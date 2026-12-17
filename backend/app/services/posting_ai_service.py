"""Bring Applications' two AI features to Jobs postings.

Reading: the posting is read with the same prompt and evidence checks autofill uses, for
what it asks for (skills, qualifications, day to day), on a smaller model than
autofill's (``openai_posting_reading_model``). The salary is read by rules first, with
the AI's reading as the fallback. Postings are public and shared, so one reading per
description serves every member; the member who opens a posting first pays one request
from the posting-reading quota.

Matching: a member's private résumé match for a posting, the same analysis Applications
runs, charged to the résumé-tailoring quota.
"""

from __future__ import annotations

import asyncio
from typing import cast
from uuid import UUID

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import JobBoardProvider
from app.core.errors import AppError
from app.core.settings import Settings
from app.core.time import utc_now
from app.db.row_security import allow_posting_insights
from app.models.job_posting import JobPosting
from app.models.job_posting_insight import JobPostingInsight
from app.models.posting_ai_analysis import PostingAiAnalysis
from app.models.user import User
from app.repositories.posting_repository import PostingRepository
from app.schemas.posting import PostingInsight, PostingMatchResponse
from app.services.account_data import lock_active_user
from app.services.ai_provider import AiProvider
from app.services.ai_quota import reserve_ai_request
from app.services.job_boards.reading import (
    READING_VERSION,
    highlights_from_details,
    insight_response,
    is_current,
    posting_document,
    reading_salary,
)
from app.services.job_posting_extraction_provider import (
    JobPostingExtractionProvider,
    OpenAiJobPostingExtractionProvider,
    close_extraction_provider,
    extraction_input,
)
from app.services.job_posting_extraction_validation import (
    validate_posting_extraction,
)
from app.services.resume_tailor import PROMPT_VERSION, run_resume_tailor


def _source(posting: JobPosting) -> str:
    """The board a posting came from, as autofill names sources.

    Taken from the posting key, which starts with the board's provider, not from the
    link: boards often point a posting at the company's own careers site
    ("instacart.careers/job/?gh_jid=..."), and a link is not a trustworthy source.
    """
    provider = posting.posting_key.split(":", 1)[0]
    known = {board.value for board in JobBoardProvider}
    return provider if provider in known else "html"


class PostingAiService:
    """Read postings once for everyone, and run members' résumé matches.

    In-flight readings are shared within this process, so members opening the same
    posting at once wait for one request instead of each paying for their own.
    """

    def __init__(self, repository: PostingRepository | None = None) -> None:
        self.repository = repository or PostingRepository()
        self._inflight: dict[tuple[UUID, str], asyncio.Task[PostingInsight]] = {}
        self._active = 0

    def _require_open(self, session: Session, posting_id: UUID) -> JobPosting:
        posting = self.repository.get_open(session, posting_id)
        if posting is None:
            raise AppError(
                404, "posting_not_found", "This posting is closed or doesn't exist."
            )
        return posting

    def current_insight(
        self, session: Session, posting: JobPosting
    ) -> PostingInsight | None:
        """The saved reading when it came from this description and prompt."""
        insight = self.repository.get_insight(session, posting.id)
        if insight is None or not is_current(insight, posting):
            return None
        return insight_response(insight)

    async def read(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        posting_id: UUID,
        *,
        settings: Settings,
        provider: JobPostingExtractionProvider | None = None,
    ) -> PostingInsight:
        """Return the posting's reading, reading it now if there's no current one.

        The workspace is only the quota's accounting scope.
        """
        posting = await run_in_threadpool(self._require_open, session, posting_id)
        saved = await run_in_threadpool(self.current_insight, session, posting)
        if saved is not None:
            return saved
        if provider is None and not settings.openai_api_key:
            raise AppError(
                503,
                "job_posting_ai_unconfigured",
                "ApplyHuddle's job analysis is not configured yet.",
            )
        document = posting_document(posting)
        extraction_input(document, settings.openai_job_posting_max_input_tokens)
        key = (posting.id, document.content_hash)
        if key in self._inflight:
            return await asyncio.shield(self._inflight[key])
        if self._active >= settings.job_posting_ai_concurrency:
            raise AppError(
                503,
                "job_posting_ai_busy",
                "ApplyHuddle is reading other postings. Try again shortly.",
            )
        # No await between the capacity check and taking a slot.
        self._active += 1
        user_id = current_user.id

        async def analyze() -> PostingInsight:
            reader = provider
            try:
                await run_in_threadpool(
                    reserve_ai_request,
                    session,
                    user_id,
                    workspace_id,
                    feature="posting",
                )
                if reader is None:
                    reader = OpenAiJobPostingExtractionProvider(
                        api_key=settings.openai_api_key or "",
                        model=settings.openai_posting_reading_model,
                        timeout_seconds=settings.openai_job_posting_timeout_seconds,
                        max_output_tokens=settings.openai_job_posting_max_output_tokens,
                        max_input_tokens=settings.openai_job_posting_max_input_tokens,
                    )
                extraction = await reader.extract(document)
                response = await run_in_threadpool(
                    validate_posting_extraction,
                    document,
                    extraction,
                    _source(posting),
                )
                salary_min, salary_max, currency, period = reading_salary(
                    posting.description, response
                )
                values = {
                    "posting_id": posting.id,
                    "description_sha256": document.content_hash,
                    "prompt_version": READING_VERSION,
                    "model_name": reader.model,
                    "highlights": (
                        highlights_from_details(response.posting_details)
                        if response.posting_details is not None
                        else None
                    ),
                    "salary_min": salary_min,
                    "salary_max": salary_max,
                    "salary_currency": currency,
                    "salary_period": str(period) if period else None,
                }
                return await run_in_threadpool(self._save_insight, session, values)
            finally:
                self._active -= 1
                self._inflight.pop(key, None)
                if provider is None and reader is not None:
                    await close_extraction_provider(reader)

        task = asyncio.create_task(analyze())
        self._inflight[key] = task
        return await task

    def _save_insight(
        self, session: Session, values: dict[str, object]
    ) -> PostingInsight:
        """Save the reading and return it as stored, so it matches later reads."""
        allow_posting_insights(session)
        self.repository.save_insight(session, values)
        session.commit()
        saved = self.repository.get_insight(session, cast(UUID, values["posting_id"]))
        return insight_response(cast(JobPostingInsight, saved))

    def get_match(
        self, session: Session, posting_id: UUID, current_user: User
    ) -> PostingMatchResponse:
        """The member's saved match for an open posting."""
        posting = self._require_open(session, posting_id)
        match = self.repository.get_match(
            session, posting.id, current_user.id, PROMPT_VERSION
        )
        if match is None:
            raise AppError(
                404,
                "ai_analysis_not_found",
                "No résumé match has been run for this posting.",
            )
        return PostingMatchResponse.from_analysis(match)

    def run_match(
        self,
        session: Session,
        workspace_id: UUID,
        posting_id: UUID,
        current_user: User,
        provider: AiProvider,
    ) -> PostingMatchResponse:
        """Match the member's résumé against the posting and save it for them."""
        posting = self._require_open(session, posting_id)
        if not posting.description.strip():
            raise AppError(
                400,
                "job_description_required",
                "This posting has no description to match against.",
            )
        result = run_resume_tailor(
            session,
            current_user,
            workspace_id,
            provider,
            company_name=posting.company_name,
            job_title=posting.title,
            job_description=posting.description,
        )
        lock_active_user(session, current_user.id)
        match = self.repository.get_match(
            session, posting.id, current_user.id, PROMPT_VERSION
        )
        result_data = result.model_dump(mode="json")
        if match is None:
            match = PostingAiAnalysis(
                posting_id=posting.id,
                user_id=current_user.id,
                prompt_version=PROMPT_VERSION,
                provider_name=provider.name,
                model_name=provider.model,
                result=result_data,
            )
            session.add(match)
        else:
            match.provider_name = provider.name
            match.model_name = provider.model
            match.result = result_data
            match.updated_at = utc_now()
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409,
                "ai_analysis_conflict",
                "The match could not be saved. Please try again.",
            ) from error
        session.refresh(match)
        return PostingMatchResponse.from_analysis(match)

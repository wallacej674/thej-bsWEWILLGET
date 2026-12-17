"""Run one résumé match: check the member's résumé is usable, reserve tailoring quota,
call the provider and validate what it returns. Applications and Jobs both use this, so
a match means the same thing on both pages; each caller saves the result its own way."""

from dataclasses import dataclass
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.user import User
from app.repositories.resume_repository import ResumeRepository
from app.schemas.ai_analysis import ResumeTailorResult
from app.services.account_data import lock_active_user
from app.services.ai_provider import AiProvider, UnconfiguredAiProvider
from app.services.ai_quota import reserve_ai_request

PROMPT_VERSION = "resume-tailor-v1"


@dataclass
class ResumeTailorPrompt:
    """Collect the job and the requesting member's private résumé into provider input."""

    company_name: str
    job_title: str
    job_description: str
    resume_text: str
    ats_warnings: list[str]


def run_resume_tailor(
    session: Session,
    current_user: User,
    workspace_id: UUID,
    provider: AiProvider,
    *,
    company_name: str,
    job_title: str,
    job_description: str,
    resumes: ResumeRepository | None = None,
) -> ResumeTailorResult:
    """Return a validated match for this job against the member's résumé.

    Quota is reserved (and committed) before the provider call, so a failed call still
    counts. The workspace is only the quota's accounting scope.
    """
    resume = (resumes or ResumeRepository()).get_for_user(session, current_user.id)
    if resume is None:
        raise AppError(
            400,
            "resume_required",
            "Upload a resume before tailoring it to this job.",
        )
    if resume.parser_status == "unreadable" or not resume.extracted_text.strip():
        raise AppError(
            400,
            "resume_unreadable",
            "Upload a readable resume before tailoring it to this job.",
        )

    prompt = ResumeTailorPrompt(
        company_name=company_name,
        job_title=job_title,
        job_description=job_description,
        resume_text=resume.extracted_text,
        ats_warnings=resume.parser_warnings,
    )
    if not isinstance(provider, UnconfiguredAiProvider):
        lock_active_user(session, current_user.id)
        reserve_ai_request(session, current_user.id, workspace_id)
    raw_result = provider.tailor_resume(prompt)
    try:
        return ResumeTailorResult.model_validate(raw_result)
    except ValidationError as error:
        raise AppError(
            502,
            "ai_provider_invalid_response",
            "The AI provider returned an invalid response.",
        ) from error

"""Serve the Jobs page: list and open the software postings downloaded from job
boards. Postings are shared by every workspace, so nothing here is workspace-scoped;
row security still requires a signed-in member."""

from __future__ import annotations

from datetime import UTC
from math import ceil
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.enums import PostingAvailability, PostingLevel, WorkArrangement
from app.core.errors import AppError
from app.core.time import application_today
from app.models.job_posting import JobPosting
from app.repositories.posting_repository import PostingRepository
from app.schemas.application import Pagination
from app.schemas.posting import (
    CompanyCount,
    PostingDetail,
    PostingListResponse,
    PostingSummary,
)
from app.services.job_boards.deadline import availability, may_be_closed_before
from app.services.job_boards.reading import insight_response, is_current


def _availability(posting: JobPosting) -> PostingAvailability:
    """Judge the posting by its deadline or age as of today in the product's time zone."""
    listed_on = (posting.posted_at or posting.first_seen_at).astimezone(UTC).date()
    return availability(posting.application_deadline, listed_on, application_today())


class PostingService:
    """Read-only access to open postings for signed-in members."""

    def __init__(self, repository: PostingRepository | None = None) -> None:
        self.repository = repository or PostingRepository()

    def list_open(
        self,
        session: Session,
        *,
        search: str | None,
        level: PostingLevel | None,
        work_arrangement: WorkArrangement | None,
        company: str | None,
        hide_may_be_closed: bool,
        page: int,
        page_size: int,
    ) -> PostingListResponse:
        """One page of open postings, newest first, with the company filter's choices."""
        items, total = self.repository.list_open(
            session,
            search=search,
            level=level,
            work_arrangement=work_arrangement,
            company=company,
            may_be_closed_before=(
                may_be_closed_before(application_today())
                if hide_may_be_closed
                else None
            ),
            page=page,
            page_size=page_size,
        )
        return PostingListResponse(
            items=[
                PostingSummary.from_posting(item, _availability(item)) for item in items
            ],
            pagination=Pagination(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=ceil(total / page_size) if total else 0,
            ),
            companies=[
                CompanyCount(name=name, open_postings=count)
                for name, count in self.repository.open_companies(session)
            ],
        )

    def get_open(self, session: Session, posting_id: UUID) -> PostingDetail:
        """One open posting with its description and, when it has been read with AI
        since its description last changed, that reading; 404 when unknown or closed."""
        posting = self.repository.get_open(session, posting_id)
        if posting is None:
            raise AppError(
                404, "posting_not_found", "This posting is closed or doesn't exist."
            )
        detail = PostingDetail.from_posting(posting, _availability(posting))
        insight = self.repository.get_insight(session, posting.id)
        if insight is not None and is_current(insight, posting):
            detail.insight = insight_response(insight)
        return detail

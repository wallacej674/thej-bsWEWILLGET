"""Serve the Jobs page: list and open the software postings downloaded from job
boards. Postings are shared by every workspace, so nothing here is workspace-scoped;
row security still requires a signed-in member."""

from __future__ import annotations

from math import ceil
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.enums import PostingLevel, WorkArrangement
from app.core.errors import AppError
from app.repositories.posting_repository import PostingRepository
from app.schemas.application import Pagination
from app.schemas.posting import (
    CompanyCount,
    PostingDetail,
    PostingListResponse,
    PostingSummary,
)
from app.services.job_boards.reading import insight_response, is_current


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
            page=page,
            page_size=page_size,
        )
        return PostingListResponse(
            items=[PostingSummary.model_validate(item) for item in items],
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
        detail = PostingDetail.model_validate(posting)
        insight = self.repository.get_insight(session, posting.id)
        if insight is not None and is_current(insight, posting):
            detail.insight = insight_response(insight)
        return detail

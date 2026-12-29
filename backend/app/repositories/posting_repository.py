"""Read open postings for members and write board downloads for the sync, plus each
posting's shared AI reading and members' résumé matches. Row security lets any
signed-in member read postings and readings; posting writes need the sync's
``app.job_sync`` flag, reading writes need ``app.posting_insights``, and a match is
visible to its member only."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Select,
    delete,
    func,
    literal_column,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, defer

from app.core.enums import JobBoardProvider, PostingLevel, WorkArrangement
from app.models.job_board import JobBoard
from app.models.job_posting import JobPosting
from app.models.job_posting_insight import JobPostingInsight
from app.models.posting_ai_analysis import PostingAiAnalysis

# Columns a new download overwrites; first_seen_at and id never change.
_REFRESHED = (
    "posting_key",
    "company_name",
    "title",
    "location",
    "department",
    "url",
    "description",
    "level",
    "work_arrangement",
    "employment_type",
    "classifier_version",
    "posted_at",
    "application_deadline",
    "deadline_may_change",
)


class PostingRepository:
    """Queries over job boards and the software postings downloaded from them."""

    # Boards: used by the sync only.

    def add_missing_boards(
        self,
        session: Session,
        boards: Iterable[tuple[JobBoardProvider, str, str]],
    ) -> None:
        """Insert boards that aren't recorded yet; existing boards keep their state."""
        rows = [
            {"id": uuid4(), "provider": provider, "token": token, "company_name": name}
            for provider, token, name in boards
        ]
        if rows:
            session.execute(
                insert(JobBoard)
                .values(rows)
                .on_conflict_do_nothing(constraint="uq_job_boards_provider_token")
            )

    def active_boards(self, session: Session) -> list[JobBoard]:
        """Every board the sync should download, in a stable order."""
        return list(
            session.scalars(
                select(JobBoard)
                .where(JobBoard.active.is_(True))
                .order_by(JobBoard.provider, JobBoard.token)
            )
        )

    # Postings: written by the sync.

    def upsert_postings(
        self, session: Session, rows: Sequence[dict[str, Any]], now: datetime
    ) -> tuple[int, int]:
        """Insert new postings and refresh known ones, reopening any that had closed.

        Returns (added, kept).
        """
        if not rows:
            return 0, 0
        values = insert(JobPosting).values(
            [
                {"id": uuid4(), **row, "first_seen_at": now, "last_seen_at": now}
                for row in rows
            ]
        )
        upsert = values.on_conflict_do_update(
            constraint="uq_job_postings_board_external_id",
            set_={
                **{column: values.excluded[column] for column in _REFRESHED},
                "last_seen_at": now,
                "closed_at": None,
            },
        )
        inserted: list[bool] = list(
            session.scalars(
                upsert.returning(literal_column("xmax = 0", Boolean).label("inserted"))
            )
        )
        added = sum(1 for flag in inserted if flag)
        return added, len(inserted) - added

    def close_missing(
        self, session: Session, board_id: UUID, listed: Iterable[str], now: datetime
    ) -> int:
        """Close the board's open postings that a complete download no longer lists."""
        result = session.execute(
            update(JobPosting)
            .where(
                JobPosting.board_id == board_id,
                JobPosting.closed_at.is_(None),
                JobPosting.external_id.not_in(list(listed)),
            )
            .values(closed_at=now)
        )
        return int(getattr(result, "rowcount", 0) or 0)

    def mark_seen(self, session: Session, board_id: UUID, now: datetime) -> int:
        """Record that an unchanged board still lists all its open postings."""
        result = session.execute(
            update(JobPosting)
            .where(JobPosting.board_id == board_id, JobPosting.closed_at.is_(None))
            .values(last_seen_at=now)
        )
        return int(getattr(result, "rowcount", 0) or 0)

    def delete_closed_before(self, session: Session, cutoff: datetime) -> int:
        """Delete postings that closed before the cutoff. Their AI readings and résumé
        matches go with them; applications keep their own copy of the job."""
        result = session.execute(
            delete(JobPosting).where(JobPosting.closed_at < cutoff)
        )
        return int(getattr(result, "rowcount", 0) or 0)

    # Postings: read by members.

    def _open(
        self,
        *,
        search: str | None,
        level: PostingLevel | None,
        work_arrangement: WorkArrangement | None,
        company: str | None,
        may_be_closed_before: datetime | None,
    ) -> Select[JobPosting]:
        """Open postings matching the Jobs page's filters. ``may_be_closed_before``
        leaves out those listed before then that state no deadline."""
        query = select(JobPosting).where(JobPosting.closed_at.is_(None))
        if search:
            query = query.where(
                or_(
                    JobPosting.title.icontains(search, autoescape=True),
                    JobPosting.company_name.icontains(search, autoescape=True),
                    JobPosting.location.icontains(search, autoescape=True),
                )
            )
        if level is not None:
            query = query.where(JobPosting.level == level)
        if work_arrangement is not None:
            query = query.where(JobPosting.work_arrangement == work_arrangement)
        if company:
            query = query.where(JobPosting.company_name == company)
        if may_be_closed_before is not None:
            listed_at = func.coalesce(JobPosting.posted_at, JobPosting.first_seen_at)
            query = query.where(
                or_(
                    JobPosting.application_deadline.is_not(None),
                    listed_at >= may_be_closed_before,
                )
            )
        return query

    def list_open(
        self,
        session: Session,
        *,
        search: str | None,
        level: PostingLevel | None,
        work_arrangement: WorkArrangement | None,
        company: str | None,
        may_be_closed_before: datetime | None,
        page: int,
        page_size: int,
    ) -> tuple[list[JobPosting], int]:
        """One page of open postings, newest first, and how many match in all."""
        query = self._open(
            search=search,
            level=level,
            work_arrangement=work_arrangement,
            company=company,
            may_be_closed_before=may_be_closed_before,
        )
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        items = session.scalars(
            query.order_by(
                JobPosting.posted_at.desc().nulls_last(),
                JobPosting.first_seen_at.desc(),
                JobPosting.id,
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(items), int(total)

    def open_companies(self, session: Session) -> list[tuple[str, int]]:
        """Companies with open postings and how many each has, for the company filter."""
        rows = session.execute(
            select(JobPosting.company_name, func.count())
            .where(JobPosting.closed_at.is_(None))
            .group_by(JobPosting.company_name)
            .order_by(JobPosting.company_name)
        )
        return [(name, int(count)) for name, count in rows]

    def get_open(self, session: Session, posting_id: UUID) -> JobPosting | None:
        """An open posting by id, or None when it's unknown or has closed."""
        return session.scalar(
            select(JobPosting).where(
                JobPosting.id == posting_id, JobPosting.closed_at.is_(None)
            )
        )

    def by_url(
        self, session: Session, urls: Iterable[str], *, posting_keys: Iterable[str] = ()
    ) -> dict[str, JobPosting]:
        """Postings, open or closed, by link and optional trusted key. Descriptions
        aren't loaded; aliases can still find the board's current availability."""
        wanted = set(urls)
        keys = set(posting_keys)
        if not wanted and not keys:
            return {}
        postings = session.scalars(
            select(JobPosting)
            .where(or_(JobPosting.url.in_(wanted), JobPosting.posting_key.in_(keys)))
            .options(defer(JobPosting.description))
        )
        result = {}
        for posting in postings:
            result[posting.url] = posting
            result[posting.posting_key] = posting
        return result

    def get_insight(
        self, session: Session, posting_id: UUID
    ) -> JobPostingInsight | None:
        """The saved AI reading of a posting, current or not."""
        return session.get(JobPostingInsight, posting_id, populate_existing=True)

    def save_insight(self, session: Session, values: dict[str, Any]) -> None:
        """Insert or replace a posting's reading. The caller sets the insights flag."""
        statement = insert(JobPostingInsight).values(**values)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[JobPostingInsight.posting_id],
                set_={
                    **{
                        key: statement.excluded[key]
                        for key in values
                        if key != "posting_id"
                    },
                    "updated_at": func.now(),
                },
            )
        )

    def get_match(
        self, session: Session, posting_id: UUID, user_id: UUID, prompt_version: str
    ) -> PostingAiAnalysis | None:
        """A member's saved résumé match for a posting."""
        return session.scalar(
            select(PostingAiAnalysis).where(
                PostingAiAnalysis.posting_id == posting_id,
                PostingAiAnalysis.user_id == user_id,
                PostingAiAnalysis.prompt_version == prompt_version,
            )
        )

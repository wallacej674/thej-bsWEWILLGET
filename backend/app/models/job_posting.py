"""Map job_postings: one open (or recently closed) job advertisement downloaded from
a job board. Postings are public job ads shared by every workspace: any signed-in
member may read them, and only the sync command may write them."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import EmploymentType, PostingLevel, WorkArrangement
from app.db.base import Base


class JobPosting(Base):
    """A software posting as its board last listed it, with facts the classifier read.

    Only postings the classifier counts as software roles are stored.

    ``posting_key`` is the posting's identity on its board (provider, board token and
    the board's job number), so different links to the same job share one key.
    ``closed_at`` is set when a complete download of the board no longer lists it; the
    sync deletes the posting once it has been closed for a while.
    """

    __tablename__ = "job_postings"
    __table_args__ = (
        UniqueConstraint(
            "board_id", "external_id", name="uq_job_postings_board_external_id"
        ),
        UniqueConstraint("posting_key", name="uq_job_postings_posting_key"),
        CheckConstraint(
            "level IN ('internship', 'new_grad', 'entry', 'mid', 'senior', "
            "'unspecified')",
            name="ck_job_postings_level",
        ),
        CheckConstraint(
            "work_arrangement IN ('remote', 'hybrid', 'onsite', 'unknown')",
            name="ck_job_postings_work_arrangement",
        ),
        CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract', "
            "'internship', 'temporary', 'unknown')",
            name="ck_job_postings_employment_type",
        ),
        # The Jobs page lists open postings newest first.
        Index(
            "ix_job_postings_open_posted",
            "posted_at",
            postgresql_where=text("closed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    board_id: Mapped[UUID] = mapped_column(
        ForeignKey("job_boards.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(100), nullable=False)
    posting_key: Mapped[str] = mapped_column(String(300), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    location: Mapped[str] = mapped_column(String(300), nullable=False)
    department: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[PostingLevel] = mapped_column(String(20), nullable=False)
    work_arrangement: Mapped[WorkArrangement] = mapped_column(
        String(20), nullable=False
    )
    employment_type: Mapped[EmploymentType] = mapped_column(String(20), nullable=False)
    classifier_version: Mapped[int] = mapped_column(Integer, nullable=False)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The last day to apply, when the posting states one, and whether it says that day
    # may change. A passed deadline doesn't close the posting: boards often keep listing
    # it, and only ``closed_at`` records that the job is gone.
    application_deadline: Mapped[date | None] = mapped_column(Date)
    deadline_may_change: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

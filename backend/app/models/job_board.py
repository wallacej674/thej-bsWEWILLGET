"""Map job_boards: one company's public board on a hiring system, such as Stripe's
Greenhouse board, which the sync command downloads. Boards are shared by every
workspace, and only the sync may change them."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import JobBoardProvider
from app.db.base import Base


class JobBoard(Base):
    """Remember a board and how its last downloads went.

    ``etag`` lets an unchanged board answer 304 instead of resending every posting;
    it is only trusted when ``classifier_version`` matches the current classifier, so
    a classifier change re-reads every board in full.
    """

    __tablename__ = "job_boards"
    __table_args__ = (
        UniqueConstraint("provider", "token", name="uq_job_boards_provider_token"),
        CheckConstraint(
            "provider IN ('greenhouse', 'lever')", name="ck_job_boards_provider"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    provider: Mapped[JobBoardProvider] = mapped_column(String(20), nullable=False)
    token: Mapped[str] = mapped_column(String(100), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    etag: Mapped[str | None] = mapped_column(String(200))
    classifier_version: Mapped[int | None] = mapped_column(Integer)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consecutive_failures: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

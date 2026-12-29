"""Persist workspace posting snapshots, recommendations and private recipient choices.

Snapshots outlive global board cleanup. A recommendation's recipients are fixed when
sent; revoking a recipient grant prevents membership readmission restoring old work.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import EmploymentType, SalaryPeriod, WorkArrangement
from app.db.base import Base


class SharedPosting(Base):
    """One durable, public posting snapshot per workspace and posting identity."""

    __tablename__ = "shared_postings"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "posting_identity", name="uq_shared_posting_identity"
        ),
        UniqueConstraint("id", "workspace_id", name="uq_shared_posting_workspace"),
        CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0", name="ck_shared_posting_salary_min"
        ),
        CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0", name="ck_shared_posting_salary_max"
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="ck_shared_posting_salary_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    posting_identity: Mapped[str] = mapped_column(String(2048), nullable=False)
    posting_key: Mapped[str | None] = mapped_column(String(300))
    job_posting_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("job_postings.id", ondelete="SET NULL")
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    job_posting_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    normalized_job_posting_url: Mapped[str] = mapped_column(
        String(2048), nullable=False
    )
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    work_arrangement: Mapped[WorkArrangement] = mapped_column(
        String(20), nullable=False
    )
    employment_type: Mapped[EmploymentType] = mapped_column(String(20), nullable=False)
    job_description: Mapped[str | None] = mapped_column(Text)
    posting_highlights: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[SalaryPeriod | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PostingShare(Base):
    """One sender's recommendation, whose recipients can each decide privately."""

    __tablename__ = "posting_shares"
    __table_args__ = (
        ForeignKeyConstraint(
            ["shared_posting_id", "workspace_id"],
            ["shared_postings.id", "shared_postings.workspace_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "workspace_id", name="uq_posting_share_workspace"),
        UniqueConstraint(
            "workspace_id", "sender_id", "request_id", name="uq_posting_share_request"
        ),
        Index("ix_posting_shares_posting", "shared_posting_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    shared_posting_id: Mapped[UUID] = mapped_column(nullable=False)
    sender_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    request_id: Mapped[UUID] = mapped_column(nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    recipient_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PostingShareRecipient(Base):
    """A recommendation's fixed recipient grant, independent of later membership."""

    __tablename__ = "posting_share_recipients"
    __table_args__ = (
        ForeignKeyConstraint(
            ["share_id", "workspace_id"],
            ["posting_shares.id", "posting_shares.workspace_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("share_id", "user_id", name="uq_posting_share_recipient"),
        Index(
            "ix_posting_share_recipient_user", "workspace_id", "user_id", "revoked_at"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    share_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SharedPostingDecision(Base):
    """One member's private save/pass choice, shared across duplicate recommendations."""

    __tablename__ = "shared_posting_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["shared_posting_id", "workspace_id"],
            ["shared_postings.id", "shared_postings.workspace_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "shared_posting_id", "user_id", name="uq_shared_posting_decision"
        ),
        CheckConstraint(
            "decision IN ('saved', 'passed')", name="ck_shared_posting_decision"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    shared_posting_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

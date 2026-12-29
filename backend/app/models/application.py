"""Map job_applications, including ownership, workspace scope, salary constraints,
URL uniqueness, board identity indexes, deletion attribution, and found-by credit. API
schemas describe the public representation separately."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import (
    ApplicationStatus,
    EmploymentType,
    SalaryPeriod,
    WorkArrangement,
)
from app.db.base import Base


class JobApplication(Base):
    """Persist authored workspace history, including recoverable deletion state.

    The URL uniqueness key includes deleted rows so creating a duplicate cannot bypass
    restoration. Foreign keys restrict accidental removal of referenced
    users/workspaces; analyses use their own cascading relationship.
    """

    __tablename__ = "job_applications"
    # Mirror API validation at storage boundaries, including writers outside FastAPI.
    __table_args__ = (
        CheckConstraint(
            "status IN ('applied', 'rejected', 'withdrawn', 'closed')",
            name="ck_application_status",
        ),
        CheckConstraint(
            "work_arrangement IN ('remote', 'hybrid', 'onsite', 'unknown')",
            name="ck_application_work_arrangement",
        ),
        CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract', "
            "'internship', 'temporary', 'unknown')",
            name="ck_application_employment_type",
        ),
        CheckConstraint(
            "salary_period IS NULL OR salary_period IN ('hourly', 'monthly', 'yearly')",
            name="ck_application_salary_period",
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_min >= 0", name="ck_application_salary_min"
        ),
        CheckConstraint(
            "salary_max IS NULL OR salary_max >= 0", name="ck_application_salary_max"
        ),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="ck_application_salary_range",
        ),
        CheckConstraint(
            "(salary_min IS NULL AND salary_max IS NULL) OR salary_period IS NOT NULL",
            name="ck_application_salary_period_required",
        ),
        UniqueConstraint(
            "workspace_id",
            "owner_id",
            "normalized_job_posting_url",
            name="uq_application_workspace_owner_normalized_url",
        ),
        # Composite indexes backing the workspace-scoped dashboard aggregates and
        # per-owner accountability rollups at 100+ members.
        Index(
            "ix_job_applications_workspace_owner_status",
            "workspace_id",
            "owner_id",
            "status",
        ),
        Index(
            "ix_job_applications_workspace_application_date",
            "workspace_id",
            "application_date",
        ),
        Index(
            "ix_job_applications_workspace_updated_at",
            "workspace_id",
            "updated_at",
        ),
        # The "Not applied" view groups and anti-joins teammates' records by posting.
        Index(
            "ix_job_applications_workspace_normalized_url",
            "workspace_id",
            "normalized_job_posting_url",
        ),
        Index(
            "ix_job_applications_workspace_owner_posting_key",
            "workspace_id",
            "owner_id",
            "posting_key",
        ),
        Index(
            "ix_job_applications_found_by_user_id",
            "workspace_id",
            "found_by_user_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    # Moderation can make the deleting actor different from the immutable author.
    deleted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    # The teammate whose posting this was copied from with "I applied too". Null for
    # postings the owner found themselves. Users are never hard-deleted, so the
    # credit survives even when the original record is erased.
    found_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    job_posting_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    # Keep the original display URL as well as the canonical duplicate-comparison key.
    normalized_job_posting_url: Mapped[str] = mapped_column(
        String(2048), nullable=False
    )
    # Board identity unifies alternate public links; unknown sources use URL fallback.
    # Keep historical duplicate records rather than deleting them in a migration.
    posting_key: Mapped[str | None] = mapped_column(String(512))
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    work_arrangement: Mapped[WorkArrangement] = mapped_column(
        String(20), nullable=False
    )
    employment_type: Mapped[EmploymentType] = mapped_column(String(20), nullable=False)
    application_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[ApplicationStatus] = mapped_column(String(20), nullable=False)
    # Use exact fixed-point amounts; binary floats can misrepresent cents.
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[SalaryPeriod | None] = mapped_column(String(20))
    job_description: Mapped[str | None] = mapped_column(Text)
    # The reviewed skills, qualifications, and responsibilities from autofill, in the
    # PostingHighlights shape. Null when the posting was entered by hand.
    # none_as_null stores Python None as SQL NULL rather than a JSON null value.
    posting_highlights: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

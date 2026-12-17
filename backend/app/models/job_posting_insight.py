"""Map job_posting_insights: the AI's reading of one posting (skills, qualifications,
responsibilities and any stated salary), the same one Applications gets from autofill.
Postings are public, so one reading serves every member. Members read it; only the
summarizing service, which sets ``app.posting_insights``, writes it."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class JobPostingInsight(Base):
    """One reading per posting, tied to the description it came from."""

    __tablename__ = "job_posting_insights"
    __table_args__ = (
        CheckConstraint(
            "salary_period IS NULL OR salary_period IN ('hourly', 'monthly', 'yearly')",
            name="ck_job_posting_insights_salary_period",
        ),
    )

    posting_id: Mapped[UUID] = mapped_column(
        ForeignKey("job_postings.id", ondelete="CASCADE"), primary_key=True
    )
    # When the board changes the description, this no longer matches and the posting
    # is read again.
    description_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # A PostingHighlights dict, or null when the posting named nothing to highlight.
    highlights: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[str | None] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

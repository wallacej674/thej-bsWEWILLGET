"""Describe postings as the Jobs page receives them: summaries for the list, one
posting's full description and AI reading for the preview, the company filter's
choices, and a member's résumé match for a posting."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import (
    EmploymentType,
    PostingAvailability,
    PostingLevel,
    SalaryPeriod,
    WorkArrangement,
)
from app.models.job_posting import JobPosting
from app.models.posting_ai_analysis import PostingAiAnalysis
from app.schemas.ai_analysis import ResumeTailorResult
from app.schemas.application import Pagination, PostingHighlights


class PostingSummary(BaseModel):
    """One open posting in the Jobs list."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_name: str
    title: str
    location: str
    department: str | None
    url: str
    level: PostingLevel
    work_arrangement: WorkArrangement
    employment_type: EmploymentType
    posted_at: datetime | None
    first_seen_at: datetime
    # The last day to apply, when the posting states one.
    application_deadline: date | None
    deadline_may_change: bool
    # Worked out when the posting is read, not stored, so it can't go stale.
    availability: PostingAvailability

    @classmethod
    def from_posting(
        cls, posting: JobPosting, availability: PostingAvailability
    ) -> Self:
        """The stored posting, with the availability the service worked out for today."""
        values = {
            name: getattr(posting, name)
            for name in cls.model_fields
            if hasattr(posting, name)
        }
        return cls(**values, availability=availability)


class PostingInsight(BaseModel):
    """What the AI read in a posting: the highlights Applications shows (skills,
    qualifications, day to day) and any salary the posting states."""

    highlights: PostingHighlights | None
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    salary_period: SalaryPeriod | None = None


class PostingDetail(PostingSummary):
    """One posting with its description as plain text."""

    description: str
    # None until the posting has been read with AI, or after its description changed.
    insight: PostingInsight | None = None


class PostingMatchResponse(BaseModel):
    """A member's résumé match for one posting, as Applications shows it."""

    id: UUID
    posting_id: UUID
    prompt_version: str
    provider_name: str
    model_name: str
    result: ResumeTailorResult
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_analysis(cls, analysis: PostingAiAnalysis) -> PostingMatchResponse:
        """Revalidate the saved result so corrupt data isn't passed on."""
        return cls(
            id=analysis.id,
            posting_id=analysis.posting_id,
            prompt_version=analysis.prompt_version,
            provider_name=analysis.provider_name,
            model_name=analysis.model_name,
            result=ResumeTailorResult.model_validate(analysis.result),
            created_at=analysis.created_at,
            updated_at=analysis.updated_at,
        )


class CompanyCount(BaseModel):
    """A company with open postings, for the company filter."""

    name: str
    open_postings: int


class PostingListResponse(BaseModel):
    """One page of open postings, with every company that has open postings."""

    items: list[PostingSummary]
    pagination: Pagination
    companies: list[CompanyCount]

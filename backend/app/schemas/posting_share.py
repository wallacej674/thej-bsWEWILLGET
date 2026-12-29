"""Validate reviewed public posting intake and safe, recipient-specific share responses."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.enums import EmploymentType, SalaryPeriod, WorkArrangement
from app.schemas.application import (
    ApplicationCreate,
    ApplicationDeadline,
    ApplicationOwner,
    Pagination,
    PostingHighlights,
)

PostingDecision = Literal["unresolved", "saved", "passed"]


class SharedPostingInput(BaseModel):
    """Public details reviewed before sharing; never notes, application status or résumé."""

    model_config = ConfigDict(extra="forbid")

    company_name: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=200)
    job_posting_url: str = Field(min_length=1, max_length=2048)
    location: str = Field(default="Unknown", min_length=1, max_length=200)
    work_arrangement: WorkArrangement = WorkArrangement.UNKNOWN
    employment_type: EmploymentType = EmploymentType.UNKNOWN
    job_description: str | None = Field(default=None, max_length=20_000)
    posting_highlights: PostingHighlights | None = None
    salary_min: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    salary_max: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    salary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    salary_period: SalaryPeriod | None = None

    @model_validator(mode="after")
    def validate_public_details(self) -> Self:
        """Reuse application field rules so a shared snapshot can later be applied to."""
        validated = ApplicationCreate.model_validate(self.model_dump())
        for name in type(self).model_fields:
            setattr(self, name, getattr(validated, name))
        return self


class PostingShareCreate(BaseModel):
    """Send exactly one posting to named members or the current huddle."""

    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    audience: Literal["members", "huddle"] = "members"
    recipient_ids: list[UUID] = Field(default_factory=list, max_length=500)
    posting_id: UUID | None = None
    application_id: UUID | None = None
    posting: SharedPostingInput | None = None

    @model_validator(mode="after")
    def validate_source_and_audience(self) -> Self:
        if (
            sum(
                value is not None
                for value in (self.posting_id, self.application_id, self.posting)
            )
            != 1
        ):
            raise ValueError(
                "Supply exactly one of posting_id, application_id or posting"
            )
        if self.audience == "members" and not self.recipient_ids:
            raise ValueError("Choose at least one teammate")
        if self.audience == "huddle" and self.recipient_ids:
            raise ValueError("Huddle shares choose current members automatically")
        return self


class PostingDecisionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: PostingDecision


class SharedPostingResponse(SharedPostingInput):
    """The durable workspace snapshot, with no global posting lifetime dependency."""

    model_config = ConfigDict(from_attributes=True)
    id: UUID
    workspace_id: UUID
    created_at: datetime
    deadline: ApplicationDeadline | None = None

    @model_validator(mode="after")
    def validate_public_details(self) -> Self:
        # The inherited intake validator's field iteration must stay on public fields.
        return self


class PostingRecommendation(BaseModel):
    id: UUID
    sender: ApplicationOwner
    reason: str
    created_at: datetime
    revoked_at: datetime | None
    recipient_count: int


class SharedPostingItem(BaseModel):
    posting: SharedPostingResponse
    recommendations: list[PostingRecommendation]
    viewer_decision: PostingDecision
    viewer_applied: bool
    application_id: UUID | None


class PostingShareListResponse(BaseModel):
    items: list[SharedPostingItem]
    pagination: Pagination

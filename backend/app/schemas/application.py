"""Define application create/patch/read contracts, salary and URL validation, autofill
proposals, dashboard summaries, pagination with the "not applied" and "passed" view
counts, weekly goals, and deletion requests. PATCH fields are merged and revalidated by
ApplicationService."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.enums import (
    ApplicationStatus,
    EmploymentType,
    PostingAvailability,
    SalaryPeriod,
    WorkArrangement,
)
from app.core.url_normalization import normalize_job_posting_url
from app.models.application import JobApplication
from app.models.user import User
from app.schemas.job_posting_extraction import JobPostingDetails


def _trim(value: str) -> str:
    return value.strip()


def _normalize_currency(value: str | None) -> str | None:
    """Normalize an explicitly supplied three-letter ASCII code without guessing a
    currency.
    """
    if value is None:
        return None
    currency = value.upper()
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise ValueError("salary_currency must be a three-letter code")
    return currency


Requirement = Literal["required", "preferred", "unspecified"]
HighlightText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)
]


class HighlightSkill(BaseModel):
    """One skill chip: a short name and whether the posting requires or prefers it."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]
    requirement: Requirement


class HighlightQualification(BaseModel):
    """One qualification in the posting's own words, with its strength and kind."""

    model_config = ConfigDict(extra="forbid")

    text: HighlightText
    requirement: Requirement
    category: Literal["skill", "experience", "education", "certification", "other"]


class PostingHighlights(BaseModel):
    """What a posting asks for, as reviewed on the form and saved with the application.

    Autofill proposes these lists and the author may remove items before saving; the
    evidence quotes used for review are not stored.
    """

    model_config = ConfigDict(extra="forbid")

    skills: list[HighlightSkill] = Field(default_factory=list, max_length=40)
    qualifications: list[HighlightQualification] = Field(
        default_factory=list, max_length=50
    )
    responsibilities: list[HighlightText] = Field(default_factory=list, max_length=40)

    def is_empty(self) -> bool:
        return not (self.skills or self.qualifications or self.responsibilities)


def _drop_empty_highlights(
    value: PostingHighlights | None,
) -> PostingHighlights | None:
    """Store "nothing to highlight" as null so views fall back to the description."""
    return None if value is None or value.is_empty() else value


class ApplicationCreate(BaseModel):
    """Describe a complete application; ownership/workspace identity are assigned by the
    server.

    Decimal bounds mirror Numeric(12, 2). Salary amounts require an explicit period;
    partial updates are merged into this contract before saving.
    """

    company_name: str = Field(min_length=1, max_length=200)
    job_title: str = Field(min_length=1, max_length=200)
    job_posting_url: str = Field(min_length=1, max_length=2048)
    location: str = Field(min_length=1, max_length=200)
    work_arrangement: WorkArrangement
    employment_type: EmploymentType
    application_date: date | None = None
    status: ApplicationStatus = ApplicationStatus.APPLIED
    salary_min: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    salary_max: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    # Manual application entry defaults currency to USD; extracted proposals do not
    # guess it.
    salary_currency: str | None = Field(default="USD", min_length=3, max_length=3)
    salary_period: SalaryPeriod | None = None
    job_description: str | None = Field(default=None, max_length=20_000)
    posting_highlights: PostingHighlights | None = None
    notes: str | None = Field(default=None, max_length=5_000)

    @field_validator(
        "company_name", "job_title", "job_posting_url", "location", mode="before"
    )
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        return _trim(value)

    @field_validator("posting_highlights")
    @classmethod
    def drop_empty_highlights(
        cls, value: PostingHighlights | None
    ) -> PostingHighlights | None:
        return _drop_empty_highlights(value)

    @field_validator("job_posting_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        """Validate using the shared normalizer but preserve the user's original display
        URL.
        """
        normalize_job_posting_url(value)
        return value

    @field_validator("salary_currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return _normalize_currency(value)

    @field_validator("job_description", "notes")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        return _trim(value) if value is not None else None

    @model_validator(mode="after")
    def validate_salary(self) -> Self:
        """Check cross-field salary order and require a period whenever an amount exists."""
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValueError("salary_min cannot exceed salary_max")
        if (self.salary_min is not None or self.salary_max is not None) and (
            self.salary_period is None
        ):
            raise ValueError("salary_period is required when salary is provided")
        return self


class JobPostingAutofillRequest(BaseModel):
    """Request reviewable suggestions only; submitting a posting URL does not create a
    record.
    """

    job_posting_url: str = Field(min_length=1, max_length=2048)

    @field_validator("job_posting_url", mode="before")
    @classmethod
    def trim_url(cls, value: str) -> str:
        return _trim(value)


class JobPostingAutofillFields(BaseModel):
    """Carry optional proposals, including incomplete salary evidence that still needs
    review.
    """

    company_name: str | None = None
    job_title: str | None = None
    location: str | None = None
    work_arrangement: WorkArrangement | None = None
    employment_type: EmploymentType | None = None
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    salary_period: SalaryPeriod | None = None
    job_description: str | None = None


class JobPostingSalaryOption(BaseModel):
    """Offer one complete selectable salary band without merging geographically distinct
    ranges.
    """

    label: str = Field(min_length=1, max_length=200)
    salary_min: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    salary_max: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    salary_currency: str = Field(pattern=r"^[A-Z]{3}$")
    salary_period: SalaryPeriod


JobPostingSource = Literal[
    "greenhouse",
    "lever",
    "ashby",
    "workday",
    "linkedin",
    "indeed",
    "json_ld",
    "html",
    "none",
]


class JobPostingAutofillResponse(BaseModel):
    """Keep proposed fields, their sources, warnings, and richer review details together."""

    fields: JobPostingAutofillFields
    source: JobPostingSource
    warnings: list[str] = Field(default_factory=list)
    field_sources: dict[str, str] = Field(default_factory=dict)
    salary_options: list[JobPostingSalaryOption] = Field(default_factory=list)
    # Detailed extracted facts are review data; the application form controls what is
    # persisted.
    posting_details: JobPostingDetails | None = None


class ApplicationUpdate(BaseModel):
    """Distinguish omitted PATCH fields from explicit values via exclude_unset in the
    service.

    The service merges these values with the saved row and revalidates
    ApplicationCreate. Explicit null is forbidden for URL/date; nullable text and
    salary fields can be cleared subject to merged validation.
    """

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    job_title: str | None = Field(default=None, min_length=1, max_length=200)
    job_posting_url: str | None = Field(default=None, min_length=1, max_length=2048)
    location: str | None = Field(default=None, min_length=1, max_length=200)
    work_arrangement: WorkArrangement | None = None
    employment_type: EmploymentType | None = None
    application_date: date | None = None
    status: ApplicationStatus | None = None
    salary_min: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    salary_max: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    salary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    salary_period: SalaryPeriod | None = None
    job_description: str | None = Field(default=None, max_length=20_000)
    posting_highlights: PostingHighlights | None = None
    notes: str | None = Field(default=None, max_length=5_000)

    @field_validator(
        "company_name", "job_title", "job_posting_url", "location", mode="before"
    )
    @classmethod
    def trim_supplied_required_text(cls, value: str | None) -> str | None:
        return _trim(value) if value is not None else None

    @field_validator("posting_highlights")
    @classmethod
    def drop_empty_supplied_highlights(
        cls, value: PostingHighlights | None
    ) -> PostingHighlights | None:
        return _drop_empty_highlights(value)

    @field_validator("job_posting_url")
    @classmethod
    def validate_supplied_url(cls, value: str | None) -> str | None:
        """Reject an explicit null URL while allowing the field to be absent from a
        PATCH.
        """
        if value is None:
            raise ValueError("job_posting_url cannot be null")
        normalize_job_posting_url(value)
        return value

    @field_validator("application_date")
    @classmethod
    def validate_supplied_application_date(cls, value: date | None) -> date | None:
        """Reject explicit clearing of the required stored date; omission preserves its
        old value.
        """
        if value is None:
            raise ValueError("application_date cannot be null")
        return value

    @field_validator("salary_currency")
    @classmethod
    def normalize_supplied_currency(cls, value: str | None) -> str | None:
        return _normalize_currency(value)

    @field_validator("job_description", "notes")
    @classmethod
    def trim_supplied_optional_text(cls, value: str | None) -> str | None:
        return _trim(value) if value is not None else None


class ApplicationOwner(BaseModel):
    """Expose only the author identity needed by shared workspace views, without
    email/passwords.
    """

    id: UUID
    display_name: str
    avatar_url: str | None

    @classmethod
    def from_user(cls, user: User) -> "ApplicationOwner":
        """Select safe author fields instead of serializing the entire User model."""
        return cls(
            id=user.id, display_name=user.display_name, avatar_url=user.avatar_url
        )


class ApplicationDeadline(BaseModel):
    """The last day to apply that an application's posting states, if any, and whether
    the posting is likely to be taking applications. Same fields as the Jobs page's."""

    application_deadline: date | None
    deadline_may_change: bool
    availability: PostingAvailability


class ApplicationResponse(BaseModel):
    """Serialize the visible application with an explicit safe author profile."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    company_name: str
    job_title: str
    job_posting_url: str
    location: str
    work_arrangement: WorkArrangement
    employment_type: EmploymentType
    application_date: date
    status: ApplicationStatus
    salary_min: Decimal | None
    salary_max: Decimal | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None
    job_description: str | None
    posting_highlights: PostingHighlights | None = None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    owner: ApplicationOwner
    # The teammate whose posting this came from with "I applied too"; null when the
    # owner found it themselves.
    found_by: ApplicationOwner | None = None
    # Whether the requester has their own record of this posting (active or deleted).
    # Set on list, detail, create and apply-too responses; null elsewhere.
    viewer_applied: bool | None = None
    # Whether the requester marked this posting "Not for me". Set on list responses.
    viewer_passed: bool | None = None
    # How many active teammates recorded this posting. Set in the "not applied" and
    # "passed" list views.
    applicant_count: int | None = None
    # What the posting says about its deadline, worked out for active records. Null on
    # deleted and just-restored ones.
    deadline: ApplicationDeadline | None = None

    @classmethod
    def from_application(
        cls,
        application: JobApplication,
        owner: User,
        found_by: User | None = None,
        *,
        viewer_applied: bool | None = None,
        viewer_passed: bool | None = None,
        applicant_count: int | None = None,
        deadline: ApplicationDeadline | None = None,
    ) -> "ApplicationResponse":
        """Copy public fields explicitly; keep internal URL keys and deletion metadata
        out of this active-record response.

        ``found_by`` must be the user named by ``application.found_by_user_id``; the
        caller loads it so list queries can join it instead of querying per row.
        """
        return cls(
            id=application.id,
            workspace_id=application.workspace_id,
            company_name=application.company_name,
            job_title=application.job_title,
            job_posting_url=application.job_posting_url,
            location=application.location,
            work_arrangement=application.work_arrangement,
            employment_type=application.employment_type,
            application_date=application.application_date,
            status=application.status,
            salary_min=application.salary_min,
            salary_max=application.salary_max,
            salary_currency=application.salary_currency,
            salary_period=application.salary_period,
            job_description=application.job_description,
            posting_highlights=(
                PostingHighlights.model_validate(application.posting_highlights)
                if application.posting_highlights
                else None
            ),
            notes=application.notes,
            created_at=application.created_at,
            updated_at=application.updated_at,
            owner=ApplicationOwner.from_user(owner),
            found_by=ApplicationOwner.from_user(found_by) if found_by else None,
            viewer_applied=viewer_applied,
            viewer_passed=viewer_passed,
            applicant_count=applicant_count,
            deadline=deadline,
        )


class Pagination(BaseModel):
    """Describe a one-based page and matching filtered totals; an empty result has zero
    pages.
    """

    page: int
    page_size: int
    total_items: int
    total_pages: int


class ApplicationViewCounts(BaseModel):
    """Unfiltered posting counts for the requester's "not applied" and "passed" views."""

    not_applied: int
    passed: int


class ApplicationListResponse(BaseModel):
    """Pair one bounded application page with the metadata used by browser pagination,
    plus the requester's view counts for the list's view switch."""

    items: list[ApplicationResponse]
    pagination: Pagination
    view_counts: ApplicationViewCounts | None = None


class ApplicationOwnerSummary(BaseModel):
    """Attach an active-application count to one public author profile for the top-N
    list.
    """

    owner: ApplicationOwner
    count: int


class ApplicationsOverTimePoint(BaseModel):
    """Represent a Monday-start week bucket computed by the service from daily counts."""

    week_start: date
    total: int


class RecentApplicationActivity(BaseModel):
    """Describe an inferred added/updated event from the current row timestamps."""

    application_id: UUID
    company_name: str
    job_title: str
    owner: ApplicationOwner
    action: Literal["added", "updated"]
    occurred_at: datetime
    status: ApplicationStatus


class ApplicationSummaryResponse(BaseModel):
    """Bounded workspace summary.

    The payload size is independent of member count: totals are scalars,
    ``applications_over_time`` carries one workspace total per week, and
    ``top_applicants`` is capped at a small top-N. Per-owner accountability
    data lives behind the paginated team-accountability endpoint instead.
    """

    total_active: int
    current_week: int
    recently_updated: int
    deleted: int
    status_counts: dict[ApplicationStatus, int]
    work_arrangement_counts: dict[WorkArrangement, int]
    applications_over_time: list[ApplicationsOverTimePoint]
    top_applicants: list[ApplicationOwnerSummary]
    recent_activity: list[RecentApplicationActivity]


class TeamAccountabilityRow(BaseModel):
    """Combine an active member's aggregate counts with that membership's optional weekly
    goal.
    """

    owner: ApplicationOwner
    active: int
    this_week: int
    rejected: int
    last_applied: date | None
    weekly_goal: int | None


class TeamAccountabilityResponse(BaseModel):
    """Keep member accountability paginated rather than growing the main dashboard
    payload.
    """

    items: list[TeamAccountabilityRow]
    pagination: Pagination


class MyWeekPoint(BaseModel):
    """Carry one recent week's count and whether it satisfies the current target."""

    week_start: date
    total: int
    met_goal: bool


class OldestOpenApplication(BaseModel):
    """Provide a small follow-up candidate rather than embedding a full application
    record.
    """

    application_id: UUID
    company_name: str
    job_title: str
    application_date: date


class MyWeekResponse(BaseModel):
    """The current member's personal accountability snapshot."""

    weekly_goal: int | None
    applied_this_week: int
    streak_weeks: int
    day_streak: int
    recent_weeks: list[MyWeekPoint]
    oldest_open: OldestOpenApplication | None
    # Personal KPI totals for the dashboard cards. total_active/recently_updated
    # are scoped to this workspace; total_applied_all_time spans every workspace
    # the member belongs to.
    total_active: int
    recently_updated: int
    total_applied_all_time: int
    # Teammates' postings in this workspace the member has not recorded or passed on.
    to_apply_count: int
    # Active applications in this workspace that teammates copied from this member's
    # postings with "I applied too".
    found_applied_count: int


class WeeklyGoalUpdate(BaseModel):
    """Require a positive bounded target; an unset stored goal is a separate state."""

    weekly_goal: int = Field(ge=1, le=100)


class DeletedApplicationResponse(ApplicationResponse):
    """Expose author and deleting actor separately so moderation remains visible."""

    deleted_at: datetime
    deleted_by: ApplicationOwner
    moderated: bool

    @classmethod
    def from_deleted_application(
        cls,
        application: JobApplication,
        owner: User,
        deleted_by: User,
        found_by: User | None = None,
    ) -> "DeletedApplicationResponse":
        """Require deletion state and derive moderation from the actor/author difference."""
        response = ApplicationResponse.from_application(
            application, owner, found_by
        ).model_dump()
        if application.deleted_at is None:
            raise ValueError("Deleted application response requires deleted_at")
        return cls(
            **response,
            deleted_at=application.deleted_at,
            deleted_by=ApplicationOwner.from_user(deleted_by),
            moderated=deleted_by.id != owner.id,
        )


class DeletedApplicationListResponse(BaseModel):
    """Page the requester's trash with deletion attribution and counts."""

    items: list[DeletedApplicationResponse]
    pagination: Pagination


class PermanentDeleteRequest(BaseModel):
    """Choose either explicit unique IDs or bulk deletion, never both."""

    application_ids: list[UUID] = Field(default_factory=list, max_length=100)
    delete_all: bool = False

    @model_validator(mode="after")
    def validate_selection(self) -> Self:
        """Reject ambiguous/empty/duplicate selections before the service authorizes
        rows.
        """
        if self.delete_all and self.application_ids:
            raise ValueError("application_ids must be empty when delete_all is true")
        if not self.delete_all and not self.application_ids:
            raise ValueError("Select at least one application")
        if len(set(self.application_ids)) != len(self.application_ids):
            raise ValueError("application_ids must be unique")
        return self


class PermanentDeleteResponse(BaseModel):
    """Return the committed removal count so the browser can refresh its selection/page."""

    deleted_count: int

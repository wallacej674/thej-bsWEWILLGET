"""Bound and serialize deliberate sharing, private actions, and published check-ins.

The server owns identity, lifecycle timestamps, weeks, and progress snapshots. A
review's text is kept exactly as previewed; blank text and unexpected fields fail.
"""

from datetime import date, datetime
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

from app.core.enums import PostingAvailability
from app.schemas.application import Pagination

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
ActionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
ActionType = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]
HelpStatus = Literal[
    "pending", "accepted", "completed", "declined", "cancelled", "open", "closed"
]
ReviewAudience = Literal["teammate", "workspace"]


class ContextInput(BaseModel):
    """Attach at most one source whose visibility is checked by the server."""

    model_config = ConfigDict(extra="forbid")
    shared_posting_id: UUID | None = None
    application_id: UUID | None = None

    @model_validator(mode="after")
    def one_context(self) -> Self:
        if self.shared_posting_id is not None and self.application_id is not None:
            raise ValueError("Choose one posting or application context.")
        return self


class HelpRequestCreate(ContextInput):
    """The UUID is a safe-retry identity; content is fixed after explicit preview."""

    request_id: UUID
    helper_id: UUID | None = None
    audience: ReviewAudience = "teammate"
    question: ShortText
    resume_text: str = Field(min_length=1, max_length=20000)

    @model_validator(mode="after")
    def audience_helper(self) -> Self:
        if self.audience == "teammate" and self.helper_id is None:
            raise ValueError("Choose one teammate for a private review.")
        if self.audience == "workspace" and self.helper_id is not None:
            raise ValueError("Workspace reviews do not have an assigned helper.")
        return self

    @field_validator("resume_text")
    @classmethod
    def nonblank_resume(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Select some resume text to share.")
        return value


class HelpFeedback(BaseModel):
    """One human response completes an accepted review."""

    model_config = ConfigDict(extra="forbid")
    feedback: ShortText


class PostingContext(BaseModel):
    """Public posting facts explicitly copied with a private request or action."""

    company_name: str
    job_title: str
    job_posting_url: str
    availability: PostingAvailability | None
    application_deadline: date | None = None


class HelpRequestResponse(BaseModel):
    """Read a fixed audience's review; workspace roles do not broaden access."""

    id: UUID
    workspace_id: UUID
    requester_id: UUID
    helper_id: UUID | None
    audience: ReviewAudience
    requester_name: str
    helper_name: str | None
    status: HelpStatus
    question: str
    resume_text: str
    feedback: str | None
    shared_posting_id: UUID | None
    application_id: UUID | None
    context: PostingContext | None
    created_at: datetime
    updated_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None
    acknowledged_at: datetime | None
    closed_at: datetime | None
    comment_count: int
    helper_access_revoked_at: datetime | None


class HelpRequestList(BaseModel):
    """Page only requests the authenticated participant may read."""

    items: list[HelpRequestResponse]
    pagination: Pagination


class ReviewCommentCreate(BaseModel):
    """One explicitly submitted flat comment; retries retain their original UUID."""

    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    text: ShortText


class ReviewCommentResponse(BaseModel):
    """A visible comment, without parent resume text or other users' private data."""

    id: UUID
    request_id: UUID
    review_id: UUID
    workspace_id: UUID
    user_id: UUID
    author_name: str
    text: str
    created_at: datetime
    deleted_at: datetime | None


class ReviewCommentList(BaseModel):
    """Bounded discussion history; scrubbed tombstones stay outside this list."""

    items: list[ReviewCommentResponse]
    pagination: Pagination


class ChatMessageCreate(BaseModel):
    """One message for the whole workspace; retries retain their original UUID."""

    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    text: ShortText


class ChatMessageResponse(BaseModel):
    """A readable message and whether this viewer may remove it."""

    id: UUID
    request_id: UUID
    workspace_id: UUID
    user_id: UUID
    author_name: str
    text: str
    created_at: datetime
    can_delete: bool


class ChatMessageList(BaseModel):
    """Newest first. Pages follow a message, not a number, so arrivals never shift them."""

    items: list[ChatMessageResponse]
    has_more: bool


class PersonalActionCreate(ContextInput):
    """Create one private action without changing application progress."""

    request_id: UUID
    text: ActionText
    type: ActionType | None = None
    due_date: date | None = None


class PersonalActionUpdate(BaseModel):
    """Omitted fields stay unchanged; nullable type/date can deliberately be cleared."""

    model_config = ConfigDict(extra="forbid")
    text: ActionText | None = None
    type: ActionType | None = None
    due_date: date | None = None
    completed: bool | None = None

    @model_validator(mode="after")
    def nonnull_required_fields(self) -> Self:
        for name in ("text", "completed"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        return self


class PersonalActionResponse(BaseModel):
    """A private action and public context, never another member's private notes."""

    id: UUID
    workspace_id: UUID
    user_id: UUID
    text: str
    type: str | None
    due_date: date | None
    shared_posting_id: UUID | None
    application_id: UUID | None
    context: PostingContext | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PersonalActionList(BaseModel):
    """Paginate only the current member's actions."""

    items: list[PersonalActionResponse]
    pagination: Pagination


class WeeklyCheckinPublish(BaseModel):
    """Explicit publication of the current member's weekly reflection."""

    model_config = ConfigDict(extra="forbid")
    progress: ShortText
    blocker: OptionalText | None = None
    next_commitment: ShortText


class WeeklyCheckinResponse(BaseModel):
    """A shared reflection with immutable counts until its author republishes."""

    id: UUID
    workspace_id: UUID
    user_id: UUID
    author_name: str
    week_start: date
    progress: str
    blocker: str | None
    next_commitment: str
    application_count_snapshot: int
    weekly_goal_snapshot: int | None
    published_at: datetime
    updated_at: datetime


class CurrentWeeklyCheckin(BaseModel):
    """Supply one authoritative product week rather than browser-local guesses."""

    today: date
    week_start: date
    week_end: date
    timezone: str
    checkin: WeeklyCheckinResponse | None


class WeeklyCheckinList(BaseModel):
    """Workspace-shared check-in history, bounded independently of team size."""

    items: list[WeeklyCheckinResponse]
    pagination: Pagination

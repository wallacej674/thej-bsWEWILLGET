"""Describe the safe current-user response, personal data export, and password-confirmed
deletion request. Secret authentication fields are excluded from the public profile."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.user import User


class DeleteAccountRequest(BaseModel):
    """Require the current password before irreversible account anonymization."""

    password: str = Field(min_length=1, max_length=1024)


class AccountExport(BaseModel):
    """Package the requester's personal records without embedding teammate profiles."""

    id: UUID
    email: str
    display_name: str
    applications: list[dict[str, Any]]
    resume: dict[str, Any] | None
    analyses: list[dict[str, Any]]
    # Postings this person marked "Not for me".
    passed_postings: list[dict[str, Any]]
    # Résumé matches this person ran on Jobs postings.
    posting_matches: list[dict[str, Any]]
    posting_shares: list[dict[str, Any]] = Field(default_factory=list)
    shared_posting_decisions: list[dict[str, Any]] = Field(default_factory=list)
    help_requests: list[dict[str, Any]] = Field(default_factory=list)
    help_feedback: list[dict[str, Any]] = Field(default_factory=list)
    review_comments: list[dict[str, Any]] = Field(default_factory=list)
    chat_messages: list[dict[str, Any]] = Field(default_factory=list)
    personal_actions: list[dict[str, Any]] = Field(default_factory=list)
    weekly_checkins: list[dict[str, Any]] = Field(default_factory=list)


class CurrentUserResponse(BaseModel):
    """Return the safe account identity used by the browser's authenticated session
    state.
    """

    id: UUID
    display_name: str
    avatar_url: str | None

    @classmethod
    def from_user(cls, user: User) -> "CurrentUserResponse":
        """Select public fields explicitly instead of dumping authentication columns."""
        return cls(
            id=user.id,
            display_name=user.display_name,
            avatar_url=user.avatar_url,
        )

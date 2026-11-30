"""Define login, signup, verification, password-reset, password-change, and session
response payloads. Email normalization and input limits live at this API boundary."""

from datetime import datetime
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, Field, field_validator

from app.core.settings import get_settings


class SessionInfo(BaseModel):
    """Expose approximate client/session metadata and mark the requesting browser's
    session.
    """

    id: UUID
    user_agent: str | None
    ip_prefix: str | None
    created_at: datetime
    last_refreshed_at: datetime | None
    current: bool


class LoginRequest(BaseModel):
    """Bound credential input without trimming or transforming the password."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class ChangePasswordRequest(BaseModel):
    """Carry proof of the current secret and a replacement; the service enforces password
    policy.
    """

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class SignupRequest(BaseModel):
    """Collect pending account/workspace details and optional challenge proof before
    verification.
    """

    display_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    workspace_name: str = Field(min_length=1, max_length=200)
    challenge_token: str | None = Field(default=None, max_length=2048)

    @field_validator("display_name", "workspace_name")
    @classmethod
    def trim_nonempty(cls, value: str) -> str:
        """Reject whitespace-only names rather than storing a visually empty identity."""
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("This field is required.")
        return trimmed

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """Normalize syntax without DNS delivery lookup; allow test domains only in test
        mode.
        """
        if not isinstance(value, str):
            return value
        try:
            result = validate_email(
                value.strip(),
                check_deliverability=False,
                test_environment=get_settings().environment == "test",
            )
        except EmailNotValidError as error:
            raise ValueError("Enter a valid email address.") from error
        return result.normalized.lower()


class SignupResponse(BaseModel):
    """Give a generic continuation message regardless of existing-account state."""

    message: str = "Check your email to continue."


class VerifyEmailRequest(BaseModel):
    """Carry the opaque emailed bearer token; only its digest is stored."""

    token: str = Field(min_length=1, max_length=512)


class VerifyEmailResponse(BaseModel):
    """Confirm successful/idempotent verification without creating cookie authentication."""

    status: str = "verified"


class ResendVerificationRequest(BaseModel):
    """Use the same email normalization as signup when locating a pending registration."""

    email: str = Field(min_length=3, max_length=320)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return SignupRequest.normalize_email(value)


class ResendVerificationResponse(BaseModel):
    """Avoid disclosing whether an account is pending or an email was actually sent."""

    message: str = "If an account is pending, a new link was sent."


class ForgotPasswordRequest(BaseModel):
    """Normalize an address for a generic reset request without proving account
    existence.
    """

    email: str = Field(min_length=3, max_length=320)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return SignupRequest.normalize_email(value)


class ForgotPasswordResponse(BaseModel):
    """Keep known and unknown account responses indistinguishable."""

    message: str = (
        "If an account uses that email, we've sent a link to reset the password."
    )


class ResetPasswordRequest(BaseModel):
    """Pair a short-lived bearer token with the exact new password input."""

    token: str = Field(min_length=1, max_length=512)
    password: str = Field(min_length=1, max_length=1024)


class ResetPasswordResponse(BaseModel):
    """Signal completion; sign-in still requires the normal credential flow."""

    status: str = "password_reset"

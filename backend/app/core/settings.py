"""Load typed environment settings, cache them per process, and reject unsafe startup
configuration. This is the complete list of runtime settings; .env.example is the
editable setup template."""

import os
from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load typed server configuration and centralize deployment/runtime bounds.

    Process-local settings are cached by get_settings. VITE_ values belong to the
    public browser build; server secrets do not.
    """

    # Tests must use explicit process configuration rather than accidentally loading a
    # developer's .env.
    model_config = SettingsConfigDict(
        env_file=None if os.getenv("ENVIRONMENT") == "test" else ".env",
        extra="ignore",
    )

    # No default: a deploy that forgets ENVIRONMENT must fail to start rather
    # than quietly run with development behaviour (SEC-04).
    environment: Literal["development", "test", "production"]
    app_name: str = "ApplyHuddle API"
    api_v1_prefix: str = "/api/v1"
    database_url: PostgresDsn
    # Optional separate connection for Alembic, as the schema-owning migrator
    # role; the API itself connects as a DML-only role (SEC-12).
    migration_database_url: PostgresDsn | None = None
    db_pool_size: int = 5
    db_max_overflow: int = 10
    # Server-side limits for the API's connections, in milliseconds.
    db_statement_timeout_ms: int = 5_000
    db_idle_in_transaction_timeout_ms: int = 10_000
    dev_identity_header_enabled: bool = False
    cors_origins: list[str] = Field(default_factory=list)
    # Host headers the API answers to. Production must list its own domains.
    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "testserver"]
    )
    auth_jwt_secret_key: str
    auth_access_token_minutes: int = 15
    auth_refresh_token_days: int = 20
    auth_cookie_secure: bool = True
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # Sign-in throttling (SEC-03). Failures are counted per source (a
    # recognised device or an IP) so a stranger can only slow themselves
    # down; a higher account-wide limit catches attempts spread across IPs
    # and only ever pauses unrecognised devices.
    login_throttle_source_failures: int = 5
    login_throttle_account_failures: int = 20
    login_throttle_window_minutes: int = 15
    login_throttle_base_lock_seconds: int = 60
    login_throttle_max_lock_minutes: int = 60
    login_device_cookie_days: int = 365
    # Request rate limits (SEC-02), as "count/second|minute|hour|day".
    # Largest request body the API accepts at all (SEC-06); resume uploads
    # are further capped at 3 MB.
    max_request_bytes: int = 4 * 1024 * 1024
    # Days after which soft-deleted applications are erased by the purge job
    # (SEC-14). Unset by default: users can restore them, so enabling this is
    # a product decision.
    purge_deleted_applications_after_days: int | None = None
    rate_limits_enabled: bool = True
    rate_limit_login_per_ip: str = "10/minute"
    rate_limit_signup_per_ip: str = "5/hour"
    rate_limit_resend_per_email: str = "3/hour"
    rate_limit_resend_per_ip: str = "10/hour"
    rate_limit_verify_per_ip: str = "20/minute"
    rate_limit_refresh_per_session: str = "30/minute"
    rate_limit_autofill_per_user: str = "20/minute"
    rate_limit_resume_upload_per_user: str = "10/hour"
    rate_limit_forgot_password_per_email: str = "3/hour"
    rate_limit_forgot_password_per_ip: str = "10/hour"
    rate_limit_reset_password_per_ip: str = "20/hour"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_app_password: str | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "ApplyHuddle"
    smtp_starttls: bool = True
    smtp_timeout_seconds: int = 15
    frontend_base_url: str = "http://localhost:5173"
    email_verification_hours: int = 24
    verification_email_hourly_ip_limit: int = Field(default=10, ge=1)
    verification_email_hourly_domain_limit: int = Field(default=50, ge=1)
    turnstile_secret_key: str | None = None
    email_resend_cooldown_seconds: int = 60
    # How long an emailed password reset link works (SEC-10).
    password_reset_minutes: int = 30
    # Refuse passwords found in Have I Been Pwned's breach corpus (SEC-24).
    breached_password_check_enabled: bool = True
    breached_password_timeout_seconds: float = 3.0
    openai_api_key: str | None = None
    # The retained legacy parser is an explicit mode; missing LLM credentials do not
    # silently select it.
    job_posting_extraction_mode: Literal["legacy", "llm"] = "llm"
    openai_job_posting_model: str = "gpt-5.4"
    openai_job_posting_max_input_tokens: int = Field(default=60_000, ge=1000)
    openai_job_posting_max_output_tokens: int = Field(default=12_000, ge=1000, le=30000)
    openai_job_posting_timeout_seconds: int = Field(default=45, ge=1, le=120)
    job_posting_document_max_characters: int = Field(default=50_000, ge=1000, le=200000)
    job_posting_ai_concurrency: int = Field(default=3, ge=1, le=20)
    job_posting_ai_cache_seconds: int = Field(default=300, ge=0, le=3600)
    ai_autofill_daily_user_limit: int = Field(default=30, ge=0)
    ai_autofill_daily_workspace_limit: int = Field(default=150, ge=0)
    ai_autofill_monthly_request_limit: int = Field(default=1000, ge=0)
    openai_resume_tailor_model: str = "gpt-5.4-nano"
    openai_resume_tailor_max_input_tokens: int = 30_000
    openai_resume_tailor_max_output_tokens: int = 1_800
    openai_resume_tailor_timeout_seconds: int = 30
    ai_tailor_daily_user_limit: int = Field(default=20, ge=0)
    ai_tailor_daily_workspace_limit: int = Field(default=100, ge=0)
    ai_tailor_monthly_request_limit: int = Field(default=1000, ge=0)
    # Reading a Jobs posting with AI. Board postings are clean text, so a smaller model
    # than autofill's reads them as well at about a third of the cost; the salary is read
    # by rules first. Each posting is read once for everyone, so the limits are higher
    # than autofill's.
    openai_posting_reading_model: str = "gpt-5.4-mini"
    ai_posting_daily_user_limit: int = Field(default=100, ge=0)
    ai_posting_daily_workspace_limit: int = Field(default=300, ge=0)
    ai_posting_monthly_request_limit: int = Field(default=3000, ge=0)
    log_level: str = "INFO"
    app_timezone: str = "America/Chicago"
    # Hard cap on active members per workspace, enforced on invite and accept.
    # Conservative default for the low-hundreds target; raise as scale grows.
    workspace_member_cap: int = 500
    # Abuse caps (SEC-18): workspaces one person can own, and invitations
    # one workspace can have waiting at once.
    max_workspaces_per_user: int = 20
    max_pending_invitations_per_workspace: int = 200
    seed_jonathan_email: str = "jonathan@example.test"
    seed_jonathan_display_name: str = "Jonathan"
    seed_kareem_email: str = "kareem@example.test"
    seed_kareem_display_name: str = "Kareem"

    def validate_configuration(self) -> None:
        """Refuse to start with settings that are unsafe (SEC-04)."""
        if self.dev_identity_header_enabled and self.environment not in {
            "development",
            "test",
        }:
            message = "DEV_IDENTITY_HEADER_ENABLED may only be enabled in development or test."
            raise RuntimeError(message)
        if "*" in self.cors_origins:
            raise RuntimeError(
                "CORS_ORIGINS must not include a wildcard with credentials."
            )
        if self.environment == "production":
            self._validate_production()

    def _validate_production(self) -> None:
        """Reject unsafe transport, host, signing, and email configuration before serving
        requests.
        """
        if not self.auth_cookie_secure:
            raise RuntimeError("AUTH_COOKIE_SECURE must be enabled in production.")
        if not jwt_secret_is_strong(self.auth_jwt_secret_key):
            raise RuntimeError(
                "AUTH_JWT_SECRET_KEY must be a random value of at least 32 bytes "
                "in production, not a placeholder."
            )
        insecure_origins = [
            origin for origin in self.cors_origins if not origin.startswith("https://")
        ]
        if insecure_origins:
            raise RuntimeError("CORS_ORIGINS must all use https:// in production.")
        if not self.allowed_hosts or "*" in self.allowed_hosts:
            raise RuntimeError(
                "ALLOWED_HOSTS must list the API's own host names in production."
            )
        if database_ssl_mode(str(self.database_url)) not in VERIFIED_SSL_MODES:
            raise RuntimeError(
                "DATABASE_URL must use sslmode=verify-full (or verify-ca) in "
                "production so the database certificate is checked."
            )
        if (
            not self.smtp_username
            or not self.smtp_app_password
            or not self.smtp_from_email
        ):
            raise RuntimeError(
                "SMTP_USERNAME, SMTP_APP_PASSWORD, and SMTP_FROM_EMAIL "
                "are required in production."
            )


# Secrets that appear in this repository and must never be used for real.
PLACEHOLDER_SECRETS = {
    "generate-a-long-random-secret-and-keep-it-out-of-git",
    "test-only-authx-signing-secret-change-me",
    "change-me",
    "secret",
}
VERIFIED_SSL_MODES = {"verify-full", "verify-ca"}


def jwt_secret_is_strong(secret: str) -> bool:
    """At least 32 bytes, not a known placeholder, and not trivially repetitive."""
    return (
        len(secret.encode("utf-8")) >= 32
        and secret not in PLACEHOLDER_SECRETS
        and len(set(secret)) >= 10
    )


def database_ssl_mode(url: str) -> str | None:
    """Read the effective final sslmode query value for production connection checks."""
    values = parse_qs(urlsplit(url).query).get("sslmode")
    return values[-1] if values else None


@lru_cache
def get_settings() -> Settings:
    """Cache one validated settings object per process; clear the cache when overriding
    in tests.
    """
    return Settings()  # type: ignore[call-arg]

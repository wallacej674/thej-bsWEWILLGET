"""Provide timezone-aware UTC timestamps and the configured local application date.
Quotas use UTC windows while dashboard application-day calculations use app_timezone."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.settings import get_settings


def utc_now() -> datetime:
    """Return an aware UTC timestamp for persisted events, expiry checks, and quota
    windows.
    """
    return datetime.now(UTC)


def application_today() -> date:
    """Compute the user-facing application day in the configured product timezone."""
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()

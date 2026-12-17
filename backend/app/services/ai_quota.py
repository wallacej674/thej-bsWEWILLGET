"""Reserve daily user/workspace and monthly global AI capacity in PostgreSQL.

Resume tailoring, job autofill and reading Jobs postings use separate feature-scoped
buckets. Reservations commit before provider calls, so admitted attempts count even if
the provider fails.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.settings import Settings, get_settings
from app.core.time import utc_now
from app.models.ai_quota import AiQuotaBucket

AiFeature = Literal["tailor", "autofill", "posting"]


@dataclass(frozen=True)
class _Bucket:
    """One feature's scope names, limits and the message shown when one runs out."""

    user_scope: str
    workspace_scope: str
    global_scope: str
    user_limit: int
    workspace_limit: int
    global_limit: int
    message: str


def _bucket(feature: AiFeature, settings: Settings) -> _Bucket:
    # Tailoring keeps its original unprefixed scope names so existing counters carry on.
    if feature == "autofill":
        return _Bucket(
            "autofill_user",
            "autofill_ws",
            "autofill_global",
            settings.ai_autofill_daily_user_limit,
            settings.ai_autofill_daily_workspace_limit,
            settings.ai_autofill_monthly_request_limit,
            "The job autofill quota has been reached. Try again after it resets.",
        )
    if feature == "posting":
        return _Bucket(
            "posting_user",
            "posting_ws",
            "posting_global",
            settings.ai_posting_daily_user_limit,
            settings.ai_posting_daily_workspace_limit,
            settings.ai_posting_monthly_request_limit,
            "The quota for reading postings has been reached. Try again after it resets.",
        )
    return _Bucket(
        "user",
        "workspace",
        "global",
        settings.ai_tailor_daily_user_limit,
        settings.ai_tailor_daily_workspace_limit,
        settings.ai_tailor_monthly_request_limit,
        "The résumé tailoring quota has been reached. Try again after it resets.",
    )


def reserve_ai_request(
    session: Session,
    user_id: UUID,
    workspace_id: UUID,
    *,
    feature: AiFeature = "tailor",
) -> None:
    """Reserve all quota scopes atomically and commit before potentially billable provider work."""
    bucket = _bucket(feature, get_settings())
    today = utc_now().date()
    month = today.replace(day=1)
    next_day = today + timedelta(days=1)
    next_month = (month + timedelta(days=32)).replace(day=1)

    # Reserve all counters atomically. Commit before calling the provider so
    # failed or interrupted billable requests still count and hold no locks.
    with session.begin_nested():
        for scope, subject, start, limit, end in (
            (bucket.user_scope, str(user_id), today, bucket.user_limit, next_day),
            (
                bucket.workspace_scope,
                str(workspace_id),
                today,
                bucket.workspace_limit,
                next_day,
            ),
            (bucket.global_scope, "", month, bucket.global_limit, next_month),
        ):
            if limit == 0 or not _increment(session, scope, subject, start, limit):
                raise AppError(
                    429,
                    "ai_quota_exceeded",
                    bucket.message,
                    {"scope": scope, "reset_at": f"{end.isoformat()}T00:00:00Z"},
                )
    session.commit()


def _increment(
    session: Session, scope: str, subject: str, start: date, limit: int
) -> bool:
    """Atomically create/increment a window only while capacity remains; return whether
    reserved.
    """
    statement = insert(AiQuotaBucket).values(
        scope=scope, subject=subject, window_start=start, used=1
    )
    statement = statement.on_conflict_do_update(
        index_elements=[
            AiQuotaBucket.scope,
            AiQuotaBucket.subject,
            AiQuotaBucket.window_start,
        ],
        set_={"used": AiQuotaBucket.used + 1},
        where=AiQuotaBucket.used < limit,
    )
    return session.scalar(statement.returning(AiQuotaBucket.used)) is not None

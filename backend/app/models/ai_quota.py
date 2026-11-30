"""Map persisted AI request reservations by scope, subject, and calendar window.
services/ai_quota.py atomically increments these buckets across API workers."""

from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AiQuotaBucket(Base):
    """Use a composite primary key so concurrent workers contend on the same quota
    window.
    """

    __tablename__ = "ai_quota_buckets"

    scope: Mapped[str] = mapped_column(String(16), primary_key=True)
    # User/workspace scopes use their UUID string; the global scope uses an empty
    # subject.
    subject: Mapped[str] = mapped_column(String(36), primary_key=True)
    # UTC day or first day of the UTC month, selected by the reservation service.
    window_start: Mapped[date] = mapped_column(Date, primary_key=True)
    used: Mapped[int]

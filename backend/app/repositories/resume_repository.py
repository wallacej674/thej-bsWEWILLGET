"""Find the private resume row belonging to one user. ResumeService owns upload
validation, parsing, replacement, and transaction decisions."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.resume import UserResume


class ResumeRepository:
    """Keep resume lookups scoped to the requesting user rather than a shared workspace."""

    def get_for_user(self, session: Session, user_id: UUID) -> UserResume | None:
        """Return the one stored profile, or None before the first successful upload."""
        return session.scalar(select(UserResume).where(UserResume.user_id == user_id))

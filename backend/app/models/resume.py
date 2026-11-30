"""Map one private resume profile per user, retaining extracted text, original filename,
and parser warnings. Uploaded PDF bytes are not retained by the profile service."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserResume(Base):
    """Store the latest private extracted-text profile, replacing a user's prior upload."""

    __tablename__ = "user_resumes"
    __table_args__ = (UniqueConstraint("user_id", name="uq_user_resumes_user_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    # The original PDF is discarded; tailoring operates on this bounded extraction.
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    parser_status: Mapped[str] = mapped_column(String(40), nullable=False)
    # default=list creates independent warning lists rather than sharing mutable
    # state.
    parser_warnings: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

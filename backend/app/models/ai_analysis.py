"""Map personal AI analysis results to application_ai_analyses, unique per application,
requesting user, and prompt version. JSONB stores validated output together with
provider/model provenance, and the job description the requester supplied when the
application had none."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApplicationAiAnalysis(Base):
    """Keep one private result per application, requesting user, and prompt version.

    Regenerating replaces that result; provider/model metadata identifies how the
    current output was produced.
    """

    __tablename__ = "application_ai_analyses"
    __table_args__ = (
        UniqueConstraint(
            "application_id",
            "user_id",
            "prompt_version",
            name="uq_application_ai_analyses_application_user_prompt",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    application_id: Mapped[UUID] = mapped_column(
        ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Validate provider output against ResumeTailorResult before saving this JSONB
    # payload.
    result: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    # Set only when the application had no saved description and the requester
    # fetched or pasted one for their own analysis; the application is unchanged.
    job_description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

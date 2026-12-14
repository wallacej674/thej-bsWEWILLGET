"""Map posting_passes: one member's "Not for me" on a teammate's posting. A pass is
keyed by the normalized posting URL, so it hides every teammate's record of that
posting from the passer's "Not applied" view, and only from theirs."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PostingPass(Base):
    """Remember that this member does not want to apply to this workspace posting.

    Row security limits every row to its own user, so teammates never learn who
    passed. Removing the row ("Bring back") returns the posting to the queue.
    """

    __tablename__ = "posting_passes"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "user_id",
            "normalized_job_posting_url",
            name="uq_posting_passes_workspace_user_url",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    normalized_job_posting_url: Mapped[str] = mapped_column(
        String(2048), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

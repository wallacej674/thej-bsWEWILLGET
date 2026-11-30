"""Map a shared workspace and its soft-deletion state. Memberships and applications
refer to this row; deleted workspaces are excluded from normal access."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Workspace(Base):
    """Keep the shared container row when soft-deleted so referenced history remains
    intact.
    """

    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    # Normal discovery and access checks hide the entire workspace when this is set.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

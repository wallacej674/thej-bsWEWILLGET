"""Map the unique user/workspace relationship, role, optional weekly goal, and removal
timestamp. Removed memberships remain recorded while no longer granting workspace
access."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import MembershipRole
from app.db.base import Base


class WorkspaceMembership(Base):
    """Retain one membership identity per user/workspace across removal and readmission.

    role governs workspace authority; it does not transfer ownership of applications
    authored by another member.
    """

    __tablename__ = "workspace_memberships"
    __table_args__ = (
        CheckConstraint(
            "role IN ('owner', 'admin', 'member')",
            name="ck_membership_role",
        ),
        UniqueConstraint(
            "user_id", "workspace_id", name="uq_membership_user_workspace"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[MembershipRole] = mapped_column(String(20), nullable=False)
    # Per-member weekly application target. NULL means the member has not set a
    # goal yet, which the dashboard renders as an invitation to set one rather
    # than as a zero target.
    weekly_goal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # A timestamp removes access while preserving membership history and its unique
    # key.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

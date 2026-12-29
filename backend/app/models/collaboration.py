"""Persist fixed-audience reviews, comments, private actions and weekly check-ins.

Review content is an immutable, deliberately shared text snapshot, never a grant to
the requester's private resume profile. Revoked helper grants remain revoked after
readmission. Deletion keeps a scrubbed retry tombstone rather than reviving a request.
"""

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class HelpRequest(Base):
    """A fixed text snapshot shared privately or with a captured workspace audience."""

    __tablename__ = "help_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'completed', 'declined', 'cancelled', 'open', 'closed')",
            name="ck_help_requests_status",
        ),
        CheckConstraint(
            "(audience = 'teammate' AND helper_id IS NOT NULL) OR (audience = 'workspace' AND helper_id IS NULL)",
            name="ck_help_requests_audience",
        ),
        UniqueConstraint(
            "id",
            "workspace_id",
            "requester_id",
            name="uq_help_requests_workspace_author",
        ),
        CheckConstraint("requester_id <> helper_id", name="ck_help_requests_distinct"),
        CheckConstraint(
            "shared_posting_id IS NULL OR application_id IS NULL",
            name="ck_help_requests_one_context",
        ),
        Index(
            "uq_help_requests_outstanding_context",
            "workspace_id",
            "requester_id",
            "helper_id",
            "context_key",
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'accepted') AND deleted_at IS NULL"
            ),
        ),
        Index("ix_help_requests_requester", "workspace_id", "requester_id"),
        Index("ix_help_requests_helper", "workspace_id", "helper_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    requester_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    helper_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    audience: Mapped[str] = mapped_column(
        String(20), default="teammate", server_default="teammate"
    )
    creation_fingerprint: Mapped[str] = mapped_column(String(64))
    context_key: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    question: Mapped[str] = mapped_column(Text)
    resume_text: Mapped[str] = mapped_column(Text)
    feedback: Mapped[str | None] = mapped_column(Text)
    shared_posting_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("shared_postings.id", ondelete="SET NULL")
    )
    application_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("job_applications.id", ondelete="SET NULL")
    )
    context_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    helper_access_revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReviewRecipient(Base):
    """A captured group grant; later membership admission never recreates it."""

    __tablename__ = "review_recipients"
    __table_args__ = (
        ForeignKeyConstraint(
            ["review_id", "workspace_id", "requester_id"],
            [
                "help_requests.id",
                "help_requests.workspace_id",
                "help_requests.requester_id",
            ],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "review_id", "user_id", name="uq_review_recipients_review_user"
        ),
        Index("ix_review_recipients_member", "workspace_id", "user_id", "revoked_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    review_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    requester_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReviewComment(Base):
    """One flat response with a stable retry ID and scrubbed deletion tombstone."""

    __tablename__ = "review_comments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["review_id", "workspace_id", "requester_id"],
            [
                "help_requests.id",
                "help_requests.workspace_id",
                "help_requests.requester_id",
            ],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "review_id", "user_id", "request_id", name="uq_review_comments_retry"
        ),
        Index("ix_review_comments_review", "review_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column(nullable=False)
    review_id: Mapped[UUID] = mapped_column(nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(nullable=False)
    requester_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    creation_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatMessage(Base):
    """One message in the workspace's shared chat; deletion blanks it for everyone."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "user_id", "request_id", name="uq_chat_messages_retry"
        ),
        Index("ix_chat_messages_workspace", "workspace_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    creation_fingerprint: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    # The insert runs under the workspace lock, so its own clock reading follows
    # conversation order. now() would be the time the transaction began waiting.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PersonalAction(Base):
    """A private action belongs to its member, even when its posting is shared."""

    __tablename__ = "personal_actions"
    __table_args__ = (
        CheckConstraint(
            "shared_posting_id IS NULL OR application_id IS NULL",
            name="ck_personal_actions_one_context",
        ),
        Index("ix_personal_actions_owner", "workspace_id", "user_id", "due_date"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    creation_fingerprint: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    type: Mapped[str | None] = mapped_column(String(40))
    due_date: Mapped[date | None] = mapped_column(Date)
    shared_posting_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("shared_postings.id", ondelete="SET NULL")
    )
    application_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("job_applications.id", ondelete="SET NULL")
    )
    context_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WeeklyCheckin(Base):
    """An author's explicitly published summary and counts at the last publication."""

    __tablename__ = "weekly_checkins"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "user_id",
            "week_start",
            name="uq_weekly_checkins_member_week",
        ),
        Index("ix_weekly_checkins_workspace_week", "workspace_id", "week_start"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    week_start: Mapped[date] = mapped_column(Date)
    progress: Mapped[str] = mapped_column(Text)
    blocker: Mapped[str | None] = mapped_column(Text)
    next_commitment: Mapped[str] = mapped_column(Text)
    application_count_snapshot: Mapped[int] = mapped_column(Integer)
    weekly_goal_snapshot: Mapped[int | None] = mapped_column(Integer)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

"""Query shared posting snapshots and audiences without exposing private decisions."""

from typing import Literal
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.posting_share import (
    PostingShare,
    PostingShareRecipient,
    SharedPosting,
    SharedPostingDecision,
)
from app.models.user import User


class PostingShareRepository:
    """Keep grouping and audience queries local to the sharing workflow."""

    def active_members(self, session: Session, workspace_id: UUID) -> set[UUID]:
        return set(
            session.scalars(
                select(WorkspaceMembership.user_id)
                .join(User, User.id == WorkspaceMembership.user_id)
                .where(
                    WorkspaceMembership.workspace_id == workspace_id,
                    WorkspaceMembership.removed_at.is_(None),
                    User.is_active.is_(True),
                )
            )
        )

    def request(
        self, session: Session, workspace_id: UUID, sender_id: UUID, request_id: UUID
    ) -> PostingShare | None:
        return session.scalar(
            select(PostingShare).where(
                PostingShare.workspace_id == workspace_id,
                PostingShare.sender_id == sender_id,
                PostingShare.request_id == request_id,
            )
        )

    def posting(
        self, session: Session, workspace_id: UUID, posting_id: UUID
    ) -> SharedPosting | None:
        return session.scalar(
            select(SharedPosting).where(
                SharedPosting.workspace_id == workspace_id,
                SharedPosting.id == posting_id,
            )
        )

    def by_identity(
        self, session: Session, workspace_id: UUID, identity: str
    ) -> SharedPosting | None:
        return session.scalar(
            select(SharedPosting).where(
                SharedPosting.workspace_id == workspace_id,
                SharedPosting.posting_identity == identity,
            )
        )

    def _recommendations(
        self,
        workspace_id: UUID,
        user_id: UUID,
        *,
        view: Literal["received", "sent"] | None = None,
        include_revoked: bool = False,
    ) -> Select[PostingShare]:
        recipient = (
            select(PostingShareRecipient.id)
            .where(
                PostingShareRecipient.share_id == PostingShare.id,
                PostingShareRecipient.user_id == user_id,
                PostingShareRecipient.revoked_at.is_(None),
            )
            .exists()
        )
        sender_active = (
            select(WorkspaceMembership.id)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == PostingShare.sender_id,
                WorkspaceMembership.removed_at.is_(None),
                User.is_active.is_(True),
            )
            .exists()
        )
        audience = (
            recipient
            if view == "received"
            else PostingShare.sender_id == user_id
            if view == "sent"
            else or_(PostingShare.sender_id == user_id, recipient)
        )
        query = select(PostingShare).where(
            PostingShare.workspace_id == workspace_id, audience, sender_active
        )
        if not include_revoked:
            query = query.where(PostingShare.revoked_at.is_(None))
        else:
            query = query.where(
                or_(
                    PostingShare.revoked_at.is_(None), PostingShare.sender_id == user_id
                )
            )
        return query

    def recommendations(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        posting_id: UUID,
        *,
        include_revoked: bool = False,
    ) -> list[PostingShare]:
        return list(
            session.scalars(
                self._recommendations(
                    workspace_id, user_id, include_revoked=include_revoked
                )
                .where(PostingShare.shared_posting_id == posting_id)
                .order_by(PostingShare.created_at, PostingShare.id)
            )
        )

    def list_postings(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        view: Literal["received", "sent"],
        page: int,
        page_size: int,
        *,
        needs_attention: bool = False,
    ) -> tuple[list[SharedPosting], int]:
        # A new recommendation brings an older posting back to the top, but only for
        # people who can see that recommendation.
        visible = (
            self._recommendations(
                workspace_id, user_id, view=view, include_revoked=view == "sent"
            )
            .with_only_columns(
                PostingShare.shared_posting_id,
                func.max(PostingShare.created_at).label("last_shared_at"),
            )
            .group_by(PostingShare.shared_posting_id)
            .subquery()
        )
        query = (
            select(SharedPosting)
            .join(visible, visible.c.shared_posting_id == SharedPosting.id)
            .where(SharedPosting.workspace_id == workspace_id)
        )
        if needs_attention:
            passed = (
                select(SharedPostingDecision.id)
                .where(
                    SharedPostingDecision.shared_posting_id == SharedPosting.id,
                    SharedPostingDecision.user_id == user_id,
                    SharedPostingDecision.decision == "passed",
                )
                .exists()
            )
            applied = (
                select(JobApplication.id)
                .where(
                    JobApplication.workspace_id == workspace_id,
                    JobApplication.owner_id == user_id,
                    or_(
                        JobApplication.normalized_job_posting_url
                        == SharedPosting.normalized_job_posting_url,
                        and_(
                            SharedPosting.posting_key.is_not(None),
                            JobApplication.posting_key == SharedPosting.posting_key,
                        ),
                    ),
                )
                .exists()
            )
            query = query.where(~passed, ~applied)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = list(
            session.scalars(
                query.order_by(visible.c.last_shared_at.desc(), SharedPosting.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def decision(
        self, session: Session, posting_id: UUID, user_id: UUID
    ) -> SharedPostingDecision | None:
        return session.scalar(
            select(SharedPostingDecision).where(
                SharedPostingDecision.shared_posting_id == posting_id,
                SharedPostingDecision.user_id == user_id,
            )
        )

    def application(
        self, session: Session, posting: SharedPosting, user_id: UUID
    ) -> JobApplication | None:
        identity: ColumnElement[bool] = (
            JobApplication.normalized_job_posting_url
            == posting.normalized_job_posting_url
        )
        if posting.posting_key is not None:
            identity = or_(identity, JobApplication.posting_key == posting.posting_key)
        return session.scalar(
            select(JobApplication)
            .where(
                JobApplication.workspace_id == posting.workspace_id,
                JobApplication.owner_id == user_id,
                identity,
            )
            .order_by(JobApplication.created_at, JobApplication.id)
        )

    def received(self, session: Session, share_id: UUID, user_id: UUID) -> bool:
        return (
            session.scalar(
                select(PostingShareRecipient.id).where(
                    and_(
                        PostingShareRecipient.share_id == share_id,
                        PostingShareRecipient.user_id == user_id,
                        PostingShareRecipient.revoked_at.is_(None),
                    )
                )
            )
            is not None
        )

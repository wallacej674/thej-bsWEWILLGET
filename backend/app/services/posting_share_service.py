"""Coordinate durable posting intake, fixed audiences, private choices and actual apply.

Sharing never creates an application. Repeated recommendations group by posting;
request UUIDs and immutable payload fingerprints make ambiguous create retries safe.
"""

import hashlib
import json
from datetime import UTC
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.core.enums import PostingAvailability
from app.core.errors import AppError
from app.core.posting_identity import posting_identity, resolve_posting_key
from app.core.time import application_today, utc_now
from app.core.url_normalization import normalize_job_posting_url
from app.models.application import JobApplication
from app.models.job_posting import JobPosting
from app.models.posting_share import (
    PostingShare,
    PostingShareRecipient,
    SharedPosting,
    SharedPostingDecision,
)
from app.models.user import User
from app.models.workspace import Workspace
from app.repositories.posting_share_repository import PostingShareRepository
from app.schemas.application import (
    ApplicationCreate,
    ApplicationDeadline,
    ApplicationOwner,
    ApplicationResponse,
    Pagination,
)
from app.schemas.posting_share import (
    PostingDecision,
    PostingRecommendation,
    PostingShareCreate,
    PostingShareListResponse,
    SharedPostingInput,
    SharedPostingItem,
    SharedPostingResponse,
)
from app.services.application_service import ApplicationService
from app.services.job_boards.deadline import (
    StatedDeadline,
    availability,
    deadline_from_text,
)


class PostingShareService:
    """Keep posting intake, membership and recipient choices behind one interface."""

    def __init__(self, repository: PostingShareRepository | None = None) -> None:
        self.repository = repository or PostingShareRepository()

    def _active(self, session: Session, workspace_id: UUID, user_id: UUID) -> set[UUID]:
        workspace = session.get(Workspace, workspace_id)
        members = self.repository.active_members(session, workspace_id)
        if (
            workspace is None
            or workspace.deleted_at is not None
            or user_id not in members
        ):
            raise AppError(
                403,
                "workspace_access_denied",
                "You do not have access to this workspace.",
            )
        return members

    @staticmethod
    def _lock_workspace(session: Session, workspace_id: UUID) -> None:
        """Serialize writes with removal and refresh any cached workspace state."""
        workspace = session.scalar(
            select(Workspace)
            .where(Workspace.id == workspace_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if workspace is None or workspace.deleted_at is not None:
            raise AppError(404, "workspace_not_found", "Workspace was not found.")

    def require_visible_shared_posting(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        shared_posting_id: UUID,
    ) -> SharedPosting:
        """Require an active audience grant, including when another feature links here."""
        self._active(session, workspace_id, user_id)
        posting = self.repository.posting(session, workspace_id, shared_posting_id)
        if posting is None or not self.repository.recommendations(
            session, workspace_id, user_id, shared_posting_id
        ):
            raise AppError(
                404,
                "shared_posting_not_found",
                "This shared posting is no longer available to you.",
            )
        return posting

    def _source(
        self, session: Session, workspace_id: UUID, payload: PostingShareCreate
    ) -> tuple[SharedPostingInput, JobPosting | None, str | None]:
        if payload.posting is not None:
            source = self._lookup_board_posting(
                session, payload.posting.job_posting_url
            )
            return (
                payload.posting,
                source,
                source.posting_key
                if source is not None
                else resolve_posting_key(payload.posting.job_posting_url),
            )
        if payload.posting_id is not None:
            posting = session.get(JobPosting, payload.posting_id)
            if posting is None or posting.closed_at is not None:
                raise AppError(
                    404, "posting_not_found", "This posting is closed or doesn't exist."
                )
            return (
                SharedPostingInput(
                    company_name=posting.company_name,
                    job_title=posting.title[:200],
                    job_posting_url=posting.url,
                    location=posting.location[:200] or "Unknown",
                    work_arrangement=posting.work_arrangement,
                    employment_type=posting.employment_type,
                    job_description=posting.description[:20_000] or None,
                ),
                posting,
                posting.posting_key,
            )
        application = session.scalar(
            select(JobApplication).where(
                JobApplication.id == payload.application_id,
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
        )
        if application is None:
            raise AppError(404, "application_not_found", "Application was not found.")
        details = SharedPostingInput.model_validate(
            {
                name: getattr(application, name)
                for name in SharedPostingInput.model_fields
            }
        )
        source = self._lookup_board_posting(
            session, application.job_posting_url, application.posting_key
        )
        return (
            details,
            source,
            application.posting_key
            or (
                source.posting_key
                if source is not None
                else resolve_posting_key(application.job_posting_url)
            ),
        )

    @staticmethod
    def _fingerprint(payload: PostingShareCreate) -> str:
        values = payload.model_dump(mode="json")
        values["recipient_ids"] = sorted(set(values["recipient_ids"]))
        return hashlib.sha256(
            json.dumps(values, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def _retry(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        payload: PostingShareCreate,
        fingerprint: str,
    ) -> SharedPostingItem | None:
        existing = self.repository.request(
            session, workspace_id, current_user.id, payload.request_id
        )
        if existing is None:
            return None
        if existing.request_fingerprint != fingerprint:
            raise AppError(
                409,
                "request_id_reused",
                "This request ID was already used for a different share.",
            )
        posting = self.repository.posting(
            session, workspace_id, existing.shared_posting_id
        )
        if posting is None:
            raise AppError(
                404, "shared_posting_not_found", "Shared posting was not found."
            )
        return self._response(session, posting, current_user.id, include_revoked=True)

    def create(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        payload: PostingShareCreate,
    ) -> SharedPostingItem:
        members = self._active(session, workspace_id, current_user.id)
        fingerprint = self._fingerprint(payload)
        previous = self._retry(
            session, workspace_id, current_user, payload, fingerprint
        )
        if previous is not None:
            return previous
        recipients = (
            members if payload.audience == "huddle" else set(payload.recipient_ids)
        ) - {current_user.id}
        if not recipients:
            raise AppError(
                400,
                "share_recipient_required",
                "Choose at least one other active teammate.",
            )
        if not recipients <= members:
            raise AppError(
                400,
                "share_recipient_unavailable",
                "Every recipient must be an active member of this workspace.",
            )
        details, source, known_key = self._source(session, workspace_id, payload)
        identity = known_key or posting_identity(details.job_posting_url)
        # Serialize shares in one workspace: this covers both posting upsert and
        # request retries without admitting duplicate audiences in a race.
        self._lock_workspace(session, workspace_id)
        previous = self._retry(
            session, workspace_id, current_user, payload, fingerprint
        )
        if previous is not None:
            return previous
        # Admission is checked again after acquiring the workspace lock, which is
        # also used by membership changes.
        if not recipients <= self._active(session, workspace_id, current_user.id):
            raise AppError(
                400,
                "share_recipient_unavailable",
                "A recipient is no longer an active teammate.",
            )
        posting = self.repository.by_identity(session, workspace_id, identity)
        if posting is None:
            values = details.model_dump(mode="python")
            if details.posting_highlights is not None:
                values["posting_highlights"] = details.posting_highlights.model_dump()
            posting = SharedPosting(
                id=uuid4(),
                workspace_id=workspace_id,
                created_by_user_id=current_user.id,
                posting_identity=identity,
                normalized_job_posting_url=normalize_job_posting_url(
                    details.job_posting_url
                ),
                posting_key=known_key,
                job_posting_id=source.id if source is not None else None,
                **values,
            )
            session.add(posting)
            session.flush()
        recommendation = PostingShare(
            id=uuid4(),
            workspace_id=workspace_id,
            shared_posting_id=posting.id,
            sender_id=current_user.id,
            request_id=payload.request_id,
            request_fingerprint=fingerprint,
            reason=payload.reason,
            recipient_count=len(recipients),
        )
        session.add(recommendation)
        session.flush()
        session.add_all(
            [
                PostingShareRecipient(
                    workspace_id=workspace_id,
                    share_id=recommendation.id,
                    user_id=user_id,
                )
                for user_id in recipients
            ]
        )
        session.commit()
        return self._response(session, posting, current_user.id)

    def _response(
        self,
        session: Session,
        posting: SharedPosting,
        user_id: UUID,
        *,
        include_revoked: bool = False,
    ) -> SharedPostingItem:
        recommendations = self.repository.recommendations(
            session,
            posting.workspace_id,
            user_id,
            posting.id,
            include_revoked=include_revoked,
        )
        decision = self.repository.decision(session, posting.id, user_id)
        application = self.repository.application(session, posting, user_id)
        result = []
        for share in recommendations:
            sender = session.get(User, share.sender_id)
            if sender is not None:
                result.append(
                    PostingRecommendation(
                        id=share.id,
                        sender=ApplicationOwner.from_user(sender),
                        reason=share.reason,
                        created_at=share.created_at,
                        revoked_at=share.revoked_at,
                        recipient_count=share.recipient_count,
                    )
                )
        snapshot = SharedPostingResponse.model_validate(posting).model_copy(
            update={"deadline": self._deadline(session, posting)}
        )
        return SharedPostingItem(
            posting=snapshot,
            recommendations=result,
            viewer_decision=cast(PostingDecision, decision.decision)
            if decision is not None
            else "unresolved",
            viewer_applied=application is not None,
            application_id=application.id if application is not None else None,
        )

    @staticmethod
    def _lookup_board_posting(
        session: Session, url: str, known_key: str | None = None
    ) -> JobPosting | None:
        """Read a downloaded identity only from an exact/normalized link or known key."""
        matches: ColumnElement[bool] = JobPosting.url.in_(
            {url, normalize_job_posting_url(url)}
        )
        key = known_key or resolve_posting_key(url)
        if key is not None:
            matches = or_(matches, JobPosting.posting_key == key)
        return session.scalar(
            select(JobPosting).where(matches).execution_options(populate_existing=True)
        )

    def _board_posting(
        self, session: Session, posting: SharedPosting
    ) -> JobPosting | None:
        """Use any trusted board identity even when a reviewed link was shared manually."""
        if posting.job_posting_id is not None:
            return session.get(
                JobPosting, posting.job_posting_id, populate_existing=True
            )
        return self._lookup_board_posting(
            session, posting.job_posting_url, posting.posting_key
        )

    def _deadline(
        self, session: Session, posting: SharedPosting
    ) -> ApplicationDeadline | None:
        source = self._board_posting(session, posting)
        listed_on = (
            (
                (source.posted_at or source.first_seen_at)
                if source is not None
                else posting.created_at
            )
            .astimezone(UTC)
            .date()
        )
        stated = (
            StatedDeadline(source.application_deadline, source.deadline_may_change)
            if source is not None and source.application_deadline is not None
            else deadline_from_text(
                posting.job_description or "", None, seen_on=listed_on
            )
        )
        day = stated.day if stated else None
        hint = (
            PostingAvailability.CLOSED
            if source is not None and source.closed_at is not None
            else availability(day, listed_on, application_today())
        )
        if source is None and stated is None and hint == PostingAvailability.OPEN:
            # A fresh snapshot alone says nothing about whether its source remains open.
            return None
        return ApplicationDeadline(
            application_deadline=day,
            deadline_may_change=stated.may_change if stated else False,
            availability=hint,
        )

    def list(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        *,
        view: Literal["received", "sent"] = "received",
        page: int = 1,
        page_size: int = 20,
        needs_attention: bool = False,
    ) -> PostingShareListResponse:
        self._active(session, workspace_id, current_user.id)
        postings, total = self.repository.list_postings(
            session,
            workspace_id,
            current_user.id,
            view,
            page,
            page_size,
            needs_attention=needs_attention,
        )
        return PostingShareListResponse(
            items=[
                self._response(
                    session, posting, current_user.id, include_revoked=view == "sent"
                )
                for posting in postings
            ],
            pagination=Pagination(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=(total + page_size - 1) // page_size if total else 0,
            ),
        )

    def get(
        self, session: Session, workspace_id: UUID, current_user: User, posting_id: UUID
    ) -> SharedPostingItem:
        posting = self.require_visible_shared_posting(
            session, workspace_id, current_user.id, posting_id
        )
        return self._response(session, posting, current_user.id)

    def decide(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        posting_id: UUID,
        choice: PostingDecision,
    ) -> SharedPostingItem:
        self._lock_workspace(session, workspace_id)
        posting = self.require_visible_shared_posting(
            session, workspace_id, current_user.id, posting_id
        )
        recommendations = self.repository.recommendations(
            session, workspace_id, current_user.id, posting_id
        )
        if not any(
            self.repository.received(session, share.id, current_user.id)
            for share in recommendations
        ):
            raise AppError(
                403,
                "share_recipient_required",
                "Only a recipient can decide on this shared posting.",
            )
        # The snapshot row serializes concurrent choices without exposing another
        # member's private row or creating duplicate choices.
        session.execute(
            select(SharedPosting.id)
            .where(SharedPosting.id == posting.id)
            .with_for_update()
        )
        decision = self.repository.decision(session, posting.id, current_user.id)
        if choice == "unresolved":
            if decision is not None:
                session.delete(decision)
        elif decision is None:
            session.add(
                SharedPostingDecision(
                    workspace_id=workspace_id,
                    shared_posting_id=posting.id,
                    user_id=current_user.id,
                    decision=choice,
                )
            )
        else:
            decision.decision = choice
        session.commit()
        return self._response(session, posting, current_user.id)

    def apply(
        self, session: Session, workspace_id: UUID, current_user: User, posting_id: UUID
    ) -> ApplicationResponse:
        self._lock_workspace(session, workspace_id)
        posting = self.require_visible_shared_posting(
            session, workspace_id, current_user.id, posting_id
        )
        existing = self.repository.application(session, posting, current_user.id)
        if existing is not None:
            if existing.deleted_at is not None:
                raise AppError(
                    409,
                    "application_deleted",
                    "Restore your deleted application instead of recording it again.",
                )
            return ApplicationResponse.from_application(
                existing,
                current_user,
                session.get(User, existing.found_by_user_id)
                if existing.found_by_user_id is not None
                else None,
                viewer_applied=True,
            )
        source = self._board_posting(session, posting)
        if source is not None and source.closed_at is not None:
            raise AppError(
                409,
                "posting_closed",
                "This posting is closed. The shared details remain available.",
            )
        recommendations = self.repository.recommendations(
            session, workspace_id, current_user.id, posting.id
        )
        finder_id = next(
            (
                share.sender_id
                for share in recommendations
                if share.sender_id != current_user.id
            ),
            None,
        )
        details = {
            name: getattr(posting, name) for name in SharedPostingInput.model_fields
        }
        try:
            return ApplicationService().create(
                session,
                workspace_id,
                current_user,
                ApplicationCreate.model_validate(details),
                found_by_user_id=finder_id,
                known_posting_key=posting.posting_key,
            )
        except AppError as error:
            if error.status_code == 409:
                # A retry may race the first application commit. Refresh its result
                # through the same identity rule rather than making another record.
                existing = self.repository.application(
                    session, posting, current_user.id
                )
                if existing is not None and existing.deleted_at is None:
                    return ApplicationResponse.from_application(
                        existing,
                        current_user,
                        session.get(User, existing.found_by_user_id)
                        if existing.found_by_user_id is not None
                        else None,
                        viewer_applied=True,
                    )
            raise

    def revoke(
        self, session: Session, workspace_id: UUID, current_user: User, share_id: UUID
    ) -> None:
        self._lock_workspace(session, workspace_id)
        self._active(session, workspace_id, current_user.id)
        share = session.scalar(
            select(PostingShare).where(
                PostingShare.id == share_id,
                PostingShare.workspace_id == workspace_id,
                PostingShare.sender_id == current_user.id,
            )
        )
        if share is None:
            raise AppError(
                404, "posting_share_not_found", "Your recommendation was not found."
            )
        if share.revoked_at is None:
            share.revoked_at = utc_now()
            session.commit()

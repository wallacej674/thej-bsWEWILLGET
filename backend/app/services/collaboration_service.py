"""Authorize private review/action lifecycles and deliberate weekly publication.

Workspace locks serialize creation, review transitions and membership revocation.
Only posting facts are copied into context; private notes, resume profiles and AI
results are never read. Completed review text remains until its requester deletes it.
"""

import hashlib
import json
from datetime import UTC, date, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import and_, delete, func, or_, select, tuple_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.enums import MembershipRole, PostingAvailability
from app.core.errors import AppError
from app.core.settings import get_settings
from app.core.time import application_today, utc_now
from app.db.row_security import allow_account_data
from app.models.application import JobApplication
from app.models.collaboration import (
    ChatMessage,
    HelpRequest,
    PersonalAction,
    ReviewComment,
    ReviewRecipient,
    WeeklyCheckin,
)
from app.models.job_posting import JobPosting
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.application import Pagination
from app.schemas.collaboration import (
    ChatMessageCreate,
    ChatMessageList,
    ChatMessageResponse,
    CurrentWeeklyCheckin,
    HelpRequestCreate,
    HelpRequestList,
    HelpRequestResponse,
    HelpStatus,
    PersonalActionCreate,
    PersonalActionList,
    PersonalActionResponse,
    PersonalActionUpdate,
    PostingContext,
    ReviewAudience,
    ReviewCommentCreate,
    ReviewCommentList,
    ReviewCommentResponse,
    WeeklyCheckinList,
    WeeklyCheckinPublish,
    WeeklyCheckinResponse,
)
from app.services.job_boards.deadline import availability, deadline_from_text


def _fingerprint(payload: BaseModel) -> str:
    """Remember the original create payload even after edits or content deletion."""
    values = payload.model_dump(mode="json")
    if isinstance(payload, HelpRequestCreate) and payload.audience == "teammate":
        # Preserve fingerprints already written by the original private-review API.
        values.pop("audience")
    encoded = json.dumps(values, sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def _pagination(total: int, page: int, page_size: int) -> Pagination:
    return Pagination(
        page=page,
        page_size=page_size,
        total_items=total,
        total_pages=(total + page_size - 1) // page_size,
    )


class CollaborationService:
    """Keep participants, authorship, and workspace membership as separate rules."""

    def _lock_workspace(self, session: Session, workspace_id: UUID) -> None:
        workspace = session.scalar(
            select(Workspace)
            .where(Workspace.id == workspace_id, Workspace.deleted_at.is_(None))
            .with_for_update()
        )
        if workspace is None:
            raise AppError(404, "workspace_not_found", "Workspace was not found.")

    def _require_member(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> WorkspaceMembership:
        membership = session.scalar(
            select(WorkspaceMembership)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.removed_at.is_(None),
                User.is_active,
            )
            .execution_options(populate_existing=True)
        )
        if membership is None:
            raise AppError(
                403, "workspace_access_denied", "Active membership is required."
            )
        return membership

    def _name(self, session: Session, user_id: UUID) -> str:
        return (
            session.scalar(select(User.display_name).where(User.id == user_id))
            or "Deleted account"
        )

    def _context(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        shared_posting_id: UUID | None,
        application_id: UUID | None,
    ) -> dict[str, object] | None:
        """Copy only visible public facts and enough evidence to calculate date hints."""
        posting: JobPosting | None = None
        if shared_posting_id is not None:
            # Account cleanup imports this module before authentication is initialized.
            # The sharing service also uses application/AI services, so defer that
            # dependency until an authenticated context is actually attached.
            from app.services.posting_share_service import PostingShareService

            shared = PostingShareService().require_visible_shared_posting(
                session=session,
                workspace_id=workspace_id,
                user_id=user_id,
                shared_posting_id=shared_posting_id,
            )
            if shared.job_posting_id is not None:
                posting = session.get(JobPosting, shared.job_posting_id)
            company, title, url = (
                shared.company_name,
                shared.job_title,
                shared.job_posting_url,
            )
            description = shared.job_description or ""
            seen_on = shared.created_at.astimezone(UTC).date()
        elif application_id is not None:
            application = session.scalar(
                select(JobApplication).where(
                    JobApplication.id == application_id,
                    JobApplication.workspace_id == workspace_id,
                    JobApplication.deleted_at.is_(None),
                )
            )
            if application is None:
                raise AppError(
                    404, "application_not_found", "Application was not found."
                )
            company, title, url = (
                application.company_name,
                application.job_title,
                application.job_posting_url,
            )
            description = application.job_description or ""
            seen_on = application.application_date
            posting = session.scalar(select(JobPosting).where(JobPosting.url == url))
        else:
            return None
        stated = deadline_from_text(description, None, seen_on=seen_on)
        return {
            "company_name": company,
            "job_title": title,
            "job_posting_url": url,
            "job_posting_id": str(posting.id) if posting else None,
            "seen_on": seen_on.isoformat(),
            "application_deadline": (
                posting.application_deadline.isoformat()
                if posting and posting.application_deadline
                else stated.day.isoformat()
                if stated
                else None
            ),
            "closed": posting is not None and posting.closed_at is not None,
        }

    def _context_response(
        self, session: Session, snapshot: dict[str, object] | None
    ) -> PostingContext | None:
        if snapshot is None:
            return None
        raw_day = snapshot.get("application_deadline")
        day = date.fromisoformat(raw_day) if isinstance(raw_day, str) else None
        raw_seen = snapshot.get("seen_on")
        seen_on = (
            date.fromisoformat(raw_seen)
            if isinstance(raw_seen, str)
            else application_today()
        )
        closed = snapshot.get("closed") is True
        source_missing = False
        raw_id = snapshot.get("job_posting_id")
        if isinstance(raw_id, str):
            posting = session.get(JobPosting, UUID(raw_id))
            if posting is not None:
                closed = posting.closed_at is not None
                day = posting.application_deadline
                seen_on = (
                    (posting.posted_at or posting.first_seen_at).astimezone(UTC).date()
                )
            else:
                # Retain the copied context without pretending absence proves closure.
                source_missing = True
        return PostingContext(
            company_name=str(snapshot["company_name"]),
            job_title=str(snapshot["job_title"]),
            job_posting_url=str(snapshot["job_posting_url"]),
            application_deadline=day,
            availability=(
                PostingAvailability.CLOSED
                if closed
                else None
                if source_missing
                else availability(day, seen_on, application_today())
            ),
        )

    def _help_response(self, session: Session, row: HelpRequest) -> HelpRequestResponse:
        fields = {
            name: getattr(row, name)
            for name in HelpRequestResponse.model_fields
            if name not in {"requester_name", "helper_name", "context", "comment_count"}
        }
        return HelpRequestResponse(
            **fields,
            requester_name=self._name(session, row.requester_id),
            helper_name=self._name(session, row.helper_id)
            if row.helper_id is not None
            else None,
            context=self._context_response(session, row.context_snapshot),
            comment_count=int(
                session.scalar(
                    select(func.count())
                    .select_from(ReviewComment)
                    .where(
                        ReviewComment.review_id == row.id,
                        ReviewComment.deleted_at.is_(None),
                    )
                )
                or 0
            ),
        )

    def list_help(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        view: Literal["all", "incoming", "outgoing"],
        page: int,
        page_size: int,
        needs_attention: bool = False,
        audience: ReviewAudience | None = None,
        status: HelpStatus | None = None,
    ) -> HelpRequestList:
        mine = HelpRequest.requester_id == user_id
        direct = and_(
            HelpRequest.audience == "teammate",
            HelpRequest.helper_id == user_id,
            HelpRequest.helper_access_revoked_at.is_(None),
        )
        group = and_(
            HelpRequest.audience == "workspace",
            select(ReviewRecipient.id)
            .where(
                ReviewRecipient.review_id == HelpRequest.id,
                ReviewRecipient.user_id == user_id,
                ReviewRecipient.revoked_at.is_(None),
            )
            .exists(),
        )
        incoming = or_(direct, group)
        filters = [
            HelpRequest.workspace_id == workspace_id,
            HelpRequest.deleted_at.is_(None),
            mine
            if view == "outgoing"
            else incoming
            if view == "incoming"
            else or_(mine, incoming),
        ]
        if audience is not None:
            filters.append(HelpRequest.audience == audience)
        if status is not None:
            filters.append(HelpRequest.status == status)
        if needs_attention:
            # A teammate's open review stops asking once this member has commented.
            # Removing that comment makes it ask again.
            commented = (
                select(ReviewComment.id)
                .where(
                    ReviewComment.review_id == HelpRequest.id,
                    ReviewComment.user_id == user_id,
                    ReviewComment.deleted_at.is_(None),
                )
                .exists()
            )
            filters.append(
                or_(
                    and_(direct, HelpRequest.status.in_(["pending", "accepted"])),
                    and_(
                        HelpRequest.audience == "workspace",
                        HelpRequest.status == "open",
                        or_(mine, ~commented),
                    ),
                    and_(
                        mine,
                        HelpRequest.status == "completed",
                        HelpRequest.acknowledged_at.is_(None),
                    ),
                )
            )
        total = int(
            session.scalar(
                select(func.count()).select_from(HelpRequest).where(*filters)
            )
            or 0
        )
        rows = session.scalars(
            select(HelpRequest)
            .where(*filters)
            .order_by(HelpRequest.created_at.desc(), HelpRequest.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return HelpRequestList(
            items=[self._help_response(session, row) for row in rows],
            pagination=_pagination(total, page, page_size),
        )

    def _help(
        self, session: Session, workspace_id: UUID, user_id: UUID, request_id: UUID
    ) -> HelpRequest:
        row = session.scalar(
            select(HelpRequest)
            .where(
                HelpRequest.id == request_id,
                HelpRequest.workspace_id == workspace_id,
                HelpRequest.deleted_at.is_(None),
            )
            .execution_options(populate_existing=True)
        )
        group_visible = (
            row is not None
            and row.audience == "workspace"
            and session.scalar(
                select(ReviewRecipient.id).where(
                    ReviewRecipient.review_id == request_id,
                    ReviewRecipient.user_id == user_id,
                    ReviewRecipient.revoked_at.is_(None),
                )
            )
            is not None
        )
        if row is None or not (
            row.requester_id == user_id
            or (
                row.audience == "teammate"
                and row.helper_id == user_id
                and row.helper_access_revoked_at is None
            )
            or group_visible
        ):
            raise AppError(404, "help_request_not_found", "Help request was not found.")
        return row

    def get_help(
        self, session: Session, workspace_id: UUID, user_id: UUID, request_id: UUID
    ) -> HelpRequestResponse:
        return self._help_response(
            session, self._help(session, workspace_id, user_id, request_id)
        )

    def create_help(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        payload: HelpRequestCreate,
    ) -> HelpRequestResponse:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        existing = session.get(HelpRequest, payload.request_id)
        fingerprint = _fingerprint(payload)
        if existing is not None:
            if (
                existing.workspace_id != workspace_id
                or existing.requester_id != user_id
                or existing.creation_fingerprint != fingerprint
            ):
                raise AppError(
                    409,
                    "request_id_conflict",
                    "Use a new request ID for different content.",
                )
            if existing.deleted_at is not None:
                raise AppError(
                    409,
                    "request_deleted",
                    "This request was deleted. Use a new request ID.",
                )
            return self._help_response(session, existing)
        if payload.helper_id == user_id:
            raise AppError(422, "help_request_self", "Choose another active teammate.")
        if payload.helper_id is not None:
            self._require_member(session, workspace_id, payload.helper_id)
        context = self._context(
            session,
            workspace_id,
            user_id,
            payload.shared_posting_id,
            payload.application_id,
        )
        row = HelpRequest(
            id=payload.request_id,
            workspace_id=workspace_id,
            requester_id=user_id,
            helper_id=payload.helper_id,
            audience=payload.audience,
            creation_fingerprint=fingerprint,
            context_key=f"shared:{payload.shared_posting_id}"
            if payload.shared_posting_id
            else f"application:{payload.application_id}"
            if payload.application_id
            else "general",
            status="pending" if payload.audience == "teammate" else "open",
            question=payload.question,
            resume_text=payload.resume_text,
            shared_posting_id=payload.shared_posting_id,
            application_id=payload.application_id,
            context_snapshot=context,
        )
        if payload.audience == "workspace":
            # Admission/removal share this workspace lock. A retry never adds people
            # who joined after this publication's original recipient snapshot.
            recipients = session.scalars(
                select(WorkspaceMembership.user_id)
                .join(User, User.id == WorkspaceMembership.user_id)
                .where(
                    WorkspaceMembership.workspace_id == workspace_id,
                    WorkspaceMembership.removed_at.is_(None),
                    WorkspaceMembership.user_id != user_id,
                    User.is_active,
                )
            ).all()
            if not recipients:
                raise AppError(
                    400,
                    "review_recipient_required",
                    "Invite an active teammate before posting a workspace review.",
                )
            session.add(row)
            session.flush()
            session.add_all(
                [
                    ReviewRecipient(
                        review_id=row.id,
                        workspace_id=workspace_id,
                        requester_id=user_id,
                        user_id=recipient_id,
                    )
                    for recipient_id in recipients
                ]
            )
        else:
            session.add(row)
        self._commit(session)
        return self._help_response(session, row)

    def transition_help(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        request_id: UUID,
        action: Literal["accept", "decline", "cancel", "feedback", "acknowledge"],
        feedback: str | None = None,
    ) -> HelpRequestResponse:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = self._help(session, workspace_id, user_id, request_id)
        if row.audience != "teammate":
            raise AppError(
                409,
                "help_request_transition",
                "Workspace reviews use comments and close.",
            )
        requester_action = action in {"cancel", "acknowledge"}
        if user_id != (row.requester_id if requester_action else row.helper_id):
            raise AppError(
                403,
                "help_request_permission_denied",
                "Only the assigned participant may do that.",
            )
        now = utc_now()
        if action == "accept" and row.status in {"pending", "accepted"}:
            self._require_member(session, workspace_id, row.requester_id)
            row.status, row.accepted_at = "accepted", row.accepted_at or now
        elif action == "decline" and row.status == "pending":
            # PostgreSQL checks SELECT visibility on the updated row as well. A
            # helper cannot revoke their own grant through a normal ORM UPDATE
            # without making that new row unreadable. A narrow actor-checked
            # definer function performs only this terminal transition.
            revoked_at = session.scalar(
                select(func.applytogether_decline_help_request(row.id))
            )
            if revoked_at is None:
                raise AppError(
                    409, "help_request_transition", "This request is no longer pending."
                )
            set_committed_value(row, "status", "declined")
            set_committed_value(row, "helper_access_revoked_at", revoked_at)
            set_committed_value(row, "updated_at", revoked_at)
        elif action == "cancel" and row.status in {"pending", "accepted", "cancelled"}:
            row.status, row.helper_access_revoked_at = (
                "cancelled",
                row.helper_access_revoked_at or now,
            )
        elif action == "feedback" and row.status in {"accepted", "completed"}:
            self._require_member(session, workspace_id, row.requester_id)
            if not feedback:
                raise AppError(
                    422,
                    "feedback_required",
                    "Write feedback before completing the review.",
                )
            if row.status == "completed" and row.feedback != feedback:
                raise AppError(
                    409, "review_already_completed", "This review is already complete."
                )
            row.status, row.feedback, row.completed_at = (
                "completed",
                feedback,
                row.completed_at or now,
            )
        elif action == "acknowledge" and row.status == "completed":
            row.acknowledged_at = row.acknowledged_at or now
        else:
            raise AppError(
                409,
                "help_request_transition",
                "That action is unavailable for this request.",
            )
        if action != "decline":
            row.updated_at = now
        self._commit(session)
        result = self._help_response(session, row)
        if row.helper_id == user_id and row.helper_access_revoked_at is not None:
            result = result.model_copy(
                update={
                    "question": "",
                    "resume_text": "",
                    "feedback": None,
                    "context": None,
                }
            )
        return result

    def close_help(
        self, session: Session, workspace_id: UUID, user_id: UUID, request_id: UUID
    ) -> HelpRequestResponse:
        """Close an outstanding review without changing its captured audience."""
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = self._help(session, workspace_id, user_id, request_id)
        if row.requester_id != user_id:
            raise AppError(
                403,
                "help_request_permission_denied",
                "Only the requester can close this review.",
            )
        if row.status not in {"pending", "accepted", "open", "closed"}:
            raise AppError(
                409, "help_request_transition", "This review is already finished."
            )
        row.status = "closed"
        row.closed_at = row.closed_at or utc_now()
        row.updated_at = row.closed_at
        self._commit(session)
        return self._help_response(session, row)

    def _comment_response(
        self, session: Session, row: ReviewComment
    ) -> ReviewCommentResponse:
        return ReviewCommentResponse(
            **{
                name: getattr(row, name)
                for name in ReviewCommentResponse.model_fields
                if name != "author_name"
            },
            author_name=self._name(session, row.user_id),
        )

    def list_comments(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        request_id: UUID,
        page: int,
        page_size: int,
    ) -> ReviewCommentList:
        """Require parent visibility before listing even a comment's metadata."""
        self._help(session, workspace_id, user_id, request_id)
        filters = [
            ReviewComment.review_id == request_id,
            ReviewComment.workspace_id == workspace_id,
            ReviewComment.deleted_at.is_(None),
        ]
        total = int(
            session.scalar(
                select(func.count()).select_from(ReviewComment).where(*filters)
            )
            or 0
        )
        rows = session.scalars(
            select(ReviewComment)
            .where(*filters)
            .order_by(ReviewComment.created_at.desc(), ReviewComment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return ReviewCommentList(
            items=[self._comment_response(session, row) for row in rows],
            pagination=_pagination(total, page, page_size),
        )

    def create_comment(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        review_id: UUID,
        payload: ReviewCommentCreate,
    ) -> ReviewCommentResponse:
        """Retry a submitted comment safely, including after its review is closed."""
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        parent = self._help(session, workspace_id, user_id, review_id)
        existing = session.scalar(
            select(ReviewComment).where(
                ReviewComment.review_id == review_id,
                ReviewComment.user_id == user_id,
                ReviewComment.request_id == payload.request_id,
            )
        )
        fingerprint = _fingerprint(payload)
        if existing is not None:
            if existing.creation_fingerprint != fingerprint:
                raise AppError(
                    409,
                    "request_id_conflict",
                    "Use a new request ID for different text.",
                )
            if existing.deleted_at is not None:
                raise AppError(
                    409,
                    "comment_deleted",
                    "This comment was deleted. Use a new request ID.",
                )
            return self._comment_response(session, existing)
        if parent.status not in {"open", "pending", "accepted"}:
            raise AppError(
                409, "review_closed", "This review no longer accepts comments."
            )
        row = ReviewComment(
            request_id=payload.request_id,
            review_id=review_id,
            workspace_id=workspace_id,
            requester_id=parent.requester_id,
            user_id=user_id,
            creation_fingerprint=fingerprint,
            text=payload.text,
        )
        session.add(row)
        self._commit(session)
        return self._comment_response(session, row)

    def delete_comment(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        review_id: UUID,
        comment_id: UUID,
    ) -> None:
        """A visible comment can be scrubbed only by its author or the requester."""
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        parent = self._help(session, workspace_id, user_id, review_id)
        row = session.scalar(
            select(ReviewComment).where(
                ReviewComment.id == comment_id,
                ReviewComment.review_id == review_id,
                ReviewComment.workspace_id == workspace_id,
            )
        )
        if row is None:
            raise AppError(404, "review_comment_not_found", "Comment was not found.")
        if user_id not in {row.user_id, parent.requester_id}:
            raise AppError(
                403,
                "review_comment_permission_denied",
                "Only the author or requester can remove this comment.",
            )
        row.text = ""
        row.deleted_at = row.deleted_at or utc_now()
        self._commit(session)

    def delete_help(
        self, session: Session, workspace_id: UUID, user_id: UUID, request_id: UUID
    ) -> None:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = session.scalar(
            select(HelpRequest).where(
                HelpRequest.id == request_id,
                HelpRequest.workspace_id == workspace_id,
                HelpRequest.requester_id == user_id,
            )
        )
        if row is None:
            raise AppError(404, "help_request_not_found", "Help request was not found.")
        # Scrub children while the parent remains visible to their requester.
        session.execute(
            update(ReviewComment)
            .where(ReviewComment.review_id == request_id)
            .values(text="", deleted_at=utc_now())
        )
        session.execute(
            update(ReviewRecipient)
            .where(ReviewRecipient.review_id == request_id)
            .values(revoked_at=utc_now())
        )
        row.question, row.resume_text, row.feedback, row.context_snapshot = (
            "",
            "",
            None,
            None,
        )
        row.deleted_at = row.deleted_at or utc_now()
        row.helper_access_revoked_at = row.helper_access_revoked_at or utc_now()
        if row.status in {"pending", "accepted", "open"}:
            row.status = "cancelled"
        self._commit(session)

    def _message_response(
        self, row: ChatMessage, author_name: str, membership: WorkspaceMembership
    ) -> ChatMessageResponse:
        return ChatMessageResponse(
            id=row.id,
            request_id=row.request_id,
            workspace_id=row.workspace_id,
            user_id=row.user_id,
            author_name=author_name,
            text=row.text,
            created_at=row.created_at,
            can_delete=row.user_id == membership.user_id
            or membership.role == MembershipRole.OWNER,
        )

    def list_messages(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        before: UUID | None,
        limit: int,
    ) -> ChatMessageList:
        """Read newest first; a deleted message still works as a page boundary."""
        membership = self._require_member(session, workspace_id, user_id)
        filters = [
            ChatMessage.workspace_id == workspace_id,
            ChatMessage.deleted_at.is_(None),
        ]
        if before is not None:
            boundary = session.scalar(
                select(ChatMessage).where(
                    ChatMessage.id == before, ChatMessage.workspace_id == workspace_id
                )
            )
            if boundary is None:
                raise AppError(404, "chat_message_not_found", "Message was not found.")
            filters.append(
                tuple_(ChatMessage.created_at, ChatMessage.id)
                < tuple_(boundary.created_at, boundary.id)
            )
        # One extra row answers whether an older page exists without counting.
        rows = session.execute(
            select(ChatMessage, User.display_name)
            .outerjoin(User, User.id == ChatMessage.user_id)
            .where(*filters)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(limit + 1)
        ).all()
        return ChatMessageList(
            items=[
                self._message_response(row, name or "Deleted account", membership)
                for row, name in rows[:limit]
            ],
            has_more=len(rows) > limit,
        )

    def create_message(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        payload: ChatMessageCreate,
    ) -> ChatMessageResponse:
        """Send once, even when the client retries after a lost response."""
        self._lock_workspace(session, workspace_id)
        membership = self._require_member(session, workspace_id, user_id)
        fingerprint = _fingerprint(payload)
        row = session.scalar(
            select(ChatMessage).where(
                ChatMessage.workspace_id == workspace_id,
                ChatMessage.user_id == user_id,
                ChatMessage.request_id == payload.request_id,
            )
        )
        if row is None:
            row = ChatMessage(
                request_id=payload.request_id,
                workspace_id=workspace_id,
                user_id=user_id,
                creation_fingerprint=fingerprint,
                text=payload.text,
            )
            session.add(row)
            self._commit(session)
        elif row.creation_fingerprint != fingerprint:
            raise AppError(
                409, "request_id_conflict", "Use a new request ID for different text."
            )
        elif row.deleted_at is not None:
            raise AppError(
                409,
                "chat_message_deleted",
                "This message was deleted. Use a new request ID.",
            )
        return self._message_response(row, self._name(session, user_id), membership)

    def delete_message(
        self, session: Session, workspace_id: UUID, user_id: UUID, message_id: UUID
    ) -> None:
        """Blank a message for everyone; owners may also remove other members' messages."""
        self._lock_workspace(session, workspace_id)
        membership = self._require_member(session, workspace_id, user_id)
        row = session.scalar(
            select(ChatMessage).where(
                ChatMessage.id == message_id, ChatMessage.workspace_id == workspace_id
            )
        )
        if row is None:
            raise AppError(404, "chat_message_not_found", "Message was not found.")
        if row.user_id != user_id and membership.role != MembershipRole.OWNER:
            raise AppError(
                403,
                "chat_message_permission_denied",
                "Only the author or a workspace owner can delete this message.",
            )
        row.text = ""
        row.deleted_at = row.deleted_at or utc_now()
        self._commit(session)

    def _action_response(
        self, session: Session, row: PersonalAction
    ) -> PersonalActionResponse:
        return PersonalActionResponse(
            **{
                name: getattr(row, name)
                for name in PersonalActionResponse.model_fields
                if name != "context"
            },
            context=self._context_response(session, row.context_snapshot),
        )

    def list_actions(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        include_completed: bool,
        page: int,
        page_size: int,
    ) -> PersonalActionList:
        filters = [
            PersonalAction.workspace_id == workspace_id,
            PersonalAction.user_id == user_id,
            PersonalAction.deleted_at.is_(None),
        ]
        if not include_completed:
            filters.append(PersonalAction.completed_at.is_(None))
        total = int(
            session.scalar(
                select(func.count()).select_from(PersonalAction).where(*filters)
            )
            or 0
        )
        rows = session.scalars(
            select(PersonalAction)
            .where(*filters)
            .order_by(
                PersonalAction.due_date.asc().nulls_last(),
                PersonalAction.created_at,
                PersonalAction.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return PersonalActionList(
            items=[self._action_response(session, row) for row in rows],
            pagination=_pagination(total, page, page_size),
        )

    def create_action(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        payload: PersonalActionCreate,
    ) -> PersonalActionResponse:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        fingerprint = _fingerprint(payload)
        existing = session.get(PersonalAction, payload.request_id)
        if existing is not None:
            if (
                existing.workspace_id != workspace_id
                or existing.user_id != user_id
                or existing.creation_fingerprint != fingerprint
            ):
                raise AppError(
                    409,
                    "request_id_conflict",
                    "Use a new request ID for different content.",
                )
            if existing.deleted_at is not None:
                raise AppError(
                    409,
                    "action_deleted",
                    "This action was deleted. Use a new request ID.",
                )
            return self._action_response(session, existing)
        context = self._context(
            session,
            workspace_id,
            user_id,
            payload.shared_posting_id,
            payload.application_id,
        )
        row = PersonalAction(
            id=payload.request_id,
            workspace_id=workspace_id,
            user_id=user_id,
            creation_fingerprint=fingerprint,
            text=payload.text,
            type=payload.type,
            due_date=payload.due_date,
            shared_posting_id=payload.shared_posting_id,
            application_id=payload.application_id,
            context_snapshot=context,
        )
        session.add(row)
        self._commit(session)
        return self._action_response(session, row)

    def update_action(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        action_id: UUID,
        payload: PersonalActionUpdate,
    ) -> PersonalActionResponse:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = self._action(session, workspace_id, user_id, action_id)
        if "text" in payload.model_fields_set and payload.text is not None:
            row.text = payload.text
        if "type" in payload.model_fields_set:
            row.type = payload.type
        if "due_date" in payload.model_fields_set:
            row.due_date = payload.due_date
        if "completed" in payload.model_fields_set:
            row.completed_at = (
                (row.completed_at or utc_now()) if payload.completed else None
            )
        row.updated_at = utc_now()
        self._commit(session)
        return self._action_response(session, row)

    def _action(
        self, session: Session, workspace_id: UUID, user_id: UUID, action_id: UUID
    ) -> PersonalAction:
        row = session.scalar(
            select(PersonalAction)
            .where(
                PersonalAction.id == action_id,
                PersonalAction.workspace_id == workspace_id,
                PersonalAction.user_id == user_id,
                PersonalAction.deleted_at.is_(None),
            )
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise AppError(
                404, "personal_action_not_found", "Personal action was not found."
            )
        return row

    def delete_action(
        self, session: Session, workspace_id: UUID, user_id: UUID, action_id: UUID
    ) -> None:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = self._action(session, workspace_id, user_id, action_id)
        row.text, row.context_snapshot, row.type, row.due_date = "", None, None, None
        row.deleted_at = utc_now()
        self._commit(session)

    def _checkin_response(
        self, session: Session, row: WeeklyCheckin
    ) -> WeeklyCheckinResponse:
        return WeeklyCheckinResponse(
            **{
                name: getattr(row, name)
                for name in WeeklyCheckinResponse.model_fields
                if name != "author_name"
            },
            author_name=self._name(session, row.user_id),
        )

    def current_checkin(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> CurrentWeeklyCheckin:
        today = application_today()
        week_start = today - timedelta(days=today.weekday())
        row = session.scalar(
            select(WeeklyCheckin).where(
                WeeklyCheckin.workspace_id == workspace_id,
                WeeklyCheckin.user_id == user_id,
                WeeklyCheckin.week_start == week_start,
            )
        )
        return CurrentWeeklyCheckin(
            today=today,
            week_start=week_start,
            week_end=week_start + timedelta(days=6),
            timezone=get_settings().app_timezone,
            checkin=self._checkin_response(session, row) if row else None,
        )

    def list_checkins(
        self, session: Session, workspace_id: UUID, page: int, page_size: int
    ) -> WeeklyCheckinList:
        filters = [WeeklyCheckin.workspace_id == workspace_id]
        total = int(
            session.scalar(
                select(func.count()).select_from(WeeklyCheckin).where(*filters)
            )
            or 0
        )
        rows = session.scalars(
            select(WeeklyCheckin)
            .where(*filters)
            .order_by(
                WeeklyCheckin.week_start.desc(),
                WeeklyCheckin.published_at.desc(),
                WeeklyCheckin.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return WeeklyCheckinList(
            items=[self._checkin_response(session, row) for row in rows],
            pagination=_pagination(total, page, page_size),
        )

    def publish_checkin(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        payload: WeeklyCheckinPublish,
    ) -> WeeklyCheckinResponse:
        self._lock_workspace(session, workspace_id)
        membership = self._require_member(session, workspace_id, user_id)
        today = application_today()
        week_start = today - timedelta(days=today.weekday())
        row = session.scalar(
            select(WeeklyCheckin).where(
                WeeklyCheckin.workspace_id == workspace_id,
                WeeklyCheckin.user_id == user_id,
                WeeklyCheckin.week_start == week_start,
            )
        )
        count = int(
            session.scalar(
                select(func.count())
                .select_from(JobApplication)
                .where(
                    JobApplication.workspace_id == workspace_id,
                    JobApplication.owner_id == user_id,
                    JobApplication.deleted_at.is_(None),
                    JobApplication.application_date >= week_start,
                    JobApplication.application_date < week_start + timedelta(days=7),
                )
            )
            or 0
        )
        now = utc_now()
        if row is None:
            row = WeeklyCheckin(
                workspace_id=workspace_id,
                user_id=user_id,
                week_start=week_start,
                published_at=now,
            )
            session.add(row)
        row.progress, row.blocker, row.next_commitment = (
            payload.progress,
            payload.blocker or None,
            payload.next_commitment,
        )
        row.application_count_snapshot, row.weekly_goal_snapshot = (
            count,
            membership.weekly_goal,
        )
        row.updated_at = now
        self._commit(session)
        return self._checkin_response(session, row)

    def delete_checkin(
        self, session: Session, workspace_id: UUID, user_id: UUID, checkin_id: UUID
    ) -> None:
        self._lock_workspace(session, workspace_id)
        self._require_member(session, workspace_id, user_id)
        row = session.scalar(
            select(WeeklyCheckin).where(
                WeeklyCheckin.id == checkin_id,
                WeeklyCheckin.workspace_id == workspace_id,
                WeeklyCheckin.user_id == user_id,
            )
        )
        if row is None:
            raise AppError(404, "weekly_checkin_not_found", "Check-in was not found.")
        session.delete(row)
        self._commit(session)

    def _commit(self, session: Session) -> None:
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409,
                "collaboration_conflict",
                "An outstanding request or retry already exists. Refresh and try again.",
            ) from error


def revoke_member_help_access(
    session: Session, workspace_id: UUID, user_id: UUID
) -> None:
    """Revoke all old helper grants persistently under the caller's workspace lock.

    The database helper accepts only workspace-owner removal or the actor's own account
    cleanup; it returns no review content and never commits its caller's transaction.
    """
    session.execute(
        select(func.applytogether_revoke_help_access(workspace_id, user_id))
    )


def _export_comment(row: ReviewComment) -> dict[str, object]:
    """Export a contribution without embedding its parent resume or profiles."""
    return {
        "id": str(row.id),
        "request_id": str(row.request_id),
        "review_id": str(row.review_id),
        "workspace_id": str(row.workspace_id),
        "user_id": str(row.user_id),
        "text": row.text,
        "created_at": row.created_at.isoformat(),
    }


def account_export_collaboration(
    session: Session, user_id: UUID
) -> dict[str, list[dict[str, object]]]:
    """Export authored records; helper exports contain their feedback, not others' CVs."""
    allow_account_data(session)
    requests = session.scalars(
        select(HelpRequest).where(
            HelpRequest.requester_id == user_id, HelpRequest.deleted_at.is_(None)
        )
    )
    feedback = session.scalars(
        select(HelpRequest).where(
            HelpRequest.helper_id == user_id,
            HelpRequest.feedback.is_not(None),
            HelpRequest.deleted_at.is_(None),
        )
    )
    actions = session.scalars(
        select(PersonalAction).where(
            PersonalAction.user_id == user_id, PersonalAction.deleted_at.is_(None)
        )
    )
    checkins = session.scalars(
        select(WeeklyCheckin).where(WeeklyCheckin.user_id == user_id)
    )
    authored_comments = session.scalars(
        select(ReviewComment).where(
            ReviewComment.user_id == user_id, ReviewComment.deleted_at.is_(None)
        )
    )
    messages = session.scalars(
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id, ChatMessage.deleted_at.is_(None))
        .order_by(ChatMessage.created_at, ChatMessage.id)
    )
    return {
        "chat_messages": [
            {
                "id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "text": row.text,
                "created_at": row.created_at.isoformat(),
            }
            for row in messages
        ],
        "help_requests": [
            {
                "id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "helper_id": str(row.helper_id) if row.helper_id is not None else None,
                "audience": row.audience,
                "closed_at": row.closed_at.isoformat() if row.closed_at else None,
                "question": row.question,
                "resume_text": row.resume_text,
                "feedback": row.feedback,
                "status": row.status,
                "shared_posting_id": str(row.shared_posting_id)
                if row.shared_posting_id
                else None,
                "application_id": str(row.application_id)
                if row.application_id
                else None,
                "context": row.context_snapshot,
                "created_at": row.created_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
                "accepted_at": row.accepted_at.isoformat() if row.accepted_at else None,
                "completed_at": row.completed_at.isoformat()
                if row.completed_at
                else None,
                "acknowledged_at": row.acknowledged_at.isoformat()
                if row.acknowledged_at
                else None,
                "helper_access_revoked_at": row.helper_access_revoked_at.isoformat()
                if row.helper_access_revoked_at
                else None,
                "comments": [
                    _export_comment(comment)
                    for comment in session.scalars(
                        select(ReviewComment)
                        .where(
                            ReviewComment.review_id == row.id,
                            ReviewComment.deleted_at.is_(None),
                        )
                        .order_by(ReviewComment.created_at, ReviewComment.id)
                    )
                ],
            }
            for row in requests
        ],
        "help_feedback": [
            {
                "request_id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "feedback": row.feedback,
                "completed_at": row.completed_at.isoformat()
                if row.completed_at
                else None,
                "created_at": row.created_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
            }
            for row in feedback
        ],
        "review_comments": [_export_comment(row) for row in authored_comments],
        "personal_actions": [
            {
                "id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "text": row.text,
                "type": row.type,
                "due_date": row.due_date.isoformat() if row.due_date else None,
                "shared_posting_id": str(row.shared_posting_id)
                if row.shared_posting_id
                else None,
                "application_id": str(row.application_id)
                if row.application_id
                else None,
                "context": row.context_snapshot,
                "created_at": row.created_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
                "completed_at": row.completed_at.isoformat()
                if row.completed_at
                else None,
            }
            for row in actions
        ],
        "weekly_checkins": [
            {
                "id": str(row.id),
                "workspace_id": str(row.workspace_id),
                "week_start": row.week_start.isoformat(),
                "progress": row.progress,
                "blocker": row.blocker,
                "next_commitment": row.next_commitment,
                "application_count_snapshot": row.application_count_snapshot,
                "weekly_goal_snapshot": row.weekly_goal_snapshot,
                "published_at": row.published_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
            }
            for row in checkins
        ],
    }


def delete_account_collaboration(session: Session, user_id: UUID) -> None:
    """Scrub requester's content and revoke helper grants without reviving old access.

    Completed feedback in another requester's retained request remains with that
    requester; the account service anonymizes the departing helper's identity.
    """
    allow_account_data(session)
    now = utc_now()
    session.execute(
        update(ChatMessage)
        .where(ChatMessage.user_id == user_id)
        .values(text="", deleted_at=func.coalesce(ChatMessage.deleted_at, now))
    )
    # Scrub authored comments everywhere and every response to the user's own
    # reviews before changing parent visibility. Tombstones retain retry safety.
    session.execute(
        update(ReviewComment)
        .where(
            or_(ReviewComment.user_id == user_id, ReviewComment.requester_id == user_id)
        )
        .values(text="", deleted_at=now)
    )
    session.execute(
        update(ReviewRecipient)
        .where(
            or_(
                ReviewRecipient.user_id == user_id,
                ReviewRecipient.requester_id == user_id,
            )
        )
        .values(revoked_at=now)
    )
    session.execute(
        update(HelpRequest)
        .where(HelpRequest.requester_id == user_id)
        .values(
            question="",
            resume_text="",
            feedback=None,
            context_snapshot=None,
            deleted_at=now,
            helper_access_revoked_at=now,
            status="cancelled",
        )
    )
    session.execute(
        update(HelpRequest)
        .where(HelpRequest.helper_id == user_id)
        .values(helper_access_revoked_at=now)
    )
    session.execute(
        update(HelpRequest)
        .where(
            HelpRequest.helper_id == user_id,
            HelpRequest.status.in_(["pending", "accepted"]),
        )
        .values(status="cancelled")
    )
    session.execute(delete(PersonalAction).where(PersonalAction.user_id == user_id))
    session.execute(delete(WeeklyCheckin).where(WeeklyCheckin.user_id == user_id))

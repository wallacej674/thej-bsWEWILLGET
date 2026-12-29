"""Expose participant-only text reviews and explicit, retry-safe lifecycle actions."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.collaboration import (
    HelpFeedback,
    HelpRequestCreate,
    HelpRequestList,
    HelpRequestResponse,
    HelpStatus,
    ReviewAudience,
    ReviewCommentCreate,
    ReviewCommentList,
    ReviewCommentResponse,
)
from app.services.collaboration_service import CollaborationService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/help-requests", tags=["help requests"]
)
service = CollaborationService()


@router.get("", response_model=HelpRequestList)
def list_help_requests(
    workspace_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    view: Literal["all", "incoming", "outgoing"] = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    needs_attention: bool = False,
    audience: ReviewAudience | None = None,
    status: HelpStatus | None = None,
) -> HelpRequestList:
    """A workspace role never expands the authenticated participant's inbox."""
    return service.list_help(
        session,
        workspace_id,
        user.id,
        view,
        page,
        page_size,
        needs_attention,
        audience,
        status,
    )


@router.post(
    "", response_model=HelpRequestResponse, status_code=status.HTTP_201_CREATED
)
def create_help_request(
    workspace_id: UUID,
    payload: HelpRequestCreate,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Publish exactly the previewed text to one active teammate."""
    return service.create_help(session, workspace_id, user.id, payload)


@router.get("/{request_id}", response_model=HelpRequestResponse)
def get_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Return a request only while this participant's grant is valid."""
    return service.get_help(session, workspace_id, user.id, request_id)


@router.post("/{request_id}/accept", response_model=HelpRequestResponse)
def accept_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Let the selected helper accept a pending request."""
    return service.transition_help(session, workspace_id, user.id, request_id, "accept")


@router.post("/{request_id}/decline", response_model=HelpRequestResponse)
def decline_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Declining also ends the helper's content grant."""
    return service.transition_help(
        session, workspace_id, user.id, request_id, "decline"
    )


@router.post("/{request_id}/cancel", response_model=HelpRequestResponse)
def cancel_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Let only the requester cancel and revoke an outstanding request."""
    return service.transition_help(session, workspace_id, user.id, request_id, "cancel")


@router.post("/{request_id}/feedback", response_model=HelpRequestResponse)
def complete_help_request(
    workspace_id: UUID,
    request_id: UUID,
    payload: HelpFeedback,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """One human feedback response completes an accepted request."""
    return service.transition_help(
        session, workspace_id, user.id, request_id, "feedback", payload.feedback
    )


@router.post("/{request_id}/acknowledge", response_model=HelpRequestResponse)
def acknowledge_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """Remember that the requester read the completed response."""
    return service.transition_help(
        session, workspace_id, user.id, request_id, "acknowledge"
    )


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Clear text/feedback and revoke access while retaining a scrubbed retry marker."""
    service.delete_help(session, workspace_id, user.id, request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{request_id}/close", response_model=HelpRequestResponse)
def close_help_request(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> HelpRequestResponse:
    """The requester ends an outstanding discussion while retaining its audience."""
    return service.close_help(session, workspace_id, user.id, request_id)


@router.get("/{request_id}/comments", response_model=ReviewCommentList)
def list_review_comments(
    workspace_id: UUID,
    request_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ReviewCommentList:
    """Read a bounded thread only while the parent review remains visible."""
    return service.list_comments(
        session, workspace_id, user.id, request_id, page, page_size
    )


@router.post(
    "/{request_id}/comments",
    response_model=ReviewCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_review_comment(
    workspace_id: UUID,
    request_id: UUID,
    payload: ReviewCommentCreate,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ReviewCommentResponse:
    """Submit an identified comment without mutating a member's resume snapshot."""
    return service.create_comment(session, workspace_id, user.id, request_id, payload)


@router.delete(
    "/{request_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_review_comment(
    workspace_id: UUID,
    request_id: UUID,
    comment_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Only its author or the visible parent requester can remove a comment."""
    service.delete_comment(session, workspace_id, user.id, request_id, comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

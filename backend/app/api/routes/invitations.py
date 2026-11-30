"""Expose the current user's invitation inbox and explicit accept/decline actions.
WorkspaceService matches the invitation recipient to the authenticated email."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.core.security_events import security_event
from app.schemas.workspace import InvitationInboxResponse, WorkspaceSummary
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/invitations", tags=["invitations"])
workspace_service = WorkspaceService()


@router.get("", response_model=InvitationInboxResponse)
def list_invitation_inbox(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InvitationInboxResponse:
    """Discover invitations by authenticated account email before workspace membership
    exists.
    """
    return workspace_service.list_invitation_inbox(session, current_user)


@router.post("/{invitation_id}/accept", response_model=WorkspaceSummary)
def accept_invitation(
    invitation_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> WorkspaceSummary:
    """Admit the verified recipient through locked capacity checks and return the joined
    workspace.
    """
    workspace = workspace_service.accept_invitation(
        session, invitation_id, current_user
    )
    security_event(
        "workspace.invitation_accepted",
        "success",
        workspace_id=workspace.id,
        user_id=current_user.id,
        invitation_id=invitation_id,
    )
    return workspace


@router.post(
    "/{invitation_id}/decline",
    status_code=status.HTTP_204_NO_CONTENT,
)
def decline_invitation(
    invitation_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Consume only this recipient's pending invitation and return no body."""
    workspace_service.decline_invitation(session, invitation_id, current_user)
    security_event(
        "workspace.invitation_declined",
        "success",
        user_id=current_user.id,
        invitation_id=invitation_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

"""Keep personal next actions private; completion never records an application."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.collaboration import (
    PersonalActionCreate,
    PersonalActionList,
    PersonalActionResponse,
    PersonalActionUpdate,
)
from app.services.collaboration_service import CollaborationService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/personal-actions", tags=["personal actions"]
)
service = CollaborationService()


@router.get("", response_model=PersonalActionList)
def list_personal_actions(
    workspace_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    include_completed: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PersonalActionList:
    """Return the member's incomplete actions by due date unless history is requested."""
    return service.list_actions(
        session, workspace_id, user.id, include_completed, page, page_size
    )


@router.post(
    "", response_model=PersonalActionResponse, status_code=status.HTTP_201_CREATED
)
def create_personal_action(
    workspace_id: UUID,
    payload: PersonalActionCreate,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> PersonalActionResponse:
    """Use a client retry UUID and check visibility of any attached context."""
    return service.create_action(session, workspace_id, user.id, payload)


@router.patch("/{action_id}", response_model=PersonalActionResponse)
def update_personal_action(
    workspace_id: UUID,
    action_id: UUID,
    payload: PersonalActionUpdate,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> PersonalActionResponse:
    """Edit, finish or reopen only the signed-in member's own action."""
    return service.update_action(session, workspace_id, user.id, action_id, payload)


@router.delete("/{action_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_personal_action(
    workspace_id: UUID,
    action_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Clear a private action without changing the attached application or posting."""
    service.delete_action(session, workspace_id, user.id, action_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

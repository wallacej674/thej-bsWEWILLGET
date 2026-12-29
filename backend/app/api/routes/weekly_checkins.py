"""Publish a member's reflection to their workspace using the server's product week."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.collaboration import (
    CurrentWeeklyCheckin,
    WeeklyCheckinList,
    WeeklyCheckinPublish,
    WeeklyCheckinResponse,
)
from app.services.collaboration_service import CollaborationService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/weekly-checkins", tags=["weekly check-ins"]
)
service = CollaborationService()


@router.get("/current", response_model=CurrentWeeklyCheckin)
def current_checkin(
    workspace_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> CurrentWeeklyCheckin:
    """Supply authoritative week/date metadata and the member's own published record."""
    return service.current_checkin(session, workspace_id, user.id)


@router.put("/current", response_model=WeeklyCheckinResponse)
def publish_current_checkin(
    workspace_id: UUID,
    payload: WeeklyCheckinPublish,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> WeeklyCheckinResponse:
    """Publish or update one reflection; the server snapshots the current count/goal."""
    return service.publish_checkin(session, workspace_id, user.id, payload)


@router.get("", response_model=WeeklyCheckinList)
def list_checkins(
    workspace_id: UUID,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> WeeklyCheckinList:
    """Read shared workspace history without granting authoring or moderator editing."""
    return service.list_checkins(session, workspace_id, page, page_size)


@router.delete("/{checkin_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_checkin(
    workspace_id: UUID,
    checkin_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Only an author can remove their own publication."""
    service.delete_checkin(session, workspace_id, user.id, checkin_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

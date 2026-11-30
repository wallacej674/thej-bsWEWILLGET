"""Expose workspace discovery/creation, member search, role changes, invitations,
removals, and soft deletion. WorkspaceService decides which management actions require
owner privileges."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.core.security_events import email_hash, security_event
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceInvitationCreate,
    WorkspaceInvitationListResponse,
    WorkspaceInvitationResponse,
    WorkspaceListResponse,
    WorkspaceMember,
    WorkspaceMemberListResponse,
    WorkspaceMemberRoleUpdate,
    WorkspaceSummary,
)
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
workspace_service = WorkspaceService()


@router.post("", response_model=WorkspaceSummary, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> WorkspaceSummary:
    """Use the authenticated creator as owner; ownership cannot be assigned by the body."""
    return workspace_service.create_workspace(session, current_user.id, payload)


@router.get("", response_model=WorkspaceListResponse)
def list_workspaces(
    current_user: CurrentUser, session: DatabaseSession
) -> WorkspaceListResponse:
    """Return workspace choices from active memberships, excluding deleted containers."""
    return workspace_service.list_accessible_workspaces(session, current_user.id)


@router.get("/{workspace_id}", response_model=WorkspaceSummary)
def get_workspace(
    workspace_id: UUID, current_user: CurrentUser, session: DatabaseSession
) -> WorkspaceSummary:
    """Confirm access to one workspace and expose the caller's role."""
    return workspace_service.get_accessible_workspace(
        session, workspace_id, current_user.id
    )


@router.get("/{workspace_id}/members", response_model=WorkspaceMemberListResponse)
def list_workspace_members(
    workspace_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
    search: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> WorkspaceMemberListResponse:
    """Pass viewer authority so the service can hide/search member emails consistently."""
    return workspace_service.list_members(
        session,
        workspace_id,
        viewer=membership,
        search=search.strip() or None if search else None,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/{workspace_id}/members/{user_id}/role",
    response_model=WorkspaceMember,
)
def update_workspace_member_role(
    workspace_id: UUID,
    user_id: UUID,
    payload: WorkspaceMemberRoleUpdate,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> WorkspaceMember:
    """Restrict accepted role values at the schema and management authority in the
    service.
    """
    updated = workspace_service.update_member_role(
        session, workspace_id, membership, user_id, payload
    )
    security_event(
        "workspace.role_changed",
        "success",
        workspace_id=workspace_id,
        actor_id=membership.user_id,
        user_id=user_id,
        role=payload.role,
    )
    return updated


@router.post(
    "/{workspace_id}/invitations",
    response_model=WorkspaceInvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_workspace_member(
    workspace_id: UUID,
    payload: WorkspaceInvitationCreate,
    current_user: CurrentUser,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> WorkspaceInvitationResponse:
    """Create a pending recipient invitation rather than silently granting membership."""
    invitation = workspace_service.invite_member(
        session,
        workspace_id,
        membership,
        current_user.id,
        payload,
    )
    security_event(
        "workspace.invitation_created",
        "success",
        workspace_id=workspace_id,
        actor_id=current_user.id,
        email_hash=email_hash(payload.email),
    )
    return invitation


@router.get(
    "/{workspace_id}/invitations",
    response_model=WorkspaceInvitationListResponse,
)
def list_workspace_invitations(
    workspace_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
    search: Annotated[str | None, Query(max_length=320)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> WorkspaceInvitationListResponse:
    """Expose paginated pending invitations only after owner authorization."""
    return workspace_service.list_pending_invitations(
        session,
        workspace_id,
        membership,
        search=search.strip() or None if search else None,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/{workspace_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_workspace_invitation(
    workspace_id: UUID,
    invitation_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Revoke an unanswered invitation within this authorized workspace."""
    workspace_service.revoke_invitation(
        session,
        workspace_id,
        membership,
        invitation_id,
    )
    security_event(
        "workspace.invitation_revoked",
        "success",
        workspace_id=workspace_id,
        actor_id=membership.user_id,
        invitation_id=invitation_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{workspace_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_workspace_member(
    workspace_id: UUID,
    user_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Record a membership removal while retaining authored application history."""
    workspace_service.remove_member(session, workspace_id, membership, user_id)
    security_event(
        "workspace.member_removed",
        "success",
        workspace_id=workspace_id,
        actor_id=membership.user_id,
        user_id=user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Soft-delete the shared container through the owner-only service rule."""
    workspace_service.delete_workspace(session, workspace_id, membership)
    security_event(
        "workspace.deleted",
        "success",
        level=logging.WARNING,
        workspace_id=workspace_id,
        actor_id=membership.user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

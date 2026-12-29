"""Expose workspace posting recommendations and private, explicit recipient actions."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.application import ApplicationResponse
from app.schemas.posting_share import (
    PostingDecisionUpdate,
    PostingShareCreate,
    PostingShareListResponse,
    SharedPostingItem,
)
from app.services.posting_share_service import PostingShareService
from app.services.rate_limit import enforce

router = APIRouter(
    prefix="/workspaces/{workspace_id}/posting-shares", tags=["posting-shares"]
)
service = PostingShareService()


@router.post("", response_model=SharedPostingItem, status_code=status.HTTP_201_CREATED)
def create_share(
    workspace_id: UUID,
    payload: PostingShareCreate,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> SharedPostingItem:
    enforce(session, "posting-shares", str(current_user.id), "60/hour")
    return service.create(session, workspace_id, current_user, payload)


@router.get("", response_model=PostingShareListResponse)
def list_shares(
    workspace_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    view: Literal["received", "sent"] = "received",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    needs_attention: bool = False,
) -> PostingShareListResponse:
    return service.list(
        session,
        workspace_id,
        current_user,
        view=view,
        page=page,
        page_size=page_size,
        needs_attention=needs_attention,
    )


@router.delete("/recommendations/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share(
    workspace_id: UUID,
    share_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    service.revoke(session, workspace_id, current_user, share_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{posting_id}", response_model=SharedPostingItem)
def get_share(
    workspace_id: UUID,
    posting_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> SharedPostingItem:
    return service.get(session, workspace_id, current_user, posting_id)


@router.patch("/{posting_id}/decision", response_model=SharedPostingItem)
def decide_share(
    workspace_id: UUID,
    posting_id: UUID,
    payload: PostingDecisionUpdate,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> SharedPostingItem:
    return service.decide(
        session, workspace_id, current_user, posting_id, payload.decision
    )


@router.post("/{posting_id}/apply", response_model=ApplicationResponse)
def apply_shared_posting(
    workspace_id: UUID,
    posting_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationResponse:
    return service.apply(session, workspace_id, current_user, posting_id)

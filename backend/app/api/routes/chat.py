"""Expose the workspace's shared chat to its current members."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.collaboration import (
    ChatMessageCreate,
    ChatMessageList,
    ChatMessageResponse,
)
from app.services.collaboration_service import CollaborationService
from app.services.rate_limit import enforce

router = APIRouter(prefix="/workspaces/{workspace_id}/chat-messages", tags=["chat"])
service = CollaborationService()


@router.get("", response_model=ChatMessageList)
def list_chat_messages(
    workspace_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    before: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ChatMessageList:
    """Read the newest messages, or the ones just before a given message."""
    return service.list_messages(session, workspace_id, user.id, before, limit)


@router.post(
    "", response_model=ChatMessageResponse, status_code=status.HTTP_201_CREATED
)
def create_chat_message(
    workspace_id: UUID,
    payload: ChatMessageCreate,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ChatMessageResponse:
    """Send one message to every member of the workspace."""
    enforce(session, "chat-messages", str(user.id), "30/minute")
    return service.create_message(session, workspace_id, user.id, payload)


@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_message(
    workspace_id: UUID,
    message_id: UUID,
    user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Let the author, or a workspace owner, remove a message for everyone."""
    service.delete_message(session, workspace_id, user.id, message_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

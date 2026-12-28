"""Expose open postings downloaded from job boards to signed-in members: the Jobs
page's list and one posting's details, which aren't workspace-scoped because postings
are shared by every workspace. The AI routes (reading a posting, a member's résumé
match) are workspace-scoped only so the AI quota has a workspace to count against."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.dependencies.ai_provider import (
    AiProviderDependency,
    PostingReaderDependency,
)
from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.core.enums import PostingLevel, WorkArrangement
from app.core.settings import get_settings
from app.schemas.posting import (
    PostingDetail,
    PostingInsight,
    PostingListResponse,
    PostingMatchResponse,
)
from app.services.posting_ai_service import PostingAiService
from app.services.posting_service import PostingService

router = APIRouter(prefix="/postings", tags=["postings"])
ai_router = APIRouter(
    prefix="/workspaces/{workspace_id}/postings/{posting_id}", tags=["postings"]
)
posting_service = PostingService()
posting_ai_service = PostingAiService()


@router.get("", response_model=PostingListResponse)
def list_postings(
    _current_user: CurrentUser,
    session: DatabaseSession,
    search: Annotated[str | None, Query(max_length=200)] = None,
    level: PostingLevel | None = None,
    work_arrangement: WorkArrangement | None = None,
    company: Annotated[str | None, Query(max_length=200)] = None,
    hide_may_be_closed: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PostingListResponse:
    """List open software postings, newest first; filters narrow the list."""
    return posting_service.list_open(
        session,
        search=search.strip() or None if search else None,
        level=level,
        work_arrangement=work_arrangement,
        company=company or None,
        hide_may_be_closed=hide_may_be_closed,
        page=page,
        page_size=page_size,
    )


@router.get("/{posting_id}", response_model=PostingDetail)
def get_posting(
    posting_id: UUID, _current_user: CurrentUser, session: DatabaseSession
) -> PostingDetail:
    """Return one open posting with its full description."""
    return posting_service.get_open(session, posting_id)


@ai_router.post("/insight", response_model=PostingInsight)
async def read_posting(
    workspace_id: UUID,
    posting_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    reader: PostingReaderDependency,
) -> PostingInsight:
    """Return what the posting asks for, reading it with AI first if no one has since
    its description last changed."""
    return await posting_ai_service.read(
        session,
        workspace_id,
        current_user,
        posting_id,
        settings=get_settings(),
        provider=reader,
    )


@ai_router.get("/ai/resume-tailor", response_model=PostingMatchResponse)
def get_posting_match(
    posting_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> PostingMatchResponse:
    """The member's saved résumé match for this posting; 404 when none was run."""
    return posting_ai_service.get_match(session, posting_id, current_user)


@ai_router.post("/ai/resume-tailor", response_model=PostingMatchResponse)
def run_posting_match(
    workspace_id: UUID,
    posting_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    provider: AiProviderDependency,
) -> PostingMatchResponse:
    """Match the member's résumé against this posting, replacing any earlier match."""
    return posting_ai_service.run_match(
        session, workspace_id, posting_id, current_user, provider
    )

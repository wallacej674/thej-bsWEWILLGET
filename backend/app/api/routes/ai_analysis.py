"""Expose retrieval and generation of personal resume-tailoring analysis for a visible
workspace application. Membership and provider dependencies are resolved before
AiAnalysisService runs."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body

from app.api.dependencies.ai_provider import AiProviderDependency
from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.schemas.ai_analysis import ResumeTailorAnalysisResponse, ResumeTailorRequest
from app.services.ai_analysis_service import AiAnalysisService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/applications/{application_id}/ai",
    tags=["ai"],
)
analysis_service = AiAnalysisService()


@router.get("/resume-tailor", response_model=ResumeTailorAnalysisResponse)
def get_resume_tailor_analysis(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ResumeTailorAnalysisResponse:
    """Fetch the requesting user's saved analysis after current workspace membership
    resolves.
    """
    return analysis_service.get_resume_tailor_analysis(
        session, workspace_id, application_id, current_user
    )


@router.post("/resume-tailor", response_model=ResumeTailorAnalysisResponse)
def generate_resume_tailor_analysis(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    provider: AiProviderDependency,
    payload: Annotated[ResumeTailorRequest | None, Body()] = None,
) -> ResumeTailorAnalysisResponse:
    """Generate personal analysis using an injected provider and server-controlled
    application scope. The optional body supplies a job description for an
    application that has none saved.
    """
    return analysis_service.generate_resume_tailor_analysis(
        session,
        workspace_id,
        application_id,
        current_user,
        provider,
        payload.job_description if payload is not None else None,
    )

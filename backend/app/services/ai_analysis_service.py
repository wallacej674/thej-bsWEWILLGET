"""Generate or retrieve per-user resume analysis for a visible application. Validate
resume/job-description readiness, reserve durable quota before provider work, validate
output, and save provider/model provenance. When the application has no saved job
description, the requester may supply one; it is kept with their analysis only."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import utc_now
from app.models.ai_analysis import ApplicationAiAnalysis
from app.models.application import JobApplication
from app.models.user import User
from app.repositories.ai_analysis_repository import AiAnalysisRepository
from app.repositories.application_repository import ApplicationRepository
from app.repositories.resume_repository import ResumeRepository
from app.schemas.ai_analysis import ResumeTailorAnalysisResponse
from app.services.account_data import lock_active_user
from app.services.ai_provider import AiProvider
from app.services.resume_tailor import (
    PROMPT_VERSION,
    ResumeTailorPrompt,
    run_resume_tailor,
)

# Re-exported: callers and tests import these from here.
__all__ = ["PROMPT_VERSION", "AiAnalysisService", "ResumeTailorPrompt"]


class AiAnalysisService:
    """Own readiness, private result identity, quotas, and provider-result persistence."""

    def __init__(
        self,
        *,
        application_repository: ApplicationRepository | None = None,
        resume_repository: ResumeRepository | None = None,
        analysis_repository: AiAnalysisRepository | None = None,
    ) -> None:
        """Accept replaceable query objects so tests can control application, resume, and
        saved-analysis lookups.
        """
        self._applications = application_repository or ApplicationRepository()
        self._resumes = resume_repository or ResumeRepository()
        self._analyses = analysis_repository or AiAnalysisRepository()

    def get_resume_tailor_analysis(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> ResumeTailorAnalysisResponse:
        """Read this user's saved analysis after confirming application visibility."""
        application = self._require_active_application(
            session, workspace_id, application_id
        )
        analysis = self._analyses.get_resume_tailor_analysis(
            session, application.id, current_user.id, PROMPT_VERSION
        )
        if analysis is None:
            raise AppError(
                404,
                "ai_analysis_not_found",
                "No AI resume analysis has been generated for this application.",
            )
        return ResumeTailorAnalysisResponse.from_analysis(analysis)

    def generate_resume_tailor_analysis(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
        provider: AiProvider,
        supplied_job_description: str | None = None,
    ) -> ResumeTailorAnalysisResponse:
        """Reserve durable quota, validate provider output, and save this user's analysis.

        The application's saved description always wins. Without one, use the
        description supplied now, else the one supplied for an earlier run.
        """
        application = self._require_active_application(
            session, workspace_id, application_id
        )
        supplied: str | None = None
        if application.job_description and application.job_description.strip():
            job_description = application.job_description
        else:
            previous = self._analyses.get_resume_tailor_analysis(
                session, application.id, current_user.id, PROMPT_VERSION
            )
            supplied = supplied_job_description or (
                previous.job_description if previous is not None else None
            )
            if not supplied:
                raise AppError(
                    400,
                    "job_description_required",
                    "Add a job description before tailoring a resume.",
                )
            job_description = supplied
        result = run_resume_tailor(
            session,
            current_user,
            workspace_id,
            provider,
            company_name=application.company_name,
            job_title=application.job_title,
            job_description=job_description,
            resumes=self._resumes,
        )

        lock_active_user(session, current_user.id)
        analysis = self._analyses.get_resume_tailor_analysis(
            session, application.id, current_user.id, PROMPT_VERSION
        )
        result_data = result.model_dump(mode="json")
        if analysis is None:
            analysis = ApplicationAiAnalysis(
                workspace_id=workspace_id,
                application_id=application.id,
                user_id=current_user.id,
                prompt_version=PROMPT_VERSION,
                provider_name=provider.name,
                model_name=provider.model,
                result=result_data,
                job_description=supplied,
            )
            session.add(analysis)
        else:
            analysis.provider_name = provider.name
            analysis.model_name = provider.model
            analysis.result = result_data
            analysis.job_description = supplied
            analysis.updated_at = utc_now()
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409,
                "ai_analysis_conflict",
                "The analysis could not be saved. Please try again.",
            ) from error
        session.refresh(analysis)
        return ResumeTailorAnalysisResponse.from_analysis(analysis)

    def _require_active_application(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
    ) -> JobApplication:
        # Any active member of the workspace may run resume tailoring against a
        # visible application. The analysis is keyed per (application, user), so
        # it is the requesting member's own artifact and never mutates the
        # application or another member's analysis.
        """Require a visible active job; analysis ownership follows the requester, not
        its author.
        """
        application = self._applications.get_in_workspace(
            session, workspace_id, application_id
        )
        if application is None or application.deleted_at is not None:
            raise AppError(404, "application_not_found", "Application was not found.")
        return application

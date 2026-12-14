"""Validate the structured resume-tailoring result and convert persisted analyses to API
responses. Provider output must pass this schema before it is saved. A request may carry
a job description for applications that have none saved."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.ai_analysis import ApplicationAiAnalysis


class ResumeTailorResult(BaseModel):
    """Validate bounded structured suggestions before persisting external provider
    output.
    """

    match_score: int = Field(ge=0, le=100)
    matched_keywords: list[str] = Field(default_factory=list, max_length=30)
    missing_keywords: list[str] = Field(default_factory=list, max_length=30)
    suggested_summary: str = Field(min_length=1, max_length=1600)
    suggested_bullets: list[str] = Field(min_length=1, max_length=10)
    interview_talking_points: list[str] = Field(default_factory=list, max_length=10)
    caution_notes: list[str] = Field(default_factory=list, max_length=10)
    ats_warnings: list[str] = Field(default_factory=list, max_length=10)

    @field_validator(
        "matched_keywords",
        "missing_keywords",
        "suggested_bullets",
        "interview_talking_points",
        "caution_notes",
        "ats_warnings",
    )
    @classmethod
    def trim_items(cls, values: list[str]) -> list[str]:
        """Discard surrounding whitespace and empty suggestions without accepting
        unbounded lists.
        """
        return [value.strip() for value in values if value.strip()]


class ResumeTailorRequest(BaseModel):
    """Optionally supply the job description when the application has none saved.

    It is used only for the requester's own analysis; the application is unchanged.
    """

    job_description: str | None = Field(default=None, max_length=20_000)

    @field_validator("job_description")
    @classmethod
    def trim_description(cls, value: str | None) -> str | None:
        """Treat a blank description as missing."""
        if value is None:
            return None
        return value.strip() or None


class ResumeTailorAnalysisResponse(BaseModel):
    """Return validated suggestions with the saved provider, model, and prompt version."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    prompt_version: str
    provider_name: str
    model_name: str
    result: ResumeTailorResult
    # The description the requester supplied, when the application had none saved.
    job_description: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_analysis(
        cls, analysis: ApplicationAiAnalysis
    ) -> "ResumeTailorAnalysisResponse":
        """Revalidate saved JSON so corrupt/legacy data does not silently bypass the
        result contract.
        """
        return cls(
            id=analysis.id,
            application_id=analysis.application_id,
            prompt_version=analysis.prompt_version,
            provider_name=analysis.provider_name,
            model_name=analysis.model_name,
            result=ResumeTailorResult.model_validate(analysis.result),
            job_description=analysis.job_description,
            created_at=analysis.created_at,
            updated_at=analysis.updated_at,
        )

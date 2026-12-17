"""Choose the resume-tailoring provider and the posting reader from server
configuration. Route dependency injection makes fakes replaceable in tests without
changing the services."""

from typing import Annotated

from fastapi import Depends

from app.core.settings import get_settings
from app.services.ai_provider import (
    AiProvider,
    OpenAiResumeTailorProvider,
    UnconfiguredAiProvider,
)
from app.services.job_posting_extraction_provider import JobPostingExtractionProvider


def get_ai_provider() -> AiProvider:
    """Choose a configured adapter or an explicit unavailable provider; tests can
    override this dependency.
    """
    settings = get_settings()
    if settings.openai_api_key:
        return OpenAiResumeTailorProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_resume_tailor_model,
            max_input_tokens=settings.openai_resume_tailor_max_input_tokens,
            max_output_tokens=settings.openai_resume_tailor_max_output_tokens,
            timeout_seconds=settings.openai_resume_tailor_timeout_seconds,
        )
    return UnconfiguredAiProvider()


AiProviderDependency = Annotated[AiProvider, Depends(get_ai_provider)]


def get_posting_reader() -> JobPostingExtractionProvider | None:
    """None means the configured OpenAI reader, built per reading; tests override this
    with a fake.
    """
    return None


PostingReaderDependency = Annotated[
    JobPostingExtractionProvider | None, Depends(get_posting_reader)
]

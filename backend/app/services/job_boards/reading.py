"""Turn a downloaded posting into the document autofill's AI reads, and the AI's
checked reading back into the highlights Applications saves. The same prompt, schema and
evidence checks as autofill apply, so a Jobs posting and an added application show the
same skills and qualifications. The salary is read by rules first (salary.py), with the
AI's reading as the fallback."""

from decimal import Decimal
from hashlib import sha256
from typing import Any

from app.core.enums import SalaryPeriod
from app.models.job_posting import JobPosting
from app.models.job_posting_insight import JobPostingInsight
from app.schemas.application import (
    HighlightQualification,
    HighlightSkill,
    JobPostingAutofillResponse,
    PostingHighlights,
)
from app.schemas.job_posting_extraction import JobPostingDetails
from app.schemas.posting import PostingInsight
from app.services.job_boards.salary import salary_from_text
from app.services.job_posting_document import PostingDocument, PostingSection
from app.services.job_posting_extraction_provider import (
    PROMPT_VERSION as EXTRACTION_PROMPT_VERSION,
)
from app.services.job_posting_extraction_provider import SCHEMA_VERSION

# A reading made with another prompt or schema is read again.
READING_VERSION = f"{EXTRACTION_PROMPT_VERSION}/schema-{SCHEMA_VERSION}"

_BULLET = "• "


def posting_document(posting: JobPosting) -> PostingDocument:
    """Sections the AI can cite: company, title, place, team, then each line of the
    description (list items marked as such), without repeats."""
    sections: list[PostingSection] = []
    seen: set[str] = set()

    def add(kind: str, value: str) -> None:
        text = " ".join(value.split())
        if text and text not in seen:
            seen.add(text)
            sections.append(PostingSection(f"s{len(sections) + 1}", kind, text))

    add("employer_identity", posting.company_name)
    add("h1", posting.title)
    add("text", f"Location: {posting.location}")
    if posting.department:
        add("text", f"Department: {posting.department}")
    for line in posting.description.splitlines():
        line = line.strip()
        if line.startswith(_BULLET):
            add("li", line.removeprefix(_BULLET))
        else:
            add("p", line)
    document = PostingDocument(posting.url, tuple(sections), "")
    content_hash = sha256(document.model_input().encode()).hexdigest()
    return PostingDocument(posting.url, tuple(sections), content_hash)


def is_current(insight: JobPostingInsight | None, posting: JobPosting) -> bool:
    """True when the saved reading came from this exact posting text and prompt."""
    return (
        insight is not None
        and insight.prompt_version == READING_VERSION
        and insight.description_sha256 == posting_document(posting).content_hash
    )


def highlights_from_details(details: JobPostingDetails) -> dict[str, Any] | None:
    """The saved highlight shape, as the add form saves it: no evidence quotes, and
    null when the posting named nothing."""
    highlights = PostingHighlights(
        skills=[
            HighlightSkill(name=skill.name.strip()[:80], requirement=skill.requirement)
            for skill in details.skills
            if skill.name.strip()
        ][:40],
        qualifications=[
            HighlightQualification(
                text=item.text.strip()[:1500],
                requirement=item.requirement,
                category=item.category,
            )
            for item in details.qualifications
            if item.text.strip()
        ][:50],
        responsibilities=[
            text.strip()[:1500] for text in details.responsibilities if text.strip()
        ][:40],
    )
    return None if highlights.is_empty() else highlights.model_dump()


SalaryFields = tuple[Decimal | None, Decimal | None, str | None, SalaryPeriod | None]


def stated_salary(response: JobPostingAutofillResponse) -> SalaryFields:
    """The salary the reading found: the single checked band, or, when the posting
    lists several bands (say one per city), the span across them if they share a
    currency and period. Nothing when no band is complete."""
    fields = response.fields
    if (fields.salary_min or fields.salary_max) and fields.salary_currency:
        return (
            fields.salary_min,
            fields.salary_max,
            fields.salary_currency,
            fields.salary_period,
        )
    options = response.salary_options
    if options and len({(o.salary_currency, o.salary_period) for o in options}) == 1:
        return (
            min(o.salary_min for o in options),
            max(o.salary_max for o in options),
            options[0].salary_currency,
            options[0].salary_period,
        )
    return None, None, None, None


def reading_salary(
    description: str, response: JobPostingAutofillResponse
) -> SalaryFields:
    """The posting's salary: the rules' range when it states its period; otherwise the
    AI's, which may have found a period or a range the rules missed; otherwise the
    rules' range without a period."""
    rule = salary_from_text(description)
    if rule is not None and rule.period is not None:
        return rule.salary_min, rule.salary_max, rule.currency, rule.period
    from_ai = stated_salary(response)
    if from_ai[0] is not None or from_ai[1] is not None:
        return from_ai
    if rule is not None:
        return rule.salary_min, rule.salary_max, rule.currency, None
    return None, None, None, None


def insight_response(insight: JobPostingInsight) -> PostingInsight:
    """The API shape of a saved reading."""
    return PostingInsight(
        highlights=(
            PostingHighlights.model_validate(insight.highlights)
            if insight.highlights
            else None
        ),
        salary_min=insight.salary_min,
        salary_max=insight.salary_max,
        salary_currency=insight.salary_currency,
        salary_period=(
            SalaryPeriod(insight.salary_period) if insight.salary_period else None
        ),
    )

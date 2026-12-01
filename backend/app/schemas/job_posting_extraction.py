"""Define strict evidence-linked job extraction facts and reviewed details, including
separate salary bands and required/preferred qualifications. These contracts support
the model-based extraction pipeline."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import SalaryPeriod


class ExtractionModel(BaseModel):
    """Forbid extra model-generated properties so extraction stays within its explicit
    contract.
    """

    model_config = ConfigDict(extra="forbid")


class PostingEvidence(ExtractionModel):
    """Name a short source excerpt and the original document section containing it."""

    id: str = Field(min_length=1, max_length=40)
    section_id: str = Field(min_length=1, max_length=40)
    quote: str = Field(min_length=1, max_length=1500)


class PostingFact(ExtractionModel):
    """Separate a proposed normalized value from its certainty and evidence references."""

    value: str | None = Field(max_length=3000)
    status: Literal["explicit", "inferred", "missing", "conflicting"]
    evidence_ids: list[str] = Field(max_length=8)


class PostingLocation(ExtractionModel):
    """Separate workplaces, remote eligibility, and pay-disclosure regions.

    entity_type distinguishes geographic names from arrangement labels such as remote;
    the validator keeps those labels out of the application location field."""

    fact: PostingFact
    kind: Literal["workplace", "remote_eligibility", "compensation"]
    entity_type: Literal["geographic", "arrangement"] = "geographic"


class PostingCompensation(ExtractionModel):
    """Keep one band's amounts, currency, period, type, and geographic scope together."""

    label: str = Field(min_length=1, max_length=200)
    minimum: PostingFact
    maximum: PostingFact
    currency: PostingFact
    period: PostingFact
    compensation_type: Literal[
        "base", "bonus", "commission", "equity", "total", "estimated", "unspecified"
    ]
    locations: list[PostingFact] = Field(max_length=20)


class PostingQualification(ExtractionModel):
    """Preserve required/preferred wording independently of skill/experience category."""

    fact: PostingFact
    requirement: Literal["required", "preferred", "unspecified"]
    category: Literal["skill", "experience", "education", "certification", "other"]


class PostingSkill(ExtractionModel):
    """Name one concrete skill, copied as written, with the requirement strength of the
    qualification that mentions it."""

    fact: PostingFact
    requirement: Literal["required", "preferred", "unspecified"]


class JobPostingExtraction(ExtractionModel):
    """Receive untrusted structured model output before source-evidence validation.

    Identifying the requested job and proving individual facts are separate checks.
    description_sections references original section IDs, not rewritten model prose.
    """

    is_job_posting: bool
    requested_posting_identified: bool
    company_name: PostingFact
    job_title: PostingFact
    department: PostingFact
    employment_type: PostingFact
    work_arrangement: PostingFact
    locations: list[PostingLocation] = Field(max_length=40)
    compensation_ranges: list[PostingCompensation] = Field(max_length=15)
    responsibilities: list[PostingFact] = Field(max_length=40)
    qualifications: list[PostingQualification] = Field(max_length=50)
    skills: list[PostingSkill] = Field(default_factory=list, max_length=40)
    description_sections: list[str] = Field(max_length=250)
    evidence: list[PostingEvidence] = Field(max_length=150)


class ReviewedCompensation(ExtractionModel):
    """Retain verified band evidence even when currency/period is incomplete for form
    saving.
    """

    label: str
    salary_min: str | None
    salary_max: str | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None
    compensation_type: str
    locations: list[str]
    evidence: list[str]


class ReviewedQualification(ExtractionModel):
    """Expose a reviewed qualification with requirement strength and supporting wording."""

    text: str
    requirement: Literal["required", "preferred", "unspecified"]
    category: Literal["skill", "experience", "education", "certification", "other"]
    evidence: list[str]


class ReviewedSkill(ExtractionModel):
    """Expose a verified skill name, the strongest requirement it was listed under, and
    the wording that mentions it."""

    name: str
    requirement: Literal["required", "preferred", "unspecified"]
    evidence: list[str]


class JobPostingDetails(ExtractionModel):
    """Present review-only detail that cannot fit in the flat application fields."""

    extraction_method: Literal["llm"] = "llm"
    department: str | None = None
    locations: list[str]
    remote_eligibility: list[str]
    compensation_ranges: list[ReviewedCompensation]
    qualifications: list[ReviewedQualification]
    skills: list[ReviewedSkill] = Field(default_factory=list)
    responsibilities: list[str]
    review_items: list[str]

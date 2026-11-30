"""Validate model extraction against original document sections before proposing form
fields. Reject unverifiable or inferred facts, keep distinct compensation/location
evidence separate, and return review details without saving an application."""

import re
from decimal import Decimal, InvalidOperation
from typing import cast

from app.core.enums import EmploymentType, SalaryPeriod, WorkArrangement
from app.schemas.application import (
    JobPostingAutofillFields,
    JobPostingAutofillResponse,
    JobPostingSalaryOption,
    JobPostingSource,
)
from app.schemas.job_posting_extraction import (
    JobPostingDetails,
    JobPostingExtraction,
    PostingFact,
    ReviewedCompensation,
    ReviewedQualification,
)
from app.services.job_posting_document import PostingDocument


def normalize_evidence(text: str) -> str:
    """Ignore casing/whitespace differences when matching a quote to its original
    section.
    """
    return " ".join(text.split()).casefold()


def validate_posting_extraction(
    document: PostingDocument, extraction: JobPostingExtraction, source: str
) -> JobPostingAutofillResponse:
    """Turn untrusted model facts into bounded review proposals only after evidence
    checks.

    Model schema validity does not establish factual support. Verify section quotes,
    explicit facts, amounts, classifications, and band relationships before allowing
    form fields.
    """
    warnings: list[str] = []
    sections = {section.id: section.text for section in document.sections}
    evidence: dict[str, str] = {}
    duplicate_ids = {
        item.id
        for item in extraction.evidence
        if sum(other.id == item.id for other in extraction.evidence) > 1
    }
    for item in extraction.evidence:
        original = sections.get(item.section_id)
        if (
            item.id not in duplicate_ids
            and original
            and normalize_evidence(item.quote) in normalize_evidence(original)
        ):
            evidence[item.id] = item.quote
        else:
            warnings.append(
                "Some analysis evidence could not be verified and was skipped."
            )

    def quotes(fact: PostingFact) -> list[str]:
        """Return only already-verified source quotes referenced by this fact."""
        return [evidence[key] for key in fact.evidence_ids if key in evidence]

    def text(fact: PostingFact) -> str | None:
        """Accept explicit, evidence-backed plain text and leave inferred/conflicting
        facts for review.
        """
        if not fact.value or fact.status == "missing":
            return None
        if fact.status != "explicit":
            warnings.append("Some inferred or conflicting details need manual review.")
            return None
        if not fact.evidence_ids or any(
            key not in evidence for key in fact.evidence_ids
        ):
            warnings.append(
                "Some details lacked verifiable source evidence and were skipped."
            )
            return None
        value = " ".join(fact.value.split())
        if "<" in value or ">" in value:
            warnings.append("Some invalid detail text was skipped.")
            return None
        return value or None

    def scalar(fact: PostingFact) -> str | None:
        """Apply the form's short-field ceiling without truncating a fact into a
        misleading value.
        """
        value = text(fact)
        if value and len(value) > 200:
            warnings.append(
                "Some details exceed the form's field limits and need manual entry."
            )
            return None
        return value

    if not extraction.is_job_posting or not extraction.requested_posting_identified:
        return JobPostingAutofillResponse(
            fields=JobPostingAutofillFields(),
            source="none",
            warnings=[
                "We could not identify one matching job posting. Use a direct employer posting URL or fill the form manually."
            ],
        )
    fields = JobPostingAutofillFields(
        company_name=scalar(extraction.company_name),
        job_title=scalar(extraction.job_title),
    )
    for key, fact in (
        ("company_name", extraction.company_name),
        ("job_title", extraction.job_title),
    ):
        value = getattr(fields, key)
        if key == "company_name" and fact.value and fact.status == "explicit":
            anchors = {
                section.text
                for section in document.sections
                if section.kind == "employer_identity"
            }
            candidate = " ".join(fact.value.split())
            if (
                len(anchors) == 1
                and len(candidate) <= 200
                and "<" not in candidate
                and ">" not in candidate
                and normalize_evidence(candidate)
                in normalize_evidence(next(iter(anchors)))
            ):
                fields.company_name = candidate
                continue
        if value and not any(
            normalize_evidence(value) in normalize_evidence(quote)
            for quote in quotes(fact)
        ):
            setattr(fields, key, None)
            warnings.append(
                "Some identity details were not supported by the quoted source and were skipped."
            )
    if not fields.job_title:
        return JobPostingAutofillResponse(
            fields=JobPostingAutofillFields(),
            source="none",
            warnings=[
                "The requested job title could not be verified. Use a direct employer posting URL or fill the form manually."
            ],
        )
    for name, fact, enum in (
        ("employment_type", extraction.employment_type, EmploymentType),
        ("work_arrangement", extraction.work_arrangement, WorkArrangement),
    ):
        value = text(fact)
        if value:
            try:
                setattr(fields, name, enum(value))
            except ValueError:
                warnings.append(f"The {name.replace('_', ' ')} needs manual review.")

    locations: dict[str, list[str]] = {"workplace": [], "remote_eligibility": []}
    for location in extraction.locations:
        # Salary disclosures may name a region that is not a workplace for the
        # requested posting. Those regions remain attached to compensation bands.
        if location.kind == "compensation" or location.entity_type == "arrangement":
            continue
        value = scalar(location.fact)
        if value and value not in locations[location.kind]:
            locations[location.kind].append(value)
    choices = (
        (
            locations["remote_eligibility"]
            if fields.work_arrangement == WorkArrangement.REMOTE
            else []
        )
        or locations["workplace"]
        or locations["remote_eligibility"]
    )
    kept: list[str] = []
    for value in choices:
        if len("; ".join([*kept, value])) <= 200:
            kept.append(value)
        else:
            warnings.append(
                "All locations are shown in posting details; the location field has a 200-character limit."
            )
    fields.location = "; ".join(kept) or None

    def amount(fact: PostingFact) -> str | None:
        """Require finite storage-safe decimals and numeric support in the cited
        compensation wording.
        """
        value = text(fact)
        if not value:
            return None
        try:
            number = Decimal(value)
            if (
                not number.is_finite()
                or not 0 <= number < Decimal("10000000000")
                or number != number.quantize(Decimal("0.01"))
            ):
                raise ValueError()
        except (InvalidOperation, ValueError):
            warnings.append("An invalid compensation amount was skipped.")
            return None
        # Verify numbers against the quoted evidence, including k and API cents.
        supported = False
        for quote in quotes(fact):
            for match in re.finditer(
                r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*([kK])?", quote
            ):
                raw = Decimal(match[1].replace(",", ""))
                if (
                    raw * (1000 if match[2] else 1) == number
                    or "cents" in quote.lower()
                    and raw / 100 == number
                ):
                    supported = True
        if not supported:
            warnings.append("An unsupported compensation amount was skipped.")
            return None
        return format(number, "f")

    bands: list[ReviewedCompensation] = []
    for band in extraction.compensation_ranges:
        minimum, maximum = amount(band.minimum), amount(band.maximum)
        if minimum is None and maximum is None:
            continue
        if (
            minimum is not None
            and maximum is not None
            and Decimal(minimum) > Decimal(maximum)
        ):
            warnings.append("A reversed compensation range was skipped.")
            continue
        currency = text(band.currency)
        if currency and not re.fullmatch(r"[A-Z]{3}", currency):
            currency = None
        currency_quote = " ".join(quotes(band.currency)).upper()
        if (
            currency
            and currency not in currency_quote
            and not (
                currency == "USD"
                and "$" in currency_quote
                and (
                    "USA" in currency_quote
                    or "U.S." in currency_quote
                    or "US DOLLAR" in currency_quote
                )
                or currency == "EUR"
                and "€" in currency_quote
                or currency == "GBP"
                and "£" in currency_quote
            )
        ):
            currency = None
            warnings.append("A salary currency without explicit evidence was skipped.")
        period = text(band.period)
        if period not in {"hourly", "monthly", "yearly"}:
            period = None
        period_words = set(re.findall(r"\w+", " ".join(quotes(band.period)).casefold()))
        units = {
            "hourly": {"hour", "hours", "hourly", "hr", "hrs"},
            "monthly": {"month", "months", "monthly", "mo", "mos"},
            "yearly": {
                "year",
                "years",
                "yearly",
                "yr",
                "yrs",
                "annual",
                "annually",
                "annualized",
                "annualised",
                "annum",
            },
        }
        if period and not period_words.intersection(units[period]):
            period = None
            warnings.append("A salary period without explicit evidence was skipped.")
        bands.append(
            ReviewedCompensation(
                label=band.label,
                salary_min=minimum,
                salary_max=maximum,
                salary_currency=currency,
                salary_period=cast(SalaryPeriod | None, period),
                compensation_type=band.compensation_type,
                locations=list(
                    dict.fromkeys(
                        value for fact in band.locations if (value := scalar(fact))
                    )
                ),
                evidence=list(
                    dict.fromkeys(
                        quote
                        for fact in (
                            band.minimum,
                            band.maximum,
                            band.currency,
                            band.period,
                        )
                        for quote in quotes(fact)
                    )
                ),
            )
        )
    # Boards repeat a band in both the header and description. Normalize numeric
    # precision before comparing; never merge different regions, currencies, or
    # explicit pay periods. Compatible missing metadata can use verified details
    # from the identical repeated band.
    distinct: list[ReviewedCompensation] = []
    for reviewed_band in bands:
        matching = next(
            (
                other
                for other in distinct
                if (Decimal(other.salary_min) if other.salary_min is not None else None)
                == (
                    Decimal(reviewed_band.salary_min)
                    if reviewed_band.salary_min is not None
                    else None
                )
                and (
                    Decimal(other.salary_max) if other.salary_max is not None else None
                )
                == (
                    Decimal(reviewed_band.salary_max)
                    if reviewed_band.salary_max is not None
                    else None
                )
                and other.compensation_type == reviewed_band.compensation_type
                and {normalize_evidence(place) for place in other.locations}
                == {normalize_evidence(place) for place in reviewed_band.locations}
                and (
                    not other.salary_currency
                    or not reviewed_band.salary_currency
                    or other.salary_currency == reviewed_band.salary_currency
                )
                and (
                    not other.salary_period
                    or not reviewed_band.salary_period
                    or other.salary_period == reviewed_band.salary_period
                )
            ),
            None,
        )
        if matching is None:
            distinct.append(reviewed_band)
        else:
            matching.salary_currency = (
                matching.salary_currency or reviewed_band.salary_currency
            )
            matching.salary_period = (
                matching.salary_period or reviewed_band.salary_period
            )
            matching.evidence = list(
                dict.fromkeys([*matching.evidence, *reviewed_band.evidence])
            )
    bands = distinct
    base_bands = [band for band in bands if band.compensation_type == "base"]
    salary_options = [
        JobPostingSalaryOption(
            label=band.label,
            salary_min=Decimal(band.salary_min),
            salary_max=Decimal(band.salary_max),
            salary_currency=band.salary_currency,
            salary_period=band.salary_period,
        )
        for band in base_bands
        if band.salary_min is not None
        and band.salary_max is not None
        and band.salary_currency
        and band.salary_period
    ]
    if len(base_bands) == 1:
        selected_band = base_bands[0]
        fields.salary_min = (
            Decimal(selected_band.salary_min)
            if selected_band.salary_min is not None
            else None
        )
        fields.salary_max = (
            Decimal(selected_band.salary_max)
            if selected_band.salary_max is not None
            else None
        )
        fields.salary_currency = selected_band.salary_currency
        fields.salary_period = selected_band.salary_period
    elif len(base_bands) > 1:
        warnings.append(
            "This posting lists multiple base salary ranges. Choose the range that matches your location."
        )
    if any(band.salary_period is None for band in base_bands):
        warnings.append(
            "The salary amounts were found, but the pay period is not explicitly stated. Confirm a period before saving."
        )
    if any(band.salary_currency is None for band in base_bands):
        warnings.append("Confirm the salary currency before saving.")

    selected = set(extraction.description_sections)
    posting_metadata_count = sum(
        section.kind == "job_posting_metadata" for section in document.sections
    )
    heading_count = len(
        {section.text for section in document.sections if section.kind == "h1"}
    )
    single_document_posting = posting_metadata_count <= 1 and (
        heading_count == 1 or posting_metadata_count == 1
    )

    def supported_bullet(fact: PostingFact) -> tuple[str | None, list[str]]:
        value = text(fact)
        if not value:
            return None, []
        for quote in quotes(fact):
            if normalize_evidence(value) in normalize_evidence(quote):
                for section in document.sections:
                    if normalize_evidence(quote) in normalize_evidence(section.text):
                        selected.add(section.id)
                return value, [quote]
        # Models sometimes attach a neighboring bullet's ID. An exact match in
        # the selected description can repair that reference without guessing.
        for section in document.sections:
            if (
                section.id in selected or single_document_posting
            ) and normalize_evidence(value) in normalize_evidence(section.text):
                selected.add(section.id)
                return value, [section.text]
        warnings.append(
            "Some qualification or responsibility wording could not be verified and was skipped."
        )
        return None, []

    qualifications: list[ReviewedQualification] = []
    for qualification in extraction.qualifications:
        value, supporting_quotes = supported_bullet(qualification.fact)
        if value:
            qualifications.append(
                ReviewedQualification(
                    text=value,
                    requirement=qualification.requirement,
                    category=qualification.category,
                    evidence=supporting_quotes,
                )
            )
    responsibilities = list(
        dict.fromkeys(
            value
            for fact in extraction.responsibilities
            if (value := supported_bullet(fact)[0])
        )
    )
    description = "\n\n".join(
        section.text
        for section in document.sections
        if section.id in selected and section.kind != "job_posting_metadata"
    )
    if len(description) > 20000:
        warnings.append(
            "The description exceeds the form limit; some sections need manual review."
        )
    fields.job_description = description[:20000] or None
    # Preserve reviewed qualifications in the saved description even if the model
    # did not select their source section. Structured lists are review-only in v1.
    for reviewed_qualification in qualifications:
        if reviewed_qualification.text not in (fields.job_description or ""):
            addition = f"\n\n{reviewed_qualification.requirement.capitalize()} qualification: {reviewed_qualification.text}"
            if len((fields.job_description or "") + addition) <= 20000:
                fields.job_description = (fields.job_description or "") + addition
    for name in ("company_name", "location", "employment_type"):
        if not getattr(fields, name):
            warnings.append(f"The {name.replace('_', ' ')} needs manual entry.")
    department = scalar(extraction.department)
    warnings = list(dict.fromkeys(warnings))
    details = JobPostingDetails(
        department=department,
        locations=locations["workplace"],
        remote_eligibility=locations["remote_eligibility"],
        compensation_ranges=bands,
        qualifications=qualifications,
        responsibilities=responsibilities,
        review_items=warnings,
    )
    return JobPostingAutofillResponse(
        fields=fields,
        source=cast(JobPostingSource, source),
        warnings=warnings,
        field_sources={key: "llm" for key in fields.model_dump(exclude_none=True)},
        salary_options=salary_options,
        posting_details=details,
    )

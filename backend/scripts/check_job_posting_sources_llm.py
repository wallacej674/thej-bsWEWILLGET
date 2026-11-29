"""Explicit live LLM checks across job boards. Never creates applications.

Run from backend with --output PATH; --case NAME limits calls to selected samples.
--replay validates saved model output offline without fetching or billing.
"""

import argparse
import asyncio
import json
from decimal import Decimal
from pathlib import Path
from time import monotonic

from app.core.errors import AppError
from app.core.settings import get_settings
from app.schemas.job_posting_extraction import JobPostingExtraction
from app.services.job_posting_autofill_service import (
    JobPostingAutofillService,
    SafeHttpJobPostingFetcher,
)
from app.services.job_posting_document import PostingDocument, PostingSection
from app.services.job_posting_extraction_provider import (
    PROMPT_VERSION,
    OpenAiJobPostingExtractionProvider,
    close_extraction_provider,
)
from app.services.job_posting_extraction_validation import validate_posting_extraction

CASES = {
    "linkedin_openai": "https://www.linkedin.com/jobs/view/full-stack-software-engineer-api-experience-at-openai-4432902781",
    "linkedin_careerscape": "https://www.linkedin.com/jobs/view/full-stack-software-engineer-at-careerscape-4459216829",
    "linkedin_workday": "https://ca.linkedin.com/jobs/view/software-development-engineer-ai-infrastructure-development-platform-at-workday-4480685678",
    "indeed_intuit": "https://www.indeed.com/viewjob?jk=50be08de64946281",
    "indeed_engineer": "https://www.indeed.com/viewjob?jk=ab5235b5ec0e74c5",
    "workday_salesforce": "https://salesforce.wd12.myworkdayjobs.com/External_Career_Site/job/Texas---Dallas/Software-Engineering-MTS_JR365253-1",
    "workday_fiserv": "https://fiserv.wd5.myworkdayjobs.com/EXT/job/Full-Stack-Software-Engineer_R-10406581",
    "workday_visa": "https://visa.wd5.myworkdayjobs.com/en-US/Visa/job/Software-Engineer--Android---iOS-_REF088446W",
}
CACHE = Path(".pytest_cache/llm_source_checks")

# Reviewed against the live posting content, not search-result snippets. The
# OpenAI salary has changed since indexing; the fetched posting says 266k.
EXPECTED = {
    "linkedin_openai": {
        "company_name": "OpenAI",
        "job_title": "Full Stack Software Engineer, API Experience",
        "salary_min": "266000",
        "salary_max": "385000",
        "salary_period": "yearly",
        "employment_type": "full_time",
    },
    "linkedin_careerscape": {
        "company_name": "Careerscape",
        "job_title": "Full Stack Software Engineer",
        "salary_min": "120000",
        "salary_max": "150000",
        "salary_period": "yearly",
        "work_arrangement": "remote",
        "location": "United States",
        "employment_type": "full_time",
    },
    "linkedin_workday": {
        "company_name": "Workday",
        "job_title": "Software Development Engineer - AI Infrastructure Development Platform",
        "employment_type": "full_time",
    },
    "workday_salesforce": {
        "job_title": "Software Engineering MTS",
        "work_arrangement": "hybrid",
        "employment_type": "full_time",
        "salary_min": None,
    },
    "workday_fiserv": {
        "company_name": "Fiserv Solutions LLC",
        "job_title": "Full Stack Software Engineer",
        "salary_min": "90000",
        "salary_max": "144000",
        "salary_period": None,
        "work_arrangement": "onsite",
        "employment_type": "full_time",
    },
}
QUALIFICATIONS = {
    "linkedin_openai": [
        "TypeScript",
        "React",
        "backend",
        "APIs",
        "SDKs",
        "reliability",
        "ML",
        "5+",
    ],
    "linkedin_careerscape": [
        "Bachelor",
        "5plus",
        "JavaScript",
        "RESTful",
        "SQL",
        "cloud",
        "Git",
        "financial",
    ],
    "linkedin_workday": ["3+", "Python", "Kubernetes", "RAG", "MLOps", "mentoring"],
    "workday_salesforce": [
        "3+",
        "Java",
        "force.com",
        "SOAP",
        "REST",
        "APEX",
        "VisualForce",
        "CI",
    ],
    "workday_fiserv": [
        "4+",
        "Java",
        "PostgreSQL",
        "Docker",
        "Fargate",
        "Angular",
        "Python",
        "Bachelor",
        "Spring",
        "monitoring",
    ],
}


def review(report):
    """Compare extracted results to reviewed source facts while keeping
    blocked/unavailable cases distinct.
    """
    if report["status"] != "extracted":
        report["review_result"] = report["status"]
        return
    name = report["sample"]
    expected = EXPECTED.get(name, {})
    fields = report["fields"]
    checks = {}
    for key, value in expected.items():
        actual = fields.get(key)
        checks[key] = (
            Decimal(actual) == Decimal(value)
            if key in {"salary_min", "salary_max"}
            and actual is not None
            and value is not None
            else actual == value
        )
    details = report.get("posting_details") or {}
    qualifications = " ".join(
        item["text"] for item in details.get("qualifications", [])
    ).casefold()
    checks["qualification_coverage"] = all(
        term.casefold() in qualifications for term in QUALIFICATIONS.get(name, [])
    )
    if name == "linkedin_openai":
        checks["new_york_location"] = "New York" in (fields.get("location") or "")
        checks["soft_background_not_mandatory"] = all(
            item["requirement"] != "required"
            for item in details.get("qualifications", [])
        )
    if name == "linkedin_workday":
        checks["canadian_job_location_preserved"] = "Vancouver" in (
            fields.get("location") or ""
        ) and "Boulder" not in (fields.get("location") or "")
        bands = details.get("compensation_ranges", [])
        checks["both_us_salary_bands_yearly"] = {
            (Decimal("130400"), Decimal("195600")),
            (Decimal("123900"), Decimal("222000")),
        } <= {
            (Decimal(b["salary_min"]), Decimal(b["salary_max"]))
            for b in bands
            if b.get("salary_min")
            and b.get("salary_max")
            and b.get("salary_currency") == "USD"
            and b.get("salary_period") == "yearly"
        }
    if name == "workday_salesforce":
        checks["dallas_location"] = "Dallas" in (fields.get("location") or "")
    if name == "workday_fiserv":
        checks["new_jersey_location"] = "Berkeley Heights" in (
            fields.get("location") or ""
        )
        scopes = " ".join(
            location
            for band in details.get("compensation_ranges", [])
            for location in band["locations"]
        ).casefold()
        checks["salary_scope_excludes_other_states"] = (
            "other states" not in scopes
            and "new jersey" in scopes
            and "new york" in scopes
        )
    report["expected_fields"] = expected
    report["checks"] = checks
    report["review_result"] = (
        "needs_fix"
        if not all(checks.values())
        else "partial"
        if any(
            "Confirm the salary currency" in warning
            for warning in report.get("warnings", [])
        )
        else "correct"
    )


class RecordingProvider:
    """Record prepared documents and provider output so validation can be replayed
    offline.
    """

    def __init__(self, name, provider):
        self.name = name
        self.provider = provider
        self.model = provider.model

    async def extract(self, document):
        """Save the source/evidence contract around one live model call."""
        (CACHE / f"{self.name}.document.json").write_text(
            document.model_input(), encoding="utf-8"
        )
        extraction = await self.provider.extract(document)
        (CACHE / f"{self.name}.extraction.json").write_text(
            extraction.model_dump_json(indent=2), encoding="utf-8"
        )
        return extraction


class ReplayProvider:
    """Load recorded output only when source sections still exactly match their recorded
    identity.
    """

    model = "recorded-model-output"

    def __init__(self, name):
        self.name = name

    async def extract(self, document):
        """Reject a changed document rather than applying old evidence IDs to new
        content.
        """
        original = json.loads(
            (CACHE / f"{self.name}.document.json").read_text(encoding="utf-8")
        )
        if json.loads(document.model_input()) != original:
            raise ValueError(
                "Prepared document changed; rerun the live extraction for new evidence IDs"
            )
        return JobPostingExtraction.model_validate_json(
            (CACHE / f"{self.name}.extraction.json").read_text(encoding="utf-8")
        )


async def check(name, url, settings, replay, cached_fetch=False):
    """Run one sample live or from recorded artifacts and report which stage blocked
    progress.
    """
    started = monotonic()
    base = None
    stage = "fetch"
    report = {
        "sample": name,
        "url": url,
        "method": "recorded replay"
        if replay
        else "new LLM call on previously protected fetch"
        if cached_fetch
        else "live protected fetch and LLM",
        "prompt_version": PROMPT_VERSION if not replay else "recorded",
        "model": settings.openai_job_posting_model if not replay else "recorded",
    }
    previous_path = CACHE / f"{name}.result.json"
    if cached_fetch and previous_path.exists():
        previous = json.loads(previous_path.read_text(encoding="utf-8"))
        if previous["status"] in {"blocked", "throttled", "unavailable"}:
            report["latest_fetch_failure"] = {
                key: previous.get(key) for key in ("status", "error_code", "message")
            }
        elif previous.get("latest_fetch_failure"):
            report["latest_fetch_failure"] = previous["latest_fetch_failure"]
    try:
        if replay:
            payload = (CACHE / f"{name}.html").read_text(encoding="utf-8")
            provider = ReplayProvider(name)
        else:
            if cached_fetch:
                payload = (CACHE / f"{name}.html").read_text(encoding="utf-8")
            else:
                payload = await SafeHttpJobPostingFetcher()(url)
                (CACHE / f"{name}.html").write_text(payload, encoding="utf-8")
            base = OpenAiJobPostingExtractionProvider(
                api_key=settings.openai_api_key or "",
                model=settings.openai_job_posting_model,
                timeout_seconds=settings.openai_job_posting_timeout_seconds,
                max_output_tokens=settings.openai_job_posting_max_output_tokens,
                max_input_tokens=settings.openai_job_posting_max_input_tokens,
            )
            provider = RecordingProvider(name, base)
        stage = "extract"
        if replay:
            recorded = json.loads(
                (CACHE / f"{name}.document.json").read_text(encoding="utf-8")
            )
            document = PostingDocument(
                recorded["requested_url"],
                tuple(PostingSection(**section) for section in recorded["sections"]),
                "recorded",
            )
            extraction = await provider.extract(document)
            result = validate_posting_extraction(
                document, extraction, name.split("_")[0]
            )
        else:
            result = await JobPostingAutofillService(lambda _: payload).autofill(
                url,
                settings=settings,
                workspace_key="explicit-source-check",
                provider=provider,
            )
        data = result.model_dump(mode="json", exclude_none=False)
        description = data["fields"].pop("job_description", None)
        report.update(
            {
                "status": "extracted" if result.posting_details else "not_identifiable",
                "seconds": round(monotonic() - started, 2),
                "usage": base.usage if base else None,
                "description_characters": len(description or ""),
                **data,
            }
        )
    except Exception as error:
        message = error.message if isinstance(error, AppError) else type(error).__name__
        status = (
            "blocked"
            if "blocked access" in message
            else "throttled"
            if "limiting requests" in message
            else "unavailable"
            if stage == "fetch"
            else "analysis_failed"
        )
        report.update(
            {
                "status": status,
                "stage": stage,
                "error_code": getattr(error, "code", type(error).__name__),
                "message": message,
            }
        )
    finally:
        if base:
            await close_extraction_provider(base)
    review(report)
    (CACHE / f"{name}.result.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ["posting_details", "field_sources"]
            }
        ),
        flush=True,
    )
    return report


async def main(args):
    """Run selected samples, consolidate cached reports, and flag incorrect reviewed
    results.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    settings = get_settings().model_copy(update={"job_posting_extraction_mode": "llm"})
    if args.model:
        settings = settings.model_copy(update={"openai_job_posting_model": args.model})
    selected = args.case or list(CASES)
    for name in selected:
        await check(name, CASES[name], settings, args.replay, args.cached_fetch)
    reports = [
        json.loads((CACHE / f"{name}.result.json").read_text(encoding="utf-8"))
        for name in CASES
        if (CACHE / f"{name}.result.json").exists()
    ]
    for report in reports:
        review(report)
    args.output.write_text(
        json.dumps(
            {
                "checked_on": "2026-11-29",
                "timezone": "America/Chicago",
                "model": settings.openai_job_posting_model,
                "prompt_version": PROMPT_VERSION,
                "note": "No applications created. Search indexing does not establish current availability. Blocked fetches never reach the model.",
                "totals": {
                    "unique_urls_attempted": len(reports),
                    "extraction_checks_passed": sum(
                        bool(report.get("checks")) and all(report["checks"].values())
                        for report in reports
                    ),
                    "blocked": sum(report["status"] == "blocked" for report in reports),
                    "throttled_on_recheck": sum(
                        report.get("latest_fetch_failure", {}).get("status")
                        == "throttled"
                        for report in reports
                    ),
                    "manual_confirmation_needed": sum(
                        report["review_result"] == "partial" for report in reports
                    ),
                },
                "reports": reports,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if any(
        report["review_result"] in {"needs_fix", "analysis_failed"}
        for report in reports
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", action="append", choices=list(CASES))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--replay", action="store_true")
    modes.add_argument(
        "--cached-fetch",
        action="store_true",
        help="New paid LLM call on a captured payload; does not retry the source website",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--model", help="Explicit model override for quality comparisons"
    )
    asyncio.run(main(parser.parse_args()))

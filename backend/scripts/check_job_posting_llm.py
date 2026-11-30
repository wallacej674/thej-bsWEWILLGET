"""Explicit live check: two public postings, two model calls, no application writes.

Run from backend: python -m scripts.check_job_posting_llm --output ../docs/autofill-llm-live-checks.json
"""

import argparse
import asyncio
import json
from decimal import Decimal
from pathlib import Path
from time import monotonic

from app.core.settings import get_settings
from app.services.job_posting_autofill_service import JobPostingAutofillService
from app.services.job_posting_extraction_provider import (
    OpenAiJobPostingExtractionProvider,
    close_extraction_provider,
)

CASES = {
    "scale_ai": "https://job-boards.greenhouse.io/scaleai/jobs/4713608005",
    "affirm": "https://job-boards.greenhouse.io/affirm/jobs/8017340003?gh_src=689c81d53us",
}


class RecordingProvider:
    """Save original source sections and raw structured output for later evidence review."""

    def __init__(self, name, provider):
        self.name = name
        self.provider = provider
        self.model = provider.model

    async def extract(self, document):
        """Capture both sides of a real provider call without creating an application
        record.
        """
        cache = Path(".pytest_cache/llm_live")
        cache.mkdir(parents=True, exist_ok=True)
        (cache / f"{self.name}.document.json").write_text(
            document.model_input(), encoding="utf-8"
        )
        extraction = await self.provider.extract(document)
        (cache / f"{self.name}.extraction.json").write_text(
            extraction.model_dump_json(indent=2), encoding="utf-8"
        )
        return extraction


async def main(output: Path) -> None:
    """Run the explicit live samples, write sanitized observations, and fail when
    reviewed checks fail.
    """
    settings = get_settings().model_copy(update={"job_posting_extraction_mode": "llm"})
    reports = []
    for name, url in CASES.items():
        started = monotonic()
        try:
            base_provider = OpenAiJobPostingExtractionProvider(
                api_key=settings.openai_api_key or "",
                model=settings.openai_job_posting_model,
                timeout_seconds=settings.openai_job_posting_timeout_seconds,
                max_output_tokens=settings.openai_job_posting_max_output_tokens,
                max_input_tokens=settings.openai_job_posting_max_input_tokens,
            )

            try:
                result = await JobPostingAutofillService().autofill(
                    url,
                    settings=settings,
                    workspace_key="explicit-live-check",
                    provider=RecordingProvider(name, base_provider),
                )
            finally:
                await close_extraction_provider(base_provider)
            data = result.model_dump(mode="json", exclude_none=False)
            description = data["fields"].pop("job_description", None)
            details = result.posting_details
            qualification_text = (
                " ".join(item.text for item in details.qualifications).casefold()
                if details
                else ""
            )
            checks = {
                "llm_result": details is not None,
                "qualifications_found": bool(details and details.qualifications),
            }
            bands = (
                {
                    (
                        Decimal(band.salary_min or "0"),
                        Decimal(band.salary_max or "0"),
                        band.salary_currency,
                        band.salary_period,
                    )
                    for band in details.compensation_ranges
                    if band.compensation_type == "base"
                }
                if details
                else set()
            )
            if name == "scale_ai":
                checks.update(
                    {
                        "qualification_coverage": all(
                            term.casefold() in qualification_text
                            for term in [
                                "7+ years",
                                "Javascript/Typescript",
                                "SQL",
                                "Kubernetes",
                                "AWS",
                                "LLMs",
                                "Track record",
                            ]
                        ),
                        "salary_amounts_and_currency": (
                            Decimal(252000),
                            Decimal(315000),
                            "USD",
                            None,
                        )
                        in bands,
                        "all_three_locations": all(
                            any(
                                city.lower() in location.lower()
                                for location in (details.locations if details else [])
                            )
                            for city in ["New York", "San Francisco", "Seattle"]
                        ),
                        "preferred_qualifications": bool(
                            details
                            and all(
                                item.requirement == "preferred"
                                for item in details.qualifications
                            )
                        ),
                        "salary_geography": bool(
                            details
                            and any(
                                any(
                                    "San Francisco" in location
                                    for location in band.locations
                                )
                                and any(
                                    "New York" in location
                                    for location in band.locations
                                )
                                and not any(
                                    "Seattle" in location for location in band.locations
                                )
                                for band in details.compensation_ranges
                            )
                        ),
                    }
                )
            else:
                checks.update(
                    {
                        "qualification_coverage": all(
                            term.casefold() in qualification_text
                            for term in [
                                "Javascript/Typescript",
                                "Python or Kotlin",
                                "code reviews",
                                "communication",
                                "Bachelor",
                                "ownership",
                                "multiple software components",
                            ]
                        ),
                        "both_salary_bands": {
                            (Decimal(130000), Decimal(180000), "USD", "yearly"),
                            (Decimal(115000), Decimal(165000), "USD", "yearly"),
                        }
                        <= bands,
                        "both_regional_scopes": bool(
                            details
                            and any(
                                Decimal(band.salary_min or "0") == Decimal(115000)
                                and any(
                                    "other" in location.lower()
                                    and "state" in location.lower()
                                    for location in band.locations
                                )
                                for band in details.compensation_ranges
                            )
                            and any(
                                Decimal(band.salary_min or "0") == Decimal(130000)
                                and band.locations
                                for band in details.compensation_ranges
                            )
                        ),
                        "remote_us": result.fields.work_arrangement == "remote"
                        and bool(
                            result.fields.location
                            and (
                                "US" in result.fields.location
                                or "United States" in result.fields.location
                            )
                        ),
                        "not_internship": result.fields.employment_type is None,
                    }
                )
            reports.append(
                {
                    "sample": name,
                    "usage": base_provider.usage,
                    "url": url,
                    "seconds": round(monotonic() - started, 2),
                    "checks": checks,
                    "description_characters": len(description or ""),
                    **data,
                }
            )
            print(
                json.dumps(
                    {
                        "sample": name,
                        "seconds": reports[-1]["seconds"],
                        "checks": checks,
                        "fields": data["fields"],
                        "posting_details": data["posting_details"],
                        "warnings": data["warnings"],
                    }
                ),
                flush=True,
            )
        except Exception as error:
            # Provider exceptions are sanitized by the module; never print request headers or credentials.
            from app.core.errors import AppError

            message = (
                error.message if isinstance(error, AppError) else type(error).__name__
            )
            reports.append({"sample": name, "url": url, "error": message})
            print(json.dumps(reports[-1]), flush=True)
    output.write_text(
        json.dumps(
            {
                "method": "Live protected fetch and configured LLM; no applications created",
                "model": settings.openai_job_posting_model,
                "reports": reports,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if any(
        "error" in report or not all(report["checks"].values()) for report in reports
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main(parser.parse_args().output))

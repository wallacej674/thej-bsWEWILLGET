"""Safely fetch a public job posting and propose form fields without saving an
application. URL/address validation, pinned DNS connections, redirect/body/deadline
limits, and evidence-sensitive extraction protect this untrusted-input boundary."""

from __future__ import annotations

import asyncio
import html as html_lib
import ipaddress
import json
import re
import socket
import zlib
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from time import monotonic
from typing import Any, Literal, TypedDict, cast
from urllib.parse import parse_qs, urlencode, urlparse

import extruct  # type: ignore[import-untyped]
import httpx
import trafilatura
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node
from starlette.concurrency import run_in_threadpool

from app.core.enums import EmploymentType, SalaryPeriod, WorkArrangement
from app.core.errors import AppError
from app.core.settings import Settings
from app.core.url_normalization import normalize_job_posting_url
from app.schemas.application import (
    JobPostingAutofillFields,
    JobPostingAutofillResponse,
    JobPostingSalaryOption,
)
from app.services.job_posting_document import prepare_posting_document
from app.services.job_posting_extraction_provider import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    JobPostingExtractionProvider,
    OpenAiJobPostingExtractionProvider,
    close_extraction_provider,
    extraction_input,
)
from app.services.job_posting_extraction_validation import validate_posting_extraction

MAX_FETCH_BYTES = 2_000_000
MAX_DESCRIPTION_CHARS = 20_000
FETCH_TIMEOUT_SECONDS = 12
MAX_REDIRECTS = 3
USER_AGENT = "ApplyHuddleJobAutofill/3.0"
BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain"}
NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")
NAT64_LOCAL_USE_PREFIX = ipaddress.IPv6Network("64:ff9b:1::/48")
ALLOWED_MEDIA_TYPES = {
    "text/html",
    "application/xhtml",
    "application/xhtml+xml",
    "text/plain",
}
CONTENT_ENCODING_WINDOWS = {"gzip": zlib.MAX_WBITS | 16, "deflate": zlib.MAX_WBITS}
COMPRESSED_CHUNK_BYTES = 4096
JOB_BOARD_SITE_NAMES = {
    "linkedin",
    "indeed",
    "ziprecruiter",
    "glassdoor",
    "monster",
    "handshake",
    "careerbuilder",
    "simplyhired",
}
SourceName = Literal[
    "greenhouse",
    "lever",
    "ashby",
    "workday",
    "linkedin",
    "indeed",
    "json_ld",
    "html",
    "none",
]
FieldName = Literal[
    "company_name",
    "job_title",
    "location",
    "work_arrangement",
    "employment_type",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_period",
    "job_description",
]


class ExtractedSalary(TypedDict):
    """Keep amounts, currency, and period together so unrelated sources cannot complete a
    false range.
    """

    salary_min: Decimal | None
    salary_max: Decimal | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None


@dataclass
class FieldCandidate:
    """Record the legacy parser's confidence and source before deciding whether to use a field."""

    value: Any
    confidence: int
    source: str


@dataclass
class ExtractionResult:
    """Collect one extraction strategy's candidates and review warnings before merging."""

    source: SourceName
    candidates: dict[FieldName, FieldCandidate] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    salary_options: list[JobPostingSalaryOption] = field(default_factory=list)


@dataclass(frozen=True)
class PostingFetchTarget:
    """Distinguish the public URL requested by the user from a supported public data
    endpoint.
    """

    url: str
    workday_json: bool = False


def _is_linkedin_host(host: str) -> bool:
    return host == "linkedin.com" or host.endswith(".linkedin.com")


def _is_indeed_host(host: str) -> bool:
    return (
        host == "indeed.com"
        or host.endswith(".indeed.com")
        or bool(
            re.fullmatch(
                r"(?:www\.)?indeed\.(?:co\.uk|ca|com\.au|de|fr|co\.in|nl|ie|es|it|co\.jp|ch|at|com\.br)",
                host,
            )
        )
    )


def _posting_fetch_target(url: str) -> PostingFetchTarget:
    """Rewrite recognized job-board IDs to public detail endpoints without widening
    allowed ports.
    """
    parsed = urlparse(url)
    if parsed.port is not None and parsed.port not in {80, 443}:
        raise _blocked_url()
    host = (parsed.hostname or "").lower()
    query = parse_qs(parsed.query)
    if _is_linkedin_host(host):
        match = re.fullmatch(r"/jobs/view/(?:[^/]*-)?(\d+)/?", parsed.path)
        job_id = match[1] if match else None
        if parsed.path.rstrip("/") in {"/jobs/search", "/jobs/collections/recommended"}:
            job_id = next(iter(query.get("currentJobId", [])), None)
        if job_id and re.fullmatch(r"\d{1,20}", job_id):
            return PostingFetchTarget(
                f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
            )
    if _is_indeed_host(host):
        job_key = next(iter(query.get("jk") or query.get("vjk") or []), None)
        if job_key and re.fullmatch(r"[a-fA-F0-9]{16}", job_key):
            return PostingFetchTarget(
                f"https://{host}/viewjob?{urlencode({'jk': job_key})}"
            )
    workday = re.fullmatch(r"([a-z0-9-]+)\.wd\d+\.myworkdayjobs\.com", host)
    if workday:
        path = re.fullmatch(
            r"/(?:[a-z]{2}(?:-[A-Za-z]{2})?/)?([A-Za-z0-9_-]+)/job/(.+?)/?", parsed.path
        )
        if path:
            job_path = path[2].removesuffix("/apply")
            return PostingFetchTarget(
                f"https://{host}/wday/cxs/{workday[1]}/{path[1]}/job/{job_path}",
                workday_json=True,
            )
    return PostingFetchTarget(url)


def _workday_document(document: str) -> str:
    """Convert the selected Workday job data into HTML containing data for extraction;
    no page script is executed.
    """
    try:
        payload = json.loads(document)
    except ValueError as error:
        raise AppError(
            502,
            "job_posting_fetch_failed",
            "Workday did not return readable job details. Use the employer posting page or fill the form manually.",
        ) from error
    info = payload.get("jobPostingInfo") if isinstance(payload, dict) else None
    if not isinstance(info, dict) or not _as_text(info.get("title")):
        raise AppError(
            502,
            "job_posting_fetch_failed",
            "Workday did not return this job's details. The posting may be unavailable.",
        )
    organization = payload.get("hiringOrganization")
    primary_location = _as_text(info.get("location"))
    country = info.get("country")
    country_name = (
        _as_text(country.get("descriptor")) if isinstance(country, dict) else None
    )
    if (
        primary_location
        and country_name
        and country_name.casefold() not in primary_location.casefold()
    ):
        primary_location = f"{primary_location}, {country_name}"
    locations = (
        [primary_location, *(info.get("additionalLocations") or [])]
        if isinstance(info.get("additionalLocations", []), list)
        else [primary_location]
    )
    posting = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": info.get("title"),
        "description": info.get("jobDescription"),
        "hiringOrganization": organization
        if isinstance(organization, (dict, str))
        else None,
        "jobLocation": [
            {"name": location} for location in locations if isinstance(location, str)
        ],
        "employmentType": info.get("timeType"),
        "jobLocationType": (
            "hybrid"
            if info.get("remoteType") == "Office - Flexible"
            else info.get("remoteType")
        ),
    }
    # Escape script delimiters: a job description is data, never executable markup.
    return (
        '<script type="application/ld+json">'
        + json.dumps(posting).replace("<", "\\u003c")
        + "</script>"
    )


class PinnedJobPostingTransport(httpx.AsyncHTTPTransport):
    """Validate DNS once per connection and connect to a checked address while retaining
    Host/TLS identity.
    """

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        """Reject unsafe ports/addresses and route through a pinned public connection."""
        url = request.url
        hostname = url.raw_host.decode("ascii")
        if url.scheme not in {"http", "https"} or not hostname or url.userinfo:
            raise _invalid_url()
        port = (
            url.port if url.port is not None else (443 if url.scheme == "https" else 80)
        )
        if port not in {80, 443}:
            raise _blocked_url()
        addresses = await _resolve_public_addresses(hostname, port)

        for address in addresses[:-1]:
            try:
                return await self._send_to_address(request, address, hostname)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                continue
        return await self._send_to_address(request, addresses[-1], hostname)

    async def _send_to_address(
        self, request: httpx.Request, address: str, hostname: str
    ) -> httpx.Response:
        # The numeric URL is used only for the connection. HTTPX still sees the
        # original origin for relative redirects, cookies, and error reporting.
        """Use a numeric connection target while preserving the original hostname for TLS
        SNI.
        """
        pinned = httpx.Request(
            request.method,
            request.url.copy_with(host=address),
            headers=request.headers,
            stream=request.stream,
            extensions={**request.extensions, "sni_hostname": hostname},
        )
        return await super().handle_async_request(pinned)


class SafeHttpJobPostingFetcher:
    """Fetch bounded public posting text without following redirects outside the safety
    checks.
    """

    async def __call__(self, url: str) -> str:
        """Apply one overall deadline and translate transport/status failures into
        actionable domain errors.
        """
        try:
            async with asyncio.timeout(FETCH_TIMEOUT_SECONDS):
                return await self._fetch(url)
        except (TimeoutError, httpx.TimeoutException) as error:
            raise AppError(
                504,
                "job_posting_fetch_timeout",
                "The job posting took too long to respond. Try again, use the direct employer URL, or fill the form manually.",
            ) from error
        except httpx.InvalidURL as error:
            raise _invalid_url() from error
        except httpx.HTTPStatusError as error:
            message = "We could not read that job posting right now."
            if error.response.status_code in {401, 403}:
                message = "This site blocked access to the posting."
            elif error.response.status_code == 429:
                message = "This job site is limiting requests. Try again later."
            elif error.response.status_code in {404, 410}:
                message = "This posting is unavailable or has been removed."
            raise AppError(
                502,
                "job_posting_fetch_failed",
                message + " Use the direct employer URL or fill the form manually.",
            ) from error
        except httpx.HTTPError as error:
            raise AppError(
                502,
                "job_posting_fetch_failed",
                "We could not read that job posting right now. Use the direct employer URL or fill the form manually.",
            ) from error

    async def _fetch(self, url: str) -> str:
        # Pool keys use the pinned IP, so never reuse a connection across hops.
        """Stream each bounded redirect hop with no proxy inheritance or cross-hop
        connection reuse.
        """
        transport = PinnedJobPostingTransport(
            trust_env=False, limits=httpx.Limits(max_keepalive_connections=0)
        )
        fetch_target = _posting_fetch_target(url)
        target = httpx.URL(fetch_target.url)
        async with httpx.AsyncClient(
            transport=transport,
            trust_env=False,
            timeout=FETCH_TIMEOUT_SECONDS,
            follow_redirects=False,
            headers={
                "User-Agent": USER_AGENT,
                "Accept-Encoding": "gzip, deflate, identity",
            },
        ) as client:
            for _ in range(MAX_REDIRECTS + 1):
                async with client.stream("GET", target) as response:
                    if response.next_request is not None:
                        target = response.next_request.url
                        continue
                    response.raise_for_status()
                    document = await _read_posting(
                        response, allow_json=fetch_target.workday_json
                    )
                    return (
                        _workday_document(document)
                        if fetch_target.workday_json
                        else document
                    )
        raise httpx.TooManyRedirects("Exceeded maximum allowed redirects.")


class JobPostingAutofillService:
    """Propose reviewable form data using configured model extraction or explicit legacy
    mode.

    AI cache/in-flight/capacity state is per service process. Persistent feature quota
    is supplied separately; no application row is written here.
    """

    def __init__(self, fetcher: Callable[[str], str] | None = None) -> None:
        self._cache: OrderedDict[
            tuple[str, ...], tuple[float, JobPostingAutofillResponse]
        ] = OrderedDict()
        self._inflight: dict[
            tuple[str, ...], asyncio.Task[JobPostingAutofillResponse]
        ] = {}
        self._active_ai = 0
        self._fetcher: Callable[[str], Awaitable[str]] = SafeHttpJobPostingFetcher()
        if fetcher is not None:

            async def fetch_in_thread(url: str) -> str:
                return await run_in_threadpool(fetcher, url)

            self._fetcher = fetch_in_thread

    async def autofill(
        self,
        job_posting_url: str,
        *,
        settings: Settings | None = None,
        workspace_key: str = "",
        reserve: Callable[[], None] | None = None,
        provider: JobPostingExtractionProvider | None = None,
        check_eligibility: Callable[[str], None] | None = None,
    ) -> JobPostingAutofillResponse:
        """Validate syntax and eligibility before fetching or reserving paid work.

        Eligibility is checked on every request, including extraction cache hits.
        Dispatch extraction without saving an application.
        """
        normalized_url = self._validate_url(job_posting_url)
        if check_eligibility is not None:
            check_eligibility(normalized_url)
        document = await self._fetcher(normalized_url)
        if (
            provider is not None
            or settings is not None
            and settings.job_posting_extraction_mode == "llm"
        ):
            return await self._autofill_llm(
                normalized_url, document, settings, workspace_key, reserve, provider
            )
        result = await run_in_threadpool(_extract_best_effort, normalized_url, document)
        fields, field_sources, skipped = _trusted_fields(result.candidates)
        warnings = _warnings_for(fields, result.warnings, skipped)
        source: SourceName = result.source
        if not fields.model_dump(exclude_none=True) and source != "workday":
            source = "none"
        return JobPostingAutofillResponse(
            fields=fields,
            source=source,
            warnings=warnings,
            field_sources=field_sources,
            salary_options=result.salary_options,
        )

    async def _autofill_llm(
        self,
        url: str,
        payload: str,
        settings: Settings | None,
        workspace_key: str,
        reserve: Callable[[], None] | None,
        provider: JobPostingExtractionProvider | None,
    ) -> JobPostingAutofillResponse:
        """Give source sections IDs, reuse matching work, reserve request capacity, and
        check the model's output against the source.
        """
        if provider is None and (settings is None or not settings.openai_api_key):
            raise AppError(
                503,
                "job_posting_ai_unconfigured",
                "ApplyHuddle's job analysis is not configured yet. Enter the details manually or contact your workspace administrator.",
            )
        parser = HTMLParser(payload)
        if _is_non_posting_page(parser):
            return JobPostingAutofillResponse(
                fields=JobPostingAutofillFields(),
                source="none",
                warnings=[
                    "This is a search, sign-in, or unavailable page. Use a direct posting URL or fill the form manually."
                ],
            )
        prepared = await run_in_threadpool(
            prepare_posting_document,
            url,
            payload,
            settings.job_posting_document_max_characters if settings else 50_000,
        )
        if settings:
            extraction_input(prepared, settings.openai_job_posting_max_input_tokens)
        model = (
            provider.model
            if provider
            else cast(Settings, settings).openai_job_posting_model
        )
        key = (
            workspace_key,
            prepared.content_hash,
            model,
            PROMPT_VERSION,
            SCHEMA_VERSION,
        )
        cached = self._cache.get(key)
        if cached and cached[0] > monotonic():
            self._cache.move_to_end(key)
            return cached[1].model_copy(deep=True)
        if cached:
            self._cache.pop(key)
        if key in self._inflight:
            return (await asyncio.shield(self._inflight[key])).model_copy(deep=True)
        limit = settings.job_posting_ai_concurrency if settings else 3
        if self._active_ai >= limit:
            raise AppError(
                503,
                "job_posting_ai_busy",
                "ApplyHuddle is analyzing other postings. Try again shortly.",
            )
        # No await between the capacity check and reservation, including other workspaces.
        self._active_ai += 1

        async def analyze() -> JobPostingAutofillResponse:
            owned_provider = provider is None
            actual_provider = provider
            try:
                if reserve:
                    await run_in_threadpool(reserve)
                if actual_provider is None:
                    config = cast(Settings, settings)
                    actual_provider = OpenAiJobPostingExtractionProvider(
                        api_key=cast(str, config.openai_api_key),
                        model=config.openai_job_posting_model,
                        timeout_seconds=config.openai_job_posting_timeout_seconds,
                        max_output_tokens=config.openai_job_posting_max_output_tokens,
                        max_input_tokens=config.openai_job_posting_max_input_tokens,
                    )
                extraction = await actual_provider.extract(prepared)
                host = urlparse(url).hostname or ""
                source = next(
                    (
                        name
                        for domain, name in (
                            ("greenhouse.io", "greenhouse"),
                            ("linkedin.com", "linkedin"),
                            ("indeed.com", "indeed"),
                            ("myworkdayjobs.com", "workday"),
                            ("lever.co", "lever"),
                            ("ashbyhq.com", "ashby"),
                        )
                        if host == domain or host.endswith("." + domain)
                    ),
                    "html",
                )
                response = await run_in_threadpool(
                    validate_posting_extraction, prepared, extraction, source
                )
                ttl = settings.job_posting_ai_cache_seconds if settings else 300
                if ttl and response.posting_details is not None:
                    self._cache[key] = (
                        monotonic() + ttl,
                        response.model_copy(deep=True),
                    )
                    while len(self._cache) > 100:
                        self._cache.popitem(last=False)
                return response
            finally:
                self._active_ai -= 1
                self._inflight.pop(key, None)
                if owned_provider and actual_provider is not None:
                    await close_extraction_provider(actual_provider)

        task = asyncio.create_task(analyze())
        self._inflight[key] = task
        return (await task).model_copy(deep=True)

    def _validate_url(self, url: str) -> str:
        """Canonicalize syntax and reject known local hosts before any network request."""
        try:
            normalized_url = normalize_job_posting_url(url.strip())
        except ValueError as error:
            raise _invalid_url() from error

        parsed = urlparse(normalized_url)
        if parsed.scheme not in {"http", "https"} or parsed.hostname is None:
            raise _invalid_url()
        _reject_blocked_host(parsed.hostname)
        return normalized_url


def _extract_best_effort(url: str, document: str) -> ExtractionResult:
    """Combine supported legacy strategies only after identifying one requested posting."""
    parser = HTMLParser(document)
    metadata = _extract_metadata(url, document)
    metadata["_url"] = url
    metadata["_heading"] = _node_text(parser.css_first("h1"))
    selected_posting = _best_structured_job_posting(metadata)
    description_value = (
        selected_posting.get("description") if selected_posting else None
    )
    structured_description = (
        description_value if isinstance(description_value, str) else None
    )
    if _is_non_posting_page(parser):
        return ExtractionResult(
            source="none",
            warnings=[
                "This is a search, sign-in, or unavailable page. Use a direct job posting URL or fill the form manually."
            ],
        )
    postings = [
        posting
        for syntax in ("json-ld", "microdata", "rdfa")
        for posting in _find_job_postings(metadata.get(syntax))
    ]
    if len(postings) > 1 and _best_structured_job_posting(metadata) is None:
        return ExtractionResult(
            source="none",
            warnings=[
                "This page contains multiple jobs and we could not identify the requested posting. Use a direct job posting URL or fill the form manually."
            ],
        )
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    path = parsed.path.lower()

    ats_result: ExtractionResult | None = None
    if _is_linkedin_host(hostname):
        ats_result = _extract_linkedin(parser)
    elif _is_indeed_host(hostname):
        ats_result = _extract_indeed(parser)
    elif hostname == "greenhouse.io" or hostname.endswith(".greenhouse.io"):
        ats_result = _extract_greenhouse(parser)
    elif hostname == "lever.co" or hostname.endswith(".lever.co"):
        ats_result = _extract_lever(parser)
    elif hostname == "ashbyhq.com" or hostname.endswith(".ashbyhq.com"):
        ats_result = _extract_ashby(parser)
    elif "myworkdayjobs.com" in hostname or "workday" in hostname or "workday" in path:
        ats_result = _extract_workday(parser, metadata)

    if ats_result is not None:
        _merge_missing_candidates(ats_result, _extract_structured(metadata))
        if ats_result.source == "workday" and not ats_result.candidates:
            return ats_result
        _merge_missing_candidates(ats_result, _extract_html(parser, document, metadata))
        return _with_salary_options(ats_result, parser, structured_description)

    structured = _extract_structured(metadata)
    if structured.candidates:
        _merge_missing_candidates(structured, _extract_html(parser, document, metadata))
        return _with_salary_options(structured, parser, structured_description)
    return _with_salary_options(_extract_html(parser, document, metadata), parser)


def _with_salary_options(
    result: ExtractionResult,
    parser: HTMLParser,
    structured_description: str | None = None,
) -> ExtractionResult:
    """Keep distinct salary bands reviewable instead of filling a synthetic cross-region
    range.
    """
    options: list[JobPostingSalaryOption] = []
    seen: set[tuple[str, str, str, str]] = set()
    bands: list[tuple[ExtractedSalary, str]] = []
    salary_parser = HTMLParser(parser.html or "")
    for noise in salary_parser.css(
        'script, style, form, nav, footer, [class*="recommended"], [class*="related-jobs"]'
    ):
        noise.decompose()
    nodes = list(
        salary_parser.css(
            '.job__description, #content, #jobDescriptionText, .show-more-less-html__markup, .compensation, .salary, .pay-range, [data-testid="compensation"], [class*="salary-range"], article'
        )
    )
    if structured_description:
        description_root = HTMLParser(structured_description).root
        if description_root is not None:
            nodes.append(description_root)
    for node in nodes:
        readable = HTMLParser(node.html or "")
        for noise in readable.css(
            'script, style, form, nav, footer, [class*="recommended"]'
        ):
            noise.decompose()
        markup = re.sub(
            r"<br\s*/?>|</(?:p|li|div|h[1-6])\s*>",
            "\n",
            readable.html or "",
            flags=re.I,
        )
        text = html_lib.unescape(re.sub(r"<[^>]+>", " ", markup))
        context = ""
        for raw_line in text.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                continue
            money = re.search(
                r"(?:[$€£]|\b(?:USD|CAD|AUD|EUR|GBP)\s*)\s*\d", line, re.I
            )
            if not money:
                context = (
                    line
                    if re.search(r"salary|base pay|compensation|pay range", line, re.I)
                    else ""
                )
                continue
            candidate = (
                line
                if re.search(r"salary|base pay|compensation|pay range", line, re.I)
                else f"{context} {line}"
            )
            # USA/U.S. explicitly identifies these dollar-denominated bands.
            if (
                "$" in line
                and re.search(r"\bUSA\b|\bU\.S\.", candidate, re.I)
                and not re.search(r"\b(?:USD|CAD|AUD|EUR|GBP)\b", candidate, re.I)
            ):
                candidate += " USD"
            salary = _salary_from_text(candidate, allow_incomplete=True)
            label = (
                line[: money.start()].strip().rstrip(":").strip()
                or context
                or "Posted salary range"
            )
            if salary["salary_min"] is not None and salary["salary_max"] is not None:
                bands.append((salary, label[:200]))
            context = ""
    for salary, label in bands:
        # Repeated amounts identify the same band. Only combine unanimous
        # currency/period evidence; never borrow details from another range.
        matching = [
            other
            for other, _ in bands
            if other["salary_min"] == salary["salary_min"]
            and other["salary_max"] == salary["salary_max"]
        ]
        currencies = {
            other["salary_currency"] for other in matching if other["salary_currency"]
        }
        periods = {
            other["salary_period"] for other in matching if other["salary_period"]
        }
        if len(currencies) != 1 or len(periods) != 1:
            continue
        complete = {
            **salary,
            "salary_currency": next(iter(currencies)),
            "salary_period": next(iter(periods)),
        }
        fields, _, _ = _trusted_fields(
            {
                cast(FieldName, key): FieldCandidate(value, 95, "html")
                for key, value in complete.items()
                if value is not None
            }
        )
        if (
            fields.salary_min is None
            or fields.salary_max is None
            or not fields.salary_currency
            or not fields.salary_period
        ):
            continue
        option_key = (
            str(fields.salary_min),
            str(fields.salary_max),
            fields.salary_currency,
            fields.salary_period.value,
        )
        if option_key not in seen:
            seen.add(option_key)
            options.append(
                JobPostingSalaryOption(
                    label=label,
                    salary_min=fields.salary_min,
                    salary_max=fields.salary_max,
                    salary_currency=fields.salary_currency,
                    salary_period=fields.salary_period,
                )
            )
    if (
        bands
        and not options
        and not any(key.startswith("salary_") for key in result.candidates)
    ):
        result.warnings.append(
            "The posted compensation does not unambiguously specify a currency and pay period. Please enter salary details manually."
        )
    if options:
        result.salary_options = options
        if len(options) > 1:
            result.candidates = {
                key: value
                for key, value in result.candidates.items()
                if not key.startswith("salary_")
            }
            result.warnings.append(
                "This posting lists multiple salary ranges. Choose the range that matches your location."
            )
        elif not any(key.startswith("salary_") for key in result.candidates):
            for key, value in options[0].model_dump().items():
                if key != "label":
                    result.candidates[cast(FieldName, key)] = FieldCandidate(
                        value, 95, "html"
                    )
    return result


def _is_non_posting_page(parser: HTMLParser) -> bool:
    """Detect common search/login/error shells before treating page chrome as job
    evidence.
    """
    headings = [
        _node_text(parser.css_first(selector)) or "" for selector in ("h1", "title")
    ]
    return any(
        re.match(
            r"^(?:search (?:jobs|careers)|job search|job openings|open positions|sign[ -]?in|log[ -]?in|access denied|verify (?:you|your)|just a moment|page not found|job (?:not found|unavailable)|this (?:job|position) is no longer available)(?:\b|$)",
            heading,
            flags=re.I,
        )
        for heading in headings
    )


def _invalid_url() -> AppError:
    return AppError(400, "job_posting_url_invalid", "Enter a valid job posting URL.")


def _blocked_url() -> AppError:
    return AppError(
        400,
        "job_posting_url_not_allowed",
        "That URL cannot be used for autofill.",
    )


def _reject_blocked_host(hostname: str) -> None:
    """Reject explicit local hostnames before resolving DNS."""
    hostname = hostname.rstrip(".").lower()
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".localhost"):
        raise _blocked_url()
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return
    _require_global_address(address)


def _require_global_address(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> None:
    """Reject non-public IPs, including embedded private addresses in supported IPv6
    forms.
    """
    if not address.is_global or address.is_multicast:
        raise _blocked_url()
    if isinstance(address, ipaddress.IPv6Address):
        if (
            address.scope_id
            or address.is_site_local
            or address in NAT64_LOCAL_USE_PREFIX
        ):
            raise _blocked_url()
        if address in NAT64_WELL_KNOWN_PREFIX:
            _require_global_address(ipaddress.IPv4Address(int(address) & 0xFFFFFFFF))
            return
        embedded = address.ipv4_mapped or address.sixtofour
        if embedded is not None:
            _require_global_address(embedded)
            return
        if address.teredo is not None:
            server, client = address.teredo
            _require_global_address(server)
            _require_global_address(client)
    if address.is_reserved:
        raise _blocked_url()


async def _resolve_public_addresses(hostname: str, port: int) -> list[str]:
    """Resolve the hostname and reject the entire answer set if any address is unsafe."""
    _reject_blocked_host(hostname)
    try:
        answers = await asyncio.get_running_loop().getaddrinfo(
            hostname, port, type=socket.SOCK_STREAM
        )
        addresses = list(
            dict.fromkeys(ipaddress.ip_address(answer[4][0]) for answer in answers)
        )
        if not addresses:
            raise socket.gaierror("No addresses found")
    except (socket.gaierror, ValueError) as error:
        raise AppError(
            400,
            "job_posting_url_unreachable",
            "We could not resolve that job posting URL.",
        ) from error
    for address in addresses:
        _require_global_address(address)
    return [str(address) for address in addresses]


def _response_too_large() -> AppError:
    return AppError(
        413,
        "job_posting_response_too_large",
        "That job posting page is too large to autofill.",
    )


async def _read_posting(response: httpx.Response, *, allow_json: bool = False) -> str:
    """Validate response headers and cap streamed/decompressed bytes before decoding
    text.
    """
    media_type = (
        response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    window = CONTENT_ENCODING_WINDOWS.get(encoding)
    if (
        media_type not in ALLOWED_MEDIA_TYPES
        and not (allow_json and media_type == "application/json")
    ) or (encoding != "identity" and window is None):
        raise AppError(
            415,
            "job_posting_content_type_unsupported",
            "That URL did not return a readable job posting page.",
        )
    content_length = response.headers.get("content-length")
    if content_length is not None:
        try:
            length = int(content_length)
        except ValueError as error:
            raise httpx.RemoteProtocolError(
                "Invalid job posting content length"
            ) from error
        if length > MAX_FETCH_BYTES:
            raise _response_too_large()

    body = bytearray()
    wire_bytes = 0
    # Bound decompressor output before allocation. HTTPX's decoded iterator
    # decompresses each transport chunk in full before yielding it.
    decoder = None
    deflate_prefix = b""
    try:
        async for chunk in response.aiter_raw():
            wire_bytes += len(chunk)
            if wire_bytes > MAX_FETCH_BYTES:
                raise _response_too_large()
            if window is None:
                body.extend(chunk)
                continue
            if decoder is None:
                if encoding == "deflate":
                    chunk = deflate_prefix + chunk
                    if len(chunk) < 2:
                        deflate_prefix = chunk
                        continue
                    # The zlib wrapper has a two-byte header. Some servers omit it.
                    cmf, flg = chunk[:2]
                    if cmf & 0x0F != 8 or cmf >> 4 > 7 or (cmf * 256 + flg) % 31:
                        window = -zlib.MAX_WBITS
                decoder = zlib.decompressobj(wbits=window)
            # Bound the data zlib can copy into unused_data for each gzip member.
            for offset in range(0, len(chunk), COMPRESSED_CHUNK_BYTES):
                compressed = chunk[offset : offset + COMPRESSED_CHUNK_BYTES]
                while compressed:
                    if decoder.eof:
                        if encoding != "gzip":
                            raise httpx.DecodingError(
                                "Unexpected data after deflate body"
                            )
                        decoder = zlib.decompressobj(
                            wbits=CONTENT_ENCODING_WINDOWS["gzip"]
                        )
                    remaining = MAX_FETCH_BYTES - len(body)
                    decoded = decoder.decompress(compressed, remaining + 1)
                    if len(decoded) > remaining:
                        raise _response_too_large()
                    body.extend(decoded)
                    compressed = decoder.unused_data
    except zlib.error as error:
        raise httpx.DecodingError("Invalid compressed body") from error
    if window is not None and (decoder is None or not decoder.eof):
        raise httpx.DecodingError("Incomplete compressed body")
    try:
        return body.decode(response.encoding or "utf-8", errors="replace")
    except (LookupError, UnicodeError):
        return body.decode("utf-8", errors="replace")


def _extract_metadata(url: str, document: str) -> dict[str, Any]:
    # A malformed script must not discard valid data from the other syntaxes.
    """Read structured markup independently so one malformed syntax does not erase other
    evidence.
    """
    metadata: dict[str, Any] = {}
    for syntax in ("json-ld", "microdata", "opengraph", "rdfa"):
        try:
            metadata.update(
                extruct.extract(document, base_url=url, syntaxes=[syntax], uniform=True)
            )
        except Exception:
            metadata[syntax] = []
    if not metadata.get("json-ld"):
        payloads = []
        for script in HTMLParser(document).css('script[type="application/ld+json"]'):
            try:
                payloads.append(json.loads(script.text()))
            except (ValueError, RecursionError):
                continue
        metadata["json-ld"] = payloads
    return metadata


def _extract_linkedin(parser: HTMLParser) -> ExtractionResult:
    """Read selected public LinkedIn detail markup rather than recommendation cards."""
    result = ExtractionResult(source="linkedin")
    _add_text(
        result,
        "job_title",
        _node_text(parser.css_first(".top-card-layout__title, .topcard__title")),
        97,
        "linkedin",
    )
    _add_text(
        result,
        "company_name",
        _node_text(parser.css_first(".topcard__org-name-link")),
        97,
        "linkedin",
        explicit=True,
    )
    location = _node_text(parser.css_first("span.topcard__flavor--bullet"))
    _add_text(result, "location", location, 97, "linkedin")
    description = _description_from_selectors(parser, (".show-more-less-html__markup",))
    _add_description(result, description, 97, "linkedin", min_length=40)
    _add_classifications(result, description, 80, "linkedin")
    for item in parser.css(".description__job-criteria-item"):
        label = _node_text(item.css_first(".description__job-criteria-subheader"))
        if (label or "").lower() == "employment type":
            _add_classifications(
                result,
                location,
                98,
                "linkedin",
                employment_text=_node_text(
                    item.css_first(".description__job-criteria-text")
                ),
            )
    return result


def _extract_indeed(parser: HTMLParser) -> ExtractionResult:
    """Read the selected Indeed detail page fields without importing unrelated listings."""
    result = ExtractionResult(source="indeed")
    _add_text(
        result,
        "job_title",
        _node_text(
            parser.css_first(
                '.jobsearch-JobInfoHeader-title, [data-testid="jobsearch-JobInfoHeader-title"]'
            )
        ),
        97,
        "indeed",
    )
    _add_text(
        result,
        "company_name",
        _node_text(
            parser.css_first(
                '[data-testid="inlineHeader-companyName"], [data-testid="company-name"], .jobsearch-InlineCompanyRating-companyHeader a'
            )
        ),
        97,
        "indeed",
        explicit=True,
    )
    location = _node_text(
        parser.css_first(
            '[data-testid="inlineHeader-companyLocation"], [data-testid="job-location"], #jobLocationText'
        )
    )
    _add_text(result, "location", location, 97, "indeed")
    description = _description_from_selectors(parser, ("#jobDescriptionText",))
    _add_description(result, description, 97, "indeed", min_length=40)
    _add_classifications(result, description, 80, "indeed")
    details = _node_text(parser.css_first("#salaryInfoAndJobType"))
    _add_classifications(result, location, 98, "indeed", employment_text=details)
    if details:
        for field_name, value in _salary_from_text(details).items():
            if value is not None:
                result.candidates[cast(FieldName, field_name)] = FieldCandidate(
                    value, 97, "indeed"
                )
    return result


def _extract_greenhouse(parser: HTMLParser) -> ExtractionResult:
    """Use Greenhouse job-specific markup for role/company/locations before generic
    fallbacks.
    """
    result = ExtractionResult(source="greenhouse")
    page_title = _node_text(parser.css_first("title"))
    title_from_page, company_from_page = _split_title_and_company(page_title)
    title = _node_text(parser.css_first("h1"))
    company = _node_text(parser.css_first(".company-name")) or company_from_page
    if not company:
        logo_name = _image_alt(parser.css_first(".logo img"))
        company = re.sub(r"\s+logo$", "", logo_name, flags=re.I) if logo_name else None
    location = _node_text(parser.css_first(".job__location, .location"))
    if location:
        location = "; ".join(
            dict.fromkeys(part.strip() for part in location.split(";") if part.strip())
        )
    description = _description_from_selectors(
        parser,
        ("#content", ".job__description", ".job-post", ".opening", "main"),
    )

    _add_text(result, "job_title", title or title_from_page, 95, "ats")
    _add_text(result, "company_name", company, 90, "ats")
    _add_text(result, "location", location, 90, "ats")
    _add_description(result, description, 90, "ats", min_length=40)
    _add_classifications(result, " ".join(_present(location, description)), 80, "ats")
    _add_classifications(
        result,
        location,
        94,
        "ats",
        employment_text=_node_text(
            parser.css_first('[data-testid="employment-type"], .employment-type')
        ),
    )
    return result


def _extract_lever(parser: HTMLParser) -> ExtractionResult:
    """Read Lever posting categories/content while preserving company/title orientation."""
    result = ExtractionResult(source="lever")
    page_title = _node_text(parser.css_first("title"))
    title_from_page, company_from_page = _split_title_and_company(page_title)
    title = _node_text(parser.css_first(".posting-headline h2"))
    company = _image_alt(parser.css_first(".main-header-logo img")) or company_from_page
    categories = _node_text(parser.css_first(".posting-categories"))
    location = _node_text(parser.css_first(".posting-categories .location"))
    if not location:
        location = next(
            (
                found
                for node in parser.css(".posting-categories > *")
                if (found := _first_location_like(_node_text(node)))
            ),
            None,
        )
    description = _description_from_selectors(
        parser,
        ('[data-qa="job-description"]', ".section-wrapper", ".posting-page", "main"),
    )

    _add_text(result, "job_title", title or title_from_page, 95, "ats")
    _add_text(result, "company_name", company, 85, "ats")
    _add_text(result, "location", location, 80, "ats")
    _add_description(result, description, 90, "ats", min_length=40)
    _add_classifications(result, " ".join(_present(categories, description)), 85, "ats")
    commitment = _node_text(parser.css_first(".posting-categories .commitment"))
    if not commitment:
        commitment = next(
            (
                text
                for node in parser.css(".posting-categories > *")
                if (text := _node_text(node)) and _employment_type_from_text(text)
            ),
            None,
        )
    _add_classifications(
        result,
        _node_text(parser.css_first(".workplaceTypes, .workplace-type")) or location,
        96,
        "ats",
        employment_text=commitment,
    )
    return result


def _extract_ashby(parser: HTMLParser) -> ExtractionResult:
    """Find the relevant embedded Ashby job object and expose supported candidate fields."""
    result = ExtractionResult(source="ashby")
    payload = _json_script_payload(parser, "__NEXT_DATA__")
    job_data = _find_dict_with_keys(
        payload,
        required=("title",),
        optional=("companyName", "locationName", "descriptionHtml", "employmentType"),
    )
    if job_data:
        description = _clean_text(
            _as_text(job_data.get("descriptionHtml") or job_data.get("description"))
        )
        _add_text(result, "job_title", _as_text(job_data.get("title")), 95, "ats")
        _add_text(
            result, "company_name", _as_text(job_data.get("companyName")), 90, "ats"
        )
        _add_text(result, "location", _as_text(job_data.get("locationName")), 90, "ats")
        _add_description(result, description, 90, "ats", min_length=40)
        _add_classifications(result, description, 80, "ats")
        _add_classifications(
            result,
            _as_text(job_data.get("workplaceType"))
            or _as_text(job_data.get("locationName")),
            96,
            "ats",
            employment_text=_as_text(job_data.get("employmentType")),
        )
        return result

    title = _node_text(parser.css_first("h1"))
    _add_text(result, "job_title", title, 75, "ats")
    return result


def _extract_workday(parser: HTMLParser, metadata: dict[str, Any]) -> ExtractionResult:
    """Use Workday detail/structured data and warn when only a JavaScript shell is
    available.
    """
    result = _extract_structured(metadata)
    if result.candidates:
        result.source = "workday"
        return result

    payload = _json_script_payload(parser, "__NEXT_DATA__")
    job_data = _find_dict_with_keys(
        payload,
        required=("title",),
        optional=("jobDescription", "locationsText", "workerSubType", "timeType"),
    )
    result = ExtractionResult(source="workday")
    if job_data:
        description = _clean_text(_as_text(job_data.get("jobDescription")))
        _add_text(result, "job_title", _as_text(job_data.get("title")), 90, "ats")
        _add_text(
            result, "location", _as_text(job_data.get("locationsText")), 85, "ats"
        )
        _add_description(result, description, 85, "ats", min_length=40)
        _add_classifications(result, description, 80, "ats")
        _add_classifications(
            result,
            _as_text(job_data.get("remoteType")),
            96,
            "ats",
            employment_text=_as_text(job_data.get("workerSubType"))
            or _as_text(job_data.get("timeType")),
        )
        return result

    result.warnings.append(
        "Workday often renders job details with JavaScript, so this posting could not be confidently extracted."
    )
    return result


def _extract_structured(metadata: dict[str, Any]) -> ExtractionResult:
    """Interpret only the selected matching JobPosting object from structured metadata."""
    posting = _best_structured_job_posting(metadata)
    if posting is None:
        return ExtractionResult(source="json_ld")
    result = _extract_job_posting(posting)
    result.source = "json_ld"
    return result


def _best_structured_job_posting(metadata: dict[str, Any]) -> dict[str, Any] | None:
    """Choose a matching posting identity and avoid blending ambiguous multiple jobs."""
    postings: list[dict[str, Any]] = []
    for syntax in ("json-ld", "microdata", "rdfa"):
        postings.extend(_find_job_postings(metadata.get(syntax)))
    postings = list(
        {json.dumps(posting, sort_keys=True): posting for posting in postings}.values()
    )
    if not postings:
        return None
    url = metadata.get("_url")
    if url:
        matching = [
            posting for posting in postings if _posting_matches_url(posting, url)
        ]
        if matching:
            return max(matching, key=_job_posting_score)
        # A recommendation with its own different URL is not the current job.
        postings = [posting for posting in postings if not posting.get("url")]
    titles = {_as_text(_first_value(posting.get("title"))) for posting in postings}
    if len(titles) > 1:
        heading = metadata.get("_heading")
        postings = [
            posting
            for posting in postings
            if _as_text(_first_value(posting.get("title"))) == heading
        ]
    if len(postings) == 1:
        return postings[0]
    # The same page may describe its one job in several syntaxes. Prefer a
    # single unambiguous record within one syntax rather than mixing records.
    for syntax in ("json-ld", "microdata", "rdfa"):
        preferred = [
            posting
            for posting in _find_job_postings(metadata.get(syntax))
            if posting in postings
        ]
        if preferred:
            return preferred[0] if len(preferred) == 1 else None
    return None


def _posting_matches_url(posting: dict[str, Any], url: str) -> bool:
    """Compare structured posting identity against the requested canonical URL/job
    identifier.
    """
    for value in (posting.get("url"), posting.get("@id")):
        if isinstance(value, str):
            try:
                # ATS referral parameters identify the campaign, not another job.
                def identity(candidate: str) -> str:
                    return re.sub(
                        r"([?&])(?:gh_src|lever-source)=[^&]*&?",
                        r"\1",
                        _posting_fetch_target(normalize_job_posting_url(candidate)).url,
                    ).rstrip("?&")

                if identity(value) == identity(url):
                    return True
            except (ValueError, AppError):
                pass
    return False


def _find_job_postings(payload: Any) -> list[dict[str, Any]]:
    """Walk nested structured data for JobPosting objects while ignoring unrelated object
    types.
    """
    if isinstance(payload, list):
        return [found for item in payload for found in _find_job_postings(item)]
    if not isinstance(payload, dict):
        return []

    item_type = payload.get("@type") or payload.get("type")
    types = item_type if isinstance(item_type, list) else [item_type]
    matches = (
        [payload]
        if any(str(candidate).lower().endswith("jobposting") for candidate in types)
        else []
    )

    for key in ("@graph", "graph", "properties", "itemListElement", "item"):
        if key in payload:
            matches.extend(_find_job_postings(payload[key]))

    return matches


def _job_posting_score(posting: dict[str, Any]) -> int:
    """Rank candidate structured objects by usable selected-job detail, not metadata size
    alone.
    """
    score = 0
    for key in (
        "title",
        "hiringOrganization",
        "description",
        "jobLocation",
        "employmentType",
    ):
        if _first_value(posting.get(key)) is not None:
            score += 1
    return score


def _extract_job_posting(posting: dict[str, Any]) -> ExtractionResult:
    """Convert one structured posting into provenance-tagged legacy field candidates."""
    result = ExtractionResult(source="json_ld")
    description = _clean_text(_as_text(_first_value(posting.get("description"))))
    organization = _first_value(posting.get("hiringOrganization"))
    organization_name: str | None = None
    if isinstance(organization, dict):
        organization_name = _as_text(_first_value(organization.get("name")))
    elif isinstance(organization, str):
        organization_name = organization

    salary = _salary_from_json_ld(_first_value(posting.get("baseSalary")))
    location = _location_from_json_ld(posting)

    _add_text(result, "company_name", organization_name, 95, "json_ld")
    _add_text(
        result, "job_title", _as_text(_first_value(posting.get("title"))), 95, "json_ld"
    )
    _add_text(result, "location", location, 90, "json_ld")
    _add_description(result, description, 95, "json_ld", min_length=30)
    _add_classifications(result, description, 80, "json_ld")
    _add_classifications(
        result,
        _as_text(_first_value(posting.get("jobLocationType"))),
        99,
        "json_ld",
        employment_text=_as_text(_first_value(posting.get("employmentType"))),
    )
    if salary["salary_min"] is not None:
        result.candidates["salary_min"] = FieldCandidate(
            salary["salary_min"], 95, "json_ld"
        )
    if salary["salary_max"] is not None:
        result.candidates["salary_max"] = FieldCandidate(
            salary["salary_max"], 95, "json_ld"
        )
    if salary["salary_currency"] is not None:
        result.candidates["salary_currency"] = FieldCandidate(
            salary["salary_currency"], 95, "json_ld"
        )
    if salary["salary_period"] is not None:
        result.candidates["salary_period"] = FieldCandidate(
            salary["salary_period"], 95, "json_ld"
        )
    return result


def _extract_html(
    parser: HTMLParser, document: str, metadata: dict[str, Any]
) -> ExtractionResult:
    """Use role-like headings, safe metadata, and cleaned main content when stronger
    evidence is absent.
    """
    result = ExtractionResult(source="html")
    meta = _open_graph(metadata)
    title_text = _node_text(parser.css_first("title"))
    h1_text = _node_text(parser.css_first("h1"))
    og_title = meta.get("og:title") or meta.get("title")
    title, company_from_title = _split_title_and_company(og_title or title_text)
    site_name = meta.get("og:site_name") or meta.get("site_name")
    company = company_from_title
    if _site_name_is_likely_company(site_name):
        company = site_name

    description = _description_from_selectors(
        parser,
        (
            '[data-testid*="description"]',
            '[class*="description"]',
            '[class*="job-detail"]',
            '[class*="jobDescription"]',
            "article",
            "main",
        ),
    )
    if not _description_if_job_like(description, min_length=80):
        description = _trafilatura_description(document)

    trusted_text = " ".join(
        _present(
            _node_text(parser.css_first('[class*="location"]')),
            description,
            meta.get("description"),
        )
    )

    title_candidate = h1_text if _looks_like_role(h1_text) else title
    _add_text(result, "job_title", title_candidate, 84, "html")
    _add_text(result, "company_name", company, 84, "html")
    location = _node_text(
        parser.css_first(
            '[data-testid="job-location"], [data-automation-id="locations"], .job__location, .location, [class*="job-location"]'
        )
    )
    if location:
        _add_text(result, "location", location, 88, "html")
    _add_description(result, description, 82, "html", min_length=80)
    _add_classifications(result, trusted_text, 80, "html")
    _add_classifications(
        result,
        _node_text(parser.css_first('[data-testid="workplace-type"], .workplace-type'))
        or location,
        96,
        "html",
        employment_text=_node_text(
            parser.css_first(
                '[data-testid="employment-type"], [data-automation-id="timeType"], .employment-type'
            )
        ),
    )
    compensation = _node_text(
        parser.css_first(
            '[data-testid="compensation"], .compensation, .salary, [class*="salary-range"]'
        )
    )
    if compensation:
        for field_name, value in _salary_from_text(compensation).items():
            if value is not None:
                result.candidates[cast(FieldName, field_name)] = FieldCandidate(
                    value, 90, "html"
                )
    return result


def _open_graph(metadata: dict[str, Any]) -> dict[str, str]:
    """Flatten extruct's supported Open Graph shapes into nonempty text properties."""
    values: dict[str, str] = {}
    for item in cast(list[Any], metadata.get("opengraph") or []):
        if not isinstance(item, dict):
            continue
        properties = item.get("properties")
        if isinstance(properties, dict):
            iterable: Iterable[tuple[Any, Any]] = properties.items()
        else:
            iterable = item.items()
        for key, value in iterable:
            text = _as_text(_first_value(value))
            if text:
                values[str(key)] = text
    return values


def _trusted_fields(
    candidates: dict[FieldName, FieldCandidate],
) -> tuple[JobPostingAutofillFields, dict[str, str], list[str]]:
    """Apply confidence/length thresholds and reject incomplete or contradictory legacy
    salary groups.
    """
    payload: dict[str, Any] = {}
    field_sources: dict[str, str] = {}
    skipped: list[str] = []
    for field_name, candidate in candidates.items():
        threshold = 80
        if field_name in {"company_name", "job_title", "job_description"}:
            threshold = 82
        fits = not (
            field_name in {"company_name", "job_title", "location"}
            and len(str(candidate.value)) > 200
        )
        if (
            fits
            and candidate.confidence >= threshold
            and candidate.value not in (None, "")
        ):
            payload[field_name] = candidate.value
            field_sources[field_name] = candidate.source
        else:
            skipped.append(field_name)
    salary_fields = [key for key in payload if key.startswith("salary_")]
    amounts = [payload[key] for key in ("salary_min", "salary_max") if key in payload]
    valid_salary = (
        bool(amounts)
        and all(
            isinstance(amount, Decimal)
            and amount.is_finite()
            and 0 <= amount < Decimal("10000000000")
            and amount == amount.quantize(Decimal("0.01"))
            for amount in amounts
        )
        and bool(payload.get("salary_period"))
        and bool(re.fullmatch(r"[A-Z]{3}", payload.get("salary_currency", "")))
    )
    if len(amounts) == 2 and amounts[0] > amounts[1]:
        valid_salary = False
    if not valid_salary:
        for key in salary_fields:
            payload.pop(key)
            field_sources.pop(key)
        skipped.extend(salary_fields)
    return JobPostingAutofillFields(**payload), field_sources, skipped


def _merge_missing_candidates(
    target: ExtractionResult, fallback: ExtractionResult
) -> None:
    """Prefer stronger facts while replacing compensation as a group, never field by
    field.
    """
    target.warnings.extend(fallback.warnings)
    # Compensation is one offer; never assemble a range from different sources.
    target_salary = max(
        (
            candidate.confidence
            for key, candidate in target.candidates.items()
            if key.startswith("salary_")
        ),
        default=0,
    )
    fallback_salary = max(
        (
            candidate.confidence
            for key, candidate in fallback.candidates.items()
            if key.startswith("salary_")
        ),
        default=0,
    )
    if fallback_salary > target_salary:
        target.candidates = {
            key: candidate
            for key, candidate in target.candidates.items()
            if not key.startswith("salary_")
        }
    for field_name, candidate in fallback.candidates.items():
        if field_name.startswith("salary_") and fallback_salary <= target_salary:
            continue
        existing = target.candidates.get(field_name)
        if existing is None or candidate.confidence > existing.confidence:
            target.candidates[field_name] = candidate


def _add_text(
    result: ExtractionResult,
    field_name: FieldName,
    value: str | None,
    confidence: int,
    source: str,
    *,
    explicit: bool = False,
) -> None:
    """Clean a candidate according to field semantics before retaining its confidence and
    source.
    """
    if field_name == "company_name":
        value = (
            _clean_text(value)
            if source == "json_ld" or explicit
            else _clean_company(value)
        )
    elif field_name == "job_title":
        value = _clean_title(value)
    else:
        value = _clean_text(value)
    if value:
        result.candidates[field_name] = FieldCandidate(value, confidence, source)


def _add_description(
    result: ExtractionResult,
    value: str | None,
    confidence: int,
    source: str,
    *,
    min_length: int,
) -> None:
    """Accept sufficiently job-like description text and cap its form length."""
    description = _description_if_job_like(value, min_length=min_length)
    if description:
        result.candidates["job_description"] = FieldCandidate(
            _limited(description, MAX_DESCRIPTION_CHARS), confidence, source
        )


def _add_classifications(
    result: ExtractionResult,
    text: str | None,
    confidence: int,
    source: str,
    *,
    employment_text: str | None = None,
) -> None:
    """Separate explicit employment labels from contextual description hints about the
    actual role.
    """
    work_arrangement = _work_arrangement_from_text(text)
    if work_arrangement is not None:
        result.candidates["work_arrangement"] = FieldCandidate(
            work_arrangement, confidence, source
        )
    employment_type = _employment_type_from_text(
        employment_text if employment_text is not None else text,
        contextual=employment_text is None,
    )
    if employment_type is not None:
        result.candidates["employment_type"] = FieldCandidate(
            employment_type, confidence, source
        )


def _node_text(node: Node | None) -> str | None:
    if node is None:
        return None
    return _clean_text(node.text(separator=" "))


def _image_alt(node: Node | None) -> str | None:
    if node is None:
        return None
    return _clean_text(node.attributes.get("alt"))


def _description_from_selectors(
    parser: HTMLParser, selectors: Iterable[str]
) -> str | None:
    """Try ordered content selectors after removing forms/navigation/recommendations from
    copies.
    """
    for selector in selectors:
        nodes = parser.css(selector)
        texts = []
        for node in nodes:
            content = HTMLParser(node.html or "")
            for noise in content.css(
                'script, style, nav, footer, form, [class*="recommended"], [class*="related-jobs"]'
            ):
                noise.decompose()
            text = _node_text(content.body)
            if text:
                texts.append(text)
        text = "\n\n".join(texts)
        if _description_if_job_like(text, min_length=40):
            return text
    return None


def _trafilatura_description(document: str) -> str | None:
    """Use precision-oriented main-text extraction as a recoverable fallback, not a fetch
    retry.
    """
    try:
        readable = HTMLParser(document)
        for noise in readable.css(
            'script, style, nav, footer, form, [class*="recommended"], [class*="related-jobs"]'
        ):
            noise.decompose()
        extracted = trafilatura.extract(
            readable.html or "",
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
    except Exception:
        return None
    return _clean_text(extracted)


def _json_script_payload(parser: HTMLParser, script_id: str) -> Any:
    """Parse one optional embedded JSON script without letting malformed data abort all
    extraction.
    """
    script = parser.css_first(f"script#{script_id}")
    if script is None:
        return None
    try:
        return json.loads(script.text())
    except json.JSONDecodeError:
        return None


def _find_dict_with_keys(
    payload: Any, *, required: tuple[str, ...], optional: tuple[str, ...]
) -> dict[str, Any] | None:
    """Search nested JSON for a candidate object with the required and at least one
    optional key.
    """
    if isinstance(payload, list):
        for item in payload:
            found = _find_dict_with_keys(item, required=required, optional=optional)
            if found is not None:
                return found
    if not isinstance(payload, dict):
        return None
    if all(key in payload for key in required) and any(
        key in payload for key in optional
    ):
        return payload
    for value in payload.values():
        found = _find_dict_with_keys(value, required=required, optional=optional)
        if found is not None:
            return found
    return None


def _first_value(value: Any) -> Any:
    """Unwrap the first item of list-valued metadata while preserving scalar values."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _present(*values: str | None) -> list[str]:
    return [value for value in values if value]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = html_lib.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _as_text(value: Any) -> str | None:
    """Normalize scalar-like metadata without rendering dictionaries as user-visible
    text.
    """
    if value is None:
        return None
    if isinstance(value, dict):
        return None
    return _clean_text(str(value))


def _split_title_and_company(title: str | None) -> tuple[str | None, str | None]:
    """Try common title/company conventions only when the proposed title resembles a
    role.
    """
    cleaned = _clean_text(title)
    if not cleaned:
        return None, None
    cleaned = re.sub(r"^job application for\s+", "", cleaned, flags=re.I)
    patterns = (
        r"^(?P<title>.+?)\s+at\s+(?P<company>.+)$",
        r"^(?P<title>.+?)\s+-\s+(?P<company>.+)$",
        r"^(?P<company>.+?)\s+-\s+(?P<title>.+)$",
        r"^(?P<company>.+?)\s+\|\s+(?P<title>.+)$",
        r"^(?P<title>.+?)\s+\|\s+(?P<company>.+)$",
    )
    for pattern in patterns:
        match = re.match(pattern, cleaned)
        if not match:
            continue
        title_candidate = _clean_title(match.group("title"))
        company_candidate = _clean_company(match.group("company"))
        if title_candidate and company_candidate and _looks_like_role(title_candidate):
            return title_candidate, company_candidate
    return _clean_title(cleaned), None


def _clean_title(title: str | None) -> str | None:
    """Remove known board/page suffixes without treating those suffixes as part of the
    role.
    """
    cleaned = _clean_text(title)
    if not cleaned:
        return None
    cleaned = re.sub(r"\s+\|\s+jobs?$", "", cleaned, flags=re.I)
    cleaned = re.sub(
        r"\s+-\s+(linkedin|indeed|ziprecruiter|glassdoor)$", "", cleaned, flags=re.I
    )
    return cleaned.strip() or None


def _clean_company(company: str | None) -> str | None:
    """Normalize company labels while excluding the job board's own brand."""
    cleaned = _clean_text(company)
    if cleaned is None:
        return None
    cleaned = re.sub(r"\s+careers?$", "", cleaned, flags=re.I).strip()
    return None if _is_job_board_name(cleaned) else cleaned


def _site_name_is_likely_company(site_name: str | None) -> bool:
    """Reject board brands and generic page labels before trusting site-name metadata."""
    cleaned = _clean_company(site_name)
    if not cleaned:
        return False
    if _looks_like_page_chrome(cleaned):
        return False
    return True


def _is_job_board_name(value: str | None) -> bool:
    cleaned = (value or "").strip().lower()
    return cleaned in JOB_BOARD_SITE_NAMES


def _looks_like_role(value: str | None) -> bool:
    """Use a conservative role-word hint for legacy title selection, not authoritative
    classification.
    """
    lowered = (value or "").lower()
    role_words = (
        "engineer",
        "developer",
        "designer",
        "manager",
        "analyst",
        "specialist",
        "director",
        "coordinator",
        "intern",
        "scientist",
        "architect",
        "lead",
        "associate",
        "product",
        "sales",
        "marketing",
        "recruiter",
    )
    return any(word in lowered for word in role_words)


def _looks_like_page_chrome(value: str) -> bool:
    lowered = value.strip().lower()
    return (
        lowered in {"careers", "jobs", "job search", "home", "apply now"}
        or len(lowered) < 3
    )


def _description_if_job_like(value: str | None, min_length: int = 80) -> str | None:
    """Require enough role-related content before accepting a generic page description."""
    text = _clean_text(value)
    if not text or len(text) < min_length:
        return None
    lowered = text.lower()
    job_terms = (
        "responsibilities",
        "requirements",
        "qualifications",
        "about the role",
        "you will",
        "we are looking",
        "experience",
        "skills",
        "build",
        "manage",
        "develop",
        "design",
        "portfolio",
        "role owns",
    )
    if not any(term in lowered for term in job_terms):
        return None
    return text


def _first_location_like(text: str | None) -> str | None:
    """Pick a remote/region-like segment from mixed legacy category text."""
    if not text:
        return None
    parts = [part.strip() for part in re.split(r"[\n|•]+", text) if part.strip()]
    for part in parts:
        lowered = part.lower()
        if "remote" in lowered:
            return part
        if re.search(r"\b[A-Z][a-zA-Z .'-]+,\s*[A-Z]{2}\b", part):
            return part
    return None


def _location_from_json_ld(posting: dict[str, Any]) -> str | None:
    """Prefer explicit remote eligibility for remote roles and keep complete locations
    within the field limit.
    """
    eligibility = posting.get("applicantLocationRequirements")
    is_remote = (
        _work_arrangement_from_text(
            _as_text(_first_value(posting.get("jobLocationType")))
        )
        == WorkArrangement.REMOTE
    )
    locations = (
        (eligibility if is_remote else None)
        or posting.get("jobLocation")
        or eligibility
    )
    values = locations if isinstance(locations, list) else [locations]
    names: list[str] = []
    for location in values:
        name = None
        if isinstance(location, str):
            name = _clean_text(location)
        elif isinstance(location, dict):
            address = _first_value(location.get("address"))
            if isinstance(address, str):
                name = _clean_text(address)
            elif isinstance(address, dict):
                parts = []
                for key in ("addressLocality", "addressRegion", "addressCountry"):
                    value = _first_value(address.get(key))
                    if isinstance(value, dict):
                        value = _first_value(value.get("name"))
                    part = _as_text(value)
                    if part and part not in parts:
                        parts.append(part)
                name = ", ".join(parts)
            else:
                name = _as_text(_first_value(location.get("name")))
        if name and name not in names:
            names.append(name)
    # Keep complete locations rather than truncating a city halfway through.
    result: list[str] = []
    for name in names:
        if len("; ".join([*result, name])) <= 200:
            result.append(name)
    return "; ".join(result) or None


def _work_arrangement_from_text(text: str | None) -> WorkArrangement | None:
    """Accept a single unnegated arrangement; conflicting patterns remain unset."""
    if not text:
        return None
    lowered = text.lower()
    found = []
    for pattern, arrangement in (
        (r"\bhybrid\b", WorkArrangement.HYBRID),
        (r"\b(?:remote|work from home|telecommute)\b", WorkArrangement.REMOTE),
        (r"\b(?:onsite|on-site|on site|in office|in person)\b", WorkArrangement.ONSITE),
    ):
        if re.search(pattern, lowered) and not re.search(
            r"\b(?:not|no)\s+" + pattern, lowered
        ):
            found.append(arrangement)
    return found[0] if len(found) == 1 else None


def _employment_type_from_text(
    text: str | None, *, contextual: bool = False
) -> EmploymentType | None:
    """Require role context for description hints so past internships do not classify the
    current job.
    """
    if not text:
        return None
    found = [
        kind
        for pattern, kind in (
            (r"\bfull[ _-]?time\b", EmploymentType.FULL_TIME),
            (r"\bpart[ _-]?time\b", EmploymentType.PART_TIME),
            (r"\bintern(?:ship)?\b", EmploymentType.INTERNSHIP),
            (r"\b(?:temporary|temp)\b", EmploymentType.TEMPORARY),
            (r"\bcontract(?:or)?\b", EmploymentType.CONTRACT),
        )
        if re.search(pattern, text, re.I)
        and (
            not contextual
            or re.search(
                pattern + r"\s+(?:role|position|job|employment|opportunity)\b",
                text,
                re.I,
            )
            or re.search(
                r"\b(?:role|position|job|employment type)\s*(?:is|will be|:)?\s*(?:a |an )?"
                + pattern,
                text,
                re.I,
            )
        )
    ]
    return found[0] if len(found) == 1 else None


def _salary_from_text(text: str, *, allow_incomplete: bool = False) -> ExtractedSalary:
    """Parse one supported range without borrowing currency or period from conflicting
    bands.
    """
    text = re.sub(
        r"\bbetween\s+((?:[$€£]\s*|\b(?:USD|CAD|AUD|EUR|GBP)\s*)?\d[\d,]*(?:\.\d+)?\s*[kK]?)\s+and\s+",
        r"\1 - ",
        text,
        flags=re.I,
    )
    empty: ExtractedSalary = {
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
    }
    currencies = set(re.findall(r"\b(?:USD|CAD|AUD|EUR|GBP)\b", text.upper()))
    if "€" in text:
        currencies.add("EUR")
    if "£" in text:
        currencies.add("GBP")
    periods = {
        period
        for word in re.findall(
            r"\b(?:hour(?:ly)?|month(?:ly)?|year(?:ly)?|annual(?:ly)?)\b", text, re.I
        )
        if (period := _salary_period(word))
    }
    if (
        len(currencies) > 1
        or len(periods) > 1
        or (not allow_incomplete and (not currencies or not periods))
    ):
        return empty
    matches = list(
        re.finditer(
            r"(?:[$€£]\s*|\b(?:USD|CAD|AUD|EUR|GBP)\s*)?(\d[\d,]*(?:\.\d+)?)\s*([kK])?\s*(?:[-–—]|to)\s*(?:[$€£]\s*)?(\d[\d,]*(?:\.\d+)?)\s*([kK])?",
            text,
        )
    )
    if len(matches) != 1:
        return empty
    match = matches[0]
    minimum = _decimal(match[1].replace(",", ""))
    maximum = _decimal(match[3].replace(",", ""))
    if minimum is None or maximum is None:
        return empty
    return {
        "salary_min": minimum * (1000 if match[2] else 1),
        "salary_max": maximum * (1000 if match[4] else 1),
        "salary_currency": next(iter(currencies), None),
        "salary_period": next(iter(periods), None),
    }


def _salary_from_json_ld(value: Any) -> ExtractedSalary:
    """Read structured compensation amounts and units without guessing missing offer
    evidence.
    """
    salary: ExtractedSalary = {
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
    }
    if not isinstance(value, dict):
        return salary
    currency = _as_text(_first_value(value.get("currency")))
    if currency and len(currency) == 3:
        salary["salary_currency"] = currency.upper()
    salary_value = _first_value(value.get("value"))
    if isinstance(salary_value, dict):
        for key, field_name in (("minValue", "salary_min"), ("maxValue", "salary_max")):
            amount = _first_value(salary_value.get(key))
            parsed_amount = _decimal(
                amount
                if amount is not None
                else _first_value(salary_value.get("value"))
            )
            if field_name == "salary_min":
                salary["salary_min"] = parsed_amount
            else:
                salary["salary_max"] = parsed_amount
        salary["salary_period"] = _salary_period(
            _as_text(_first_value(salary_value.get("unitText")))
        )
    else:
        amount = _decimal(salary_value)
        salary["salary_min"] = amount
        salary["salary_max"] = amount
    return salary


def _decimal(value: Any) -> Decimal | None:
    text = _as_text(value)
    if not text:
        return None
    try:
        amount = Decimal(text)
        return amount if amount.is_finite() and amount >= 0 else None
    except InvalidOperation:
        return None


def _salary_period(value: str | None) -> SalaryPeriod | None:
    """Normalize recognized pay units to the API enum; unsupported units remain absent."""
    if not value:
        return None
    lowered = value.lower()
    if lowered in {"hour", "hourly", "h"}:
        return SalaryPeriod.HOURLY
    if lowered in {"month", "monthly"}:
        return SalaryPeriod.MONTHLY
    if lowered in {"year", "yearly", "annual", "annually"}:
        return SalaryPeriod.YEARLY
    return None


def _warnings_for(
    fields: JobPostingAutofillFields, existing: list[str], skipped: list[str]
) -> list[str]:
    """Explain missing/skipped proposals so partial extraction remains reviewable rather
    than silently complete.
    """
    dumped = fields.model_dump(exclude_none=True)
    warnings = list(dict.fromkeys(existing))
    if not dumped:
        warnings.append(
            "We could not find high-confidence job details on this page. You can still fill the form manually."
        )
        return warnings
    if skipped:
        warnings.append(
            "Some low-confidence guesses were skipped instead of autofilled."
        )
    if not fields.job_title:
        warnings.append("We could not confidently find the job title.")
    if not fields.company_name:
        warnings.append("We could not confidently find the company name.")
    if not fields.location:
        warnings.append("We could not confidently find the location.")
    if not fields.job_description:
        warnings.append("We could not find a readable job description.")
    if not fields.employment_type:
        warnings.append(
            "This posting does not clearly state an employment type. Please choose it manually."
        )
    return warnings


def _limited(value: str | None, max_length: int) -> str | None:
    if value is None:
        return None
    return value[:max_length]

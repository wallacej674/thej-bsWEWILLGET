"""Download one job board's postings from its hiring system's public API.

``fetch_board`` returns either a complete ``BoardSnapshot`` or a ``BoardFailure``,
never a partial list: the sync closes postings a snapshot no longer lists, so a
half-read board must not look like a board whose jobs closed.

Facts behind the rules here (research ticket "Job board API terms, rate limits and
caching"): every provider answers ``If-None-Match`` with 304 when nothing changed;
a missing board is a 404; Lever keeps EU boards on a separate host, so a Lever board
is missing only when both hosts say 404; 429, 5xx, timeouts and unexpected bodies are
temporary and must never close postings.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from app.core.enums import EmploymentType, JobBoardProvider, WorkArrangement

USER_AGENT = (
    "ApplyHuddle job discovery (+https://github.com/wallacej674/thej-bsWEWILLGET)"
)
TIMEOUT = httpx.Timeout(30.0, connect=10.0)
MAX_DESCRIPTION_CHARS = 20_000
# Board tokens are path segments chosen by each company; anything else is refused
# before a request is built.
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
_BLOCK_END = re.compile(
    r"<\s*(?:br\s*/?|/p|/div|/h[1-6]|/ul|/ol|/tr|/table|/section|/blockquote)\s*>",
    re.I,
)
_LIST_ITEM = re.compile(r"<\s*li(?:\s[^>]*)?>", re.I)


@dataclass(frozen=True)
class RawPosting:
    """One posting as the board lists it, before classification."""

    external_id: str
    title: str
    url: str
    location: str
    department: str | None
    description: str
    posted_at: datetime | None
    stated_arrangement: WorkArrangement | None = None
    stated_employment: EmploymentType | None = None
    # The last day to apply, when the board has a field for it.
    stated_deadline: date | None = None


@dataclass(frozen=True)
class BoardSnapshot:
    """Every posting the board lists now, or ``not_modified`` when the board answered
    304 to the stored ETag (its postings are unchanged since the last snapshot).
    """

    postings: tuple[RawPosting, ...]
    etag: str | None
    not_modified: bool = False


@dataclass(frozen=True)
class BoardFailure:
    """Why a board couldn't be read. ``not_found`` means the board itself is gone or
    misspelled; ``temporary`` and ``bad_response`` are worth retrying next run.
    """

    reason: Literal["not_found", "temporary", "bad_response"]
    detail: str


BoardResult = BoardSnapshot | BoardFailure


def html_to_text(markup: str) -> str:
    """Turn a posting's HTML description into plain text with paragraph breaks."""
    marked = _LIST_ITEM.sub("\n• ", _BLOCK_END.sub("\n", markup))
    tree = HTMLParser(marked)
    tree.strip_tags(["script", "style", "noscript", "template"])
    body = tree.body
    text = body.text(separator="") if body is not None else ""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return collapsed[:MAX_DESCRIPTION_CHARS]


def _timestamp(value: Any) -> datetime | None:
    """Parse an ISO-8601 string or epoch milliseconds into an aware UTC datetime."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value / 1000, tz=UTC)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def _day(value: Any) -> date | None:
    """The calendar day of an ISO-8601 timestamp, as its own time zone counts it."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _text(value: Any, limit: int) -> str:
    """Return a trimmed string field, or empty when the board sent something else."""
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def _greenhouse_postings(payload: Any) -> tuple[RawPosting, ...] | None:
    """Read Greenhouse's ``{"jobs": [...]}``; None when the shape is unexpected."""
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(jobs, list):
        return None
    postings = []
    for job in jobs:
        if not isinstance(job, dict) or job.get("id") is None:
            return None
        location = job.get("location")
        departments = job.get("departments")
        department = (
            _text(departments[0].get("name"), 200) or None
            if isinstance(departments, list)
            and departments
            and isinstance(departments[0], dict)
            else None
        )
        # Greenhouse sends the description HTML-escaped.
        content = job.get("content")
        postings.append(
            RawPosting(
                external_id=str(job["id"])[:100],
                title=_text(job.get("title"), 300),
                url=_text(job.get("absolute_url"), 2048),
                location=_text(
                    location.get("name") if isinstance(location, dict) else None, 300
                ),
                department=department,
                description=html_to_text(html.unescape(content))
                if isinstance(content, str)
                else "",
                posted_at=_timestamp(job.get("first_published"))
                or _timestamp(job.get("updated_at")),
                stated_deadline=_day(job.get("application_deadline")),
            )
        )
    return tuple(postings)


_LEVER_ARRANGEMENT = {
    "remote": WorkArrangement.REMOTE,
    "hybrid": WorkArrangement.HYBRID,
    "on-site": WorkArrangement.ONSITE,
    "onsite": WorkArrangement.ONSITE,
}


def _lever_employment(commitment: str) -> EmploymentType | None:
    """Map Lever's free-text commitment ("Full-time", "Intern") to an employment type."""
    value = commitment.lower()
    for words, employment in (
        (("intern",), EmploymentType.INTERNSHIP),
        (("part-time", "part time"), EmploymentType.PART_TIME),
        (("contract", "contractor"), EmploymentType.CONTRACT),
        (("temporary", "temp "), EmploymentType.TEMPORARY),
        (("full-time", "full time", "permanent"), EmploymentType.FULL_TIME),
    ):
        if any(word in value for word in words):
            return employment
    return None


def _lever_postings(payload: Any) -> tuple[RawPosting, ...] | None:
    """Read Lever's list of postings; None when the shape is unexpected."""
    if not isinstance(payload, list):
        return None
    postings = []
    for job in payload:
        if not isinstance(job, dict) or not isinstance(job.get("id"), str):
            return None
        categories = job.get("categories")
        categories = categories if isinstance(categories, dict) else {}
        description = job.get("description")
        lists = job.get("lists")
        sections = [description] if isinstance(description, str) else []
        for item in lists if isinstance(lists, list) else []:
            if isinstance(item, dict):
                sections.append(
                    f"<h3>{item.get('text', '')}</h3>{item.get('content', '')}"
                )
        additional = job.get("additional")
        if isinstance(additional, str):
            sections.append(additional)
        workplace = job.get("workplaceType")
        postings.append(
            RawPosting(
                external_id=job["id"][:100],
                title=_text(job.get("text"), 300),
                url=_text(job.get("hostedUrl"), 2048),
                location=_text(categories.get("location"), 300),
                department=_text(categories.get("team"), 200) or None,
                description=html_to_text("".join(sections)),
                posted_at=_timestamp(job.get("createdAt")),
                stated_arrangement=_LEVER_ARRANGEMENT.get(workplace)
                if isinstance(workplace, str)
                else None,
                stated_employment=_lever_employment(
                    _text(categories.get("commitment"), 100)
                ),
            )
        )
    return tuple(postings)


def _board_urls(provider: JobBoardProvider, token: str) -> list[str]:
    """The URLs to try in order; a later URL is tried only after a 404."""
    if provider == JobBoardProvider.GREENHOUSE:
        return [f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"]
    return [
        f"https://api.lever.co/v0/postings/{token}?mode=json",
        f"https://api.eu.lever.co/v0/postings/{token}?mode=json",
    ]


_PARSERS: dict[JobBoardProvider, Callable[[Any], tuple[RawPosting, ...] | None]] = {
    JobBoardProvider.GREENHOUSE: _greenhouse_postings,
    JobBoardProvider.LEVER: _lever_postings,
}


def fetch_board(
    client: httpx.Client,
    provider: JobBoardProvider,
    token: str,
    *,
    etag: str | None = None,
) -> BoardResult:
    """Download a whole board, or say why it couldn't be read."""
    if not _TOKEN.fullmatch(token):
        return BoardFailure("not_found", "The board name isn't a valid board token.")
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if etag:
        headers["If-None-Match"] = etag
    for url in _board_urls(provider, token):
        try:
            response = client.get(url, headers=headers, timeout=TIMEOUT)
        except httpx.HTTPError as error:
            return BoardFailure("temporary", f"{type(error).__name__} from {url}")
        if response.status_code == 404:
            continue
        if response.status_code == 304:
            return BoardSnapshot((), etag, not_modified=True)
        if response.status_code != 200:
            return BoardFailure("temporary", f"HTTP {response.status_code} from {url}")
        try:
            payload = response.json()
        except ValueError:
            return BoardFailure("bad_response", f"Invalid JSON from {url}")
        postings = _PARSERS[provider](payload)
        if postings is None:
            return BoardFailure("bad_response", f"Unexpected response shape from {url}")
        return BoardSnapshot(postings, response.headers.get("ETag"))
    return BoardFailure("not_found", "The board returned 404 (missing or renamed).")

"""Resolve supported public board links to posting keys without making network calls.

Unknown hosts, incomplete board identities, and nonstandard ports retain their full
normalized URL. A job number without its board is never enough to merge postings.
"""

import re
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import UUID

from app.core.url_normalization import normalize_job_posting_url

_BOARD = re.compile(r"[A-Za-z0-9_.-]{1,200}\Z")


def resolve_posting_key(value: str) -> str | None:
    """Return provider:board:job for known board URL forms, or None when uncertain."""
    parsed = urlsplit(normalize_job_posting_url(value))
    if parsed.port not in {None, 80 if parsed.scheme == "http" else 443}:
        return None
    host = parsed.hostname or ""
    parts = [unquote(part) for part in parsed.path.split("/") if part]
    board: str | None = None
    external_id: str | None = None
    provider: str | None = None
    if host in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
        if len(parts) in {3, 4} and parts[1] == "jobs":
            if len(parts) == 3 or parts[3] in {"apply", "application"}:
                board, external_id = parts[0], parts[2]
        elif parts == ["embed", "job_app"]:
            query = parse_qs(parsed.query)
            boards, tokens = query.get("for", []), query.get("token", [])
            if len(boards) == len(tokens) == 1:
                board, external_id = boards[0], tokens[0]
        if external_id is not None:
            if not external_id.isascii() or not external_id.isdigit():
                return None
            external_id = external_id.lstrip("0") or "0"
        provider = "greenhouse"
    elif host in {"jobs.lever.co", "jobs.eu.lever.co", "jobs.ashbyhq.com"}:
        if len(parts) not in {2, 3} or (
            len(parts) == 3 and parts[2] not in {"apply", "application"}
        ):
            return None
        board = parts[0]
        try:
            external_id = str(UUID(parts[1]))
        except ValueError:
            return None
        provider = "ashby" if host == "jobs.ashbyhq.com" else "lever"
    if (
        provider is None
        or board is None
        or external_id is None
        or _BOARD.fullmatch(board) is None
    ):
        return None
    key = f"{provider}:{board}:{external_id}"
    return key if len(key) <= 300 else None


def posting_identity(value: str) -> str:
    """Use the posting key when known, otherwise preserve the normalized URL."""
    return resolve_posting_key(value) or normalize_job_posting_url(value)

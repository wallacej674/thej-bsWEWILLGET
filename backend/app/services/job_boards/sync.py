"""Record one board download: store its software postings, close the ones a complete
download no longer lists, and keep the board's health so failures are visible.

A failure never closes postings: only a complete snapshot can show that a job is gone.
Every function here expects the caller's transaction to have called
``allow_job_sync``; the sync command does that once per board.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

import httpx
from sqlalchemy.orm import Session

from app.models.job_board import JobBoard
from app.repositories.posting_repository import PostingRepository
from app.services.job_boards.classifier import CLASSIFIER_VERSION, classify
from app.services.job_boards.deadline import StatedDeadline, deadline_from_text
from app.services.job_boards.fetch import BoardFailure, BoardResult, RawPosting
from app.services.job_boards.seed import SEED_BOARDS

repository = PostingRepository()
# Lever's robots.txt asks for one second between requests; the same pace is polite
# to every provider and keeps a full run of the seed boards under a minute.
REQUEST_GAP_SECONDS = 1.0
# How long a closed posting is kept, hidden, in case the board lists the job again.
CLOSED_RETENTION = timedelta(days=90)


@dataclass(frozen=True)
class BoardOutcome:
    """What one board's download changed, for the command's report."""

    board: str
    status: Literal["updated", "unchanged", "failed"]
    added: int = 0
    kept: int = 0
    closed: int = 0
    skipped: int = 0
    detail: str | None = None


def board_label(board: JobBoard) -> str:
    """Name a board the way people and logs refer to it, such as ``greenhouse:stripe``."""
    return f"{board.provider}:{board.token}"


def usable_etag(board: JobBoard) -> str | None:
    """Send the stored ETag only if the current classifier produced the stored postings;
    otherwise download in full so every posting is reclassified.
    """
    return board.etag if board.classifier_version == CLASSIFIER_VERSION else None


def ensure_seed_boards(session: Session) -> None:
    """Add any seed board that isn't recorded yet."""
    repository.add_missing_boards(session, SEED_BOARDS)


def _deadline(posting: RawPosting) -> StatedDeadline | None:
    """The board's own deadline field when it has one, else the one in the description."""
    if posting.stated_deadline is not None:
        return StatedDeadline(posting.stated_deadline)
    posted_on = posting.posted_at.date() if posting.posted_at else None
    return deadline_from_text(posting.description, posted_on)


def _row(board: JobBoard, posting: RawPosting) -> dict[str, object] | None:
    """Turn a listed posting into a stored row, or None if it isn't a software role."""
    if not posting.title or not posting.url:
        return None
    facts = classify(
        posting.title,
        posting.location,
        stated_arrangement=posting.stated_arrangement,
        stated_employment=posting.stated_employment,
    )
    if not facts.is_software:
        return None
    deadline = _deadline(posting)
    return {
        "board_id": board.id,
        "external_id": posting.external_id,
        "posting_key": f"{board.provider}:{board.token}:{posting.external_id}",
        "company_name": board.company_name,
        "title": posting.title,
        "location": posting.location or "Not stated",
        "department": posting.department,
        "url": posting.url,
        "description": posting.description,
        "level": facts.level,
        "work_arrangement": facts.work_arrangement,
        "employment_type": facts.employment_type,
        "classifier_version": CLASSIFIER_VERSION,
        "posted_at": posting.posted_at,
        "application_deadline": deadline.day if deadline else None,
        "deadline_may_change": deadline.may_change if deadline else False,
    }


def record_board_result(
    session: Session, board: JobBoard, result: BoardResult, now: datetime
) -> BoardOutcome:
    """Apply one download's result to the board and its postings."""
    label = board_label(board)
    board.last_checked_at = now
    if isinstance(result, BoardFailure):
        board.consecutive_failures += 1
        board.last_error = f"{result.reason}: {result.detail}"[:500]
        return BoardOutcome(label, "failed", detail=board.last_error)

    board.consecutive_failures = 0
    board.last_error = None
    board.last_succeeded_at = now
    if result.not_modified:
        kept = repository.mark_seen(session, board.id, now)
        return BoardOutcome(label, "unchanged", kept=kept)

    rows: dict[str, dict[str, object]] = {}
    for posting in result.postings:
        row = _row(board, posting)
        # A board listing the same job twice keeps the first copy.
        if row is not None and posting.external_id not in rows:
            rows[posting.external_id] = row
    added, kept = repository.upsert_postings(session, list(rows.values()), now)
    closed = repository.close_missing(session, board.id, rows.keys(), now)
    board.etag = result.etag
    board.classifier_version = CLASSIFIER_VERSION
    return BoardOutcome(
        label,
        "updated",
        added=added,
        kept=kept,
        closed=closed,
        skipped=len(result.postings) - len(rows),
    )


def delete_long_closed(session: Session, now: datetime) -> int:
    """Delete postings whose board stopped listing them longer than the retention ago."""
    return repository.delete_closed_before(session, now - CLOSED_RETENTION)


class HostPacer:
    """An httpx request hook that waits so requests to one host are a gap apart."""

    def __init__(
        self,
        gap: float = REQUEST_GAP_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._gap = gap
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def __call__(self, request: httpx.Request) -> None:
        host = request.url.host
        previous = self._last.get(host)
        if previous is not None:
            wait = previous + self._gap - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last[host] = self._clock()

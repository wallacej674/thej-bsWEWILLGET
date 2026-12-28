"""Download every active job board and update the postings the Jobs page shows.

Production runs every six hours through the private Vercel schedule. Run by hand:

    python -m app.commands.sync_job_boards
    python -m app.commands.sync_job_boards --board greenhouse:stripe

Boards are downloaded one at a time, a second apart per host. Each board is recorded
in its own transaction, so one failing board never undoes another. Safe to run
repeatedly: an unchanged board answers 304 and nothing is rewritten. A full run ends by
deleting postings that closed more than 90 days ago.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import datetime

import httpx
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import JobBoardProvider
from app.core.time import utc_now
from app.db.row_security import allow_job_sync
from app.db.session import get_session_factory
from app.models.job_board import JobBoard
from app.repositories.posting_repository import PostingRepository
from app.services.job_boards.fetch import fetch_board
from app.services.job_boards.sync import (
    BoardOutcome,
    HostPacer,
    board_label,
    delete_long_closed,
    ensure_seed_boards,
    record_board_result,
    usable_etag,
)

repository = PostingRepository()


def sync_boards(
    session_factory: sessionmaker[Session],
    client: httpx.Client,
    *,
    only: set[str] | None = None,
    now: Callable[[], datetime] = utc_now,
) -> list[BoardOutcome]:
    """Download each active board (or only the named ones) and record the results."""
    outcomes: list[BoardOutcome] = []
    with session_factory() as session:
        with session.begin():
            allow_job_sync(session)
            ensure_seed_boards(session)
            boards: list[JobBoard] = [
                board
                for board in repository.active_boards(session)
                if only is None or board_label(board) in only
            ]
        for board in boards:
            result = fetch_board(
                client,
                JobBoardProvider(board.provider),
                board.token,
                etag=usable_etag(board),
            )
            with session.begin():
                allow_job_sync(session)
                session.add(board)
                outcomes.append(record_board_result(session, board, result, now()))
    return outcomes


def remove_long_closed(
    session_factory: sessionmaker[Session], *, now: Callable[[], datetime] = utc_now
) -> int:
    """Delete postings closed past their retention, apart from any board's transaction,
    and report how many went."""
    with session_factory() as session, session.begin():
        allow_job_sync(session)
        removed = delete_long_closed(session, now())
    print(f"{removed} long-closed postings deleted.")
    return removed


def _report(outcome: BoardOutcome) -> str:
    """One line per board for the command's output."""
    if outcome.status == "failed":
        return f"{outcome.board:<28} failed     {outcome.detail}"
    if outcome.status == "unchanged":
        return f"{outcome.board:<28} unchanged  {outcome.kept} open"
    return (
        f"{outcome.board:<28} updated    {outcome.added} new, {outcome.kept} kept, "
        f"{outcome.closed} closed, {outcome.skipped} not software"
    )


def report_outcomes(outcomes: list[BoardOutcome]) -> int:
    """Print the per-board report and return how many downloads failed."""
    for outcome in outcomes:
        print(_report(outcome))
    failed = sum(outcome.status == "failed" for outcome in outcomes)
    print(f"{len(outcomes)} boards, {failed} failed.")
    return failed


def main() -> None:
    """Parse options, run the sync against the configured database, and report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--board",
        action="append",
        metavar="PROVIDER:TOKEN",
        help="Sync only this board, such as greenhouse:stripe (repeatable).",
    )
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit unsuccessfully if any board fails, while keeping successful updates.",
    )
    args = parser.parse_args()
    with httpx.Client(event_hooks={"request": [HostPacer()]}) as client:
        outcomes = sync_boards(
            get_session_factory(), client, only=set(args.board) if args.board else None
        )
    failed = report_outcomes(outcomes)
    if not args.board:
        remove_long_closed(get_session_factory())
    if failed and (args.fail_on_error or failed == len(outcomes)):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

"""Scheduled runs report partial failures without changing the manual command default."""

import pytest

from app.commands import sync_job_boards
from app.services.job_boards.sync import BoardOutcome


@pytest.mark.parametrize(
    ("strict", "statuses", "exit_code"),
    [
        (False, ["updated", "failed"], 0),
        (True, ["updated", "failed"], 1),
        (True, ["updated", "unchanged"], 0),
        (False, ["failed", "failed"], 1),
    ],
)
def test_sync_exit_status_reports_failures(
    monkeypatch, capsys, strict, statuses, exit_code
) -> None:
    outcomes = [
        BoardOutcome(f"greenhouse:board{index}", status, detail="HTTP 503")
        for index, status in enumerate(statuses)
    ]
    monkeypatch.setattr(
        "sys.argv", ["sync_job_boards", *(["--fail-on-error"] if strict else [])]
    )
    monkeypatch.setattr(sync_job_boards, "get_session_factory", lambda: None)
    monkeypatch.setattr(
        sync_job_boards, "sync_boards", lambda *args, **kwargs: outcomes
    )
    cleanups: list[object] = []
    monkeypatch.setattr(sync_job_boards, "remove_long_closed", cleanups.append)

    if exit_code:
        with pytest.raises(SystemExit) as error:
            sync_job_boards.main()
        assert error.value.code == exit_code
    else:
        sync_job_boards.main()

    report = capsys.readouterr().out
    assert f"2 boards, {statuses.count('failed')} failed." in report
    assert all(outcome.board in report for outcome in outcomes)
    # A failing board doesn't hold up the cleanup of long-closed postings.
    assert len(cleanups) == 1


def test_syncing_named_boards_skips_the_cleanup(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["sync_job_boards", "--board", "greenhouse:one"])
    monkeypatch.setattr(sync_job_boards, "get_session_factory", lambda: None)
    monkeypatch.setattr(
        sync_job_boards,
        "sync_boards",
        lambda *args, **kwargs: [BoardOutcome("greenhouse:one", "updated")],
    )
    cleanups: list[object] = []
    monkeypatch.setattr(sync_job_boards, "remove_long_closed", cleanups.append)

    sync_job_boards.main()

    assert cleanups == []

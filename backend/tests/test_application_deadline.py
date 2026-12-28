"""Applications say what their posting states about its deadline, as the Jobs page does:
from the downloaded posting with the same link when there is one, otherwise from the
description the member saved."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.enums import JobBoardProvider
from app.core.time import application_today
from app.db.row_security import allow_job_sync
from app.models.job_board import JobBoard
from app.services.job_boards.fetch import BoardSnapshot, RawPosting
from app.services.job_boards.sync import record_board_result

LINK = "https://boards.example/jobs/1"
NOW = datetime.now(UTC)


def words(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def on(days: int) -> date:
    return application_today() + timedelta(days=days)


@pytest.fixture
def applications(api_client, shared_workspace, active_member):
    """Call the applications API as the active member."""

    def call(method: str, path: str = "", **payload):
        response = api_client.request(
            method,
            f"/api/v1/workspaces/{shared_workspace.id}/applications{path}",
            headers={"X-User-Id": str(active_member.id)},
            json=payload or None,
        )
        assert response.status_code in (200, 201), response.text
        return response.json()

    return call


def details(**changes) -> dict:
    return {
        "company_name": "Example",
        "job_title": "Engineer",
        "job_posting_url": LINK,
        "location": "Remote",
        "work_arrangement": "remote",
        "employment_type": "full_time",
    } | changes


def stated(day: date | None, availability: str, may_change: bool = False) -> dict:
    return {
        "application_deadline": day.isoformat() if day else None,
        "deadline_may_change": may_change,
        "availability": availability,
    }


@pytest.fixture
def download(database_session: Session):
    """Record what the job board lists for the application's link, as the sync does."""
    allow_job_sync(database_session)
    board = JobBoard(
        provider=JobBoardProvider.GREENHOUSE, token="example", company_name="Example"
    )
    database_session.add(board)
    database_session.flush()

    def record(*, listed: bool = True, **changes) -> None:
        values = {
            "external_id": "1",
            "title": "Software Engineer",
            "url": LINK,
            "location": "Remote - US",
            "department": None,
            "description": "Build things.",
            "posted_at": NOW - timedelta(days=5),
        } | changes
        postings = (RawPosting(**values),) if listed else ()
        allow_job_sync(database_session)
        record_board_result(database_session, board, BoardSnapshot(postings, None), NOW)
        database_session.commit()

    return record


@pytest.mark.parametrize(
    ("description", "applied", "expected"),
    [
        (None, 0, stated(None, "open")),
        ("Build things.", -90, stated(None, "open")),
        ("Build things.", -91, stated(None, "may_be_closed")),
        (f"Please apply by {words(on(9))}.", -200, stated(on(9), "open")),
        (f"Please apply by {words(on(0))}.", -3, stated(on(0), "open")),
        (f"Please apply by {words(on(-1))}.", -3, stated(on(-1), "deadline_passed")),
        # Applied after the deadline, while the job was still listed.
        (f"Please apply by {words(on(-9))}.", -3, stated(on(-9), "deadline_passed")),
        (
            f"Expected to be open. Please apply by {words(on(9))}, subject to change.",
            0,
            stated(on(9), "open", may_change=True),
        ),
    ],
)
def test_the_saved_description_states_the_deadline(
    applications, description, applied, expected
) -> None:
    created = applications(
        "POST",
        **details(
            job_description=description, application_date=on(applied).isoformat()
        ),
    )

    assert created["deadline"] == expected
    assert applications("GET")["items"][0]["deadline"] == expected
    assert applications("GET", f"/{created['id']}")["deadline"] == expected


def test_editing_the_description_changes_the_deadline(applications) -> None:
    created = applications("POST", **details())

    updated = applications(
        "PATCH",
        f"/{created['id']}",
        job_description=f"Application deadline: {words(on(9))}",
    )

    assert updated["deadline"] == stated(on(9), "open")


def test_the_job_board_outranks_the_saved_description(applications, download) -> None:
    download(stated_deadline=on(20), posted_at=NOW - timedelta(days=120))
    # A shared link often carries tracking parameters.
    created = applications(
        "POST",
        **details(
            job_posting_url=f"{LINK}?utm_source=newsletter",
            job_description=f"Please apply by {words(on(9))}.",
        ),
    )
    assert created["deadline"] == stated(on(20), "open")

    # The board states none: the member's own description still counts.
    download(posted_at=NOW - timedelta(days=120))
    assert applications("GET")["items"][0]["deadline"] == stated(on(9), "open")


def test_age_counts_from_when_the_board_posted_the_job(applications, download) -> None:
    download(posted_at=NOW - timedelta(days=120))

    created = applications("POST", **details(job_description="Build things."))

    assert created["deadline"] == stated(None, "may_be_closed")


def test_a_job_its_board_dropped_is_closed_until_it_is_listed_again(
    applications, download
) -> None:
    download(stated_deadline=on(20))
    applications("POST", **details())

    download(listed=False)
    assert applications("GET")["items"][0]["deadline"] == stated(on(20), "closed")

    download(stated_deadline=on(20))
    assert applications("GET")["items"][0]["deadline"] == stated(on(20), "open")


def test_applying_too_carries_the_deadline_over(
    api_client, applications, shared_workspace, second_active_member
) -> None:
    source = applications(
        "POST", **details(job_description=f"Please apply by {words(on(9))}.")
    )

    copied = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{source['id']}/apply-too",
        headers={"X-User-Id": str(second_active_member.id)},
    )

    assert copied.json()["deadline"] == stated(on(9), "open")

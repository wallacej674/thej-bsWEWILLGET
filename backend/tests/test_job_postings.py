"""Job Discovery postings: how a board download is recorded, the postings API, and the
row security that lets members read postings while only the sync writes them."""

from datetime import UTC, date, datetime, time, timedelta

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.commands.sync_job_boards import remove_long_closed, sync_boards
from app.core.enums import JobBoardProvider
from app.core.time import application_today
from app.db.row_security import allow_job_sync, set_workspace_actor
from app.models.job_board import JobBoard
from app.models.job_posting import JobPosting
from app.models.posting_ai_analysis import PostingAiAnalysis
from app.services.job_boards.classifier import CLASSIFIER_VERSION
from app.services.job_boards.fetch import BoardFailure, BoardSnapshot, RawPosting
from app.services.job_boards.seed import SEED_BOARDS
from app.services.job_boards.sync import (
    CLOSED_RETENTION,
    delete_long_closed,
    record_board_result,
    usable_etag,
)
from tests.test_workspace_rls import runtime_role

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def raw(external_id: str, title: str = "Software Engineer", **changes) -> RawPosting:
    values = {
        "external_id": external_id,
        "title": title,
        "url": f"https://boards.example/jobs/{external_id}",
        "location": "Remote - US",
        "department": "Engineering",
        "description": "Build things.",
        "posted_at": NOW
        - timedelta(days=int(external_id) if external_id.isdigit() else 0),
    }
    return RawPosting(**(values | changes))


@pytest.fixture
def board(database_session: Session) -> JobBoard:
    allow_job_sync(database_session)
    board = JobBoard(
        provider=JobBoardProvider.GREENHOUSE, token="example", company_name="Example"
    )
    database_session.add(board)
    database_session.flush()
    return board


def open_titles(session: Session, board: JobBoard) -> list[str]:
    return list(
        session.scalars(
            select(JobPosting.title)
            .where(JobPosting.board_id == board.id, JobPosting.closed_at.is_(None))
            .order_by(JobPosting.external_id)
        )
    )


def snapshot(*postings: RawPosting, etag: str | None = '"v1"') -> BoardSnapshot:
    return BoardSnapshot(tuple(postings), etag)


# Recording downloads


def test_a_snapshot_stores_only_software_postings(database_session, board) -> None:
    outcome = record_board_result(
        database_session,
        board,
        snapshot(raw("1"), raw("2", "Solutions Engineer"), raw("3", "Data Scientist")),
        NOW,
    )

    assert (outcome.status, outcome.added, outcome.skipped) == ("updated", 2, 1)
    assert open_titles(database_session, board) == [
        "Software Engineer",
        "Data Scientist",
    ]
    stored = database_session.scalar(
        select(JobPosting).where(JobPosting.external_id == "1")
    )
    assert stored.posting_key == "greenhouse:example:1"
    assert stored.work_arrangement == "remote"
    assert stored.classifier_version == CLASSIFIER_VERSION
    assert board.etag == '"v1"' and usable_etag(board) == '"v1"'


def test_a_later_snapshot_closes_what_it_no_longer_lists(
    database_session, board
) -> None:
    record_board_result(database_session, board, snapshot(raw("1"), raw("2")), NOW)

    later = NOW + timedelta(hours=6)
    outcome = record_board_result(
        database_session, board, snapshot(raw("2", "Software Engineer II")), later
    )

    assert (outcome.added, outcome.kept, outcome.closed) == (0, 1, 1)
    assert open_titles(database_session, board) == ["Software Engineer II"]
    first = database_session.scalar(
        select(JobPosting).where(JobPosting.external_id == "1")
    )
    assert first.closed_at == later


def test_a_posting_that_reappears_is_reopened(database_session, board) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)
    record_board_result(database_session, board, snapshot(), NOW + timedelta(hours=6))
    assert open_titles(database_session, board) == []

    record_board_result(
        database_session, board, snapshot(raw("1")), NOW + timedelta(hours=12)
    )

    assert open_titles(database_session, board) == ["Software Engineer"]


def test_a_failed_download_never_closes_postings(database_session, board) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)

    outcome = record_board_result(
        database_session, board, BoardFailure("temporary", "HTTP 503"), NOW
    )

    assert outcome.status == "failed"
    assert board.consecutive_failures == 1
    assert board.last_error == "temporary: HTTP 503"
    assert open_titles(database_session, board) == ["Software Engineer"]


def test_an_unchanged_board_keeps_its_postings_open(database_session, board) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)
    later = NOW + timedelta(hours=6)

    outcome = record_board_result(
        database_session, board, BoardSnapshot((), '"v1"', not_modified=True), later
    )

    assert (outcome.status, outcome.kept) == ("unchanged", 1)
    posting = database_session.scalar(select(JobPosting))
    assert posting.closed_at is None and posting.last_seen_at == later


def test_a_classifier_change_ignores_the_stored_etag(database_session, board) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)
    board.classifier_version = CLASSIFIER_VERSION - 1

    assert usable_etag(board) is None


def test_a_stated_deadline_is_stored_and_follows_the_board(
    database_session, board
) -> None:
    text_deadline = "Applications are intended to be accepted until January 8, 2027."
    stated = raw("1", description=text_deadline)
    record_board_result(
        database_session,
        board,
        snapshot(
            stated,
            # The board's own field wins over the description.
            raw("2", description=text_deadline, stated_deadline=date(2027, 1, 5)),
            raw("3"),
        ),
        NOW,
    )

    def deadlines() -> dict[str, tuple[date | None, bool]]:
        database_session.expire_all()
        return {
            posting.external_id: (
                posting.application_deadline,
                posting.deadline_may_change,
            )
            for posting in database_session.scalars(select(JobPosting))
        }

    assert deadlines() == {
        "1": (date(2027, 1, 8), True),
        "2": (date(2027, 1, 5), False),
        "3": (None, False),
    }

    # The company extends one deadline and drops the other.
    extended = raw("1", description="Application deadline: February 1, 2027")
    record_board_result(
        database_session, board, snapshot(extended, raw("2"), raw("3")), NOW
    )
    assert deadlines() == {
        "1": (date(2027, 2, 1), False),
        "2": (None, False),
        "3": (None, False),
    }


def test_a_passed_deadline_does_not_close_a_posting_the_board_still_lists(
    database_session, board
) -> None:
    passed = raw("1", stated_deadline=date(2026, 12, 1))
    record_board_result(database_session, board, snapshot(passed), NOW)

    record_board_result(
        database_session, board, snapshot(passed), NOW + timedelta(days=30)
    )

    assert open_titles(database_session, board) == ["Software Engineer"]


# Deleting long-closed postings


def test_only_postings_closed_past_the_retention_are_deleted(
    database_session, board
) -> None:
    def ids() -> list[str]:
        return sorted(database_session.scalars(select(JobPosting.external_id)))

    record_board_result(
        database_session, board, snapshot(raw("1"), raw("2"), raw("3")), NOW
    )
    record_board_result(database_session, board, snapshot(raw("2"), raw("3")), NOW)
    record_board_result(
        database_session, board, snapshot(raw("3")), NOW + timedelta(days=1)
    )

    # Closed exactly the retention ago is still kept.
    assert delete_long_closed(database_session, NOW + CLOSED_RETENTION) == 0
    just_after = NOW + CLOSED_RETENTION + timedelta(hours=6)
    assert delete_long_closed(database_session, just_after) == 1
    assert ids() == ["2", "3"]
    # An open posting is never deleted, however old it is.
    assert delete_long_closed(database_session, NOW + timedelta(days=2000)) == 1
    assert ids() == ["3"]


def test_the_sync_login_deletes_a_posting_with_its_private_matches(
    database_session, board, active_member
) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)
    record_board_result(database_session, board, snapshot(), NOW)
    posting = database_session.scalar(select(JobPosting))
    database_session.add(
        PostingAiAnalysis(
            posting_id=posting.id,
            user_id=active_member.id,
            prompt_version="test",
            provider_name="test",
            model_name="test",
            result={},
        )
    )
    database_session.flush()
    later = NOW + CLOSED_RETENTION + timedelta(days=1)

    with runtime_role(database_session):
        # As in production: DELETE on postings only, nothing on members' matches.
        database_session.execute(text("RESET ROLE"))
        database_session.execute(
            text("REVOKE ALL ON posting_ai_analyses FROM applytogether_rls_test")
        )
        database_session.execute(text("SET LOCAL ROLE applytogether_rls_test"))
        # Without the sync's flag, nothing can be deleted.
        database_session.execute(text("SELECT set_config('app.job_sync', '', true)"))
        assert delete_long_closed(database_session, later) == 0

        allow_job_sync(database_session)
        assert delete_long_closed(database_session, later) == 1

    matches = select(func.count()).select_from(PostingAiAnalysis)
    assert database_session.scalar(matches) == 0


def test_the_cleanup_commits_on_its_own_and_reports(
    database_connection, capsys
) -> None:
    factory = sessionmaker(
        bind=database_connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    with factory() as session, session.begin():
        allow_job_sync(session)
        board = JobBoard(
            provider=JobBoardProvider.LEVER, token="example", company_name="Example"
        )
        session.add(board)
        session.flush()
        record_board_result(session, board, snapshot(raw("1")), NOW)
        record_board_result(session, board, snapshot(), NOW)

    later = NOW + CLOSED_RETENTION + timedelta(days=1)
    assert remove_long_closed(factory, now=lambda: later) == 1
    assert "1 long-closed postings deleted." in capsys.readouterr().out
    assert remove_long_closed(factory, now=lambda: later) == 0


def test_the_sync_command_adds_the_seed_boards_and_records_each_one(
    database_connection,
) -> None:
    factory = sessionmaker(
        bind=database_connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    jobs = {
        "jobs": [{"id": 1, "title": "Backend Engineer", "absolute_url": "https://x/1"}]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if "/boards/stripe/" in request.url.path:
            return httpx.Response(200, json=jobs)
        return httpx.Response(503)

    outcomes = sync_boards(
        factory,
        httpx.Client(transport=httpx.MockTransport(handler)),
        only={"greenhouse:stripe", "greenhouse:airbnb"},
        now=lambda: NOW,
    )

    assert [(o.board, o.status, o.added) for o in outcomes] == [
        ("greenhouse:airbnb", "failed", 0),
        ("greenhouse:stripe", "updated", 1),
    ]
    with factory() as session:
        allow_job_sync(session)
        assert session.scalar(select(func.count()).select_from(JobBoard)) == len(
            SEED_BOARDS
        )


# The postings API


def seed_postings(session: Session, board: JobBoard) -> None:
    record_board_result(
        session,
        board,
        snapshot(
            raw("1", "Software Engineer Intern", location="San Francisco, CA"),
            raw("2", "Senior Backend Engineer"),
            raw("3", "Software Engineer I, Payments", location="Seattle, WA"),
            raw("4", "Closed Role Engineer"),
        ),
        NOW,
    )
    record_board_result(
        session,
        board,
        snapshot(
            raw("1", "Software Engineer Intern", location="San Francisco, CA"),
            raw("2", "Senior Backend Engineer"),
            raw("3", "Software Engineer I, Payments", location="Seattle, WA"),
        ),
        NOW,
    )


def test_postings_need_a_signed_in_member(api_client) -> None:
    assert api_client.get("/api/v1/postings").status_code == 401


def test_jobs_list_shows_open_postings_newest_first(
    api_client, database_session, board, active_member
) -> None:
    seed_postings(database_session, board)

    response = api_client.get(
        "/api/v1/postings", headers={"X-User-Id": str(active_member.id)}
    )

    assert response.status_code == 200
    body = response.json()
    # raw() dates posting N as N days old, so "1" is newest; "4" closed.
    assert [item["title"] for item in body["items"]] == [
        "Software Engineer Intern",
        "Senior Backend Engineer",
        "Software Engineer I, Payments",
    ]
    assert body["pagination"]["total_items"] == 3
    assert body["companies"] == [{"name": "Example", "open_postings": 3}]
    assert "description" not in body["items"][0]


@pytest.mark.parametrize(
    ("query", "titles"),
    [
        ("level=internship", ["Software Engineer Intern"]),
        ("level=entry", ["Software Engineer I, Payments"]),
        ("work_arrangement=remote", ["Senior Backend Engineer"]),
        ("search=seattle", ["Software Engineer I, Payments"]),
        ("search=100%25", []),
        ("company=Nobody", []),
    ],
)
def test_jobs_list_filters(
    api_client, database_session, board, active_member, query, titles
) -> None:
    seed_postings(database_session, board)

    response = api_client.get(
        f"/api/v1/postings?{query}", headers={"X-User-Id": str(active_member.id)}
    )

    assert [item["title"] for item in response.json()["items"]] == titles


def test_jobs_say_when_a_deadline_passed_or_a_posting_may_be_closed(
    api_client, database_session, board, active_member
) -> None:
    today = datetime.now(UTC)

    def posted(days_ago: int) -> datetime:
        return today - timedelta(days=days_ago)

    past, future = (today - timedelta(days=3)).date(), (today + timedelta(9)).date()
    record_board_result(
        database_session,
        board,
        snapshot(
            raw("1", "Backend Engineer", posted_at=posted(5)),
            raw("2", "Data Engineer", posted_at=posted(200), stated_deadline=future),
            raw("3", "Security Engineer", posted_at=posted(210), stated_deadline=past),
            raw("4", "Software Engineer", posted_at=posted(220)),
        ),
        today,
    )
    headers = {"X-User-Id": str(active_member.id)}

    items = api_client.get("/api/v1/postings", headers=headers).json()["items"]

    assert [
        (item["title"], item["availability"], item["application_deadline"])
        for item in items
    ] == [
        ("Backend Engineer", "open", None),
        ("Data Engineer", "open", future.isoformat()),
        ("Security Engineer", "deadline_passed", past.isoformat()),
        ("Software Engineer", "may_be_closed", None),
    ]
    opened = api_client.get(f"/api/v1/postings/{items[2]['id']}", headers=headers)
    assert opened.json()["availability"] == "deadline_passed"
    assert opened.json()["deadline_may_change"] is False


def test_jobs_can_hide_the_postings_tagged_may_be_closed(
    api_client, database_session, board, active_member
) -> None:
    last_open_day = datetime.combine(
        application_today() - timedelta(days=90), time.min, UTC
    )
    moment_before = last_open_day - timedelta(seconds=1)
    past = application_today() - timedelta(days=3)
    record_board_result(
        database_session,
        board,
        snapshot(
            raw("1", "Backend Engineer", posted_at=datetime.now(UTC)),
            raw("2", "Data Engineer", posted_at=last_open_day),
            raw("3", "Platform Engineer", posted_at=moment_before),
            # An old posting that states a deadline, even a passed one, isn't a guess.
            raw(
                "4", "Security Engineer", posted_at=moment_before, stated_deadline=past
            ),
        ),
        datetime.now(UTC),
    )
    # The board gives no posting date: age counts from when the sync first saw it.
    record_board_result(
        database_session,
        board,
        snapshot(
            raw("1", "Backend Engineer", posted_at=datetime.now(UTC)),
            raw("2", "Data Engineer", posted_at=last_open_day),
            raw("3", "Platform Engineer", posted_at=moment_before),
            raw(
                "4", "Security Engineer", posted_at=moment_before, stated_deadline=past
            ),
            raw("5", "Software Engineer", posted_at=None),
        ),
        moment_before,
    )

    def jobs(query: str = "") -> dict:
        return api_client.get(
            f"/api/v1/postings{query}", headers={"X-User-Id": str(active_member.id)}
        ).json()

    everything = jobs()["items"]
    hidden = jobs("?hide_may_be_closed=true")

    assert {
        item["title"] for item in everything if item["availability"] == "may_be_closed"
    } == {"Platform Engineer", "Software Engineer"}
    # Exactly the untagged ones are left, in the same order, and the total agrees.
    assert hidden["items"] == [
        item for item in everything if item["availability"] != "may_be_closed"
    ]
    assert hidden["pagination"]["total_items"] == 3


def test_a_posting_opens_with_its_description_until_it_closes(
    api_client, database_session, board, active_member
) -> None:
    seed_postings(database_session, board)
    headers = {"X-User-Id": str(active_member.id)}
    by_title = {
        posting.title: posting.id
        for posting in database_session.scalars(select(JobPosting))
    }

    opened = api_client.get(
        f"/api/v1/postings/{by_title['Senior Backend Engineer']}", headers=headers
    )
    closed = api_client.get(
        f"/api/v1/postings/{by_title['Closed Role Engineer']}", headers=headers
    )

    assert opened.status_code == 200
    assert opened.json()["description"] == "Build things."
    assert opened.json()["level"] == "senior"
    assert closed.status_code == 404
    assert closed.json()["error"]["code"] == "posting_not_found"


# Row security


def test_members_read_postings_but_only_the_sync_writes_them(
    database_session, board, active_member
) -> None:
    record_board_result(database_session, board, snapshot(raw("1")), NOW)
    database_session.flush()

    with runtime_role(database_session):
        # Without a signed-in member, nothing is visible.
        set_workspace_actor(database_session, active_member.id)
        database_session.execute(text("SELECT set_config('app.user_id', '', true)"))
        database_session.execute(text("SELECT set_config('app.job_sync', '', true)"))
        assert database_session.scalar(text("SELECT count(*) FROM job_postings")) == 0

        database_session.execute(
            text("SELECT set_config('app.user_id', :id, true)"),
            {"id": str(active_member.id)},
        )
        assert database_session.scalar(text("SELECT count(*) FROM job_postings")) == 1
        # Members can't see the sync's board state.
        assert database_session.scalar(text("SELECT count(*) FROM job_boards")) == 0
        # Nor change postings: updates match no rows, inserts are refused.
        changed = database_session.execute(
            text("UPDATE job_postings SET title = 'Hacked'")
        ).rowcount
        assert changed == 0
        savepoint = database_session.begin_nested()
        with pytest.raises(ProgrammingError, match="row-level security"):
            database_session.execute(
                text(
                    "INSERT INTO job_postings (id, board_id, external_id, posting_key, "
                    "company_name, title, location, url, description, level, "
                    "work_arrangement, employment_type, classifier_version) VALUES "
                    "(gen_random_uuid(), :board, 'x', 'x', 'x', 'x', 'x', 'x', '', "
                    "'entry', 'unknown', 'unknown', 1)"
                ),
                {"board": str(board.id)},
            )
        savepoint.rollback()

        allow_job_sync(database_session)
        changed = database_session.execute(
            text("UPDATE job_postings SET title = 'Software Engineer II'")
        ).rowcount
        assert changed == 1

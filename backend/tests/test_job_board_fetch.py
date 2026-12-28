"""Downloading a job board: a complete snapshot or a named failure, never a partial
list. Responses are faked with httpx.MockTransport; tests make no network calls."""

import html
from collections.abc import Callable
from datetime import date

import httpx

from app.core.enums import EmploymentType, JobBoardProvider, WorkArrangement
from app.services.job_boards.fetch import (
    BoardFailure,
    BoardSnapshot,
    fetch_board,
    html_to_text,
)
from app.services.job_boards.sync import HostPacer

GREENHOUSE = JobBoardProvider.GREENHOUSE
LEVER = JobBoardProvider.LEVER

GREENHOUSE_JOBS = {
    "jobs": [
        {
            "id": 7216664,
            "title": "Software Engineer, Payments",
            "absolute_url": "https://stripe.com/jobs/search?gh_jid=7216664",
            "location": {"name": "Remote - US"},
            "departments": [{"name": "Payments"}],
            "first_published": "2026-12-01T09:00:00-05:00",
            "updated_at": "2026-12-10T09:00:00-05:00",
            "application_deadline": "2027-01-05T22:45:00-05:00",
            "content": html.escape("<p>Build <b>payments</b>.</p><ul><li>Go</li></ul>"),
        }
    ],
    "meta": {"total": 1},
}
LEVER_JOBS = [
    {
        "id": "a1b2c3",
        "text": "Software Engineer Intern",
        "hostedUrl": "https://jobs.lever.co/example/a1b2c3",
        "categories": {
            "location": "Berlin",
            "team": "Platform",
            "commitment": "Intern",
        },
        "workplaceType": "hybrid",
        "createdAt": 1765000000000,
        "description": "<div>Join us.</div>",
        "lists": [{"text": "What you'll do", "content": "<li>Ship code</li>"}],
    }
]


def client_for(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_a_greenhouse_board_becomes_a_complete_snapshot() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=GREENHOUSE_JOBS, headers={"ETag": '"v1"'})

    result = fetch_board(client_for(handler), GREENHOUSE, "stripe")

    assert isinstance(result, BoardSnapshot)
    assert result.etag == '"v1"' and not result.not_modified
    [posting] = result.postings
    assert posting.external_id == "7216664"
    assert posting.location == "Remote - US"
    assert posting.department == "Payments"
    assert posting.description == "Build payments.\n\n• Go"
    assert posting.posted_at is not None and posting.posted_at.day == 1
    # The employer's own day, though it's already January 6 in UTC.
    assert posting.stated_deadline == date(2027, 1, 5)
    assert str(seen[0].url).startswith(
        "https://boards-api.greenhouse.io/v1/boards/stripe/"
    )
    assert "If-None-Match" not in seen[0].headers


def test_an_unchanged_board_answers_304_to_the_stored_etag() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["If-None-Match"] == '"v1"'
        return httpx.Response(304)

    result = fetch_board(client_for(handler), GREENHOUSE, "stripe", etag='"v1"')

    assert result == BoardSnapshot((), '"v1"', not_modified=True)


def test_a_lever_board_reads_its_stated_workplace_and_commitment() -> None:
    result = fetch_board(
        client_for(lambda _: httpx.Response(200, json=LEVER_JOBS)), LEVER, "example"
    )

    assert isinstance(result, BoardSnapshot)
    [posting] = result.postings
    assert posting.stated_arrangement is WorkArrangement.HYBRID
    assert posting.stated_employment is EmploymentType.INTERNSHIP
    assert posting.stated_deadline is None
    assert posting.description == "Join us.\nWhat you'll do\n\n• Ship code"


def test_a_lever_board_missing_on_the_global_host_is_tried_on_the_eu_host() -> None:
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        if request.url.host == "api.lever.co":
            return httpx.Response(
                404, json={"ok": False, "error": "Document not found"}
            )
        return httpx.Response(200, json=LEVER_JOBS)

    result = fetch_board(client_for(handler), LEVER, "example")

    assert hosts == ["api.lever.co", "api.eu.lever.co"]
    assert isinstance(result, BoardSnapshot) and len(result.postings) == 1


def test_a_board_is_missing_only_when_every_host_says_404() -> None:
    result = fetch_board(
        client_for(lambda _: httpx.Response(404, text="Not Found")), LEVER, "gone"
    )

    assert isinstance(result, BoardFailure) and result.reason == "not_found"


def test_server_errors_timeouts_and_odd_bodies_are_failures_not_empty_boards() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    cases = [
        (lambda _: httpx.Response(503), "temporary"),
        (lambda _: httpx.Response(429), "temporary"),
        (timeout, "temporary"),
        (
            lambda _: httpx.Response(200, text="<html>maintenance</html>"),
            "bad_response",
        ),
        (lambda _: httpx.Response(200, json={"jobs": "nope"}), "bad_response"),
    ]
    for handler, reason in cases:
        result = fetch_board(client_for(handler), GREENHOUSE, "stripe")
        assert isinstance(result, BoardFailure) and result.reason == reason


def test_a_token_that_could_change_the_url_is_refused_without_a_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request should be made")

    for token in ("../admin", "stripe/jobs", "", "a b"):
        result = fetch_board(client_for(handler), GREENHOUSE, token)
        assert isinstance(result, BoardFailure) and result.reason == "not_found"


def test_descriptions_become_plain_text() -> None:
    markup = "<h2>About</h2><p>We&rsquo;re <script>x</script>hiring.</p><br><p>Join</p>"
    text = html_to_text(markup)

    assert text == "About\nWe’re hiring.\n\nJoin"


def test_requests_to_one_host_are_spaced_a_second_apart() -> None:
    now = [100.0]
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    pacer = HostPacer(gap=1.0, clock=lambda: now[0], sleep=sleep)
    pacer(httpx.Request("GET", "https://api.lever.co/a"))
    now[0] += 0.25
    pacer(httpx.Request("GET", "https://api.lever.co/b"))
    pacer(httpx.Request("GET", "https://boards-api.greenhouse.io/c"))

    assert slept == [0.75]

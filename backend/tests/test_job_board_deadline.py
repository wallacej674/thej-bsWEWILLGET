"""Reading a posting's stated deadline with rules, and judging whether it may be closed.
The sentences are ones real postings use (Cloudflare and Twilio, December 2026)."""

from datetime import date

import pytest

from app.core.enums import PostingAvailability
from app.services.job_boards.deadline import (
    StatedDeadline,
    availability,
    deadline_from_text,
    deadline_sentence,
)

POSTED = date(2026, 7, 17)


@pytest.mark.parametrize(
    ("text", "day", "may_change"),
    [
        (
            "Applications will be accepted until November 25, 2026.",
            date(2026, 11, 25),
            False,
        ),
        (
            "Applications will be accepted until January 15th, 2027.",
            date(2027, 1, 15),
            False,
        ),
        (
            "Applications will be accepted until February 16, 2027",
            date(2027, 2, 16),
            False,
        ),
        ("Application Deadline: December 1, 2026", date(2026, 12, 1), False),
        ("Application Deadline\n\nDecember 1, 2026", date(2026, 12, 1), False),
        (
            "Application deadline information\n\nApplications for this role are "
            "intended to be accepted until Dec 17, 2026, but may change based on "
            "business needs.",
            date(2026, 12, 17),
            True,
        ),
        (
            "Applications for this role are intended to be accepted until February 1st "
            "2027, but may change based on business needs.",
            date(2027, 2, 1),
            True,
        ),
        (
            "Applications for this role are intended to be accepted until 2/15/2027, "
            "but may change based on business needs.",
            date(2027, 2, 15),
            True,
        ),
        (
            "Please apply by Friday, 11:59 PM PT on 2026-12-31.",
            date(2026, 12, 31),
            False,
        ),
        ("This posting will close on 5 January 2027.", date(2027, 1, 5), False),
        (
            "The application window opens January 5, 2027. The application window "
            "closes January 20, 2027 or until the role is filled.",
            date(2027, 1, 20),
            True,
        ),
    ],
)
def test_reads_stated_deadlines(text: str, day: date, may_change: bool) -> None:
    assert deadline_from_text(text, POSTED) == StatedDeadline(day, may_change)


@pytest.mark.parametrize(
    ("seen_on", "day"),
    [
        (date(2026, 9, 10), date(2026, 9, 30)),
        # Seen just after the deadline: it has passed, it isn't next year's.
        (date(2026, 10, 12), date(2026, 9, 30)),
        (date(2027, 1, 5), date(2026, 9, 30)),
    ],
)
def test_without_a_posting_date_a_missing_year_is_the_closest_one(
    seen_on: date, day: date
) -> None:
    text = "Applications will be accepted until 30th of Sept."

    assert deadline_from_text(text, None, seen_on=seen_on) == StatedDeadline(day)
    assert deadline_from_text(text, None) is None


def test_the_deadline_sentence_is_quoted_as_the_page_words_it() -> None:
    page = (
        "Build things.\nWe are kind. Applications are intended to be accepted until "
        "January 5, 2027, but may change. Apply today.\nApplication Deadline\n"
        "December 1, 2026"
    )

    sentence = deadline_sentence(page, date(2026, 12, 1))

    assert sentence == (
        "Applications are intended to be accepted until January 5, 2027, but may change"
    )
    assert deadline_from_text(sentence, None) == StatedDeadline(date(2027, 1, 5), True)
    assert deadline_sentence("Apply whenever you like.", date(2026, 12, 1)) is None


def test_a_date_without_a_year_is_the_first_one_after_posting() -> None:
    text = (
        "Applications are intended to be accepted until 30th of Sept, but may change."
    )

    assert deadline_from_text(text, POSTED) == StatedDeadline(date(2026, 9, 30), True)
    late = deadline_from_text(text, date(2026, 10, 2))
    assert late is not None and late.day == date(2027, 9, 30)
    assert deadline_from_text(text, None) is None


@pytest.mark.parametrize(
    "text",
    [
        "Applications for this role will be accepted on an ongoing basis.",
        "Comfortable working on projects with tight deadlines. Founded May 5, 2010.",
        "Manage project deadlines. Start date: January 4, 2027.",
        # Could be March 4 or April 3.
        "Applications will be accepted until 3/4/2027.",
        "Applications will be accepted until February 30, 2027.",
        # Before the job was posted, so left over from an earlier opening.
        "Applications will be accepted until March 1, 2026.",
        "Apply by joining our May 5, 2027 event.",
        "",
    ],
)
def test_states_no_deadline_rather_than_guessing(text: str) -> None:
    assert deadline_from_text(text, POSTED) is None


def test_the_latest_of_several_deadlines_counts() -> None:
    text = (
        "US: applications will be accepted until December 1, 2026.\n"
        "Canada: applications will be accepted until December 20, 2026."
    )

    assert deadline_from_text(text, POSTED) == StatedDeadline(date(2026, 12, 20))


@pytest.mark.parametrize(
    ("deadline", "listed_on", "expected"),
    [
        # The deadline itself is still a day to apply.
        (date(2026, 12, 22), date(2026, 12, 1), PostingAvailability.OPEN),
        (date(2026, 12, 21), date(2026, 12, 1), PostingAvailability.DEADLINE_PASSED),
        # A stated deadline decides, however old the posting is.
        (date(2027, 2, 16), date(2026, 1, 22), PostingAvailability.OPEN),
        # Ninety days exactly is not yet "may be closed".
        (None, date(2026, 9, 23), PostingAvailability.OPEN),
        (None, date(2026, 9, 22), PostingAvailability.MAY_BE_CLOSED),
    ],
)
def test_availability(
    deadline: date | None, listed_on: date, expected: PostingAvailability
) -> None:
    assert availability(deadline, listed_on, date(2026, 12, 22)) is expected

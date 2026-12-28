"""Read the application deadline a posting states, and judge whether it may still be open.

Few boards send a deadline as a field, but some companies write one in the description:
"Applications will be accepted until November 25, 2026" or "Application Deadline:
December 1, 2026". Those sentences are regular, so rules read them, without AI.

Nothing is guessed: a date counts only right after words about applying, a numeric date
that could be read two ways ("3/4/2027") is ignored, and so is a deadline earlier than
the day the job was posted.

The sync reads postings from job boards with this, and Applications reads the
descriptions members save.

A deadline is a claim, not proof. Boards often keep listing a job after its deadline, so
``availability`` never closes a posting; only the board dropping it does that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from app.core.enums import PostingAvailability

# With no stated deadline, a posting this old may have been filled and left up.
MAY_BE_CLOSED_AFTER = timedelta(days=90)

_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        start=1,
    )
    for name in names
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_YEAR = r"(?:19|20)\d{2}"
_DATE = (
    rf"(?:(?P<iso>{_YEAR}-\d{{1,2}}-\d{{1,2}})"
    rf"|(?P<numeric>\d{{1,2}}/\d{{1,2}}/{_YEAR})"
    rf"|(?P<month1>{_MONTH})\.?\s+(?P<day1>{_DAY})(?:\s*,?\s*(?P<year1>{_YEAR}))?"
    rf"|(?P<day2>{_DAY})\s+(?:of\s+)?(?P<month2>{_MONTH})\b\.?"
    rf"(?:\s*,?\s*(?P<year2>{_YEAR}))?)(?!\w)"
)
# Words that say the date after them is the last day to apply.
_CUE = (
    r"(?:application\s+deadline|deadline\s+(?:to\s+apply|for\s+applications?)"
    r"|(?:applications?|candidates)\b[^.\n]{0,60}?\baccepted\s+(?:until|through|thru)"
    r"|accept(?:ing)?\s+applications\s+(?:until|through|thru)"
    r"|(?:applications?|application\s+window|(?:job\s+)?posting|(?:this\s+)?(?:role|position))"
    r"\s+(?:will\s+)?(?:closes?|closing|expires?)"
    r"|(?:applications?|application\s+window|(?:job\s+)?posting)\s+(?:will\s+)?"
    r"(?:remains?|be|is|are)\s+(?:open|posted)\s+(?:until|through|thru)"
    r"|(?:applications?\s+)?closing\s+date"
    r"|(?:please\s+)?(?:apply|submit\s+your\s+application)\s+(?:by|before|no\s+later\s+than))"
)
# Only these may stand between the cue and its date, so "apply by joining us in May
# 2027" isn't a deadline.
_FILLER = (
    r"(?:[\s:–—-]|\b(?:is|on|by|at|the|of|until|through|midnight|end|day)\b"
    r"|\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b,?"
    r"|\b\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?(?:\s*\(?[a-z]{2,4}\)?)?,?(?=\s))*"
)
_STATED = re.compile(rf"\b{_CUE}{_FILLER}{_DATE}", re.IGNORECASE)
_MAY_CHANGE = re.compile(
    r"\bmay\s+(?:change|be\s+(?:extended|changed))\b|\bsubject\s+to\s+change\b"
    r"|\b(?:intended|expected|anticipated|estimated|approximately)\b"
    r"|\bor\s+until\b[^.\n]{0,40}\bfilled\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StatedDeadline:
    """The last day to apply, and whether the posting says that day may change."""

    day: date
    may_change: bool = False


def _date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _numeric(text: str) -> date | None:
    """Read "12/18/2026" only when just one of its numbers can be the month."""
    first, second, year = (int(part) for part in text.split("/"))
    if first <= 12 and second <= 12 and first != second:
        return None
    return _date(year, first, second) or _date(year, second, first)


def _matched_date(
    match: re.Match[str], posted_on: date | None, seen_on: date | None
) -> date | None:
    if match["iso"]:
        year, month, day = (int(part) for part in match["iso"].split("-"))
        return _date(year, month, day)
    if match["numeric"]:
        return _numeric(match["numeric"])
    month = _MONTHS[(match["month1"] or match["month2"]).lower()]
    day = int(re.sub(r"\D", "", match["day1"] or match["day2"]))
    stated_year = match["year1"] or match["year2"]
    if stated_year:
        return _date(int(stated_year), month, day)
    if posted_on is not None:
        # "until 30th of Sept" means the first one after the job was posted.
        this_year = _date(posted_on.year, month, day)
        if this_year is not None and this_year >= posted_on:
            return this_year
        return _date(posted_on.year + 1, month, day)
    if seen_on is None:
        return None
    # Without the posting date, it's the one closest to when someone saw the job.
    nearby = (_date(seen_on.year + offset, month, day) for offset in (-1, 0, 1))
    return min(
        (found for found in nearby if found is not None),
        key=lambda found: abs(found - seen_on),
        default=None,
    )


def _latest_statement(
    description: str, posted_on: date | None, seen_on: date | None
) -> tuple[StatedDeadline, str] | None:
    """The latest deadline a posting states, with the sentence that states it."""
    found: list[tuple[StatedDeadline, str]] = []
    for match in _STATED.finditer(description):
        day = _matched_date(match, posted_on, seen_on)
        if day is None or (posted_on is not None and day < posted_on):
            continue
        # The sentence around the date, for "but may change based on business needs".
        start = max(description.rfind(mark, 0, match.start()) for mark in ("\n", ". "))
        rest = re.split(r"\n|\.(?:\s|$)", description[match.end() :], maxsplit=1)[0]
        sentence = description[start + 1 : match.end()] + rest
        deadline = StatedDeadline(day, bool(_MAY_CHANGE.search(sentence)))
        found.append((deadline, " ".join(sentence.split())))
    return max(found, key=lambda item: item[0].day) if found else None


def deadline_from_text(
    description: str, posted_on: date | None, *, seen_on: date | None = None
) -> StatedDeadline | None:
    """The posting's last day to apply, or None when it states no clear one.

    When a posting states several (one per location, say) the latest counts, so it is
    never called past its deadline while anyone can still apply. ``seen_on`` is a day
    the posting was known to exist, for a date without a year when nobody knows when
    the job was posted.
    """
    found = _latest_statement(description, posted_on, seen_on)
    return found[0] if found else None


def deadline_sentence(text: str, seen_on: date) -> str | None:
    """The sentence in a job page that states its deadline, as the page words it."""
    found = _latest_statement(text, None, seen_on)
    return found[1] if found else None


def may_be_closed_before(today: date) -> datetime:
    """The moment before which a listed posting with no stated deadline may be closed:
    the same rule as ``availability``, for a query."""
    return datetime.combine(today - MAY_BE_CLOSED_AFTER, time.min, UTC)


def availability(
    deadline: date | None, listed_on: date, today: date
) -> PostingAvailability:
    """How likely a posting its board still lists is to be taking applications.
    ``listed_on`` is a UTC day.

    A stated deadline decides when there is one; age is only the fallback.
    """
    if deadline is not None:
        return (
            PostingAvailability.DEADLINE_PASSED
            if today > deadline
            else PostingAvailability.OPEN
        )
    if today - listed_on > MAY_BE_CLOSED_AFTER:
        return PostingAvailability.MAY_BE_CLOSED
    return PostingAvailability.OPEN

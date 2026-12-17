"""Read the pay a posting states, with rules instead of AI.

Pay-transparency lines on job boards are regular: "$212,000—$265,000 USD" under a
heading like "Annual Salary Range", "Hourly Pay Range" or "Estimated annual salary of
$166,000 - $208,000", often one range per location. Reading them with rules is free,
instant and doesn't depend on the model, which can miss them.

Nothing is guessed: a pay period is taken only from words on the pay line or the short
heading just above it, and a posting with no clear range gives no salary.
"""

import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.core.enums import SalaryPeriod

_SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR"}
_NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_CODES = r"USD|CAD|AUD|EUR|GBP|SGD|NZD"
_RANGE = re.compile(
    rf"(?P<sym>[$£€])\s?(?P<low>{_NUMBER})(?P<low_k>[kK])?(?![\d,.]*\s?[MmBb]\b)"
    rf"\s*(?:{_CODES})?\s*(?:-|–|—|to)\s*"
    rf"[$£€]?\s?(?P<high>{_NUMBER})(?P<high_k>[kK])?(?![\d,.]*\s?[MmBb]\b)"
    rf"(?:\s*(?P<code>{_CODES})\b)?"
)
# One amount counts only with its period right after it: "$60 per hour".
_SINGLE = re.compile(
    rf"(?P<sym>[$£€])\s?(?P<amount>{_NUMBER})(?P<k>[kK])?(?:\s*(?P<code>{_CODES})\b)?"
    r"\s*(?:per|an|a|/)\s*(?:hour|hr|year|yr|annum|month|mo)\b",
    re.IGNORECASE,
)
_HOURLY = re.compile(r"\bhourly\b|\bper\s+hour\b|\ban\s+hour\b|/\s?(?:hr|hour)\b", re.I)
_MONTHLY = re.compile(r"\bmonthly\b|\bper\s+month\b|/\s?(?:mo|month)\b", re.I)
_YEARLY = re.compile(
    r"\bannual(?:ly|ized)?\b|\byearly\b|\bper\s+(?:year|annum)\b|\ba\s+year\b"
    r"|/\s?(?:yr|year)\b",
    re.I,
)
# Ranges on lines about these are not pay, unless the line also says it is.
_NOT_PAY = re.compile(
    r"\bbonus|stipend|equity|commission|relocation|reimburs|allowance|raised|funding",
    re.I,
)
_PAY = re.compile(r"\bsalary|\bpay\b|\bwage|\brate\b|\bcompensation|\bbase\b", re.I)
# A line above the pay line is read for its period only when it is a short heading,
# not a paragraph that mentions an "annual bonus".
_HEADING_MAX = 90


@dataclass(frozen=True)
class StatedSalary:
    """A salary range as the posting states it; period None when it doesn't say."""

    salary_min: Decimal
    salary_max: Decimal
    currency: str
    period: SalaryPeriod | None


def _amount(number: str, thousands: str | None) -> Decimal | None:
    try:
        value = Decimal(number.replace(",", ""))
    except InvalidOperation:
        return None
    return value * 1000 if thousands else value


def _period(text: str) -> SalaryPeriod | None:
    if _HOURLY.search(text):
        return SalaryPeriod.HOURLY
    if _MONTHLY.search(text):
        return SalaryPeriod.MONTHLY
    if _YEARLY.search(text):
        return SalaryPeriod.YEARLY
    return None


def _line_period(line: str, heading: str | None) -> SalaryPeriod | None:
    """The period said on the pay line itself, else in the short heading above it."""
    period = _period(line)
    if period is None and heading is not None and len(heading) <= _HEADING_MAX:
        period = _period(heading)
    return period


def _about_other_money(before: str) -> bool:
    """True when the words before an amount are about a bonus, stipend or funding."""
    return bool(_NOT_PAY.search(before)) and not _PAY.search(before)


def _ranges(line: str, heading: str | None) -> list[StatedSalary]:
    found: list[StatedSalary] = []
    for match in _RANGE.finditer(line):
        if _about_other_money(line[: match.start()]):
            continue
        low = _amount(match["low"], match["low_k"])
        # "$140K - 165K" means thousands on both ends.
        high = _amount(match["high"], match["high_k"] or match["low_k"])
        if low is None or high is None or low <= 0 or high < low or high > low * 10:
            continue
        currency = match["code"] or _SYMBOLS[match["sym"]]
        found.append(StatedSalary(low, high, currency, _line_period(line, heading)))
    if found:
        return found
    for match in _SINGLE.finditer(line):
        if _about_other_money(line[: match.start()]):
            continue
        amount = _amount(match["amount"], match["k"])
        if amount is None or amount <= 0:
            continue
        currency = match["code"] or _SYMBOLS[match["sym"]]
        period = _period(line[match.start() :])
        found.append(StatedSalary(amount, amount, currency, period))
    return found


def salary_from_text(description: str) -> StatedSalary | None:
    """The posting's pay range, or None when it states no clear one.

    Several ranges (one per location or zone) become one span. US dollars are
    preferred when the posting also lists other currencies; within a currency, ranges
    with a stated period win over ranges without one.
    """
    lines = [line.strip() for line in description.splitlines() if line.strip()]
    found: list[StatedSalary] = []
    for index, line in enumerate(lines):
        heading = lines[index - 1] if index else None
        found.extend(_ranges(line, heading))
    if not found:
        return None
    currencies = Counter(item.currency for item in found)
    currency = "USD" if "USD" in currencies else currencies.most_common(1)[0][0]
    same_currency = [item for item in found if item.currency == currency]
    periods = Counter(item.period for item in same_currency if item.period is not None)
    period = periods.most_common(1)[0][0] if periods else None
    chosen = [item for item in same_currency if item.period == period]
    return StatedSalary(
        min(item.salary_min for item in chosen),
        max(item.salary_max for item in chosen),
        currency,
        period,
    )

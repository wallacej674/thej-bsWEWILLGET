"""Reading the pay a Jobs posting states, with rules instead of AI. The cases follow
the formats real board postings use."""

from decimal import Decimal

import pytest

from app.core.enums import SalaryPeriod
from app.services.job_boards.salary import StatedSalary, salary_from_text

YEARLY, HOURLY = SalaryPeriod.YEARLY, SalaryPeriod.HOURLY


def salary(low, high, currency="USD", period=None) -> StatedSalary:
    return StatedSalary(Decimal(low), Decimal(high), currency, period)


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        # A heading names the period; the range sits on the next line.
        (
            "Annual Salary Range\n$189,580—$225,810 USD",
            salary(189580, 225810, period=YEARLY),
        ),
        ("Hourly Pay Range\n$72—$72 USD", salary(72, 72, period=HOURLY)),
        ("SF Bay Area Hourly Rate\n$51.50—$60 USD", salary("51.50", 60, period=HOURLY)),
        (
            "US, WA, Seattle - Annually\n$110,500—$160,000 USD",
            salary(110500, 160000, period=YEARLY),
        ),
        (
            "The reasonably estimated yearly salary for this role is:\n$320,000—$400,000 USD",
            salary(320000, 400000, period=YEARLY),
        ),
        # The period on the pay line itself.
        (
            "• For New York based hires: Estimated annual salary of $166,000 - $208,000.",
            salary(166000, 208000, period=YEARLY),
        ),
        ("Salary: $215,000-$254,000 / year", salary(215000, 254000, period=YEARLY)),
        ("Salary: $206,086 - $285,600/yr.", salary(206086, 285600, period=YEARLY)),
        (
            "The pay rate for this position is $29 to $46 per hour.",
            salary(29, 46, period=HOURLY),
        ),
        (
            "This is an hourly position with a pay rate of $60 per hour.",
            salary(60, 60, period=HOURLY),
        ),
        ("Pay: $140K - $165K a year", salary(140000, 165000, period=YEARLY)),
        # No period stated: the range is kept, the period isn't guessed.
        (
            "The base pay for this position range from $165,000.00 - $242,000.00, accordingly.",
            salary(165000, 242000),
        ),
        ("Zone 1 Pay Range\n$182,000—$250,208 USD", salary(182000, 250208)),
        ("CAN\n$154,000—$162,500 CAD", salary(154000, 162500, "CAD")),
        (
            "United Kingdom Annual Pay Range\n£96,000—£120,000 GBP",
            salary(96000, 120000, "GBP", YEARLY),
        ),
        # Missing $ on the upper end.
        ("• Based in Vermont: $211,920 - 264,900", salary(211920, 264900)),
    ],
)
def test_reads_the_stated_range(description, expected) -> None:
    assert salary_from_text(description) == expected


def test_one_range_per_location_becomes_a_span() -> None:
    description = "\n".join(
        [
            "The estimated pay ranges for this role are as follows:",
            "• Based in Colorado: $233,120 - $262,260.",
            "• Based in New York: $246,800 - $277,650.",
            "• Based in the San Francisco Bay area: $274,240 - $308,520.",
        ]
    )

    assert salary_from_text(description) == salary(233120, 308520)


def test_us_dollars_win_over_other_currencies() -> None:
    description = "\n".join(
        [
            "USA Annual Base Pay Hiring Range",
            "$212,000—$265,000 USD",
            "United Kingdom Annual Pay Range",
            "£96,000—£120,000 GBP",
            "Canada Pay Range",
            "$171,100—$227,500 CAD",
        ]
    )

    assert salary_from_text(description) == salary(212000, 265000, period=YEARLY)


def test_ranges_with_a_stated_period_win_over_ranges_without() -> None:
    description = "\n".join(
        [
            "SF Bay Area Hourly Rate",
            "$54—$60 USD",
            "Local Pay Range",
            "$170.40—$255.60 USD",
        ]
    )

    assert salary_from_text(description) == salary(54, 60, period=HOURLY)


def test_a_paragraph_above_does_not_set_the_period() -> None:
    description = (
        "The total compensation package may also include an annual performance bonus, "
        "equity, and the benefits listed above. For more information visit our page.\n"
        "$182,000—$250,208 USD"
    )

    assert salary_from_text(description) == salary(182000, 250208)


@pytest.mark.parametrize(
    "description",
    [
        "Nuro has raised over $2B in capital from leading investors.",
        "This role is eligible for a sign-on bonus of $10,000 - $20,000.",
        "We offer a $1,500 learning stipend per year.",
        "Experience with 401(k) plans and 2020-2024 roadmaps.",
        "Ranges like $250,000 - $20,000 make no sense.",
        "No pay is listed here.",
        "",
    ],
)
def test_no_salary_when_none_is_stated(description) -> None:
    assert salary_from_text(description) is None

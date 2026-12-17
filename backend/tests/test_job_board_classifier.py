"""Job Discovery's classifier: which titles are software roles, the level a title
states, and remote or hybrid work. Titles are real ones from the 14 seed boards."""

import pytest

from app.core.enums import EmploymentType, PostingLevel, WorkArrangement
from app.services.job_boards.classifier import (
    classify,
    is_software_title,
    level_from_title,
)


@pytest.mark.parametrize(
    "title",
    [
        "Software Engineer, Payments",
        "Senior Backend Engineer",
        "Machine Learning Research Scientist, Behavior",
        "Applied Scientist",
        "Member of Technical Staff",
        "Embedded Software Engineer",
        "Engineering Manager, Object Storage",
        "Software Engineer, Customer Data Platform",
        "Site Reliability Engineer",
    ],
)
def test_software_roles_are_kept(title: str) -> None:
    assert is_software_title(title)


@pytest.mark.parametrize(
    "title",
    [
        "Solutions Engineer",
        "Sales Engineer, Enterprise",
        "Technical Support Engineer",
        "Developer Engagement Representative",
        "Head of Developer GTM",
        "Network Engineer",
        "Data Center Design Engineer",
        "Mechanical Engineer",
        "Senior Business Development Manager, Physical AI",
        "Account Executive",
        "Recruiter, Engineering",
        "Senior/Staff Safety Standards Engineer",
    ],
)
def test_other_roles_are_dropped(title: str) -> None:
    assert not is_software_title(title)


@pytest.mark.parametrize(
    ("title", "level"),
    [
        ("Software Engineer, Intern", PostingLevel.INTERNSHIP),
        (
            "Undergrad Software Engineering Intern (Grad Year: 2027)",
            PostingLevel.INTERNSHIP,
        ),
        ("[2027] Software Engineer, Rendering - Early Career", PostingLevel.NEW_GRAD),
        ("Software Engineer, New Grad", PostingLevel.NEW_GRAD),
        ("Software Engineer I, Payments", PostingLevel.ENTRY),
        ("Software Dev Engineer I - Security Platform", PostingLevel.ENTRY),
        ("Junior Frontend Developer", PostingLevel.ENTRY),
        ("Software Engineer II, Fintech", PostingLevel.MID),
        ("Software Engineer III", PostingLevel.SENIOR),
        ("Machine Learning Engineer 4", PostingLevel.SENIOR),
        ("Staff Software Engineer", PostingLevel.SENIOR),
        ("Sr. Data Engineer", PostingLevel.SENIOR),
        ("Software Engineer, Payments", PostingLevel.UNSPECIFIED),
        # "In Test" is not the numeral I.
        ("Software Engineer in Test", PostingLevel.UNSPECIFIED),
    ],
)
def test_level_comes_from_the_title(title: str, level: PostingLevel) -> None:
    assert level_from_title(title) is level


def test_remote_and_hybrid_come_from_the_location_unless_the_board_states_it() -> None:
    assert (
        classify("Engineer", "Remote - US").work_arrangement is WorkArrangement.REMOTE
    )
    assert classify("Engineer", "New York (Hybrid)").work_arrangement is (
        WorkArrangement.HYBRID
    )
    # A city alone can't show the job is onsite.
    assert classify("Engineer", "Seattle, WA").work_arrangement is (
        WorkArrangement.UNKNOWN
    )
    stated = classify(
        "Engineer", "Remote", stated_arrangement=WorkArrangement.ONSITE
    ).work_arrangement
    assert stated is WorkArrangement.ONSITE


def test_an_internship_title_implies_internship_employment() -> None:
    assert classify("Software Engineer Intern", "").employment_type is (
        EmploymentType.INTERNSHIP
    )
    assert classify("Software Engineer", "").employment_type is EmploymentType.UNKNOWN

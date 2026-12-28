"""Read facts from a posting's title and location: whether it is a software role, the
career level its title states, and where the work happens.

Rules only, no AI. Levels come from the title alone: research on 416 real postings
found that level words in descriptions ("mentored by senior engineers") were wrong
about 85% of the time. Bump CLASSIFIER_VERSION whenever a rule changes, so the sync
re-reads every board and reclassifies every posting.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.enums import EmploymentType, PostingLevel, WorkArrangement

# 2: stores the application deadline (deadline.py) alongside these facts.
CLASSIFIER_VERSION = 2


def _words(*patterns: str) -> re.Pattern[str]:
    """Match any pattern as whole words, ignoring case."""
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(patterns) + r")(?![a-z0-9])", re.I)


# A title naming a software role.
_SOFTWARE = _words(
    r"engineer(?:s|ing)?",
    r"developers?",
    r"programmers?",
    r"software",
    r"sre",
    r"site reliability",
    r"devops",
    r"back[- ]?end",
    r"front[- ]?end",
    r"full[- ]?stack",
    r"data scientists?",
    r"applied scientists?",
    r"research scientists?",
    r"machine learning",
    r"ml",
    r"ai",
    r"member of technical staff",
)
# Titles that name a software word but aren't building software: sales and customer
# engineering, support, IT and operations, hardware and other engineering, advocacy,
# and non-tech jobs ("Developer Engagement Representative"). Research found these were 34% of what a
# keyword-only filter kept.
_NOT_SOFTWARE = _words(
    r"sales",
    r"pre-?sales",
    r"solutions?",
    r"customer",
    r"partners?",
    r"support",
    r"escalations?",
    r"it",
    r"help ?desk",
    r"technical operations",
    r"integrations?",
    r"implementation",
    r"network",
    r"hardware",
    r"fleet",
    r"data ?center",
    r"facilities",
    r"field",
    r"advocate",
    r"advocacy",
    r"developer relations",
    r"community",
    r"evangelist",
    r"gtm",
    r"go-to-market",
    r"representative",
    r"recruit(?:er|ing)",
    r"compensation",
    r"enablement",
    r"specialist",
    r"coordinator",
    r"assistant",
    r"counsel",
    r"account",
    r"business systems?",
    r"business development",
    r"strategy",
    r"safety",
    r"white space",
    r"marketing",
    r"analyst",
    r"av",
    r"event",
    r"director",
    r"vp",
    r"avp",
    r"vice president",
    r"head of",
    r"chief",
    r"program manager",
    r"product manager",
    # Engineering that isn't software.
    r"mechanical",
    r"electrical",
    r"manufacturing",
    r"mechatronics",
    r"thermal",
    r"structural",
    r"civil",
    r"chemical",
    r"optical",
    r"rf",
    r"asic",
    r"fpga",
    r"pcb",
    r"silicon",
    r"analog",
    r"battery",
    r"physical design",
    r"supply chain",
    r"construction",
)
# An engineering role that is still a software job despite a word above, such as
# "Software Engineer, Customer Data Platform" or "Engineer, Developer Support Tools".
_SOFTWARE_DESPITE = _words(r"software engineer(?:ing)?", r"software developer")

_INTERNSHIP = _words(r"interns?", r"internships?", r"co-?op")
_NEW_GRAD = _words(
    r"new grad(?:uate)?s?",
    r"university grad(?:uate)?s?",
    r"early[- ]career",
    r"graduate",
    r"campus",
)
_SENIOR = _words(
    r"senior",
    r"sr\.?",
    r"staff",
    r"principal",
    r"lead",
    r"distinguished",
    r"architect",
    r"fellow",
    r"manager",
    r"iii",
    r"iv",
    r"v",
    r"l[4-9]",
)
_MID = _words(r"ii", r"l[23]", r"mid[- ]level", r"intermediate")
_ENTRY = _words(r"junior", r"jr\.?", r"associate", r"entry[- ]level", r"l1")
# "Software Engineer I" or "Engineer I, Payments": a level-one numeral after the role.
_LEVEL_ONE = re.compile(r"(?:engineer|developer|scientist)\s+(?:i|1)(?![a-z0-9])", re.I)
_ROLE_NUMBER = re.compile(
    r"(?:engineer|developer|scientist)\s+(?P<number>[2-9])(?![a-z0-9])", re.I
)

_REMOTE = _words(r"remote", r"anywhere", r"distributed")
_HYBRID = _words(r"hybrid")


@dataclass(frozen=True)
class PostingFacts:
    """What the classifier read from one posting."""

    is_software: bool
    level: PostingLevel
    work_arrangement: WorkArrangement
    employment_type: EmploymentType


def is_software_title(title: str) -> bool:
    """Tell whether a title names a role that builds software."""
    if not _SOFTWARE.search(title):
        return False
    if _SOFTWARE_DESPITE.search(title):
        return not _words(r"sales", r"support", r"solutions?").search(title)
    return not _NOT_SOFTWARE.search(title)


def level_from_title(title: str) -> PostingLevel:
    """Read the career level a title states, or ``unspecified`` when it states none."""
    if _INTERNSHIP.search(title):
        return PostingLevel.INTERNSHIP
    if _NEW_GRAD.search(title):
        return PostingLevel.NEW_GRAD
    number = _ROLE_NUMBER.search(title)
    if _SENIOR.search(title) or (number and int(number["number"]) >= 3):
        return PostingLevel.SENIOR
    if _MID.search(title) or number:
        return PostingLevel.MID
    if _ENTRY.search(title) or _LEVEL_ONE.search(title):
        return PostingLevel.ENTRY
    return PostingLevel.UNSPECIFIED


def work_arrangement_from(
    location: str, stated: WorkArrangement | None = None
) -> WorkArrangement:
    """Use the board's own remote/hybrid/onsite field when it has one, else the
    location text; a location alone can't show that a job is onsite.
    """
    if stated is not None and stated is not WorkArrangement.UNKNOWN:
        return stated
    if _REMOTE.search(location):
        return WorkArrangement.REMOTE
    if _HYBRID.search(location):
        return WorkArrangement.HYBRID
    return WorkArrangement.UNKNOWN


def classify(
    title: str,
    location: str,
    *,
    stated_arrangement: WorkArrangement | None = None,
    stated_employment: EmploymentType | None = None,
) -> PostingFacts:
    """Classify one posting from its title, location and any facts its board states."""
    level = level_from_title(title)
    employment = stated_employment or EmploymentType.UNKNOWN
    if employment is EmploymentType.UNKNOWN and level is PostingLevel.INTERNSHIP:
        employment = EmploymentType.INTERNSHIP
    return PostingFacts(
        is_software=is_software_title(title),
        level=level,
        work_arrangement=work_arrangement_from(location, stated_arrangement),
        employment_type=employment,
    )

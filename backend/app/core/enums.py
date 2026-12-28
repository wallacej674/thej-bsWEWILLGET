"""Define the string values shared by membership roles and application status, work
arrangement, employment type, and salary period. Schemas and database checks must
agree with these values."""

from enum import StrEnum


class MembershipRole(StrEnum):
    """Describe authority within a workspace, independently of application authorship."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


class ApplicationStatus(StrEnum):
    """Track the submitted application outcome; applied is the still-open state."""

    APPLIED = "applied"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    CLOSED = "closed"


class WorkArrangement(StrEnum):
    """Represent the job's workplace pattern; unknown means the user has not established
    it.
    """

    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class EmploymentType(StrEnum):
    """Represent this role's employment category, not experience mentioned in the
    posting.
    """

    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    TEMPORARY = "temporary"
    UNKNOWN = "unknown"


class SalaryPeriod(StrEnum):
    """Give the unit attached to an amount; never infer it solely from amount size."""

    HOURLY = "hourly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class ApplicationView(StrEnum):
    """Choose which applications list a member sees.

    ``all`` is every active workspace record. ``not_applied`` is teammates' open
    postings the member has no record of and hasn't passed on, one row per posting. ``passed`` is the postings they marked "Not for me", one row each.
    """

    ALL = "all"
    NOT_APPLIED = "not_applied"
    PASSED = "passed"


class JobBoardProvider(StrEnum):
    """The hiring systems whose public job boards ApplyHuddle reads."""

    GREENHOUSE = "greenhouse"
    LEVER = "lever"


class PostingAvailability(StrEnum):
    """Whether a posting is likely to be taking applications.

    ``closed`` is the only certain one: its job board stopped listing it. The Jobs page
    hides those, so only applications report it.
    """

    OPEN = "open"
    DEADLINE_PASSED = "deadline_passed"
    MAY_BE_CLOSED = "may_be_closed"
    CLOSED = "closed"


class PostingLevel(StrEnum):
    """The career level a posting's title states; ``unspecified`` when it states none."""

    INTERNSHIP = "internship"
    NEW_GRAD = "new_grad"
    ENTRY = "entry"
    MID = "mid"
    SENIOR = "senior"
    UNSPECIFIED = "unspecified"

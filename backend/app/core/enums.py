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

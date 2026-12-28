"""Work out what an application's posting says about its deadline, the way the Jobs page
does for the postings it lists.

When the posting is also one the sync downloaded, that copy knows more than the saved
description: the board's own deadline field, when the job was posted, and whether the
board has stopped listing it. Otherwise the description the member saved is read with the
same rules, and the application date is the earliest day the posting is known to exist.

Nothing is stored, so editing the description or a new sync shows up straight away.
"""

from datetime import UTC, date

from app.core.enums import PostingAvailability
from app.models.application import JobApplication
from app.models.job_posting import JobPosting
from app.schemas.application import ApplicationDeadline
from app.services.job_boards.deadline import (
    StatedDeadline,
    availability,
    deadline_from_text,
)


def application_deadline(
    application: JobApplication, posting: JobPosting | None, today: date
) -> ApplicationDeadline:
    """The deadline and availability of the posting behind ``application``.

    ``posting`` is the downloaded copy with the same link, or None when there is none.
    """
    description = application.job_description or ""
    stated: StatedDeadline | None
    if posting is None:
        listed_on = application.application_date
        stated = deadline_from_text(description, None, seen_on=listed_on)
    else:
        listed_on = (posting.posted_at or posting.first_seen_at).astimezone(UTC).date()
        stated = (
            StatedDeadline(posting.application_deadline, posting.deadline_may_change)
            if posting.application_deadline is not None
            else deadline_from_text(description, listed_on)
        )
    day = stated.day if stated else None
    return ApplicationDeadline(
        application_deadline=day,
        deadline_may_change=stated.may_change if stated else False,
        availability=(
            PostingAvailability.CLOSED
            if posting is not None and posting.closed_at is not None
            else availability(day, listed_on, today)
        ),
    )

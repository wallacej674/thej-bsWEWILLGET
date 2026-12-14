"""Fill a development workspace with a realistic team for checking team numbers.

Adds ten named teammates (with weekly goals) to an existing workspace and gives them
applications to fictional postings over the last six weeks, so dashboards, team
accountability, the Applications list and its "Not applied" view have real-looking
numbers. Several teammates apply to the same posting: the first one found it, and
the rest record it with "I applied too", crediting the finder. Some postings have no
job description, to exercise fetching or pasting one in the résumé tailor.

Rerunning is safe: existing teammates, memberships and records are reused, never
duplicated. Existing members' own records are never changed. Development/test only.

Teammates can sign in when SEED_TEAM_PASSWORD is set; the command never prints it.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import (
    ApplicationStatus,
    EmploymentType,
    MembershipRole,
    SalaryPeriod,
    WorkArrangement,
)
from app.core.passwords import validate_password
from app.core.settings import get_settings
from app.core.time import application_today
from app.core.url_normalization import normalize_job_posting_url
from app.db.seed import LEGACY_WORKSPACE_NAME, WORKSPACE_NAME
from app.db.session import get_session_factory
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.services.auth_service import AuthenticationService

# (display name, email local part, weekly goal or None)
TEAMMATES: list[tuple[str, str, int | None]] = [
    ("Priya Shah", "priya", 10),
    ("Marcus Lee", "marcus", 5),
    ("Sofia Alvarez", "sofia", 8),
    ("Daniel Okafor", "daniel", None),
    ("Hannah Kim", "hannah", 6),
    ("Luis Ortega", "luis", 4),
    ("Aisha Bello", "aisha", 7),
    ("Tom Nguyen", "tom", None),
    ("Grace Chen", "grace", 12),
    ("Omar Haddad", "omar", 3),
]

APPLIED = ApplicationStatus.APPLIED
REJECTED = ApplicationStatus.REJECTED
WITHDRAWN = ApplicationStatus.WITHDRAWN
CLOSED = ApplicationStatus.CLOSED


@dataclass(frozen=True)
class Posting:
    """One fictional posting and who applied to it, in the order they applied.

    ``applicants`` holds (teammate index, days ago, status); the first applicant found
    the posting and the rest are credited to them.
    """

    slug: str
    company: str
    title: str
    location: str
    arrangement: WorkArrangement
    employment: EmploymentType
    salary: tuple[int, int, SalaryPeriod] | None
    description: str | None
    skills: tuple[str, ...]
    applicants: tuple[tuple[int, int, ApplicationStatus], ...]


def _description(company: str, focus: str, stack: str) -> str:
    return (
        f"{company} is hiring an engineer to work on {focus}. You will design, build "
        f"and run production services, review code, and partner with product and "
        f"design.\n\nWhat you'll need:\n- 2+ years building software professionally\n"
        f"- Strong experience with {stack}\n- Clear written communication\n\n"
        f"Nice to have:\n- Experience on a small, fast-moving team\n- Interest in "
        f"mentoring newer engineers"
    )


YEARLY = SalaryPeriod.YEARLY
HOURLY = SalaryPeriod.HOURLY
FULL_TIME = EmploymentType.FULL_TIME
REMOTE = WorkArrangement.REMOTE
HYBRID = WorkArrangement.HYBRID
ONSITE = WorkArrangement.ONSITE

POSTINGS: list[Posting] = [
    Posting(
        "northwind-backend",
        "Northwind Labs",
        "Backend Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (130_000, 165_000, YEARLY),
        _description("Northwind Labs", "our order pipeline", "Python and PostgreSQL"),
        ("Python", "PostgreSQL", "AWS"),
        ((0, 1, APPLIED), (2, 1, APPLIED), (4, 0, APPLIED), (8, 0, APPLIED)),
    ),
    Posting(
        "brightline-fullstack",
        "Brightline Health",
        "Full Stack Engineer",
        "Austin, TX",
        HYBRID,
        FULL_TIME,
        (115_000, 150_000, YEARLY),
        _description("Brightline Health", "patient scheduling", "React and Node.js"),
        ("React", "TypeScript", "Node.js"),
        ((1, 3, APPLIED), (0, 2, APPLIED), (6, 1, APPLIED)),
    ),
    Posting(
        "cobalt-robotics-swe",
        "Cobalt Robotics",
        "Software Engineer, Fleet",
        "Pittsburgh, PA",
        ONSITE,
        FULL_TIME,
        (125_000, 160_000, YEARLY),
        None,
        (),
        ((3, 4, APPLIED), (7, 2, APPLIED)),
    ),
    Posting(
        "harbor-data-eng",
        "Harbor Analytics",
        "Data Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (120_000, 145_000, YEARLY),
        _description("Harbor Analytics", "our ingestion platform", "SQL and Airflow"),
        ("SQL", "Airflow", "dbt"),
        ((8, 9, APPLIED), (2, 8, REJECTED), (5, 4, APPLIED)),
    ),
    Posting(
        "lumen-pay-api",
        "Lumen Pay",
        "API Platform Engineer",
        "New York, NY",
        HYBRID,
        FULL_TIME,
        (150_000, 190_000, YEARLY),
        _description("Lumen Pay", "payments APIs", "Go and Kafka"),
        ("Go", "Kafka", "gRPC"),
        ((6, 0, APPLIED), (0, 0, APPLIED)),
    ),
    Posting(
        "pinecrest-frontend",
        "Pinecrest Software",
        "Frontend Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (110_000, 140_000, YEARLY),
        _description("Pinecrest Software", "our design system", "React and CSS"),
        ("React", "CSS", "Accessibility"),
        ((4, 12, APPLIED), (1, 10, WITHDRAWN), (9, 2, APPLIED), (2, 1, APPLIED)),
    ),
    Posting(
        "atlas-freight-intern",
        "Atlas Freight",
        "Software Engineering Intern",
        "Chicago, IL",
        ONSITE,
        EmploymentType.INTERNSHIP,
        (38, 45, HOURLY),
        None,
        (),
        ((5, 6, APPLIED),),
    ),
    Posting(
        "redwood-climate-ml",
        "Redwood Climate",
        "Machine Learning Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (140_000, 175_000, YEARLY),
        _description("Redwood Climate", "emissions forecasting", "Python and PyTorch"),
        ("Python", "PyTorch", "MLOps"),
        ((2, 15, REJECTED), (8, 14, APPLIED), (0, 13, APPLIED)),
    ),
    Posting(
        "summit-bank-platform",
        "Summit Bank Technology",
        "Platform Engineer",
        "Charlotte, NC",
        HYBRID,
        FULL_TIME,
        (135_000, 155_000, YEARLY),
        _description(
            "Summit Bank Technology",
            "internal developer tools",
            "Kubernetes and Terraform",
        ),
        ("Kubernetes", "Terraform", "CI/CD"),
        ((7, 20, APPLIED), (3, 19, APPLIED)),
    ),
    Posting(
        "tidepool-ai-eng",
        "Tidepool AI",
        "AI Engineer",
        "San Francisco, CA",
        HYBRID,
        FULL_TIME,
        (160_000, 210_000, YEARLY),
        _description("Tidepool AI", "LLM evaluation tooling", "Python and LLM APIs"),
        ("Python", "LLMs", "Evaluation"),
        (
            (0, 2, APPLIED),
            (4, 2, APPLIED),
            (8, 1, APPLIED),
            (6, 1, APPLIED),
            (2, 0, APPLIED),
        ),
    ),
    Posting(
        "verity-security",
        "Verity Security",
        "Security Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (145_000, 170_000, YEARLY),
        None,
        (),
        ((9, 25, APPLIED), (5, 22, CLOSED)),
    ),
    Posting(
        "juniper-learning",
        "Juniper Learning",
        "Software Engineer II",
        "Denver, CO",
        HYBRID,
        FULL_TIME,
        (105_000, 130_000, YEARLY),
        _description("Juniper Learning", "course authoring", "Ruby on Rails"),
        ("Ruby on Rails", "PostgreSQL"),
        ((1, 30, APPLIED), (3, 28, REJECTED)),
    ),
    Posting(
        "orbit-games-tools",
        "Orbit Games",
        "Tools Engineer",
        "Seattle, WA",
        ONSITE,
        EmploymentType.CONTRACT,
        (70, 90, HOURLY),
        _description("Orbit Games", "our level editor", "C# and Unity"),
        ("C#", "Unity"),
        ((7, 35, APPLIED),),
    ),
    Posting(
        "keystone-cloud-sre",
        "Keystone Cloud",
        "Site Reliability Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (140_000, 165_000, YEARLY),
        _description("Keystone Cloud", "our hosting platform", "Linux and Go"),
        ("Linux", "Go", "Observability"),
        ((3, 5, APPLIED), (7, 4, APPLIED), (9, 3, APPLIED)),
    ),
    Posting(
        "beacon-civic-fullstack",
        "Beacon Civic Tech",
        "Full Stack Developer",
        "Washington, DC",
        HYBRID,
        FULL_TIME,
        (100_000, 125_000, YEARLY),
        None,
        (),
        ((6, 8, APPLIED), (1, 7, APPLIED), (5, 3, APPLIED)),
    ),
    Posting(
        "ironleaf-analytics",
        "Ironleaf Data",
        "Analytics Engineer",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (115_000, 135_000, YEARLY),
        _description("Ironleaf Data", "self-serve reporting", "dbt and SQL"),
        ("dbt", "SQL", "Looker"),
        ((4, 40, WITHDRAWN), (0, 38, REJECTED)),
    ),
    Posting(
        "meadow-mobile",
        "Meadow Foods Digital",
        "Mobile Engineer (iOS)",
        "Remote, US",
        REMOTE,
        FULL_TIME,
        (125_000, 150_000, YEARLY),
        _description("Meadow Foods Digital", "our ordering app", "Swift and SwiftUI"),
        ("Swift", "SwiftUI"),
        ((2, 3, APPLIED),),
    ),
    Posting(
        "quill-media-backend",
        "Quill Media",
        "Backend Engineer, Search",
        "Boston, MA",
        HYBRID,
        FULL_TIME,
        (130_000, 160_000, YEARLY),
        _description("Quill Media", "article search", "Java and Elasticsearch"),
        ("Java", "Elasticsearch"),
        ((8, 6, APPLIED), (0, 5, APPLIED), (1, 5, APPLIED), (4, 4, APPLIED)),
    ),
]


@dataclass
class TeamSeedResult:
    """What the seed touched, for the command's summary."""

    workspace_id: UUID
    teammates_added: int
    applications_added: int
    member_count: int


def _find_workspace(session: Session, workspace_id: UUID | None) -> Workspace:
    """Use the given workspace, else the seeded development workspace."""
    if workspace_id is not None:
        workspace = session.get(Workspace, workspace_id)
    else:
        workspace = session.scalar(
            select(Workspace)
            .where(Workspace.name.in_([WORKSPACE_NAME, LEGACY_WORKSPACE_NAME]))
            .order_by(Workspace.created_at)
        )
    if workspace is None:
        raise RuntimeError(
            "No workspace to fill. Run app.db.seed first or pass --workspace-id."
        )
    return workspace


def _ensure_teammate(
    session: Session,
    workspace: Workspace,
    display_name: str,
    email: str,
    weekly_goal: int | None,
    password: str | None,
) -> tuple[User, bool]:
    """Reuse or create the teammate and their membership; return (user, created)."""
    user = session.scalar(select(User).where(User.email == email))
    created = user is None
    if user is None:
        user = User(email=email, display_name=display_name)
        session.add(user)
        session.flush()
    if password is not None:
        AuthenticationService().reset_password(session, user=user, password=password)
    membership = session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == user.id,
        )
    )
    if membership is None:
        session.add(
            WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=user.id,
                role=MembershipRole.MEMBER,
                weekly_goal=weekly_goal,
            )
        )
    elif membership.removed_at is not None:
        membership.removed_at = None
    session.flush()
    return user, created


def _logged_at(application_date: date, order: int) -> datetime:
    """Spread same-day records through the afternoon so ordering looks natural."""
    stamp = datetime.combine(application_date, time(15, 0), tzinfo=UTC)
    return min(stamp + timedelta(minutes=17 * order), datetime.now(UTC))


def seed_team(
    session: Session,
    *,
    workspace_id: UUID | None = None,
    password: str | None = None,
    today: date | None = None,
) -> TeamSeedResult:
    """Add the teammates and their applications, then commit."""
    today = today or application_today()
    workspace = _find_workspace(session, workspace_id)
    domain = get_settings().seed_jonathan_email.rsplit("@", 1)[-1]
    users: list[User] = []
    added_teammates = 0
    for display_name, local_part, goal in TEAMMATES:
        user, created = _ensure_teammate(
            session, workspace, display_name, f"{local_part}@{domain}", goal, password
        )
        users.append(user)
        added_teammates += int(created)

    added_applications = 0
    for posting in POSTINGS:
        url = f"https://jobs.example.test/team/{posting.slug}"
        normalized_url = normalize_job_posting_url(url)
        finder = users[posting.applicants[0][0]]
        for order, (index, days_ago, status) in enumerate(posting.applicants):
            owner = users[index]
            exists = session.scalar(
                select(JobApplication.id).where(
                    JobApplication.workspace_id == workspace.id,
                    JobApplication.owner_id == owner.id,
                    JobApplication.normalized_job_posting_url == normalized_url,
                )
            )
            if exists is not None:
                continue
            applied_on = today - timedelta(days=days_ago)
            logged_at = _logged_at(applied_on, order)
            salary_min, salary_max, period = posting.salary or (None, None, None)
            session.add(
                JobApplication(
                    workspace_id=workspace.id,
                    owner_id=owner.id,
                    found_by_user_id=None if owner.id == finder.id else finder.id,
                    company_name=posting.company,
                    job_title=posting.title,
                    job_posting_url=url,
                    normalized_job_posting_url=normalized_url,
                    location=posting.location,
                    work_arrangement=posting.arrangement,
                    employment_type=posting.employment,
                    application_date=applied_on,
                    status=status,
                    salary_min=Decimal(salary_min) if salary_min is not None else None,
                    salary_max=Decimal(salary_max) if salary_max is not None else None,
                    salary_currency="USD" if posting.salary else None,
                    salary_period=period,
                    job_description=posting.description,
                    posting_highlights=(
                        {
                            "skills": [
                                {"name": skill, "requirement": "required"}
                                for skill in posting.skills
                            ],
                            "qualifications": [],
                            "responsibilities": [],
                        }
                        if posting.skills
                        else None
                    ),
                    created_at=logged_at,
                    updated_at=logged_at,
                )
            )
            added_applications += 1
    session.commit()
    member_count = len(
        session.scalars(
            select(WorkspaceMembership.id).where(
                WorkspaceMembership.workspace_id == workspace.id,
                WorkspaceMembership.removed_at.is_(None),
            )
        ).all()
    )
    return TeamSeedResult(
        workspace_id=workspace.id,
        teammates_added=added_teammates,
        applications_added=added_applications,
        member_count=member_count,
    )


def main() -> None:
    """Parse options, refuse non-development environments, and report what was added."""
    parser = argparse.ArgumentParser(
        description="Add ten teammates with applications to a development workspace."
    )
    parser.add_argument(
        "--workspace-id",
        type=UUID,
        default=None,
        help="Workspace to fill (default: the seeded ApplyHuddle workspace)",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.environment not in {"development", "test"}:
        raise RuntimeError("The team seed is only permitted in development or test.")
    password = os.environ.get("SEED_TEAM_PASSWORD") or None
    if password is not None:
        validate_password(password)

    with get_session_factory()() as session:
        result = seed_team(session, workspace_id=args.workspace_id, password=password)
    print(f"Workspace UUID: {result.workspace_id}")
    print(
        f"Teammates added: {result.teammates_added} (members now: {result.member_count})"
    )
    print(f"Applications added: {result.applications_added}")
    print(
        "Teammates can sign in with SEED_TEAM_PASSWORD."
        if password
        else "Set SEED_TEAM_PASSWORD to let teammates sign in."
    )


if __name__ == "__main__":
    main()

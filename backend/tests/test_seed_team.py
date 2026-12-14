"""Check the development team seed: ten signed-in-able teammates with realistic,
overlapping applications, safe to rerun, and visible in the "Not applied" view."""

from datetime import date

from sqlalchemy import func, select

from app.db.seed_team import POSTINGS, TEAMMATES, seed_team
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.user import User

TODAY = date(2026, 12, 11)


def test_seed_team_adds_ten_teammates_with_credited_overlapping_applications(
    api_client, database_session, shared_workspace, active_member
) -> None:
    before = database_session.scalar(
        select(func.count())
        .select_from(WorkspaceMembership)
        .where(WorkspaceMembership.workspace_id == shared_workspace.id)
    )

    result = seed_team(
        database_session,
        workspace_id=shared_workspace.id,
        password="a-long-test-password",
        today=TODAY,
    )

    expected = sum(len(posting.applicants) for posting in POSTINGS)
    assert result.teammates_added == len(TEAMMATES) == 10
    assert result.applications_added == expected
    assert result.member_count == before + 10

    teammate = database_session.scalar(
        select(User).where(User.email == "priya@example.test")
    )
    assert teammate is not None and teammate.password_hash

    # The first applicant found each posting; everyone after them is credited to them.
    shared = database_session.scalars(
        select(JobApplication)
        .where(
            JobApplication.workspace_id == shared_workspace.id,
            JobApplication.job_posting_url.endswith("/team/tidepool-ai-eng"),
        )
        .order_by(JobApplication.created_at)
    ).all()
    assert len(shared) == 5
    assert shared[0].found_by_user_id is None
    assert {row.found_by_user_id for row in shared[1:]} == {shared[0].owner_id}

    # Jonathan has none of these postings yet, so they are all "not applied" for him
    # (except the one a teammate marked closed), one row each.
    queue = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers={"X-User-Id": str(active_member.id)},
        params={"view": "not_applied", "page_size": 50},
    )
    assert queue.status_code == 200
    assert queue.json()["pagination"]["total_items"] == len(POSTINGS) - 1

    again = seed_team(database_session, workspace_id=shared_workspace.id, today=TODAY)
    assert again.teammates_added == 0
    assert again.applications_added == 0
    assert again.member_count == result.member_count

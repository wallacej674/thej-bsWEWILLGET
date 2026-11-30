"""Reject unsavable duplicate postings before fetching or reserving paid AI work."""

from unittest.mock import Mock

import pytest

from app.api.routes import applications
from app.core.enums import MembershipRole
from app.models.membership import WorkspaceMembership
from app.models.workspace import Workspace
from app.services.job_posting_autofill_service import JobPostingAutofillService

POSTING_URL = "https://jobs.example.test/openings/123"
PAYLOAD = {
    "company_name": "Example Company",
    "job_title": "Engineer",
    "job_posting_url": POSTING_URL,
    "location": "Remote US",
    "work_arrangement": "remote",
    "employment_type": "full_time",
}


@pytest.fixture
def autofill_boundaries(monkeypatch):
    """Record fetches and make any paid reservation fail, exposing work done too early."""
    fetcher = Mock(return_value="<html><h1>Engineer</h1></html>")
    reserve = Mock(side_effect=AssertionError("Unexpected paid quota reservation"))
    monkeypatch.setattr(
        applications, "job_posting_autofill_service", JobPostingAutofillService(fetcher)
    )
    monkeypatch.setattr(applications, "reserve_ai_request", reserve)
    return fetcher, reserve


def create_application(api_client, workspace_id, user_id, **changes):
    """Save through the real API so duplicate checks see the same normalized identity."""
    response = api_client.post(
        f"/api/v1/workspaces/{workspace_id}/applications",
        headers={"X-User-Id": str(user_id)},
        json={**PAYLOAD, **changes},
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("deleted", [False, True])
@pytest.mark.parametrize(
    "url",
    [POSTING_URL, POSTING_URL + "/?utm_source=newsletter#description"],
)
def test_autofill_rejects_the_same_duplicates_as_create_before_paid_work(
    api_client, active_member, shared_workspace, autofill_boundaries, deleted, url
):
    # Compare create/autofill errors for live and deleted duplicates, including URL noise.
    # Neither network fetch nor paid quota may happen after this early rejection.
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    headers = {"X-User-Id": str(active_member.id)}
    saved = create_application(api_client, shared_workspace.id, active_member.id)
    if deleted:
        assert (
            api_client.delete(f"{path}/{saved['id']}", headers=headers).status_code
            == 204
        )

    save_response = api_client.post(
        path, headers=headers, json={**PAYLOAD, "job_posting_url": url}
    )
    response = api_client.post(
        f"{path}/autofill", headers=headers, json={"job_posting_url": url}
    )

    assert response.status_code == save_response.status_code == 409
    assert response.json()["error"] == save_response.json()["error"]
    fetcher, reserve = autofill_boundaries
    fetcher.assert_not_called()
    reserve.assert_not_called()


@pytest.mark.parametrize("other_scope", ["member", "workspace"])
def test_autofill_keeps_the_existing_owner_and_workspace_duplicate_scope(
    api_client,
    database_session,
    active_member,
    second_active_member,
    shared_workspace,
    autofill_boundaries,
    other_scope,
):
    # One posting may legitimately be recorded by another author or in another workspace.
    if other_scope == "member":
        owner_id, workspace_id = second_active_member.id, shared_workspace.id
    else:
        workspace = Workspace(name="Another workspace")
        database_session.add(workspace)
        database_session.flush()
        database_session.add(
            WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=active_member.id,
                role=MembershipRole.OWNER,
            )
        )
        database_session.flush()
        owner_id, workspace_id = active_member.id, workspace.id
    create_application(api_client, workspace_id, owner_id)

    response = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/autofill",
        headers={"X-User-Id": str(active_member.id)},
        json={"job_posting_url": POSTING_URL},
    )
    assert response.status_code == 200
    autofill_boundaries[0].assert_called_once()

"""Exercise posting identity through application creation and personal queue behavior.

Different supported board links to one posting must not bypass an author's duplicate
rule, including after soft deletion. Unknown links retain their normalized URL key.
"""

import pytest

from app.core.enums import MembershipRole
from app.models.membership import WorkspaceMembership
from app.models.user import User


def _payload(url: str) -> dict[str, str]:
    return {
        "company_name": "Stripe",
        "job_title": "Backend Engineer",
        "job_posting_url": url,
        "location": "Remote",
        "work_arrangement": "remote",
        "employment_type": "full_time",
    }


@pytest.mark.parametrize(
    ("url", "alias"),
    [
        (
            "https://job-boards.greenhouse.io/stripe/jobs/12345",
            "https://boards.greenhouse.io/stripe/jobs/12345?gh_src=friend",
        ),
        (
            "https://boards.greenhouse.io/stripe/jobs/12345",
            "https://boards.greenhouse.io/embed/job_app?for=stripe&token=12345",
        ),
        (
            "https://jobs.lever.co/stripe/5de6ddbd-3857-4e59-abba-0f9f24414a8a",
            "https://jobs.lever.co/stripe/5de6ddbd-3857-4e59-abba-0f9f24414a8a/apply?source=friend",
        ),
        (
            "https://jobs.ashbyhq.com/stripe/5de6ddbd-3857-4e59-abba-0f9f24414a8a",
            "https://jobs.ashbyhq.com/stripe/5de6ddbd-3857-4e59-abba-0f9f24414a8a/application?source=friend",
        ),
    ],
)
def test_alternate_board_links_cannot_create_a_second_application(
    api_client, active_member, shared_workspace, url, alias
) -> None:
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    headers = {"X-User-Id": str(active_member.id)}
    posting = _payload(url)
    first = api_client.post(path, headers=headers, json=posting)
    assert first.status_code == 201, first.text
    duplicate = api_client.post(
        path,
        headers=headers,
        json={
            **posting,
            "job_posting_url": alias,
        },
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["error"]["code"] == "duplicate_application"
    applications = api_client.get(path, headers=headers).json()
    assert applications["pagination"]["total_items"] == 1
    assert (
        api_client.delete(f"{path}/{first.json()['id']}", headers=headers).status_code
        == 204
    )
    deleted_duplicate = api_client.post(path, headers=headers, json=_payload(alias))
    assert deleted_duplicate.status_code == 409
    assert deleted_duplicate.json()["error"]["code"] == "deleted_application_exists"


def test_unknown_links_and_different_boards_keep_distinct_postings(
    api_client, active_member, shared_workspace
) -> None:
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    headers = {"X-User-Id": str(active_member.id)}
    for url in (
        "https://jobs.example.test/role?id=1",
        "https://jobs.example.test/role?id=2",
        "https://boards.greenhouse.io/companyone/jobs/12345",
        "https://boards.greenhouse.io/companytwo/jobs/12345",
    ):
        result = api_client.post(path, headers=headers, json=_payload(url))
        assert result.status_code == 201, result.text
    assert (
        api_client.get(path, headers=headers).json()["pagination"]["total_items"] == 4
    )


def test_url_edit_cannot_bypass_the_same_posting_rule(
    api_client, active_member, shared_workspace
) -> None:
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    headers = {"X-User-Id": str(active_member.id)}
    first = api_client.post(
        path,
        headers=headers,
        json=_payload("https://boards.greenhouse.io/stripe/jobs/12345"),
    )
    second = api_client.post(
        path, headers=headers, json=_payload("https://jobs.example.test/other")
    )
    assert first.status_code == second.status_code == 201
    result = api_client.patch(
        f"{path}/{second.json()['id']}",
        headers=headers,
        json={
            "job_posting_url": "https://job-boards.greenhouse.io/stripe/jobs/12345?gh_src=friend"
        },
    )
    assert result.status_code == 409, result.text
    unchanged = api_client.get(f"{path}/{second.json()['id']}", headers=headers)
    assert unchanged.json()["job_posting_url"] == "https://jobs.example.test/other"


def test_private_pass_and_apply_too_cover_alternate_links(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    third = User(email="third-identity@example.test", display_name="Third")
    database_session.add(third)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=third.id,
            role=MembershipRole.MEMBER,
        )
    )
    database_session.flush()
    path = f"/api/v1/workspaces/{shared_workspace.id}/applications"
    me = {"X-User-Id": str(active_member.id)}
    sources = []
    for user, url in (
        (second_active_member, "https://boards.greenhouse.io/stripe/jobs/12345"),
        (third, "https://job-boards.greenhouse.io/stripe/jobs/12345?gh_src=friend"),
    ):
        created = api_client.post(
            path, headers={"X-User-Id": str(user.id)}, json=_payload(url)
        )
        assert created.status_code == 201, created.text
        sources.append(created.json())
    queue = api_client.get(path, headers=me, params={"view": "not_applied"}).json()
    assert queue["pagination"]["total_items"] == 1
    assert queue["items"][0]["applicant_count"] == 2
    assert (
        api_client.post(f"{path}/{sources[0]['id']}/pass", headers=me).status_code
        == 204
    )
    assert (
        api_client.get(path, headers=me, params={"view": "not_applied"}).json()["items"]
        == []
    )
    passed = api_client.get(path, headers=me, params={"view": "passed"}).json()
    assert passed["pagination"]["total_items"] == 1
    assert (
        api_client.delete(f"{path}/{sources[1]['id']}/pass", headers=me).status_code
        == 204
    )
    applied = api_client.post(f"{path}/{sources[1]['id']}/apply-too", headers=me)
    assert applied.status_code == 201, applied.text
    assert (
        api_client.get(path, headers=me, params={"view": "not_applied"}).json()["items"]
        == []
    )

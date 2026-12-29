"""Exercise durable pre-application sharing through the authenticated HTTP interface."""

from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, text

from app.core.enums import (
    EmploymentType,
    JobBoardProvider,
    MembershipRole,
    PostingLevel,
    WorkArrangement,
)
from app.core.time import utc_now
from app.db.row_security import set_workspace_actor
from app.models.job_board import JobBoard
from app.models.job_posting import JobPosting
from app.models.membership import WorkspaceMembership
from app.models.posting_share import PostingShare, SharedPosting
from app.models.user import User
from tests.test_workspace_rls import runtime_role


def _path(workspace, suffix: str = "") -> str:
    return f"/api/v1/workspaces/{workspace.id}/posting-shares{suffix}"


def _as(user) -> dict[str, str]:
    return {"X-User-Id": str(user.id)}


def _payload(recipient, **overrides) -> dict:
    return {
        "request_id": str(uuid4()),
        "reason": "The Python work matches what you want to do.",
        "audience": "members",
        "recipient_ids": [str(recipient.id)],
        "posting": {
            "company_name": "Example Labs",
            "job_title": "Python Engineer",
            "job_posting_url": "https://jobs.example.test/python-engineer",
            "job_description": "Build Python services with our small team.",
        },
        **overrides,
    }


def test_share_precedes_applying_and_retry_preserves_one_recommendation(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    payload = _payload(second_active_member)
    response = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=payload
    )
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["posting"]["company_name"] == "Example Labs"
    assert item["recommendations"][0]["reason"] == payload["reason"]
    retry = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=payload
    )
    assert retry.status_code == 201, retry.text
    assert retry.json()["recommendations"][0]["id"] == item["recommendations"][0]["id"]
    inbox = api_client.get(_path(shared_workspace), headers=_as(second_active_member))
    assert inbox.status_code == 200, inbox.text
    assert len(inbox.json()["items"]) == 1
    assert inbox.json()["items"][0]["viewer_applied"] is False
    applications = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers=_as(second_active_member),
    )
    assert applications.json()["pagination"]["total_items"] == 0


def _share(api_client, workspace, sender, recipient, **overrides) -> dict:
    response = api_client.post(
        _path(workspace), headers=_as(sender), json=_payload(recipient, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_recipient_decisions_are_private_and_apply_credits_sender_without_editing_them(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    item = _share(api_client, shared_workspace, active_member, second_active_member)
    posting_id = item["posting"]["id"]
    decision = api_client.patch(
        _path(shared_workspace, f"/{posting_id}/decision"),
        headers=_as(second_active_member),
        json={"decision": "saved"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["viewer_decision"] == "saved"
    sender_view = api_client.get(
        _path(shared_workspace, f"/{posting_id}"), headers=_as(active_member)
    ).json()
    assert sender_view["viewer_decision"] == "unresolved"
    applied = api_client.post(
        _path(shared_workspace, f"/{posting_id}/apply"),
        headers=_as(second_active_member),
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["owner"]["id"] == str(second_active_member.id)
    assert applied.json()["found_by"]["id"] == str(active_member.id)
    retry = api_client.post(
        _path(shared_workspace, f"/{posting_id}/apply"),
        headers=_as(second_active_member),
    )
    assert retry.json()["id"] == applied.json()["id"]
    listing = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers=_as(active_member),
    ).json()
    assert len(listing["items"]) == 1
    assert listing["items"][0]["owner"]["id"] == str(second_active_member.id)


def test_alias_recommendations_group_and_changed_retry_payload_is_rejected(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    first = _payload(second_active_member)
    first["posting"]["job_posting_url"] = (
        "https://boards.greenhouse.io/example/jobs/123"
    )
    response = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=first
    )
    assert response.status_code == 201, response.text
    posting_id = response.json()["posting"]["id"]
    second = _payload(second_active_member)
    second["posting"]["job_posting_url"] = (
        "https://job-boards.greenhouse.io/example/jobs/123?utm_source=friend"
    )
    response = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=second
    )
    assert response.status_code == 201, response.text
    assert response.json()["posting"]["id"] == posting_id
    inbox = api_client.get(
        _path(shared_workspace), headers=_as(second_active_member)
    ).json()
    assert len(inbox["items"]) == 1
    assert len(inbox["items"][0]["recommendations"]) == 2
    first["reason"] = "A different request using the same ID."
    changed = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=first
    )
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "request_id_reused"


def test_revoke_removes_recipient_access_without_deleting_an_application(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    item = _share(api_client, shared_workspace, active_member, second_active_member)
    posting_id = item["posting"]["id"]
    applied = api_client.post(
        _path(shared_workspace, f"/{posting_id}/apply"),
        headers=_as(second_active_member),
    )
    assert applied.status_code == 200, applied.text
    share_id = item["recommendations"][0]["id"]
    assert (
        api_client.delete(
            _path(shared_workspace, f"/recommendations/{share_id}"),
            headers=_as(second_active_member),
        ).status_code
        == 404
    )
    assert (
        api_client.delete(
            _path(shared_workspace, f"/recommendations/{share_id}"),
            headers=_as(active_member),
        ).status_code
        == 204
    )
    assert (
        api_client.delete(
            _path(shared_workspace, f"/recommendations/{share_id}"),
            headers=_as(active_member),
        ).status_code
        == 204
    )
    assert (
        api_client.get(
            _path(shared_workspace, f"/{posting_id}"), headers=_as(second_active_member)
        ).status_code
        == 404
    )
    assert (
        api_client.get(
            _path(shared_workspace), headers=_as(second_active_member)
        ).json()["items"]
        == []
    )
    application = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{applied.json()['id']}",
        headers=_as(second_active_member),
    )
    assert application.status_code == 200


def test_huddle_captures_current_recipients_and_targeted_shares_do_not_leak(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    item = _share(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        audience="huddle",
        recipient_ids=[],
    )
    assert item["recommendations"][0]["recipient_count"] == 1
    newcomer = User(email="newcomer@example.test", display_name="Newcomer")
    database_session.add(newcomer)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=newcomer.id,
            role=MembershipRole.MEMBER,
        )
    )
    database_session.flush()
    assert (
        api_client.get(_path(shared_workspace), headers=_as(newcomer)).json()["items"]
        == []
    )
    assert (
        api_client.get(
            _path(shared_workspace, f"/{item['posting']['id']}"), headers=_as(newcomer)
        ).status_code
        == 404
    )
    invalid = _payload(newcomer)
    invalid["recipient_ids"] = [str(uuid4())]
    assert (
        api_client.post(
            _path(shared_workspace), headers=_as(active_member), json=invalid
        ).status_code
        == 400
    )


def test_runtime_role_enforces_audiences_and_keeps_decisions_private(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    with runtime_role(database_session):
        database_session.execute(text("RESET ROLE"))
        database_session.execute(
            text(
                "GRANT EXECUTE ON FUNCTION public.applytogether_share_sender(uuid), public.applytogether_share_recipient(uuid), public.applytogether_revoke_posting_shares(uuid,uuid) TO applytogether_rls_test"
            )
        )
        database_session.execute(text("SET LOCAL ROLE applytogether_rls_test"))
        item = _share(api_client, shared_workspace, active_member, second_active_member)
        posting_id = item["posting"]["id"]
        decided = api_client.patch(
            _path(shared_workspace, f"/{posting_id}/decision"),
            headers=_as(second_active_member),
            json={"decision": "passed"},
        )
        assert decided.status_code == 200, decided.text
        set_workspace_actor(database_session, active_member.id)
        assert (
            database_session.scalar(
                text("SELECT count(*) FROM shared_posting_decisions")
            )
            == 0
        )
        set_workspace_actor(database_session, second_active_member.id)
        assert (
            database_session.scalar(
                text("SELECT count(*) FROM shared_posting_decisions")
            )
            == 1
        )
        inbox = api_client.get(
            _path(shared_workspace), headers=_as(second_active_member)
        )
        assert inbox.status_code == 200, inbox.text
        assert inbox.json()["items"][0]["viewer_decision"] == "passed"


def test_member_removal_and_readmission_do_not_revive_old_recommendations(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    item = _share(api_client, shared_workspace, active_member, second_active_member)
    set_workspace_actor(database_session, active_member.id)
    database_session.execute(
        text(
            "SELECT public.applytogether_revoke_posting_shares(:workspace_id,:user_id)"
        ),
        {"workspace_id": shared_workspace.id, "user_id": second_active_member.id},
    )
    # Re-admission must not reset the old per-recommendation revocation timestamp.
    membership = database_session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == shared_workspace.id,
            WorkspaceMembership.user_id == second_active_member.id,
        )
    )
    assert membership is not None
    membership.removed_at = None
    database_session.flush()
    assert (
        api_client.get(
            _path(shared_workspace, f"/{item['posting']['id']}"),
            headers=_as(second_active_member),
        ).status_code
        == 404
    )


def test_shared_snapshot_survives_global_posting_purge(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    board = JobBoard(
        provider=JobBoardProvider.GREENHOUSE,
        token="durable",
        company_name="Durable Labs",
    )
    database_session.add(board)
    database_session.flush()
    source = JobPosting(
        board_id=board.id,
        external_id="123",
        posting_key="greenhouse:durable:123",
        company_name="Durable Labs",
        title="Software Engineer",
        location="Remote",
        url="https://boards.greenhouse.io/durable/jobs/123",
        description="Build useful software.",
        level=PostingLevel.ENTRY,
        work_arrangement=WorkArrangement.REMOTE,
        employment_type=EmploymentType.FULL_TIME,
        classifier_version=1,
    )
    database_session.add(source)
    database_session.flush()
    item = _share(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        posting=None,
        posting_id=str(source.id),
    )
    database_session.delete(source)
    database_session.flush()
    opened = api_client.get(
        _path(shared_workspace, f"/{item['posting']['id']}"),
        headers=_as(second_active_member),
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["posting"]["company_name"] == "Durable Labs"
    assert opened.json()["posting"]["job_description"] == "Build useful software."


def test_needs_attention_filters_before_pagination_and_keeps_saved_choices(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    postings = []
    for index in range(4):
        payload = _payload(second_active_member)
        payload["posting"]["job_posting_url"] = (
            f"https://jobs.example.test/attention/{index}"
        )
        payload["posting"]["company_name"] = f"Attention {index}"
        response = api_client.post(
            _path(shared_workspace), headers=_as(active_member), json=payload
        )
        assert response.status_code == 201, response.text
        postings.append(response.json()["posting"]["id"])
    for posting_id, decision in ((postings[0], "saved"), (postings[1], "passed")):
        assert (
            api_client.patch(
                _path(shared_workspace, f"/{posting_id}/decision"),
                headers=_as(second_active_member),
                json={"decision": decision},
            ).status_code
            == 200
        )
    assert (
        api_client.post(
            _path(shared_workspace, f"/{postings[2]}/apply"),
            headers=_as(second_active_member),
        ).status_code
        == 200
    )
    first = api_client.get(
        _path(shared_workspace),
        headers=_as(second_active_member),
        params={"needs_attention": True, "page_size": 1},
    ).json()
    second = api_client.get(
        _path(shared_workspace),
        headers=_as(second_active_member),
        params={"needs_attention": True, "page_size": 1, "page": 2},
    ).json()
    assert first["pagination"]["total_items"] == 2
    assert len(first["items"]) == len(second["items"]) == 1
    assert {
        first["items"][0]["posting"]["id"],
        second["items"][0]["posting"]["id"],
    } == {postings[0], postings[3]}
    all_items = api_client.get(
        _path(shared_workspace), headers=_as(second_active_member)
    ).json()
    assert all_items["pagination"]["total_items"] == 4


def test_employer_link_retains_trusted_key_and_rejects_canonical_alias(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    board = JobBoard(
        provider=JobBoardProvider.GREENHOUSE, token="custom", company_name="Custom Labs"
    )
    database_session.add(board)
    database_session.flush()
    source = JobPosting(
        board_id=board.id,
        external_id="456",
        posting_key="greenhouse:custom:456",
        company_name="Custom Labs",
        title="Software Engineer",
        location="Remote",
        url="https://custom.example.test/careers?gh_jid=456",
        description="Build useful software.",
        level=PostingLevel.ENTRY,
        work_arrangement=WorkArrangement.REMOTE,
        employment_type=EmploymentType.FULL_TIME,
        classifier_version=1,
    )
    database_session.add(source)
    database_session.flush()
    item = _share(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        posting=None,
        posting_id=str(source.id),
    )
    manual = _payload(second_active_member)
    manual["posting"]["job_posting_url"] = source.url + "&utm_source=teammate"
    same = api_client.post(
        _path(shared_workspace), headers=_as(active_member), json=manual
    )
    assert same.status_code == 201, same.text
    assert same.json()["posting"]["id"] == item["posting"]["id"]
    applied = api_client.post(
        _path(shared_workspace, f"/{item['posting']['id']}/apply"),
        headers=_as(second_active_member),
    )
    assert applied.status_code == 200, applied.text
    duplicate = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers=_as(second_active_member),
        json={
            "company_name": "Custom Labs",
            "job_title": "Software Engineer",
            "job_posting_url": "https://boards.greenhouse.io/custom/jobs/456",
            "location": "Remote",
            "work_arrangement": "remote",
            "employment_type": "full_time",
        },
    )
    assert duplicate.status_code == 409, duplicate.text
    canonical_application = api_client.post(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers=_as(active_member),
        json={
            "company_name": "Custom Labs",
            "job_title": "Software Engineer",
            "job_posting_url": "https://boards.greenhouse.io/custom/jobs/456",
            "location": "Remote",
            "work_arrangement": "remote",
            "employment_type": "full_time",
        },
    )
    assert canonical_application.status_code == 201, canonical_application.text
    teammate_detail = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{applied.json()['id']}",
        headers=_as(active_member),
    )
    assert teammate_detail.status_code == 200, teammate_detail.text
    assert teammate_detail.json()["viewer_applied"] is True
    source.closed_at = utc_now()
    database_session.flush()
    own_detail = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications/{canonical_application.json()['id']}",
        headers=_as(active_member),
    )
    assert own_detail.json()["deadline"]["availability"] == "closed"
    assert (
        api_client.get(
            _path(shared_workspace),
            headers=_as(second_active_member),
            params={"needs_attention": True},
        ).json()["items"]
        == []
    )


def test_shared_posting_warns_when_board_closes_it_and_keeps_context_readable(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    board = JobBoard(
        provider=JobBoardProvider.GREENHOUSE,
        token="closing",
        company_name="Closing Labs",
    )
    database_session.add(board)
    database_session.flush()
    source = JobPosting(
        board_id=board.id,
        external_id="789",
        posting_key="greenhouse:closing:789",
        company_name="Closing Labs",
        title="Software Engineer",
        location="Remote",
        url="https://boards.greenhouse.io/closing/jobs/789",
        description="Build useful software.",
        level=PostingLevel.ENTRY,
        work_arrangement=WorkArrangement.REMOTE,
        employment_type=EmploymentType.FULL_TIME,
        classifier_version=1,
    )
    database_session.add(source)
    database_session.flush()
    item = _share(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        posting=None,
        posting_id=str(source.id),
    )
    source.closed_at = utc_now()
    database_session.flush()
    opened = api_client.get(
        _path(shared_workspace, f"/{item['posting']['id']}"),
        headers=_as(second_active_member),
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["posting"]["deadline"]["availability"] == "closed"
    refused = api_client.post(
        _path(shared_workspace, f"/{item['posting']['id']}/apply"),
        headers=_as(second_active_member),
    )
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "posting_closed"


def test_inbox_orders_by_latest_recommendation_visible_to_the_viewer(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    third = User(email=f"third-{uuid4().hex}@example.test", display_name="Third")
    database_session.add(third)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=third.id,
            role=MembershipRole.MEMBER,
        )
    )
    database_session.commit()

    def share(sender, recipient, name: str) -> dict:
        return _share(
            api_client,
            shared_workspace,
            sender,
            recipient,
            posting={
                "company_name": name,
                "job_title": "Engineer",
                "job_posting_url": f"https://jobs.example.test/order/{name}",
            },
        )

    older = share(active_member, second_active_member, "older")
    newer = share(active_member, second_active_member, "newer")
    again = share(third, second_active_member, "older")
    # Only the third member can see this later recommendation.
    hidden = share(active_member, third, "newer")
    # Every request joins one test transaction, so now() is the same for all rows.
    start = utc_now() - timedelta(days=5)
    for item, day in ((older, 0), (newer, 1)):
        posting = database_session.get(SharedPosting, UUID(item["posting"]["id"]))
        posting.created_at = start + timedelta(days=day)
    for item, day in ((older, 0), (newer, 1), (again, 2), (hidden, 3)):
        latest = item["recommendations"][-1]["id"]
        ids = {entry["id"] for entry in item["recommendations"]}
        if item is hidden:
            ids -= {newer["recommendations"][0]["id"]}
            latest = ids.pop()
        database_session.get(PostingShare, UUID(latest)).created_at = start + timedelta(
            days=day
        )
    database_session.commit()

    def names(user) -> list[str]:
        items = api_client.get(_path(shared_workspace), headers=_as(user)).json()
        return [item["posting"]["company_name"] for item in items["items"]]

    assert names(second_active_member) == ["older", "newer"]
    assert names(third) == ["newer"]

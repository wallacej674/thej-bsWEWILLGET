"""Exercise fixed workspace review audiences, comments and retained private boundaries.

HTTP workflows cover immutable sharing, revocation and retries. Restricted-role
checks prove that a workspace role or comment UUID cannot bypass the parent audience.
"""

from uuid import uuid4

from sqlalchemy import select, text

from app.core.enums import MembershipRole
from app.db.row_security import set_workspace_actor
from app.models.collaboration import ReviewComment
from app.models.membership import WorkspaceMembership
from app.models.user import User
from tests.test_account_data import PASSWORD, login
from tests.test_collaboration import _headers, _path, _review_payload
from tests.test_workspace_rls import runtime_role


def _member(session, workspace, *, role=MembershipRole.MEMBER):
    user = User(
        email=f"review-{uuid4().hex}@example.test", display_name="Review member"
    )
    session.add(user)
    session.flush()
    membership = WorkspaceMembership(
        workspace_id=workspace.id, user_id=user.id, role=role
    )
    session.add(membership)
    session.flush()
    return user, membership


def _workspace_review(client, workspace, requester, **overrides):
    payload = {
        "request_id": str(uuid4()),
        "audience": "workspace",
        "question": "Is this accomplishment clear?",
        "resume_text": "  My deliberately selected resume excerpt.  ",
    }
    payload.update(overrides)
    response = client.post(
        _path(workspace, "help-requests"), headers=_headers(requester), json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


def _comment(
    client, base, user, text="Add who benefited from that work.", request_id=None
):
    return client.post(
        f"{base}/comments",
        headers=_headers(user),
        json={"request_id": request_id or str(uuid4()), "text": text},
    )


def test_workspace_review_comments_close_and_delete_work_as_one_flow(
    api_client, active_member, second_active_member, shared_workspace
):
    review = _workspace_review(api_client, shared_workspace, active_member)
    base = f"{_path(shared_workspace, 'help-requests')}/{review['id']}"
    assert review["audience"] == "workspace"
    assert review["helper_id"] is None and review["helper_name"] is None
    assert review["status"] == "open"
    assert review["resume_text"] == "  My deliberately selected resume excerpt.  "
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 200
    )
    request_id = str(uuid4())
    response = _comment(api_client, base, second_active_member, request_id=request_id)
    assert response.status_code == 201, response.text
    comment = response.json()
    assert comment["review_id"] == review["id"]
    assert comment["request_id"] == request_id
    assert comment["user_id"] == str(second_active_member.id)
    assert (
        api_client.get(base, headers=_headers(active_member)).json()["comment_count"]
        == 1
    )
    assert (
        api_client.post(
            f"{base}/close", headers=_headers(second_active_member)
        ).status_code
        == 403
    )
    closed = api_client.post(f"{base}/close", headers=_headers(active_member))
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"
    assert (
        api_client.post(f"{base}/close", headers=_headers(active_member)).json()[
            "closed_at"
        ]
        == closed.json()["closed_at"]
    )
    assert (
        api_client.get(
            f"{base}/comments", headers=_headers(second_active_member)
        ).json()["pagination"]["total_items"]
        == 1
    )
    assert _comment(api_client, base, second_active_member).status_code == 409
    retry = _comment(api_client, base, second_active_member, request_id=request_id)
    assert retry.status_code == 201 and retry.json()["id"] == comment["id"]
    assert api_client.delete(base, headers=_headers(active_member)).status_code == 204
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 404
    )
    assert (
        api_client.get(
            f"{base}/comments", headers=_headers(second_active_member)
        ).status_code
        == 404
    )


def test_workspace_audience_is_fixed_and_removal_does_not_restore_old_grants(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    existing, membership = _member(database_session, shared_workspace)
    review = _workspace_review(api_client, shared_workspace, active_member)
    base = f"{_path(shared_workspace, 'help-requests')}/{review['id']}"
    late, _ = _member(database_session, shared_workspace, role=MembershipRole.OWNER)
    assert api_client.get(base, headers=_headers(late)).status_code == 404
    assert api_client.get(base, headers=_headers(existing)).status_code == 200
    removed = api_client.delete(
        f"/api/v1/workspaces/{shared_workspace.id}/members/{existing.id}",
        headers=_headers(active_member),
    )
    assert removed.status_code == 204, removed.text
    database_session.refresh(membership)
    membership.removed_at = None
    database_session.flush()
    assert api_client.get(base, headers=_headers(existing)).status_code == 404
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 200
    )


def test_old_private_requests_never_become_workspace_posts(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    other, _ = _member(database_session, shared_workspace, role=MembershipRole.OWNER)
    payload = _review_payload(second_active_member)
    response = api_client.post(
        _path(shared_workspace, "help-requests"),
        headers=_headers(active_member),
        json=payload,
    )
    assert response.status_code == 201
    assert response.json()["audience"] == "teammate"
    base = f"{_path(shared_workspace, 'help-requests')}/{response.json()['id']}"
    assert api_client.get(base, headers=_headers(other)).status_code == 404
    retry = api_client.post(
        _path(shared_workspace, "help-requests"),
        headers=_headers(active_member),
        json=payload,
    )
    assert retry.status_code == 201 and retry.json()["id"] == response.json()["id"]
    changed = {**payload, "audience": "workspace", "helper_id": None}
    assert (
        api_client.post(
            _path(shared_workspace, "help-requests"),
            headers=_headers(active_member),
            json=changed,
        ).status_code
        == 409
    )
    assert (
        api_client.post(f"{base}/close", headers=_headers(active_member)).status_code
        == 200
    )
    assert (
        api_client.post(
            f"{base}/accept", headers=_headers(second_active_member)
        ).status_code
        == 409
    )
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 200
    )


def test_requester_removal_ends_distribution_without_republishing_on_readmission(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    requester, membership = _member(database_session, shared_workspace)
    review = _workspace_review(api_client, shared_workspace, requester)
    base = f"{_path(shared_workspace, 'help-requests')}/{review['id']}"
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 200
    )
    assert (
        api_client.delete(
            f"/api/v1/workspaces/{shared_workspace.id}/members/{requester.id}",
            headers=_headers(active_member),
        ).status_code
        == 204
    )
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 404
    )
    database_session.refresh(membership)
    membership.removed_at = None
    database_session.flush()
    retained = api_client.get(base, headers=_headers(requester))
    assert retained.status_code == 200
    assert retained.json()["status"] == "cancelled"
    assert (
        api_client.get(base, headers=_headers(second_active_member)).status_code == 404
    )


def test_runtime_role_enforces_group_grants_comment_authorship_and_parent_deletion(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    observer, _ = _member(database_session, shared_workspace, role=MembershipRole.OWNER)
    with runtime_role(database_session):
        review = _workspace_review(api_client, shared_workspace, active_member)
        base = f"{_path(shared_workspace, 'help-requests')}/{review['id']}"
        response = _comment(api_client, base, second_active_member)
        assert response.status_code == 201, response.text
        comment_id = response.json()["id"]
        assert (
            api_client.delete(
                f"{base}/comments/{comment_id}", headers=_headers(observer)
            ).status_code
            == 403
        )
        set_workspace_actor(database_session, second_active_member.id)
        changed = database_session.execute(
            text("UPDATE help_requests SET status = 'closed' WHERE id = :id"),
            {"id": review["id"]},
        )
        assert changed.rowcount == 0
        # Add a late member as fixture setup, then resume the runtime role.
        database_session.execute(text("RESET ROLE"))
        late, _ = _member(database_session, shared_workspace, role=MembershipRole.OWNER)
        database_session.execute(text("SET LOCAL ROLE applytogether_rls_test"))
        set_workspace_actor(database_session, late.id)
        assert (
            database_session.scalar(
                text("SELECT count(*) FROM help_requests WHERE id = :id"),
                {"id": review["id"]},
            )
            == 0
        )
        assert (
            database_session.scalar(
                text("SELECT count(*) FROM review_comments WHERE review_id = :id"),
                {"id": review["id"]},
            )
            == 0
        )
        assert api_client.get(base, headers=_headers(late)).status_code == 404
        assert (
            api_client.get(f"{base}/comments", headers=_headers(late)).status_code
            == 404
        )
        closed = api_client.post(f"{base}/close", headers=_headers(active_member))
        assert closed.status_code == 200, closed.text
        assert _comment(api_client, base, second_active_member).status_code == 409
        assert (
            api_client.delete(
                f"{base}/comments/{comment_id}", headers=_headers(second_active_member)
            ).status_code
            == 204
        )
        deleted = api_client.delete(base, headers=_headers(active_member))
        assert deleted.status_code == 204, deleted.text
        set_workspace_actor(database_session, active_member.id)
        assert (
            database_session.scalar(
                text("SELECT resume_text FROM help_requests WHERE id = :id"),
                {"id": review["id"]},
            )
            == ""
        )
        set_workspace_actor(database_session, second_active_member.id)
        assert (
            database_session.scalar(
                text("SELECT count(*) FROM review_comments WHERE review_id = :id"),
                {"id": review["id"]},
            )
            == 0
        )


def test_comments_are_paginated_safe_to_retry_and_removable_by_requester(
    api_client, active_member, second_active_member, shared_workspace
):
    review = _workspace_review(api_client, shared_workspace, active_member)
    base = f"{_path(shared_workspace, 'help-requests')}/{review['id']}"
    submitted = []
    for index in range(21):
        response = _comment(
            api_client, base, second_active_member, text=f"Suggestion {index}"
        )
        assert response.status_code == 201
        submitted.append(response.json())
    page = api_client.get(f"{base}/comments", headers=_headers(active_member)).json()
    assert len(page["items"]) == 20
    assert page["pagination"] == {
        "page": 1,
        "page_size": 20,
        "total_items": 21,
        "total_pages": 2,
    }
    second = api_client.get(
        f"{base}/comments", headers=_headers(active_member), params={"page": 2}
    ).json()
    assert len(second["items"]) == 1
    assert {item["id"] for item in page["items"]}.isdisjoint(
        {item["id"] for item in second["items"]}
    )
    assert (
        api_client.get(
            f"{base}/comments",
            headers=_headers(active_member),
            params={"page_size": 101},
        ).status_code
        == 422
    )
    first = submitted[0]
    assert (
        _comment(
            api_client,
            base,
            second_active_member,
            text="Changed retry",
            request_id=first["request_id"],
        ).status_code
        == 409
    )
    assert (
        api_client.delete(
            f"{base}/comments/{first['id']}", headers=_headers(active_member)
        ).status_code
        == 204
    )
    assert (
        api_client.get(base, headers=_headers(active_member)).json()["comment_count"]
        == 20
    )
    assert (
        _comment(
            api_client,
            base,
            second_active_member,
            text=first["text"],
            request_id=first["request_id"],
        ).status_code
        == 409
    )
    assert (
        _comment(api_client, base, second_active_member, text="x" * 2001).status_code
        == 422
    )
    assert (
        _comment(api_client, base, second_active_member, text="  ").status_code == 422
    )


def test_group_export_and_account_cleanup_keep_only_owned_comment_data(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    own = _workspace_review(
        api_client, shared_workspace, active_member, resume_text="OWN_RESUME_ONLY"
    )
    other = _workspace_review(
        api_client,
        shared_workspace,
        second_active_member,
        resume_text="OTHER_RESUME_SECRET",
    )
    own_base = f"{_path(shared_workspace, 'help-requests')}/{own['id']}"
    other_base = f"{_path(shared_workspace, 'help-requests')}/{other['id']}"
    received = _comment(
        api_client, own_base, second_active_member, text="Received response"
    )
    authored = _comment(
        api_client, other_base, active_member, text="My authored response"
    )
    assert received.status_code == authored.status_code == 201
    exported = api_client.get(
        "/api/v1/users/me/export", headers=_headers(active_member)
    )
    assert exported.status_code == 200, exported.text
    data = exported.json()
    assert data["help_requests"][0]["comments"][0]["text"] == "Received response"
    assert [comment["text"] for comment in data["review_comments"]] == [
        "My authored response"
    ]
    assert "OTHER_RESUME_SECRET" not in exported.text
    headers = login(api_client, database_session, active_member)
    deleted = api_client.request(
        "DELETE", "/api/v1/users/me", headers=headers, json={"password": PASSWORD}
    )
    assert deleted.status_code == 204, deleted.text
    database_session.expire_all()
    for comment in database_session.scalars(select(ReviewComment)):
        assert comment.text == "" and comment.deleted_at is not None
    assert (
        api_client.get(own_base, headers=_headers(second_active_member)).status_code
        == 404
    )
    assert (
        api_client.get(other_base, headers=_headers(second_active_member)).json()[
            "comment_count"
        ]
        == 0
    )


def test_workspace_review_requires_a_current_recipient_and_valid_audience(
    api_client, active_member, second_active_member, shared_workspace
):
    invalid = {**_review_payload(second_active_member), "audience": "workspace"}
    base = _path(shared_workspace, "help-requests")
    assert (
        api_client.post(base, headers=_headers(active_member), json=invalid).status_code
        == 422
    )
    solo = api_client.post(
        "/api/v1/workspaces",
        headers=_headers(active_member),
        json={"name": "Solo review"},
    )
    assert solo.status_code == 201
    payload = {
        "request_id": str(uuid4()),
        "audience": "workspace",
        "question": "Can someone review this?",
        "resume_text": "A selected excerpt",
    }
    refused = api_client.post(
        f"/api/v1/workspaces/{solo.json()['id']}/help-requests",
        headers=_headers(active_member),
        json=payload,
    )
    assert refused.status_code == 400
    assert refused.json()["error"]["code"] == "review_recipient_required"


def test_commenting_clears_a_workspace_review_from_attention(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    third, _ = _member(database_session, shared_workspace)
    database_session.commit()
    review = _workspace_review(api_client, shared_workspace, active_member)
    base = _path(shared_workspace, "help-requests")

    def waiting(user):
        response = api_client.get(
            base, headers=_headers(user), params={"needs_attention": True}
        )
        return response.json()["pagination"]["total_items"]

    assert waiting(second_active_member) == waiting(third) == 1
    comment = _comment(api_client, f"{base}/{review['id']}", second_active_member)
    assert comment.status_code == 201, comment.text
    assert waiting(second_active_member) == 0
    assert waiting(third) == waiting(active_member) == 1
    listed = api_client.get(base, headers=_headers(second_active_member)).json()
    assert listed["pagination"]["total_items"] == 1
    removed = api_client.delete(
        f"{base}/{review['id']}/comments/{comment.json()['id']}",
        headers=_headers(second_active_member),
    )
    assert removed.status_code == 204
    assert waiting(second_active_member) == 1

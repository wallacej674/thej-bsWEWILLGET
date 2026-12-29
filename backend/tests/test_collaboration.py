"""Exercise review privacy/revocation, private action completion and weekly snapshots.

Tests use HTTP behavior and the real migration graph. Raw runtime-role checks ensure
privacy is enforced below route filters; membership readmission must not revive grants.
"""

from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, text

from app.core.enums import MembershipRole
from app.core.time import application_today, utc_now
from app.db.row_security import set_workspace_actor
from app.models.collaboration import HelpRequest, PersonalAction, WeeklyCheckin
from app.models.job_board import JobBoard
from app.models.job_posting import JobPosting
from app.models.membership import WorkspaceMembership
from app.models.user import User
from tests.test_account_data import PASSWORD, login
from tests.test_ai_resume_tailor import create_application
from tests.test_workspace_rls import runtime_role


def _headers(user):
    return {"X-User-Id": str(user.id)}


def _path(workspace, feature):
    return f"/api/v1/workspaces/{workspace.id}/{feature}"


def _review_payload(helper, **overrides):
    payload = {
        "request_id": str(uuid4()),
        "helper_id": str(helper.id),
        "question": "Does this describe the result clearly?",
        "resume_text": "  Built the reporting API.\nReduced manual work by 4 hours.  ",
    }
    return {**payload, **overrides}


def _another_owner(session, workspace):
    user = User(email=f"owner-{uuid4().hex}@example.test", display_name="Other owner")
    session.add(user)
    session.flush()
    session.add(
        WorkspaceMembership(
            workspace_id=workspace.id, user_id=user.id, role=MembershipRole.OWNER
        )
    )
    session.flush()
    return user


def test_review_keeps_fixed_text_private_and_has_a_complete_lifecycle(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    outsider = _another_owner(database_session, shared_workspace)
    base = _path(shared_workspace, "help-requests")
    payload = _review_payload(second_active_member)
    created = api_client.post(base, headers=_headers(active_member), json=payload)
    assert created.status_code == 201, created.text
    result = created.json()
    assert result["resume_text"] == payload["resume_text"]
    assert result["status"] == "pending"
    path = f"{base}/{result['id']}"
    assert api_client.get(path, headers=_headers(outsider)).status_code == 404
    assert api_client.get(base, headers=_headers(outsider)).json()["items"] == []
    assert (
        api_client.post(f"{path}/accept", headers=_headers(active_member)).status_code
        == 403
    )
    assert (
        api_client.post(
            f"{path}/feedback",
            headers=_headers(second_active_member),
            json={"feedback": "Too soon"},
        ).status_code
        == 409
    )

    accepted = api_client.post(f"{path}/accept", headers=_headers(second_active_member))
    assert accepted.status_code == 200, accepted.text
    repeated = api_client.post(f"{path}/accept", headers=_headers(second_active_member))
    assert repeated.json()["accepted_at"] == accepted.json()["accepted_at"]
    feedback = {"feedback": "Add the reporting volume and who used it."}
    completed = api_client.post(
        f"{path}/feedback", headers=_headers(second_active_member), json=feedback
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    attention = api_client.get(
        base, headers=_headers(active_member), params={"needs_attention": True}
    ).json()
    assert attention["pagination"]["total_items"] == 1
    assert (
        api_client.get(
            base,
            headers=_headers(second_active_member),
            params={"needs_attention": True},
        ).json()["pagination"]["total_items"]
        == 0
    )
    assert (
        api_client.post(
            f"{path}/feedback", headers=_headers(second_active_member), json=feedback
        ).json()["completed_at"]
        == completed.json()["completed_at"]
    )
    assert (
        api_client.post(
            f"{path}/feedback",
            headers=_headers(second_active_member),
            json={"feedback": "Replace it"},
        ).status_code
        == 409
    )
    assert (
        api_client.post(f"{path}/cancel", headers=_headers(active_member)).status_code
        == 409
    )
    acknowledged = api_client.post(
        f"{path}/acknowledge", headers=_headers(active_member)
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["acknowledged_at"] is not None
    assert (
        api_client.get(
            base, headers=_headers(active_member), params={"needs_attention": True}
        ).json()["items"]
        == []
    )
    assert (
        api_client.delete(path, headers=_headers(second_active_member)).status_code
        == 404
    )
    assert api_client.delete(path, headers=_headers(active_member)).status_code == 204
    assert api_client.get(path, headers=_headers(active_member)).status_code == 404
    assert (
        api_client.get(path, headers=_headers(second_active_member)).status_code == 404
    )
    database_session.expire_all()
    tombstone = database_session.get(HelpRequest, UUID(payload["request_id"]))
    assert tombstone.question == tombstone.resume_text == ""
    assert tombstone.feedback is None
    assert (
        api_client.post(base, headers=_headers(active_member), json=payload).status_code
        == 409
    )


def test_review_retry_duplicate_cancel_and_decline_do_not_leak(
    api_client, active_member, second_active_member, shared_workspace
):
    base = _path(shared_workspace, "help-requests")
    payload = _review_payload(second_active_member)
    first = api_client.post(base, headers=_headers(active_member), json=payload)
    assert first.status_code == 201
    assert (
        api_client.post(base, headers=_headers(active_member), json=payload).json()[
            "id"
        ]
        == first.json()["id"]
    )
    changed = {**payload, "resume_text": "A different snapshot"}
    assert (
        api_client.post(base, headers=_headers(active_member), json=changed).status_code
        == 409
    )
    duplicate = {**payload, "request_id": str(uuid4())}
    assert (
        api_client.post(
            base, headers=_headers(active_member), json=duplicate
        ).status_code
        == 409
    )
    path = f"{base}/{first.json()['id']}"
    assert (
        api_client.post(f"{path}/cancel", headers=_headers(active_member)).status_code
        == 200
    )
    assert (
        api_client.post(f"{path}/cancel", headers=_headers(active_member)).status_code
        == 200
    )
    assert (
        api_client.get(path, headers=_headers(second_active_member)).status_code == 404
    )
    assert (
        api_client.get(
            base, headers=_headers(second_active_member), params={"view": "incoming"}
        ).json()["items"]
        == []
    )
    next_request = api_client.post(
        base, headers=_headers(active_member), json=duplicate
    )
    assert next_request.status_code == 201
    next_path = f"{base}/{next_request.json()['id']}"
    declined = api_client.post(
        f"{next_path}/decline", headers=_headers(second_active_member)
    )
    assert declined.status_code == 200
    assert declined.json()["resume_text"] == ""
    assert (
        api_client.get(next_path, headers=_headers(second_active_member)).status_code
        == 404
    )
    assert (
        api_client.get(next_path, headers=_headers(active_member)).json()["status"]
        == "declined"
    )


def test_help_rejects_self_blank_and_invisible_context(
    api_client, active_member, second_active_member, shared_workspace
):
    base = _path(shared_workspace, "help-requests")
    assert (
        api_client.post(
            base, headers=_headers(active_member), json=_review_payload(active_member)
        ).status_code
        == 422
    )
    assert (
        api_client.post(
            base,
            headers=_headers(active_member),
            json=_review_payload(second_active_member, resume_text=" \n "),
        ).status_code
        == 422
    )
    assert (
        api_client.post(
            base,
            headers=_headers(active_member),
            json=_review_payload(second_active_member, application_id=str(uuid4())),
        ).status_code
        == 404
    )
    assert (
        api_client.post(
            base,
            headers=_headers(active_member),
            json=_review_payload(second_active_member, shared_posting_id=str(uuid4())),
        ).status_code
        == 404
    )
    assert (
        api_client.post(
            base,
            headers=_headers(active_member),
            json=_review_payload(
                second_active_member,
                shared_posting_id=str(uuid4()),
                application_id=str(uuid4()),
            ),
        ).status_code
        == 422
    )


def test_removing_and_readmitting_helper_preserves_completed_history_without_grant(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    membership = database_session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == shared_workspace.id,
            WorkspaceMembership.user_id == second_active_member.id,
        )
    )
    membership.role = MembershipRole.MEMBER
    database_session.flush()
    base = _path(shared_workspace, "help-requests")
    created = api_client.post(
        base,
        headers=_headers(active_member),
        json=_review_payload(second_active_member),
    )
    assert created.status_code == 201
    path = f"{base}/{created.json()['id']}"
    assert (
        api_client.post(
            f"{path}/accept", headers=_headers(second_active_member)
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"{path}/feedback",
            headers=_headers(second_active_member),
            json={"feedback": "Keep the result, add context."},
        ).status_code
        == 200
    )
    pending = api_client.post(
        base,
        headers=_headers(active_member),
        json=_review_payload(second_active_member),
    )
    assert pending.status_code == 201
    removed = api_client.delete(
        f"/api/v1/workspaces/{shared_workspace.id}/members/{second_active_member.id}",
        headers=_headers(active_member),
    )
    assert removed.status_code == 204, removed.text
    retained = api_client.get(path, headers=_headers(active_member))
    assert retained.status_code == 200
    assert retained.json()["status"] == "completed"
    assert retained.json()["feedback"] == "Keep the result, add context."
    assert retained.json()["helper_access_revoked_at"] is not None
    cancelled = api_client.get(
        f"{base}/{pending.json()['id']}", headers=_headers(active_member)
    )
    assert cancelled.json()["status"] == "cancelled"
    assert (
        api_client.get(path, headers=_headers(second_active_member)).status_code == 403
    )
    # Readmission restores membership, not the old review's explicit grant.
    database_session.expire_all()
    membership.removed_at = None
    database_session.flush()
    assert (
        api_client.get(path, headers=_headers(second_active_member)).status_code == 404
    )
    assert api_client.get(path, headers=_headers(active_member)).status_code == 200


def test_personal_actions_stay_private_and_never_count_as_applications(
    api_client, active_member, second_active_member, shared_workspace
):
    base = _path(shared_workspace, "personal-actions")
    payload = {
        "request_id": str(uuid4()),
        "text": "Ask about the interview process",
        "type": "follow_up",
        "due_date": application_today().isoformat(),
    }
    created = api_client.post(base, headers=_headers(active_member), json=payload)
    assert created.status_code == 201, created.text
    path = f"{base}/{created.json()['id']}"
    assert (
        api_client.post(base, headers=_headers(active_member), json=payload).json()[
            "id"
        ]
        == created.json()["id"]
    )
    assert (
        api_client.get(base, headers=_headers(second_active_member)).json()["items"]
        == []
    )
    assert (
        api_client.patch(
            path, headers=_headers(second_active_member), json={"completed": True}
        ).status_code
        == 404
    )
    done = api_client.patch(
        path,
        headers=_headers(active_member),
        json={"completed": True, "due_date": None},
    )
    assert done.status_code == 200
    assert done.json()["completed_at"] is not None
    assert done.json()["due_date"] is None
    assert api_client.get(base, headers=_headers(active_member)).json()["items"] == []
    history = api_client.get(
        base, headers=_headers(active_member), params={"include_completed": True}
    ).json()
    assert history["pagination"]["total_items"] == 1
    assert (
        api_client.patch(
            path, headers=_headers(active_member), json={"completed": False}
        ).json()["completed_at"]
        is None
    )
    assert (
        api_client.patch(
            path, headers=_headers(active_member), json={"text": None}
        ).status_code
        == 422
    )
    week = api_client.get(
        _path(shared_workspace, "applications/my-week"), headers=_headers(active_member)
    ).json()
    assert week["applied_this_week"] == 0
    assert api_client.delete(path, headers=_headers(active_member)).status_code == 204
    assert (
        api_client.post(base, headers=_headers(active_member), json=payload).status_code
        == 409
    )


def test_weekly_checkin_snapshots_counts_authority_and_rollover(
    api_client, active_member, second_active_member, shared_workspace, monkeypatch
):
    base = _path(shared_workspace, "weekly-checkins")
    current = api_client.get(f"{base}/current", headers=_headers(active_member)).json()
    assert current["checkin"] is None
    today = application_today()
    assert (
        current["week_start"] == (today - timedelta(days=today.weekday())).isoformat()
    )
    assert (
        current["week_end"]
        == (today - timedelta(days=today.weekday()) + timedelta(days=6)).isoformat()
    )
    create_application(api_client, shared_workspace.id, active_member.id)
    api_client.patch(
        _path(shared_workspace, "applications/weekly-goal"),
        headers=_headers(active_member),
        json={"weekly_goal": 3},
    )
    payload = {
        "progress": "Applied to the role we discussed.",
        "blocker": "Need feedback on my introduction.",
        "next_commitment": "Send one thoughtful follow-up.",
    }
    published = api_client.put(
        f"{base}/current", headers=_headers(active_member), json=payload
    )
    assert published.status_code == 200, published.text
    saved = published.json()
    assert saved["application_count_snapshot"] == 1
    assert saved["weekly_goal_snapshot"] == 3
    assert (
        api_client.get(base, headers=_headers(second_active_member)).json()["items"][0][
            "progress"
        ]
        == payload["progress"]
    )
    assert (
        api_client.delete(
            f"{base}/{saved['id']}", headers=_headers(second_active_member)
        ).status_code
        == 404
    )
    api_client.patch(
        _path(shared_workspace, "applications/weekly-goal"),
        headers=_headers(active_member),
        json={"weekly_goal": 8},
    )
    assert (
        api_client.get(f"{base}/current", headers=_headers(active_member)).json()[
            "checkin"
        ]["weekly_goal_snapshot"]
        == 3
    )
    updated = api_client.put(
        f"{base}/current",
        headers=_headers(active_member),
        json={**payload, "progress": "Updated this week."},
    ).json()
    assert updated["id"] == saved["id"]
    assert updated["weekly_goal_snapshot"] == 8
    monkeypatch.setattr(
        "app.services.collaboration_service.application_today",
        lambda: today + timedelta(days=7),
    )
    assert (
        api_client.get(f"{base}/current", headers=_headers(active_member)).json()[
            "checkin"
        ]
        is None
    )
    next_week = api_client.put(
        f"{base}/current", headers=_headers(active_member), json=payload
    ).json()
    assert next_week["id"] != saved["id"]
    assert next_week["application_count_snapshot"] == 0
    assert (
        api_client.get(base, headers=_headers(active_member)).json()["pagination"][
            "total_items"
        ]
        == 2
    )
    assert (
        api_client.delete(
            f"{base}/{saved['id']}", headers=_headers(active_member)
        ).status_code
        == 204
    )


def test_runtime_role_protects_review_and_personal_actions_from_other_owner(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    outsider = _another_owner(database_session, shared_workspace)
    help_base = _path(shared_workspace, "help-requests")
    action_base = _path(shared_workspace, "personal-actions")
    review = api_client.post(
        help_base,
        headers=_headers(active_member),
        json=_review_payload(second_active_member),
    )
    assert review.status_code == 201
    action = api_client.post(
        action_base,
        headers=_headers(active_member),
        json={"request_id": str(uuid4()), "text": "Private preparation"},
    )
    assert action.status_code == 201
    with runtime_role(database_session):
        # Extend this ephemeral restricted test role with the same narrow function
        # privilege the migration grants the production application role.
        database_session.execute(text("RESET ROLE"))
        database_session.execute(
            text(
                "GRANT EXECUTE ON FUNCTION public.applytogether_decline_help_request(uuid) TO applytogether_rls_test"
            )
        )
        database_session.execute(text("SET LOCAL ROLE applytogether_rls_test"))
        accepted = api_client.post(
            f"{help_base}/{review.json()['id']}/accept",
            headers=_headers(second_active_member),
        )
        assert accepted.status_code == 200, accepted.text
        completed = api_client.post(
            f"{help_base}/{review.json()['id']}/feedback",
            headers=_headers(second_active_member),
            json={"feedback": "The evidence is clear."},
        )
        assert completed.status_code == 200, completed.text
        another = api_client.post(
            help_base,
            headers=_headers(active_member),
            json=_review_payload(second_active_member),
        )
        assert another.status_code == 201, another.text
        declined = api_client.post(
            f"{help_base}/{another.json()['id']}/decline",
            headers=_headers(second_active_member),
        )
        assert declined.status_code == 200, declined.text
        set_workspace_actor(database_session, outsider.id)
        assert database_session.scalar(text("SELECT count(*) FROM help_requests")) == 0
        assert (
            database_session.scalar(text("SELECT count(*) FROM personal_actions")) == 0
        )
        set_workspace_actor(database_session, second_active_member.id)
        assert database_session.scalar(text("SELECT count(*) FROM help_requests")) == 1
        assert (
            database_session.scalar(text("SELECT count(*) FROM personal_actions")) == 0
        )
        set_workspace_actor(database_session, active_member.id)
        assert (
            database_session.scalar(text("SELECT count(*) FROM personal_actions")) == 1
        )
        deleted = api_client.delete(
            f"{help_base}/{review.json()['id']}", headers=_headers(active_member)
        )
        assert deleted.status_code == 204, deleted.text


def _completed_review(api_client, workspace, requester, helper, resume_text):
    base = _path(workspace, "help-requests")
    created = api_client.post(
        base,
        headers=_headers(requester),
        json=_review_payload(helper, resume_text=resume_text),
    )
    assert created.status_code == 201, created.text
    path = f"{base}/{created.json()['id']}"
    assert (
        api_client.post(f"{path}/accept", headers=_headers(helper)).status_code == 200
    )
    completed = api_client.post(
        f"{path}/feedback",
        headers=_headers(helper),
        json={"feedback": f"Feedback by {helper.display_name}"},
    )
    assert completed.status_code == 200, completed.text
    return completed.json()


def test_account_export_includes_authored_work_without_others_resume_text(
    api_client, active_member, second_active_member, shared_workspace
):
    own = _completed_review(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        "MY_SELECTED_RESUME",
    )
    other = _completed_review(
        api_client,
        shared_workspace,
        second_active_member,
        active_member,
        "OTHER_PRIVATE_RESUME",
    )
    for member in (active_member, second_active_member):
        action = api_client.post(
            _path(shared_workspace, "personal-actions"),
            headers=_headers(member),
            json={
                "request_id": str(uuid4()),
                "text": f"Action by {member.display_name}",
            },
        )
        assert action.status_code == 201
        checkin = api_client.put(
            _path(shared_workspace, "weekly-checkins/current"),
            headers=_headers(member),
            json={
                "progress": f"Progress by {member.display_name}",
                "next_commitment": "Prepare a focused application.",
            },
        )
        assert checkin.status_code == 200
    exported = api_client.get(
        "/api/v1/users/me/export", headers=_headers(active_member)
    )
    assert exported.status_code == 200, exported.text
    data = exported.json()
    assert [item["id"] for item in data["help_requests"]] == [own["id"]]
    assert [item["request_id"] for item in data["help_feedback"]] == [other["id"]]
    assert "OTHER_PRIVATE_RESUME" not in exported.text
    assert [item["text"] for item in data["personal_actions"]] == [
        f"Action by {active_member.display_name}"
    ]
    assert [item["progress"] for item in data["weekly_checkins"]] == [
        f"Progress by {active_member.display_name}"
    ]


def test_account_deletion_scrubs_owned_reviews_but_retains_completed_feedback_for_requester(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    own = _completed_review(
        api_client,
        shared_workspace,
        active_member,
        second_active_member,
        "PRIVATE_SELECTED_TEXT",
    )
    retained = _completed_review(
        api_client,
        shared_workspace,
        second_active_member,
        active_member,
        "REQUESTER_KEEPS_THIS_TEXT",
    )
    authored_feedback = retained["feedback"]
    assert (
        api_client.post(
            _path(shared_workspace, "personal-actions"),
            headers=_headers(active_member),
            json={"request_id": str(uuid4()), "text": "Private unfinished action"},
        ).status_code
        == 201
    )
    assert (
        api_client.put(
            _path(shared_workspace, "weekly-checkins/current"),
            headers=_headers(active_member),
            json={
                "progress": "My published progress",
                "blocker": "My blocker",
                "next_commitment": "My commitment",
            },
        ).status_code
        == 200
    )
    headers = login(api_client, database_session, active_member)
    deleted = api_client.request(
        "DELETE", "/api/v1/users/me", headers=headers, json={"password": PASSWORD}
    )
    assert deleted.status_code == 204, deleted.text
    database_session.expire_all()
    tombstone = database_session.get(HelpRequest, UUID(own["id"]))
    assert tombstone.resume_text == tombstone.question == ""
    assert tombstone.feedback is None
    assert (
        database_session.scalar(
            select(PersonalAction).where(PersonalAction.user_id == active_member.id)
        )
        is None
    )
    assert (
        database_session.scalar(
            select(WeeklyCheckin).where(WeeklyCheckin.user_id == active_member.id)
        )
        is None
    )
    remaining = api_client.get(
        f"{_path(shared_workspace, 'help-requests')}/{retained['id']}",
        headers=_headers(second_active_member),
    )
    assert remaining.status_code == 200, remaining.text
    assert remaining.json()["status"] == "completed"
    assert remaining.json()["resume_text"] == "REQUESTER_KEEPS_THIS_TEXT"
    assert remaining.json()["feedback"] == authored_feedback
    assert remaining.json()["helper_name"] == "Deleted account"
    assert remaining.json()["helper_access_revoked_at"] is not None


def test_private_action_requires_visible_shared_context_and_retains_public_snapshot(
    api_client, database_session, active_member, second_active_member, shared_workspace
):
    outsider = _another_owner(database_session, shared_workspace)
    board = JobBoard(
        provider="greenhouse", token="review-context", company_name="Context Labs"
    )
    database_session.add(board)
    database_session.flush()
    source = JobPosting(
        board_id=board.id,
        external_id="456",
        posting_key="greenhouse:review-context:456",
        company_name="Context Labs",
        title="Software Engineer",
        location="Remote",
        url="https://boards.greenhouse.io/review-context/jobs/456",
        description="Build useful software.",
        level="entry",
        work_arrangement="remote",
        employment_type="full_time",
        classifier_version=1,
    )
    database_session.add(source)
    database_session.flush()
    shared = api_client.post(
        _path(shared_workspace, "posting-shares"),
        headers=_headers(active_member),
        json={
            "request_id": str(uuid4()),
            "reason": "A reason visible only to the chosen teammate.",
            "audience": "members",
            "recipient_ids": [str(second_active_member.id)],
            "posting_id": str(source.id),
        },
    )
    assert shared.status_code == 201, shared.text
    posting_id = shared.json()["posting"]["id"]
    actions = _path(shared_workspace, "personal-actions")
    denied = api_client.post(
        actions,
        headers=_headers(outsider),
        json={
            "request_id": str(uuid4()),
            "text": "Guess another recommendation",
            "shared_posting_id": posting_id,
        },
    )
    assert denied.status_code == 404
    action = api_client.post(
        actions,
        headers=_headers(second_active_member),
        json={
            "request_id": str(uuid4()),
            "text": "Consider this role",
            "shared_posting_id": posting_id,
        },
    )
    assert action.status_code == 201, action.text
    assert action.json()["context"]["company_name"] == "Context Labs"
    source.closed_at = utc_now()
    database_session.flush()
    closed = api_client.get(actions, headers=_headers(second_active_member)).json()[
        "items"
    ][0]
    assert closed["context"]["availability"] == "closed"
    assert closed["completed_at"] is None
    database_session.delete(source)
    database_session.flush()
    retained = api_client.get(actions, headers=_headers(second_active_member)).json()[
        "items"
    ][0]
    assert retained["context"]["company_name"] == "Context Labs"
    assert retained["context"]["availability"] is None
    assert "reason" not in retained["context"]

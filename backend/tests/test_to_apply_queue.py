"""Exercise the Applications list's "not applied" and "passed" views: which teammates'
postings appear (one row per posting), how they combine with the other filters,
one-click "I applied" copies with found-by credit, personal passes, and their
account-data handling.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core.enums import MembershipRole
from app.core.time import application_today, utc_now
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.posting_pass import PostingPass
from app.models.user import User
from app.models.workspace import Workspace
from tests.test_account_data import PASSWORD, login
from tests.test_ai_resume_tailor import (
    create_application,
    fake_ai_provider,  # noqa: F401 - pytest fixture
    upload_resume,
)


@pytest.fixture
def third_member(database_session, shared_workspace) -> User:
    """Add Ana as an ordinary member so postings can have several teammate records."""
    user = User(email="ana@example.test", display_name="Ana")
    database_session.add(user)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )
    )
    database_session.flush()
    return user


def _path(workspace_id, suffix: str = "") -> str:
    return f"/api/v1/workspaces/{workspace_id}/applications{suffix}"


def _as(user: User) -> dict[str, str]:
    return {"X-User-Id": str(user.id)}


def _log(api_client, workspace, user, slug: str, **overrides) -> dict:
    """Record a posting for ``user`` at a URL unique to ``slug``."""
    return create_application(
        api_client,
        workspace.id,
        user.id,
        job_posting_url=f"https://jobs.example.test/{slug}",
        company_name=overrides.pop("company_name", slug.title()),
        **overrides,
    )


def _age(database_session, application: dict, minutes: int) -> None:
    """Backdate a record; every row in a test shares one transaction's now()."""
    database_session.execute(
        update(JobApplication)
        .where(JobApplication.id == application["id"])
        .values(created_at=utc_now() - timedelta(minutes=minutes))
    )
    database_session.flush()


def _view(api_client, workspace, user, view: str, **params) -> dict:
    response = api_client.get(
        _path(workspace.id), headers=_as(user), params={"view": view, **params}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _queue(api_client, workspace, user, **params) -> dict:
    """The "not applied" view: what used to be the "To apply" page."""
    return _view(api_client, workspace, user, "not_applied", **params)


def _passed(api_client, workspace, user, **params) -> dict:
    return _view(api_client, workspace, user, "passed", **params)


def _my_week(api_client, workspace, user) -> dict:
    response = api_client.get(_path(workspace.id, "/my-week"), headers=_as(user))
    assert response.status_code == 200, response.text
    return response.json()


def test_queue_lists_only_teammates_postings_i_have_not_recorded(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    """Each member sees the other's posting, never their own."""
    kareems = _log(api_client, shared_workspace, second_active_member, "stripe")
    jonathans = _log(api_client, shared_workspace, active_member, "plaid")

    queue = _queue(api_client, shared_workspace, active_member)
    assert [item["id"] for item in queue["items"]] == [kareems["id"]]
    item = queue["items"][0]
    assert item["owner"]["display_name"] == "Kareem"
    assert item["found_by"] is None
    assert item["applicant_count"] == 1
    assert item["viewer_applied"] is False
    assert item["viewer_passed"] is False
    assert queue["pagination"]["total_items"] == 1
    assert queue["view_counts"] == {"not_applied": 1, "passed": 0}

    other = _queue(api_client, shared_workspace, second_active_member)
    assert [item["id"] for item in other["items"]] == [jonathans["id"]]

    # The whole list still shows everyone's records, with no applicant counts.
    everything = _view(api_client, shared_workspace, active_member, "all")
    assert {item["id"] for item in everything["items"]} == {
        kareems["id"],
        jonathans["id"],
    }
    assert {item["applicant_count"] for item in everything["items"]} == {None}
    assert everything["view_counts"] == {"not_applied": 1, "passed": 0}


def test_queue_shows_one_row_per_posting_led_by_its_earliest_finder(
    api_client,
    database_session,
    active_member,
    second_active_member,
    third_member,
    shared_workspace,
) -> None:
    """Two teammates recording the same posting make one row, led by whoever was
    first, counting both as applicants."""
    anas = _log(api_client, shared_workspace, third_member, "stripe")
    kareems = _log(api_client, shared_workspace, second_active_member, "stripe")
    _age(database_session, kareems, minutes=60)
    _age(database_session, anas, minutes=30)

    queue = _queue(api_client, shared_workspace, active_member)
    assert len(queue["items"]) == 1
    item = queue["items"][0]
    assert item["id"] == kareems["id"]
    assert item["applicant_count"] == 2
    assert queue["view_counts"]["not_applied"] == 1


def test_queue_sorts_and_paginates_like_the_list(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    older = _log(api_client, shared_workspace, second_active_member, "older")
    middle = _log(api_client, shared_workspace, second_active_member, "middle")
    newest = _log(api_client, shared_workspace, second_active_member, "newest")
    _age(database_session, older, minutes=300)
    _age(database_session, middle, minutes=200)
    _age(database_session, newest, minutes=100)

    newest_first = {"sort_by": "created_at", "sort_order": "desc"}
    first = _queue(
        api_client, shared_workspace, active_member, page_size=2, **newest_first
    )
    assert [item["id"] for item in first["items"]] == [
        newest["id"],
        middle["id"],
    ]
    assert first["pagination"] == {
        "page": 1,
        "page_size": 2,
        "total_items": 3,
        "total_pages": 2,
    }
    second = _queue(
        api_client,
        shared_workspace,
        active_member,
        page=2,
        page_size=2,
        **newest_first,
    )
    assert [item["id"] for item in second["items"]] == [older["id"]]


def test_queue_skips_deleted_closed_inactive_and_other_workspace_postings(
    api_client,
    database_session,
    active_member,
    second_active_member,
    third_member,
    shared_workspace,
) -> None:
    """Only open postings from active teammates, in this workspace, that I have never
    recorded (even if I deleted my record), belong in my queue."""
    me = _as(active_member)
    # I recorded it, then deleted my record: still mine under the duplicate rule.
    _log(api_client, shared_workspace, second_active_member, "deleted-by-me")
    mine = _log(api_client, shared_workspace, active_member, "deleted-by-me")
    assert (
        api_client.delete(
            _path(shared_workspace.id, f"/{mine['id']}"), headers=me
        ).status_code
        == 204
    )
    # The teammate deleted their own record.
    gone = _log(api_client, shared_workspace, second_active_member, "teammate-deleted")
    assert (
        api_client.delete(
            _path(shared_workspace.id, f"/{gone['id']}"),
            headers=_as(second_active_member),
        ).status_code
        == 204
    )
    # Anyone marking the posting closed retires it.
    _log(api_client, shared_workspace, second_active_member, "closed")
    _log(api_client, shared_workspace, third_member, "closed", status="closed")
    # Inactive (deleted) accounts drop out.
    _log(api_client, shared_workspace, third_member, "inactive-owner")
    third_member.is_active = False
    database_session.flush()
    # Another workspace's postings never cross over.
    other = Workspace(name="Elsewhere")
    database_session.add(other)
    database_session.flush()
    for user in (active_member, second_active_member):
        database_session.add(
            WorkspaceMembership(
                workspace_id=other.id, user_id=user.id, role=MembershipRole.MEMBER
            )
        )
    database_session.flush()
    _log(api_client, other, second_active_member, "other-workspace")

    visible = _log(api_client, shared_workspace, second_active_member, "visible")
    queue = _queue(api_client, shared_workspace, active_member)
    assert [item["id"] for item in queue["items"]] == [visible["id"]]
    assert _my_week(api_client, shared_workspace, active_member)["to_apply_count"] == 1


def test_not_applied_view_combines_with_the_other_filters(
    api_client,
    database_session,
    active_member,
    second_active_member,
    third_member,
    shared_workspace,
) -> None:
    """Search, member and status filters narrow the view; filtering by a member who
    wasn't first to a posting still shows their record of it."""
    kareems = _log(api_client, shared_workspace, second_active_member, "stripe")
    anas = _log(api_client, shared_workspace, third_member, "stripe", status="rejected")
    _age(database_session, kareems, minutes=60)
    plaid = _log(api_client, shared_workspace, third_member, "plaid")

    by_search = _queue(api_client, shared_workspace, active_member, search="plai")
    assert [item["id"] for item in by_search["items"]] == [plaid["id"]]
    # Counts on the view switch ignore the other filters.
    assert by_search["view_counts"] == {"not_applied": 2, "passed": 0}

    by_ana = _queue(
        api_client, shared_workspace, active_member, owner_id=str(third_member.id)
    )
    assert {item["id"] for item in by_ana["items"]} == {anas["id"], plaid["id"]}
    assert by_ana["pagination"]["total_items"] == 2

    rejected = _queue(api_client, shared_workspace, active_member, status="rejected")
    assert [item["id"] for item in rejected["items"]] == [anas["id"]]
    assert rejected["items"][0]["applicant_count"] == 2


def test_apply_too_copies_the_posting_and_credits_the_finder(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    """My copy gets the posting's details, today's date, Applied, and no notes; the
    teammate's record is untouched; both members' counts move."""
    source = _log(
        api_client,
        shared_workspace,
        second_active_member,
        "stripe",
        company_name="Stripe",
        job_title="Backend Engineer",
        location="Remote, US",
        work_arrangement="remote",
        employment_type="contract",
        status="rejected",
        application_date=(application_today() - timedelta(days=20)).isoformat(),
        salary_min="140000.00",
        salary_max="165000.00",
        salary_currency="USD",
        salary_period="yearly",
        notes="Kareem's private thoughts",
        posting_highlights={"skills": [{"name": "Go", "requirement": "required"}]},
    )
    before = _my_week(api_client, shared_workspace, active_member)
    assert before["to_apply_count"] == 1

    response = api_client.post(
        _path(shared_workspace.id, f"/{source['id']}/apply-too"),
        headers=_as(active_member),
    )
    assert response.status_code == 201, response.text
    mine = response.json()
    assert mine["id"] != source["id"]
    assert mine["owner"]["id"] == str(active_member.id)
    assert mine["found_by"]["id"] == str(second_active_member.id)
    for field in (
        "company_name",
        "job_title",
        "job_posting_url",
        "location",
        "work_arrangement",
        "employment_type",
        "salary_min",
        "salary_max",
        "salary_currency",
        "salary_period",
        "job_description",
        "posting_highlights",
    ):
        assert mine[field] == source[field], field
    assert mine["notes"] is None
    assert mine["status"] == "applied"
    assert mine["application_date"] == application_today().isoformat()

    theirs = api_client.get(
        _path(shared_workspace.id, f"/{source['id']}"), headers=_as(active_member)
    ).json()
    assert theirs["notes"] == "Kareem's private thoughts"
    assert theirs["status"] == "rejected"
    assert theirs["found_by"] is None

    after = _my_week(api_client, shared_workspace, active_member)
    assert after["applied_this_week"] == before["applied_this_week"] + 1
    assert after["to_apply_count"] == 0
    finder = _my_week(api_client, shared_workspace, second_active_member)
    assert finder["found_applied_count"] == 1

    # found_by also comes back on the list and single-record reads.
    listed = api_client.get(
        _path(shared_workspace.id), headers=_as(second_active_member)
    ).json()
    credited = {item["id"]: item["found_by"] for item in listed["items"]}
    assert credited[mine["id"]]["display_name"] == "Kareem"
    single = api_client.get(
        _path(shared_workspace.id, f"/{mine['id']}"), headers=_as(active_member)
    ).json()
    assert single["found_by"]["display_name"] == "Kareem"


def test_apply_too_credits_the_original_finder_through_a_copy(
    api_client,
    database_session,
    active_member,
    second_active_member,
    third_member,
    shared_workspace,
) -> None:
    """When the queue shows a teammate's copy, credit still goes to who found it."""
    original = _log(api_client, shared_workspace, second_active_member, "stripe")
    copied = api_client.post(
        _path(shared_workspace.id, f"/{original['id']}/apply-too"),
        headers=_as(third_member),
    ).json()
    assert (
        api_client.delete(
            _path(shared_workspace.id, f"/{original['id']}"),
            headers=_as(second_active_member),
        ).status_code
        == 204
    )

    queue = _queue(api_client, shared_workspace, active_member)
    assert [item["id"] for item in queue["items"]] == [copied["id"]]
    assert queue["items"][0]["found_by"]["display_name"] == "Kareem"

    mine = api_client.post(
        _path(shared_workspace.id, f"/{copied['id']}/apply-too"),
        headers=_as(active_member),
    ).json()
    assert mine["found_by"]["id"] == str(second_active_member.id)


def test_apply_too_rejects_repeats_own_deleted_and_foreign_records(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    me = _as(active_member)
    source = _log(api_client, shared_workspace, second_active_member, "stripe")
    url = _path(shared_workspace.id, f"/{source['id']}/apply-too")
    first = api_client.post(url, headers=me)
    assert first.status_code == 201

    repeat = api_client.post(url, headers=me)
    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "duplicate_application"

    # After deleting my copy, I must restore it rather than apply again.
    assert (
        api_client.delete(
            _path(shared_workspace.id, f"/{first.json()['id']}"), headers=me
        ).status_code
        == 204
    )
    restore_instead = api_client.post(url, headers=me)
    assert restore_instead.status_code == 409
    assert restore_instead.json()["error"]["code"] == "deleted_application_exists"

    own = _log(api_client, shared_workspace, active_member, "mine")
    own_response = api_client.post(
        _path(shared_workspace.id, f"/{own['id']}/apply-too"), headers=me
    )
    assert own_response.status_code == 400
    assert own_response.json()["error"]["code"] == "own_application"

    deleted = _log(api_client, shared_workspace, second_active_member, "gone")
    api_client.delete(
        _path(shared_workspace.id, f"/{deleted['id']}"),
        headers=_as(second_active_member),
    )
    assert (
        api_client.post(
            _path(shared_workspace.id, f"/{deleted['id']}/apply-too"), headers=me
        ).status_code
        == 404
    )

    other = Workspace(name="Elsewhere")
    database_session.add(other)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=other.id,
            user_id=second_active_member.id,
            role=MembershipRole.OWNER,
        )
    )
    database_session.flush()
    foreign = _log(api_client, other, second_active_member, "foreign")
    assert (
        api_client.post(
            _path(shared_workspace.id, f"/{foreign['id']}/apply-too"), headers=me
        ).status_code
        == 404
    )


def test_pass_hides_a_posting_for_me_only_and_bring_back_returns_it(
    api_client,
    database_session,
    active_member,
    second_active_member,
    third_member,
    shared_workspace,
) -> None:
    me = _as(active_member)
    kareems = _log(api_client, shared_workspace, second_active_member, "stripe")
    _log(api_client, shared_workspace, third_member, "stripe")
    _age(database_session, kareems, minutes=10)
    still_queued = _log(api_client, shared_workspace, second_active_member, "plaid")
    pass_url = _path(shared_workspace.id, f"/{kareems['id']}/pass")

    assert api_client.post(pass_url, headers=me).status_code == 204
    # Passing again changes nothing.
    assert api_client.post(pass_url, headers=me).status_code == 204
    assert (
        database_session.scalar(
            select(PostingPass.id).where(PostingPass.user_id == active_member.id)
        )
        is not None
    )

    queue = _queue(api_client, shared_workspace, active_member)
    assert [item["id"] for item in queue["items"]] == [still_queued["id"]]
    assert queue["view_counts"] == {"not_applied": 1, "passed": 1}
    assert _my_week(api_client, shared_workspace, active_member)["to_apply_count"] == 1
    passed = _passed(api_client, shared_workspace, active_member)
    assert [item["id"] for item in passed["items"]] == [kareems["id"]]
    assert passed["items"][0]["applicant_count"] == 2
    assert passed["items"][0]["viewer_passed"] is True
    assert passed["pagination"]["total_items"] == 1
    # The whole list marks both teammate records of the passed posting.
    everything = _view(api_client, shared_workspace, active_member, "all")
    assert {item["id"] for item in everything["items"] if item["viewer_passed"]} == {
        item["id"] for item in everything["items"] if item["id"] != still_queued["id"]
    }

    # My pass never shows up in a teammate's passed list.
    assert _passed(api_client, shared_workspace, third_member)["items"] == []

    assert api_client.delete(pass_url, headers=me).status_code == 204
    queue = _queue(api_client, shared_workspace, active_member)
    assert {item["id"] for item in queue["items"]} == {
        kareems["id"],
        still_queued["id"],
    }
    assert _passed(api_client, shared_workspace, active_member)["items"] == []


def test_pass_rejects_own_and_deleted_records(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    me = _as(active_member)
    own = _log(api_client, shared_workspace, active_member, "mine")
    response = api_client.post(
        _path(shared_workspace.id, f"/{own['id']}/pass"), headers=me
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "own_application"

    deleted = _log(api_client, shared_workspace, second_active_member, "gone")
    api_client.delete(
        _path(shared_workspace.id, f"/{deleted['id']}"),
        headers=_as(second_active_member),
    )
    assert (
        api_client.post(
            _path(shared_workspace.id, f"/{deleted['id']}/pass"), headers=me
        ).status_code
        == 404
    )


def test_account_export_includes_passes_and_deletion_removes_them(
    api_client, database_session, active_member, second_active_member, shared_workspace
) -> None:
    source = _log(api_client, shared_workspace, second_active_member, "stripe")
    assert (
        api_client.post(
            _path(shared_workspace.id, f"/{source['id']}/pass"),
            headers=_as(active_member),
        ).status_code
        == 204
    )
    headers = login(api_client, database_session, active_member)

    exported = api_client.get("/api/v1/users/me/export")
    assert exported.status_code == 200
    assert [row["job_posting_url"] for row in exported.json()["passed_postings"]] == [
        "https://jobs.example.test/stripe"
    ]

    response = api_client.request(
        "DELETE", "/api/v1/users/me", json={"password": PASSWORD}, headers=headers
    )
    assert response.status_code == 204
    assert (
        database_session.scalar(
            select(PostingPass.id).where(PostingPass.user_id == active_member.id)
        )
        is None
    )


def test_list_and_detail_say_whether_i_have_applied(
    api_client, active_member, second_active_member, shared_workspace
) -> None:
    """The wall can offer "I applied too" only on postings the viewer hasn't recorded."""
    jonathans = _log(api_client, shared_workspace, active_member, "plaid")

    def flags(user) -> dict[str, bool]:
        response = api_client.get(_path(shared_workspace.id), headers=_as(user))
        assert response.status_code == 200
        return {item["id"]: item["viewer_applied"] for item in response.json()["items"]}

    def detail(user, application_id) -> bool:
        response = api_client.get(
            _path(shared_workspace.id, f"/{application_id}"), headers=_as(user)
        )
        assert response.status_code == 200
        return response.json()["viewer_applied"]

    assert flags(second_active_member) == {jonathans["id"]: False}
    assert detail(second_active_member, jonathans["id"]) is False
    assert flags(active_member) == {jonathans["id"]: True}
    assert detail(active_member, jonathans["id"]) is True
    assert (
        _queue(api_client, shared_workspace, second_active_member)["items"][0][
            "viewer_applied"
        ]
        is False
    )

    copied = api_client.post(
        _path(shared_workspace.id, f"/{jonathans['id']}/apply-too"),
        headers=_as(second_active_member),
    )
    assert copied.status_code == 201
    assert copied.json()["viewer_applied"] is True
    assert flags(second_active_member) == {
        jonathans["id"]: True,
        copied.json()["id"]: True,
    }
    assert detail(second_active_member, jonathans["id"]) is True


def test_apply_too_carries_my_analysis_and_supplied_description(
    api_client,
    active_member,
    second_active_member,
    shared_workspace,
    fake_ai_provider,  # noqa: F811 - pytest fixture
) -> None:
    """Tailoring before applying isn't lost: the new record keeps both."""
    jonathans = _log(
        api_client, shared_workspace, active_member, "plaid", job_description=None
    )
    upload_resume(api_client, second_active_member.id)
    analysis = api_client.post(
        _path(shared_workspace.id, f"/{jonathans['id']}/ai/resume-tailor"),
        headers=_as(second_active_member),
        json={"job_description": "Payments APIs in Python"},
    )
    assert analysis.status_code == 200, analysis.text

    copied = api_client.post(
        _path(shared_workspace.id, f"/{jonathans['id']}/apply-too"),
        headers=_as(second_active_member),
    )
    assert copied.status_code == 201, copied.text
    assert copied.json()["job_description"] == "Payments APIs in Python"

    carried = api_client.get(
        _path(shared_workspace.id, f"/{copied.json()['id']}/ai/resume-tailor"),
        headers=_as(second_active_member),
    )
    assert carried.status_code == 200
    assert carried.json()["result"] == analysis.json()["result"]
    assert carried.json()["application_id"] == copied.json()["id"]

    # Jonathan's record and his (absent) analysis are untouched.
    original = api_client.get(
        _path(shared_workspace.id, f"/{jonathans['id']}"), headers=_as(active_member)
    )
    assert original.json()["job_description"] is None
    assert (
        api_client.get(
            _path(shared_workspace.id, f"/{jonathans['id']}/ai/resume-tailor"),
            headers=_as(active_member),
        ).status_code
        == 404
    )

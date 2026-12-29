"""Exercise the shared workspace chat: ordering, paging, retries, deletion and access.

Restricted-role checks prove the database itself refuses outsiders, impersonation and
edits, so those rules do not depend on the HTTP routes.
"""

from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from app.core.enums import MembershipRole
from app.core.settings import get_settings
from app.core.time import utc_now
from app.db.row_security import set_workspace_actor
from app.models.collaboration import ChatMessage
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from tests.test_account_data import PASSWORD, login
from tests.test_collaboration import _headers, _path
from tests.test_workspace_rls import runtime_role


def _member(session, workspace):
    user = User(email=f"chat-{uuid4().hex}@example.test", display_name="Chat member")
    session.add(user)
    session.flush()
    membership = WorkspaceMembership(
        workspace_id=workspace.id, user_id=user.id, role=MembershipRole.MEMBER
    )
    session.add(membership)
    session.flush()
    return user, membership


def _send(client, workspace, user, words="Hello, huddle", request_id=None):
    return client.post(
        _path(workspace, "chat-messages"),
        headers=_headers(user),
        json={"request_id": request_id or str(uuid4()), "text": words},
    )


def _read(client, workspace, user, **params):
    response = client.get(
        _path(workspace, "chat-messages"), headers=_headers(user), params=params
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_members_share_one_conversation_including_people_who_join_later(
    api_client, database_session, active_member, shared_workspace
):
    sent = _send(api_client, shared_workspace, active_member, "  First!  ")
    assert sent.status_code == 201, sent.text
    assert sent.json()["text"] == "First!"
    assert sent.json()["author_name"] == "Jonathan"
    late, _ = _member(database_session, shared_workspace)
    assert _send(api_client, shared_workspace, late, "Second").status_code == 201
    page = _read(api_client, shared_workspace, late)
    assert [item["text"] for item in page["items"]] == ["Second", "First!"]
    assert [item["can_delete"] for item in page["items"]] == [True, False]
    assert page["has_more"] is False


def test_older_pages_do_not_shift_when_messages_arrive_or_are_deleted(
    api_client, active_member, shared_workspace
):
    sent = [
        _send(api_client, shared_workspace, active_member, f"m{n}").json()
        for n in range(5)
    ]
    newest = _read(api_client, shared_workspace, active_member, limit=2)
    assert [item["text"] for item in newest["items"]] == ["m4", "m3"]
    assert newest["has_more"] is True
    _send(api_client, shared_workspace, active_member, "m5")
    boundary = sent[3]["id"]
    url = f"{_path(shared_workspace, 'chat-messages')}/{boundary}"
    assert api_client.delete(url, headers=_headers(active_member)).status_code == 204
    older = _read(api_client, shared_workspace, active_member, limit=3, before=boundary)
    assert [item["text"] for item in older["items"]] == ["m2", "m1", "m0"]
    assert older["has_more"] is False


def test_retry_sends_once_and_cannot_revive_a_deleted_message(
    api_client, database_session, active_member, shared_workspace
):
    request_id = str(uuid4())
    first = _send(api_client, shared_workspace, active_member, request_id=request_id)
    again = _send(api_client, shared_workspace, active_member, request_id=request_id)
    assert again.status_code == 201 and again.json()["id"] == first.json()["id"]
    changed = _send(
        api_client, shared_workspace, active_member, "Other", request_id=request_id
    )
    assert changed.status_code == 409
    url = f"{_path(shared_workspace, 'chat-messages')}/{first.json()['id']}"
    assert api_client.delete(url, headers=_headers(active_member)).status_code == 204
    assert api_client.delete(url, headers=_headers(active_member)).status_code == 204
    assert _read(api_client, shared_workspace, active_member)["items"] == []
    assert database_session.scalar(select(ChatMessage.text)) == ""
    retry = _send(api_client, shared_workspace, active_member, request_id=request_id)
    assert retry.status_code == 409


def test_only_the_author_or_an_owner_can_delete(
    api_client, database_session, active_member, shared_workspace
):
    author, _ = _member(database_session, shared_workspace)
    other, _ = _member(database_session, shared_workspace)
    message = _send(api_client, shared_workspace, author).json()
    owned = _send(api_client, shared_workspace, active_member).json()
    base = _path(shared_workspace, "chat-messages")

    def remove(user, target):
        return api_client.delete(
            f"{base}/{target['id']}", headers=_headers(user)
        ).status_code

    assert remove(other, message) == 403
    assert remove(author, owned) == 403
    assert remove(active_member, message) == 204
    assert remove(active_member, owned) == 204


def test_blank_and_oversized_messages_are_rejected(
    api_client, active_member, shared_workspace
):
    for words in ("   ", "x" * 2001):
        assert (
            _send(api_client, shared_workspace, active_member, words).status_code == 422
        )


def test_outsiders_and_removed_members_lose_access(
    api_client, database_session, active_member, shared_workspace
):
    member, membership = _member(database_session, shared_workspace)
    elsewhere = Workspace(name="Elsewhere")
    database_session.add(elsewhere)
    database_session.flush()
    outsider, _ = _member(database_session, elsewhere)
    message = _send(api_client, shared_workspace, member).json()
    membership.removed_at = utc_now()
    database_session.flush()
    base = _path(shared_workspace, "chat-messages")
    for user in (member, outsider):
        assert api_client.get(base, headers=_headers(user)).status_code in {403, 404}
        assert _send(api_client, shared_workspace, user).status_code in {403, 404}
    # Another workspace's message is neither a page boundary nor a deletion target.
    other = _path(elsewhere, "chat-messages")
    assert (
        api_client.get(
            other, headers=_headers(outsider), params={"before": message["id"]}
        ).status_code
        == 404
    )
    assert (
        api_client.delete(
            f"{other}/{message['id']}", headers=_headers(outsider)
        ).status_code
        == 404
    )
    kept = _read(api_client, shared_workspace, active_member)["items"]
    assert [item["id"] for item in kept] == [message["id"]]


def test_sending_is_rate_limited(
    api_client, active_member, shared_workspace, monkeypatch
):
    monkeypatch.setattr(get_settings(), "rate_limits_enabled", True)
    codes = {
        _send(api_client, shared_workspace, active_member).status_code
        for _ in range(61)
    }
    assert codes == {201, 429}


def test_runtime_role_enforces_membership_authorship_and_no_editing(
    api_client, database_session, active_member, shared_workspace
):
    author, _ = _member(database_session, shared_workspace)
    peer, _ = _member(database_session, shared_workspace)
    outsider = User(email=f"out-{uuid4().hex}@example.test", display_name="Outsider")
    database_session.add(outsider)
    database_session.flush()
    count = text("SELECT count(*) FROM chat_messages")
    blank = text("UPDATE chat_messages SET text = '', deleted_at = now() WHERE id = :i")

    def refused(statement, values):
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            database_session.begin_nested(),
        ):
            database_session.execute(statement, values)

    with runtime_role(database_session):
        message = _send(api_client, shared_workspace, author).json()
        set_workspace_actor(database_session, outsider.id)
        assert database_session.scalar(count) == 0
        set_workspace_actor(database_session, peer.id)
        assert database_session.scalar(count) == 1
        assert database_session.execute(blank, {"i": message["id"]}).rowcount == 0
        refused(
            text(
                "INSERT INTO chat_messages (id, request_id, workspace_id, user_id, creation_fingerprint, text)"
                " VALUES (:id, :id, :workspace, :author, 'x', 'Forged')"
            ),
            {"id": uuid4(), "workspace": shared_workspace.id, "author": author.id},
        )
        for editor in (author, active_member):
            set_workspace_actor(database_session, editor.id)
            refused(
                text("UPDATE chat_messages SET text = 'Edited' WHERE id = :i"),
                {"i": message["id"]},
            )
        url = f"{_path(shared_workspace, 'chat-messages')}/{message['id']}"
        assert (
            api_client.delete(url, headers=_headers(active_member)).status_code == 204
        )


def test_account_export_and_deletion_cover_only_the_members_own_messages(
    api_client, database_session, second_active_member, active_member, shared_workspace
):
    _send(api_client, shared_workspace, second_active_member, "Kept")
    _send(api_client, shared_workspace, active_member, "Mine")
    exported = api_client.get(
        "/api/v1/users/me/export", headers=_headers(active_member)
    )
    assert [row["text"] for row in exported.json()["chat_messages"]] == ["Mine"]
    headers = login(api_client, database_session, active_member)
    deleted = api_client.request(
        "DELETE", "/api/v1/users/me", headers=headers, json={"password": PASSWORD}
    )
    assert deleted.status_code == 204, deleted.text
    database_session.expire_all()
    api_client.cookies.clear()
    left = _read(api_client, shared_workspace, second_active_member)["items"]
    assert [item["text"] for item in left] == ["Kept"]
    assert set(database_session.scalars(select(ChatMessage.text))) == {"Kept", ""}

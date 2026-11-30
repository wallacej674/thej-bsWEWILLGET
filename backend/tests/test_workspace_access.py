"""Exercise denial of application access without an active workspace membership.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from app.models.user import User


def test_active_user_without_workspace_membership_cannot_list_applications(
    api_client, database_session, shared_workspace
) -> None:
    """A real active account remains an outsider until a live membership grants workspace
    access.
    """
    outsider = User(email="outsider@example.test", display_name="Outsider")
    database_session.add(outsider)
    database_session.flush()

    response = api_client.get(
        f"/api/v1/workspaces/{shared_workspace.id}/applications",
        headers={"X-User-Id": str(outsider.id)},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "workspace_access_denied"

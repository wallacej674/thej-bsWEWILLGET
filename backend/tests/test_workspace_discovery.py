"""Exercise discovery of workspaces available to an active member.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from uuid import UUID


def test_active_member_can_discover_a_shared_workspace(
    api_client, active_member, shared_workspace
) -> None:
    """The browser gets the membership's role with the shared workspace choice, not a
    global account role.
    """
    response = api_client.get(
        "/api/v1/workspaces",
        headers={"X-User-Id": str(active_member.id)},
    )

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": str(shared_workspace.id),
                "name": "ApplyHuddle",
                "role": "owner",
            }
        ]
    }
    assert UUID(response.json()["items"][0]["id"]) == shared_workspace.id

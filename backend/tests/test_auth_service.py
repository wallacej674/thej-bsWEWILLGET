"""Exercise password login creating the server-side session that backs a JWT pair.

Read the test names as behavioral examples; shared database and API fixtures live in
tests/conftest.py."""

from authx.schema import TokenPayload

from app.core.auth import get_authx
from app.core.passwords import hash_password
from app.services.auth_service import AuthenticationService


def test_successful_login_creates_a_server_side_session(
    database_session, active_member
) -> None:
    """Decode sid from the issued refresh JWT to prove tokens reference the newly
    persisted revocable session.
    """
    active_member.password_hash = hash_password("correct horse battery staple")
    database_session.flush()

    result = AuthenticationService().login(
        database_session,
        email="JONATHAN@EXAMPLE.TEST",
        password="correct horse battery staple",
    )

    refresh_payload = TokenPayload.decode(
        result.refresh_token,
        key=get_authx().config.public_key,
        algorithms=[get_authx().config.JWT_ALGORITHM],
    )

    assert result.user.id == active_member.id
    assert result.session.user_id == active_member.id
    assert result.session.revoked_at is None
    assert (refresh_payload.model_extra or {})["sid"] == str(result.session.id)

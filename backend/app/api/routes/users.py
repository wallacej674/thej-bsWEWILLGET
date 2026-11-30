"""Expose the current safe user profile, personal data export, and password-confirmed
account deletion. Cookie cleanup follows successful deletion."""

from fastapi import APIRouter, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.core.auth import get_authx
from app.core.device_cookie import DEVICE_COOKIE_NAME, DEVICE_COOKIE_PATH
from app.schemas.user import AccountExport, CurrentUserResponse, DeleteAccountRequest
from app.services.account_data import delete_account, export_account

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUserResponse)
def get_current_user(current_user: CurrentUser) -> CurrentUserResponse:
    """Return the safe authenticated profile used during browser session restoration."""
    return CurrentUserResponse.from_user(current_user)


@router.get("/me/export", response_model=AccountExport)
def get_account_export(
    current_user: CurrentUser, session: DatabaseSession
) -> AccountExport:
    """Return the requester's personal export using the dedicated account-data policy
    branch.
    """
    return export_account(session, current_user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def remove_account(
    payload: DeleteAccountRequest, current_user: CurrentUser, session: DatabaseSession
) -> Response:
    """Require password-confirmed anonymization, then clear authentication/device
    cookies.
    """
    delete_account(session, current_user.id, payload.password)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    get_authx().unset_cookies(response)
    response.delete_cookie(DEVICE_COOKIE_NAME, path=DEVICE_COOKIE_PATH)
    return response

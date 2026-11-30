"""Handle login, signup, verification, password reset/change, refresh, logout, and
session management. This HTTP layer sets or clears cookies, applies abuse controls,
commits authentication state, and records security events."""

import logging
from ipaddress import ip_address, ip_network
from uuid import UUID

from authx.exceptions import AuthXException, TokenExpiredError
from authx.schema import TokenPayload
from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select, update

from app.api.dependencies.client import client_ip
from app.api.dependencies.current_user import (
    CurrentCookieIdentity,
    CurrentUser,
    DatabaseSession,
)
from app.api.dependencies.email_delivery import EmailSenderDependency
from app.core.auth import get_authx
from app.core.device_cookie import (
    DEVICE_COOKIE_NAME,
    DEVICE_COOKIE_PATH,
    issue_device_cookie,
    read_device_cookie,
)
from app.core.errors import AppError
from app.core.passwords import PasswordPolicyError
from app.core.security_events import email_hash, security_event
from app.core.settings import get_settings
from app.core.time import utc_now
from app.models.auth_session import AuthenticationSession
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ResendVerificationRequest,
    ResendVerificationResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    SessionInfo,
    SignupRequest,
    SignupResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.auth_service import (
    AuthenticationService,
    CurrentPasswordInvalidError,
    InvalidCredentialsError,
    InvalidSessionError,
    RefreshTokenReuseError,
)
from app.services.email_delivery import EmailDeliveryError, EmailSender
from app.services.login_throttle import LoginThrottledError
from app.services.password_reset_service import (
    InvalidResetTokenError,
    PasswordResetService,
)
from app.services.rate_limit import enforce
from app.services.registration_service import (
    InvalidVerificationTokenError,
    RegistrationService,
)
from app.services.signup_abuse import (
    limit_verification_request,
    verify_signup_challenge,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
authentication_service = AuthenticationService()
registration_service = RegistrationService()
password_reset_service = PasswordResetService()


def _set_auth_cookies(
    response: Response, access_token: str, refresh_token: str
) -> None:
    """Set both JWT cookies and the readable CSRF companions from one issued token pair."""
    authx = get_authx()
    authx.set_access_cookies(access_token, response)
    authx.set_refresh_cookies(refresh_token, response)


def _clear_auth_cookies(response: Response) -> None:
    """Expire access/refresh cookies with their configured paths so both credentials are
    removed.
    """
    get_authx().unset_cookies(response)


def _set_device_cookie(response: Response, user_id: UUID) -> None:
    """Remember a successful browser for throttle grouping without granting
    authentication.
    """
    settings = get_settings()
    response.set_cookie(
        DEVICE_COOKIE_NAME,
        issue_device_cookie(user_id),
        max_age=settings.login_device_cookie_days * 24 * 60 * 60,
        path=DEVICE_COOKIE_PATH,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )


def _notify_login_paused(
    email_sender: EmailSender, recipient: str, paused_for_seconds: int
) -> None:
    """Send a rate-limited owner notice without turning mail failure into a credential
    leak.
    """
    try:
        email_sender.send_login_paused_notice(
            recipient=recipient,
            paused_minutes=max(1, -(-paused_for_seconds // 60)),
        )
    except EmailDeliveryError:
        # The pause still protects the account; the email is a courtesy.
        logger.warning("Could not send the sign-in paused notice.")


async def _refresh_token_payload(request: Request) -> TokenPayload:
    """Verify refresh-cookie claims/CSRF and map token errors into stable public
    failures.
    """
    authx = get_authx()
    try:
        token = await authx.get_refresh_token_from_request(request)
        # AuthX validates the JWT signature, type, expiry, and the refresh
        # cookie's distinct CSRF header before rotation is attempted.
        return authx.verify_token(token, verify_csrf=True)
    except AuthXException as error:
        raise AppError(
            401,
            "invalid_refresh_token",
            "The refresh session is invalid.",
        ) from error


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def login(
    payload: LoginRequest,
    request: Request,
    session: DatabaseSession,
    email_sender: EmailSenderDependency,
) -> Response:
    """Apply request limits, verify credentials, commit session/failure state, and issue
    cookies.
    """
    settings = get_settings()
    # Per-IP across all accounts, so one address can't spray guesses over
    # many emails. Per-email limits live in the throttle (SEC-03), which
    # can't be used to lock someone out.
    enforce(session, "login-ip", client_ip(request), settings.rate_limit_login_per_ip)
    try:
        result = authentication_service.login(
            session,
            email=payload.email,
            password=payload.password,
            client_ip=client_ip(request),
            device=read_device_cookie(request.cookies.get(DEVICE_COOKIE_NAME)),
        )
        result.session.user_agent = request.headers.get("user-agent", "")[:512] or None
        if request.client is not None:
            try:
                address = ip_address(request.client.host)
                bits = 24 if address.version == 4 else 64
                result.session.ip_prefix = str(
                    ip_network(f"{address}/{bits}", strict=False)
                )
            except ValueError:
                pass
        session.commit()
    except LoginThrottledError as error:
        session.rollback()
        security_event(
            "auth.login",
            "throttled",
            level=logging.WARNING,
            email_hash=email_hash(payload.email),
            retry_after_seconds=error.retry_after_seconds,
        )
        minutes = error.retry_after_minutes
        raise AppError(
            429,
            "login_throttled",
            f"Too many sign-in attempts. Try again in {minutes} "
            f"minute{'' if minutes == 1 else 's'}.",
            {"retry_after_seconds": error.retry_after_seconds},
            headers={"Retry-After": str(error.retry_after_seconds)},
        ) from error
    except InvalidCredentialsError as error:
        # Commit, not roll back: the failure has to be counted.
        session.commit()
        security_event("auth.login", "failure", email_hash=email_hash(payload.email))
        if error.notify_user is not None:
            security_event(
                "auth.login_paused",
                "paused",
                level=logging.WARNING,
                user_id=error.notify_user.id,
                paused_for_seconds=error.paused_for_seconds,
            )
            _notify_login_paused(
                email_sender, error.notify_user.email, error.paused_for_seconds
            )
        raise AppError(
            401,
            "invalid_credentials",
            "Email or password is incorrect.",
        ) from error

    security_event(
        "auth.login",
        "success",
        user_id=result.user.id,
        session_id=result.session.id,
        recognised_device=result.trusted_device,
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _set_auth_cookies(response, result.access_token, result.refresh_token)
    if not result.trusted_device:
        _set_device_cookie(response, result.user.id)
    return response


@router.post(
    "/signup",
    response_model=SignupResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def signup(
    payload: SignupRequest,
    request: Request,
    session: DatabaseSession,
    email_sender: EmailSenderDependency,
) -> SignupResponse:
    """Validate challenge and shared verification budget before persisting/sending
    pending signup.
    """
    enforce(
        session,
        "signup-ip",
        client_ip(request),
        get_settings().rate_limit_signup_per_ip,
    )
    limit_verification_request(session, request)
    verify_signup_challenge(payload.challenge_token)
    try:
        registration_service.signup(session, payload, email_sender)
    except PasswordPolicyError as error:
        # Previously unhandled, so a short password sent straight to the API
        # was a 500.
        raise AppError(422, "password_policy_failed", str(error)) from error
    except EmailDeliveryError as error:
        security_event(
            "auth.signup", "email_failed", email_hash=email_hash(payload.email)
        )
        raise AppError(
            503,
            "email_delivery_unavailable",
            "Your registration was saved, but the verification email could not be sent.",
        ) from error
    security_event("auth.signup", "requested", email_hash=email_hash(payload.email))
    return SignupResponse()


@router.post("/verify-email", response_model=VerifyEmailResponse)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    session: DatabaseSession,
) -> VerifyEmailResponse:
    """Consume a verification link without implicitly signing the browser in."""
    enforce(
        session,
        "verify-ip",
        client_ip(request),
        get_settings().rate_limit_verify_per_ip,
    )
    try:
        registration_service.verify(session, payload.token)
    except InvalidVerificationTokenError as error:
        session.rollback()
        security_event("auth.email_verified", "failure")
        raise AppError(
            400,
            "verification_link_invalid",
            "This verification link is invalid or has expired.",
        ) from error
    security_event("auth.email_verified", "success")
    return VerifyEmailResponse()


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    session: DatabaseSession,
    email_sender: EmailSenderDependency,
) -> ResendVerificationResponse:
    """Apply generic resend controls without disclosing pending/account existence."""
    settings = get_settings()
    enforce(session, "resend-ip", client_ip(request), settings.rate_limit_resend_per_ip)
    enforce(
        session, "resend-email", payload.email, settings.rate_limit_resend_per_email
    )
    limit_verification_request(session, request)
    try:
        registration_service.resend(session, payload.email, email_sender)
    except EmailDeliveryError as error:
        raise AppError(
            503,
            "email_delivery_unavailable",
            "The verification email could not be sent. Try again.",
        ) from error
    return ResendVerificationResponse()


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    session: DatabaseSession,
    email_sender: EmailSenderDependency,
) -> ForgotPasswordResponse:
    """Email a reset link if the account exists; always answers the same."""
    settings = get_settings()
    enforce(
        session,
        "forgot-password-ip",
        client_ip(request),
        settings.rate_limit_forgot_password_per_ip,
    )
    enforce(
        session,
        "forgot-password-email",
        payload.email,
        settings.rate_limit_forgot_password_per_email,
    )
    sent = password_reset_service.request_reset(session, payload.email, email_sender)
    security_event(
        "auth.password_reset_requested",
        "sent" if sent else "not_sent",
        email_hash=email_hash(payload.email),
    )
    return ForgotPasswordResponse()


@router.post("/reset-password", response_model=ResetPasswordResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    session: DatabaseSession,
    email_sender: EmailSenderDependency,
) -> ResetPasswordResponse:
    """Apply the one-time reset, notify the user, and leave sign-in to the normal login
    flow.
    """
    enforce(
        session,
        "reset-password-ip",
        client_ip(request),
        get_settings().rate_limit_reset_password_per_ip,
    )
    try:
        user = password_reset_service.reset(session, payload.token, payload.password)
    except InvalidResetTokenError as error:
        session.rollback()
        security_event("auth.password_reset", "failure", level=logging.WARNING)
        raise AppError(
            400,
            "reset_link_invalid",
            "This reset link is invalid or has expired. Ask for a new one.",
        ) from error
    except PasswordPolicyError as error:
        session.rollback()
        raise AppError(422, "password_policy_failed", str(error)) from error

    security_event("auth.password_reset", "success", user_id=user.id)
    try:
        email_sender.send_password_changed_notice(recipient=user.email)
    except EmailDeliveryError:
        logger.warning("Could not send the password changed notice.")
    return ResetPasswordResponse()


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT)
async def refresh(request: Request, session: DatabaseSession) -> Response:
    """Rotate a verified refresh token and commit replay revocation even on rejected
    reuse.
    """
    payload = await _refresh_token_payload(request)
    enforce(
        session,
        "refresh-session",
        str((payload.model_extra or {}).get("sid")),
        get_settings().rate_limit_refresh_per_session,
    )
    try:
        result = authentication_service.refresh(session, payload)
        session.commit()
    except RefreshTokenReuseError as error:
        session.commit()
        # A rotated refresh token came back: likely stolen. Worth an alert.
        security_event(
            "auth.refresh_reuse",
            "blocked",
            level=logging.WARNING,
            user_id=payload.sub,
            session_id=(payload.model_extra or {}).get("sid"),
        )
        raise AppError(
            401,
            "session_revoked",
            "The refresh session is invalid.",
        ) from error
    except InvalidSessionError as error:
        session.rollback()
        raise AppError(
            401,
            "invalid_refresh_token",
            "The refresh session is invalid.",
        ) from error

    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _set_auth_cookies(response, result.access_token, result.refresh_token)
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, session: DatabaseSession) -> Response:
    """Revoke server state and clear cookies, including when a live access token is
    unavailable.
    """
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    authx = get_authx()
    try:
        payload = None
        if authx.config.JWT_ACCESS_COOKIE_NAME in request.cookies:
            try:
                token = await authx.get_access_token_from_request(request)
                payload = authx.verify_token(token, verify_csrf=True)
            except TokenExpiredError:
                pass
        if payload is None and authx.config.JWT_REFRESH_COOKIE_NAME in request.cookies:
            token = await authx.get_refresh_token_from_request(request)
            payload = authx.verify_token(token, verify_csrf=True)
        if payload is not None:
            authentication_service.revoke_session(session, payload)
            session.commit()
            security_event(
                "auth.logout",
                "success",
                user_id=payload.sub,
                session_id=(payload.model_extra or {}).get("sid"),
            )
    except TokenExpiredError:
        # With no usable token, clearing stale cookies is still safe.
        session.rollback()
    except (AuthXException, InvalidSessionError) as error:
        session.rollback()
        raise AppError(
            403,
            "csrf_validation_failed",
            "The request could not be validated.",
        ) from error
    _clear_auth_cookies(response)
    return response


@router.get("/sessions", response_model=list[SessionInfo])
def list_sessions(
    identity: CurrentCookieIdentity, session: DatabaseSession
) -> list[SessionInfo]:
    """Return only this authenticated account's unrevoked, unexpired sessions."""
    sessions = session.scalars(
        select(AuthenticationSession)
        .where(
            AuthenticationSession.user_id == identity.user.id,
            AuthenticationSession.revoked_at.is_(None),
            AuthenticationSession.expires_at > utc_now(),
        )
        .order_by(AuthenticationSession.created_at.desc(), AuthenticationSession.id)
    )
    return [
        SessionInfo(
            id=row.id,
            user_agent=row.user_agent,
            ip_prefix=row.ip_prefix,
            created_at=row.created_at,
            last_refreshed_at=row.last_refreshed_at,
            current=row.id == identity.auth_session.id,
        )
        for row in sessions
    ]


@router.delete("/sessions/others", status_code=status.HTTP_204_NO_CONTENT)
def revoke_other_sessions(
    identity: CurrentCookieIdentity, session: DatabaseSession
) -> Response:
    """Revoke the account's other sessions while preserving the current session."""
    now = utc_now()
    session.execute(
        update(AuthenticationSession)
        .where(
            AuthenticationSession.user_id == identity.user.id,
            AuthenticationSession.id != identity.auth_session.id,
            AuthenticationSession.revoked_at.is_(None),
            AuthenticationSession.expires_at > now,
        )
        .values(revoked_at=now)
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_one_session(
    session_id: UUID, identity: CurrentCookieIdentity, session: DatabaseSession
) -> Response:
    """Scope the requested session revocation to the authenticated account."""
    now = utc_now()
    revoked = session.scalar(
        update(AuthenticationSession)
        .where(
            AuthenticationSession.user_id == identity.user.id,
            AuthenticationSession.id == session_id,
            AuthenticationSession.revoked_at.is_(None),
            AuthenticationSession.expires_at > now,
        )
        .values(revoked_at=now)
        .returning(AuthenticationSession.id)
    )
    if revoked is None:
        raise AppError(404, "session_not_found", "Session was not found.")
    session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    if revoked == identity.auth_session.id:
        _clear_auth_cookies(response)
    return response


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Verify the current secret, revoke old sessions, and clear cookies after the
    commit.
    """
    try:
        authentication_service.change_password(
            session,
            user=current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
        session.commit()
    except CurrentPasswordInvalidError as error:
        session.rollback()
        security_event(
            "auth.password_changed",
            "failure",
            level=logging.WARNING,
            user_id=current_user.id,
        )
        raise AppError(
            400,
            "current_password_invalid",
            "The current password is incorrect.",
        ) from error
    except PasswordPolicyError as error:
        session.rollback()
        raise AppError(
            422,
            "password_policy_failed",
            str(error),
        ) from error

    security_event("auth.password_changed", "success", user_id=current_user.id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_auth_cookies(response)
    return response

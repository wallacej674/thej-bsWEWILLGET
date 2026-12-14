"""Translate application CRUD, autofill, deleted-bin, dashboard, weekly-goal, and
"I applied too" / "Not for me" HTTP requests into service calls. Workspace access and
route-specific rate limits are enforced here before business rules run."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies.current_user import CurrentUser, DatabaseSession
from app.api.dependencies.rate_limits import limit_per_user
from app.api.dependencies.workspace_access import WorkspaceAccess
from app.core.enums import (
    ApplicationStatus,
    ApplicationView,
    EmploymentType,
    WorkArrangement,
)
from app.core.security_events import security_event
from app.core.settings import get_settings
from app.schemas.application import (
    ApplicationCreate,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationSummaryResponse,
    ApplicationUpdate,
    DeletedApplicationListResponse,
    JobPostingAutofillRequest,
    JobPostingAutofillResponse,
    MyWeekResponse,
    PermanentDeleteRequest,
    PermanentDeleteResponse,
    TeamAccountabilityResponse,
    WeeklyGoalUpdate,
)
from app.services.ai_quota import reserve_ai_request
from app.services.application_service import ApplicationService
from app.services.job_posting_autofill_service import JobPostingAutofillService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/applications", tags=["applications"]
)
application_service = ApplicationService()
job_posting_autofill_service = JobPostingAutofillService()


@router.get("/summary", response_model=ApplicationSummaryResponse)
def summarize_applications(
    workspace_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationSummaryResponse:
    """Return bounded workspace aggregates plus the current user's deletion count."""
    return application_service.summarize(session, workspace_id, current_user.id)


@router.get("/team-accountability", response_model=TeamAccountabilityResponse)
def team_accountability(
    workspace_id: UUID,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    sort: Literal["active", "this_week", "rejected", "last_applied", "name"] = "active",
    order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> TeamAccountabilityResponse:
    """Pass validated search/sort/page controls to the member-rollup service."""
    return application_service.team_accountability(
        session,
        workspace_id,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
        search=search,
    )


@router.get("/my-week", response_model=MyWeekResponse)
def my_week(
    workspace_id: UUID,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> MyWeekResponse:
    """Use this active membership's personal goal, never another member's target."""
    return application_service.my_week(
        session, workspace_id, membership.user_id, membership.weekly_goal
    )


@router.patch("/weekly-goal", response_model=MyWeekResponse)
def set_weekly_goal(
    workspace_id: UUID,
    payload: WeeklyGoalUpdate,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> MyWeekResponse:
    """Change only the requesting membership's target and return refreshed progress."""
    return application_service.set_weekly_goal(
        session, workspace_id, membership, payload.weekly_goal
    )


@router.get("", response_model=ApplicationListResponse)
def list_applications(
    workspace_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    view: ApplicationView = ApplicationView.ALL,
    search: Annotated[str | None, Query(max_length=200)] = None,
    owner_id: UUID | None = None,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    work_arrangement: WorkArrangement | None = None,
    employment_type: EmploymentType | None = None,
    sort_by: Literal[
        "application_date", "created_at", "updated_at", "company_name", "job_title"
    ] = "application_date",
    sort_order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApplicationListResponse:
    """Read an active workspace page; filters do not choose mutation ownership.

    ``view`` narrows to teammates' postings the requester hasn't recorded
    (``not_applied``) or passed on (``passed``), one row per posting.
    """
    return application_service.list_active(
        session,
        workspace_id,
        current_user,
        view=view,
        search=search.strip() or None if search else None,
        owner_id=owner_id,
        status=status_filter,
        work_arrangement=work_arrangement,
        employment_type=employment_type,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/deleted", response_model=DeletedApplicationListResponse)
def list_deleted_applications(
    workspace_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DeletedApplicationListResponse:
    """List the current user's attributed deletions within the authorized workspace."""
    return application_service.list_deleted(
        session, workspace_id, current_user, page, page_size
    )


@router.post(
    "/deleted/permanent-delete",
    response_model=PermanentDeleteResponse,
)
def permanently_delete_applications(
    workspace_id: UUID,
    payload: PermanentDeleteRequest,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> PermanentDeleteResponse:
    """Authorize the requested trash removal through the service before logging success."""
    result = application_service.permanently_delete(
        session, workspace_id, current_user, payload
    )
    security_event(
        "applications.permanently_deleted",
        "success",
        workspace_id=workspace_id,
        user_id=current_user.id,
        count=result.deleted_count,
    )
    return result


@router.post(
    "/autofill",
    response_model=JobPostingAutofillResponse,
    response_model_exclude_none=True,
    # Each autofill fetches an outside page, so cap it per user (SEC-02).
    dependencies=[
        Depends(limit_per_user("autofill-user", "rate_limit_autofill_per_user"))
    ],
)
async def autofill_job_posting(
    workspace_id: UUID,
    payload: JobPostingAutofillRequest,
    _membership: WorkspaceAccess,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> JobPostingAutofillResponse:
    """Reject saved/deleted duplicates before fetching or using the feature quota.

    The service controls safe network access and cache misses; this endpoint does not
    create or update an application.
    """
    user_id = current_user.id
    return await job_posting_autofill_service.autofill(
        payload.job_posting_url,
        settings=get_settings(),
        workspace_key=str(workspace_id),
        check_eligibility=lambda normalized_url: (
            application_service.ensure_posting_available(
                session,
                workspace_id,
                current_user,
                normalized_url,
            )
        ),
        reserve=lambda: reserve_ai_request(
            session, user_id, workspace_id, feature="autofill"
        ),
    )


# Declare fixed subpaths above this dynamic UUID route so summary/deleted/autofill are
# not parsed as IDs.
@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationResponse:
    """Resolve a visible active record using both route IDs and verified membership."""
    return application_service.get_active(
        session, workspace_id, application_id, current_user
    )


@router.patch("/{application_id}", response_model=ApplicationResponse)
def update_application(
    workspace_id: UUID,
    application_id: UUID,
    payload: ApplicationUpdate,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationResponse:
    """Forward the verified author and partial body; service ownership checks remain
    authoritative.
    """
    return application_service.update(
        session, workspace_id, application_id, current_user, payload
    )


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Pass the actor's membership so the service can distinguish author and moderation
    authority.
    """
    application_service.soft_delete(
        session, workspace_id, application_id, current_user, membership
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{application_id}/apply-too",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_too(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationResponse:
    """Create the requester's own record from a teammate's posting; theirs is unchanged."""
    return application_service.apply_too(
        session, workspace_id, application_id, current_user
    )


@router.post("/{application_id}/pass", status_code=status.HTTP_204_NO_CONTENT)
def pass_posting(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Hide this posting from the requester's "not applied" view only."""
    application_service.pass_posting(
        session, workspace_id, application_id, current_user
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{application_id}/pass", status_code=status.HTTP_204_NO_CONTENT)
def unpass_posting(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> Response:
    """Return a passed posting to the requester's "not applied" view."""
    application_service.unpass_posting(
        session, workspace_id, application_id, current_user
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{application_id}/restore", response_model=ApplicationResponse)
def restore_application(
    workspace_id: UUID,
    application_id: UUID,
    current_user: CurrentUser,
    _membership: WorkspaceAccess,
    session: DatabaseSession,
) -> ApplicationResponse:
    """Let the service enforce deleting-user restoration, then log the committed
    transition.
    """
    return application_service.restore(
        session, workspace_id, application_id, current_user
    )


@router.post(
    "", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED
)
def create_application(
    workspace_id: UUID,
    payload: ApplicationCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
    _membership: WorkspaceAccess,
) -> ApplicationResponse:
    """Assign author identity from authentication rather than accepting it in the
    payload.
    """
    return application_service.create(session, workspace_id, current_user, payload)

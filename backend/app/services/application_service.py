"""Apply application ownership, duplicate URL, validation, moderation,
deletion/restoration, and accountability rules. The repository handles SQL; this
service controls mutations, commits, and response construction."""

from datetime import date, timedelta
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import (
    ApplicationStatus,
    EmploymentType,
    MembershipRole,
    WorkArrangement,
)
from app.core.errors import AppError
from app.core.time import application_today, utc_now
from app.core.url_normalization import normalize_job_posting_url
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.repositories.application_repository import (
    TEAM_ACCOUNTABILITY_SORTS,
    ApplicationRepository,
)
from app.schemas.application import (
    ApplicationCreate,
    ApplicationListResponse,
    ApplicationOwner,
    ApplicationOwnerSummary,
    ApplicationResponse,
    ApplicationsOverTimePoint,
    ApplicationSummaryResponse,
    ApplicationUpdate,
    DeletedApplicationListResponse,
    DeletedApplicationResponse,
    MyWeekPoint,
    MyWeekResponse,
    OldestOpenApplication,
    Pagination,
    PermanentDeleteRequest,
    PermanentDeleteResponse,
    RecentApplicationActivity,
    TeamAccountabilityResponse,
    TeamAccountabilityRow,
)

# Bounds for the dashboard summary so the payload stays small regardless of how
# many members or applications a workspace holds.
SUMMARY_WEEK_WINDOW = 8
TOP_APPLICANTS_LIMIT = 8
RECENT_ACTIVITY_LIMIT = 5

# The personal snapshot reports exact streaks from full application history,
# while the response sparkline remains bounded to the most recent weeks.
MY_WEEK_RECENT_WEEKS = 8


def _week_start_of(day: date) -> date:
    """Monday of the week containing ``day`` (matches the rest of the app)."""
    return day - timedelta(days=day.weekday())


def compute_week_streak(
    counts_by_week: dict[date, int], goal: int | None, current_week_start: date
) -> int:
    """Consecutive weeks meeting ``goal``, counting back from this week.

    The in-progress current week never breaks the streak: it only adds to it
    once already met, otherwise the streak is the run of completed prior weeks.
    A missing or non-positive goal yields no streak.
    """
    if goal is None or goal <= 0:
        return 0
    streak = 0
    if counts_by_week.get(current_week_start, 0) >= goal:
        streak += 1
    cursor = current_week_start - timedelta(days=7)
    while counts_by_week.get(cursor, 0) >= goal:
        streak += 1
        cursor -= timedelta(days=7)
    return streak


def compute_day_streak(active_days: set[date], today: date) -> int:
    """Consecutive days with at least one application, counting back from today.

    Today being empty does not break the streak (the day is still in progress);
    the count then runs back from yesterday.
    """
    streak = 0
    cursor = today
    if today not in active_days:
        cursor = today - timedelta(days=1)
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


class ApplicationService:
    """Own authorization/lifecycle rules and transaction completion for application
    workflows.
    """

    def __init__(self, repository: ApplicationRepository | None = None) -> None:
        """Allow query behavior to be supplied independently while keeping business rules
        centralized.
        """
        self._repository = repository or ApplicationRepository()

    def create(
        self,
        session: Session,
        workspace_id: UUID,
        owner: User,
        payload: ApplicationCreate,
    ) -> ApplicationResponse:
        """Create a record owned by the authenticated user; reject duplicates and commit."""
        if (
            payload.application_date is not None
            and payload.application_date > application_today()
        ):
            raise AppError(
                400,
                "validation_error",
                "application_date cannot be in the future.",
            )
        normalized_url = normalize_job_posting_url(payload.job_posting_url)
        self.ensure_posting_available(session, workspace_id, owner, normalized_url)

        application = JobApplication(
            workspace_id=workspace_id,
            owner_id=owner.id,
            company_name=payload.company_name,
            job_title=payload.job_title,
            job_posting_url=payload.job_posting_url,
            normalized_job_posting_url=normalized_url,
            location=payload.location,
            work_arrangement=payload.work_arrangement,
            employment_type=payload.employment_type,
            application_date=payload.application_date or application_today(),
            status=payload.status,
            salary_min=payload.salary_min,
            salary_max=payload.salary_max,
            salary_currency=payload.salary_currency,
            salary_period=payload.salary_period,
            job_description=payload.job_description,
            posting_highlights=(
                payload.posting_highlights.model_dump()
                if payload.posting_highlights is not None
                else None
            ),
            notes=payload.notes,
        )
        self._repository.add(session, application)
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409,
                "duplicate_application",
                "You have already recorded an application for this posting.",
            ) from error
        session.refresh(application)
        return ApplicationResponse.from_application(application, owner)

    def ensure_posting_available(
        self,
        session: Session,
        workspace_id: UUID,
        owner: User,
        normalized_url: str,
    ) -> None:
        """Apply the save duplicate rule before work on an already normalized URL.

        Deleted records retain their posting key and must be restored instead.
        """
        existing = self._repository.find_by_normalized_url(
            session, workspace_id, owner.id, normalized_url
        )
        if existing is not None:
            if existing.deleted_at is not None:
                raise AppError(
                    409,
                    "deleted_application_exists",
                    "You have a deleted application for this posting. Restore it instead.",
                )
            raise AppError(
                409,
                "duplicate_application",
                "You have already recorded an application for this posting.",
            )

    def list_active(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        search: str | None,
        owner_id: UUID | None,
        status: ApplicationStatus | None,
        work_arrangement: WorkArrangement | None,
        employment_type: EmploymentType | None,
        sort_by: str,
        sort_order: str,
        page: int,
        page_size: int,
    ) -> ApplicationListResponse:
        """Return one server-filtered page with public owner profiles and total counts."""
        rows, total = self._repository.list_active(
            session,
            workspace_id,
            search=search,
            owner_id=owner_id,
            status=status,
            work_arrangement=work_arrangement,
            employment_type=employment_type,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        return ApplicationListResponse(
            items=[
                ApplicationResponse.from_application(application, owner)
                for application, owner in rows
            ],
            pagination=Pagination(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=(total + page_size - 1) // page_size if total else 0,
            ),
        )

    def summarize(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> ApplicationSummaryResponse:
        """Build a bounded workspace snapshot without returning every member or application."""
        today = application_today()
        current_week_start = today - timedelta(days=today.weekday())
        next_week_start = current_week_start + timedelta(days=7)
        week_starts = [
            current_week_start - timedelta(weeks=offset)
            for offset in reversed(range(SUMMARY_WEEK_WINDOW))
        ]
        window_start = week_starts[0]

        total_active, current_week, recently_updated, deleted = (
            self._repository.summarize_totals(
                session, workspace_id, user_id, current_week_start, next_week_start
            )
        )
        status_counts = self._repository.summarize_status_counts(session, workspace_id)
        work_arrangement_counts = self._repository.summarize_work_arrangement_counts(
            session, workspace_id
        )

        daily_counts = self._repository.applications_over_time(
            session, workspace_id, window_start, next_week_start
        )
        applications_over_time = [
            ApplicationsOverTimePoint(
                week_start=week_start,
                total=sum(
                    count
                    for day, count in daily_counts.items()
                    if week_start <= day < week_start + timedelta(days=7)
                ),
            )
            for week_start in week_starts
        ]

        top_applicants = [
            ApplicationOwnerSummary(
                owner=ApplicationOwner.from_user(owner),
                count=count,
            )
            for owner, count in self._repository.top_applicants(
                session, workspace_id, TOP_APPLICANTS_LIMIT
            )
        ]

        recent_activity = [
            RecentApplicationActivity(
                application_id=application.id,
                company_name=application.company_name,
                job_title=application.job_title,
                owner=ApplicationOwner.from_user(owner),
                action=(
                    "added"
                    if abs(
                        (
                            application.updated_at - application.created_at
                        ).total_seconds()
                    )
                    < 1
                    else "updated"
                ),
                occurred_at=application.updated_at,
                status=application.status,
            )
            for application, owner in self._repository.list_recent_activity(
                session, workspace_id, RECENT_ACTIVITY_LIMIT
            )
        ]
        return ApplicationSummaryResponse(
            total_active=total_active,
            current_week=current_week,
            recently_updated=recently_updated,
            deleted=deleted,
            status_counts=status_counts,
            work_arrangement_counts=work_arrangement_counts,
            applications_over_time=applications_over_time,
            top_applicants=top_applicants,
            recent_activity=recent_activity,
        )

    def team_accountability(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        sort: str,
        order: str,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> TeamAccountabilityResponse:
        """Return a paginated active-member rollup using the configured local week."""
        if sort not in TEAM_ACCOUNTABILITY_SORTS:
            raise AppError(
                400, "validation_error", "Unsupported team-accountability sort."
            )
        today = application_today()
        current_week_start = today - timedelta(days=today.weekday())
        next_week_start = current_week_start + timedelta(days=7)
        rows, total = self._repository.team_accountability(
            session,
            workspace_id,
            week_start=current_week_start,
            next_week_start=next_week_start,
            sort=sort,
            order=order,
            page=page,
            page_size=page_size,
            search=(search.strip() or None) if search else None,
        )
        return TeamAccountabilityResponse(
            items=[
                TeamAccountabilityRow(
                    owner=ApplicationOwner.from_user(owner),
                    active=active,
                    this_week=this_week,
                    rejected=rejected,
                    last_applied=last_applied,
                    weekly_goal=weekly_goal,
                )
                for owner, active, this_week, rejected, last_applied, weekly_goal in rows
            ],
            pagination=Pagination(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=(total + page_size - 1) // page_size if total else 0,
            ),
        )

    def my_week(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        weekly_goal: int | None,
    ) -> MyWeekResponse:
        """Compute personal progress from full history while bounding recent chart points."""
        today = application_today()
        current_week_start = _week_start_of(today)
        next_week_start = current_week_start + timedelta(days=7)

        daily_counts = self._repository.owner_daily_counts(
            session, workspace_id, user_id, next_week_start
        )
        counts_by_week: dict[date, int] = {}
        for day, count in daily_counts.items():
            counts_by_week[_week_start_of(day)] = (
                counts_by_week.get(_week_start_of(day), 0) + count
            )

        recent_week_starts = [
            current_week_start - timedelta(weeks=offset)
            for offset in reversed(range(MY_WEEK_RECENT_WEEKS))
        ]
        recent_weeks = [
            MyWeekPoint(
                week_start=week_start,
                total=counts_by_week.get(week_start, 0),
                met_goal=weekly_goal is not None
                and weekly_goal > 0
                and counts_by_week.get(week_start, 0) >= weekly_goal,
            )
            for week_start in recent_week_starts
        ]

        oldest = self._repository.oldest_open_application(
            session, workspace_id, user_id
        )
        oldest_open = (
            OldestOpenApplication(
                application_id=oldest.id,
                company_name=oldest.company_name,
                job_title=oldest.job_title,
                application_date=oldest.application_date,
            )
            if oldest is not None
            else None
        )

        total_active, recently_updated = self._repository.owner_workspace_totals(
            session, workspace_id, user_id
        )
        total_applied_all_time = self._repository.owner_total_applications(
            session, user_id
        )

        return MyWeekResponse(
            weekly_goal=weekly_goal,
            applied_this_week=counts_by_week.get(current_week_start, 0),
            streak_weeks=compute_week_streak(
                counts_by_week, weekly_goal, current_week_start
            ),
            day_streak=compute_day_streak(set(daily_counts.keys()), today),
            recent_weeks=recent_weeks,
            oldest_open=oldest_open,
            total_active=total_active,
            recently_updated=recently_updated,
            total_applied_all_time=total_applied_all_time,
        )

    def set_weekly_goal(
        self,
        session: Session,
        workspace_id: UUID,
        membership: WorkspaceMembership,
        weekly_goal: int,
    ) -> MyWeekResponse:
        """Persist this membership's target and return its refreshed personal snapshot."""
        membership.weekly_goal = weekly_goal
        self._commit(session)
        return self.my_week(session, workspace_id, membership.user_id, weekly_goal)

    def get_active(
        self, session: Session, workspace_id: UUID, application_id: UUID
    ) -> ApplicationResponse:
        """Return a visible active record; treat soft-deleted records as unavailable."""
        application = self._require_application(session, workspace_id, application_id)
        if application.deleted_at is not None:
            raise AppError(404, "application_not_found", "Application was not found.")
        owner = session.get(User, application.owner_id)
        if owner is None:
            raise AppError(404, "application_not_found", "Application was not found.")
        return ApplicationResponse.from_application(application, owner)

    def update(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
        payload: ApplicationUpdate,
    ) -> ApplicationResponse:
        """Require authorship, merge the PATCH with saved values, revalidate, and commit."""
        application = self._require_owned_active_application(
            session, workspace_id, application_id, current_user
        )
        # PATCH omission means preserve; explicit null remains a supplied change and
        # is revalidated.
        changes = payload.model_dump(exclude_unset=True)
        if "job_posting_url" in changes:
            normalized_url = normalize_job_posting_url(changes["job_posting_url"])
            if normalized_url != application.normalized_job_posting_url:
                existing = self._repository.find_by_normalized_url(
                    session, workspace_id, current_user.id, normalized_url
                )
                if existing is not None and existing.id != application.id:
                    code = (
                        "deleted_application_exists"
                        if existing.deleted_at is not None
                        else "duplicate_application"
                    )
                    raise AppError(409, code, "You have already recorded this posting.")
                application.normalized_job_posting_url = normalized_url
        # Validate the resulting complete record, especially salary relationships
        # spanning changed/unchanged fields.
        merged = {
            "company_name": changes.get("company_name", application.company_name),
            "job_title": changes.get("job_title", application.job_title),
            "job_posting_url": changes.get(
                "job_posting_url", application.job_posting_url
            ),
            "location": changes.get("location", application.location),
            "work_arrangement": changes.get(
                "work_arrangement", application.work_arrangement
            ),
            "employment_type": changes.get(
                "employment_type", application.employment_type
            ),
            "application_date": changes.get(
                "application_date", application.application_date
            ),
            "status": changes.get("status", application.status),
            "salary_min": changes.get("salary_min", application.salary_min),
            "salary_max": changes.get("salary_max", application.salary_max),
            "salary_currency": changes.get(
                "salary_currency", application.salary_currency
            ),
            "salary_period": changes.get("salary_period", application.salary_period),
            "job_description": changes.get(
                "job_description", application.job_description
            ),
            "posting_highlights": changes.get(
                "posting_highlights", application.posting_highlights
            ),
            "notes": changes.get("notes", application.notes),
        }
        try:
            validated = ApplicationCreate.model_validate(merged)
        except ValidationError as error:
            raise AppError(
                400,
                "validation_error",
                "Application update is invalid.",
                error.errors(),
            ) from error
        if (
            validated.application_date is not None
            and validated.application_date > application_today()
        ):
            raise AppError(
                400, "validation_error", "application_date cannot be in the future."
            )
        for field, value in changes.items():
            setattr(application, field, value)
        application.updated_at = utc_now()
        self._commit(session)
        return ApplicationResponse.from_application(application, current_user)

    def soft_delete(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
        membership: WorkspaceMembership,
    ) -> None:
        """Allow author/owner/admin moderation and record who performed the deletion."""
        application = self._require_application(session, workspace_id, application_id)
        if application.owner_id != current_user.id and membership.role not in {
            MembershipRole.OWNER,
            MembershipRole.ADMIN,
        }:
            raise AppError(
                403,
                "application_delete_forbidden",
                "Only the application author, a workspace admin, or the owner may delete it.",
            )
        if application.deleted_at is not None:
            raise AppError(
                409, "application_already_deleted", "Application is already deleted."
            )
        application.deleted_at = utc_now()
        application.deleted_by_user_id = current_user.id
        application.updated_at = utc_now()
        self._commit(session)

    def list_deleted(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        page: int,
        page_size: int,
    ) -> DeletedApplicationListResponse:
        """Return the requester's deletion history, including records they moderated."""
        applications, total = self._repository.list_deleted(
            session,
            workspace_id,
            current_user.id,
            page,
            page_size,
        )
        return DeletedApplicationListResponse(
            items=[
                DeletedApplicationResponse.from_deleted_application(
                    application, owner, deleted_by
                )
                for application, owner, deleted_by in applications
            ],
            pagination=Pagination(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=(total + page_size - 1) // page_size if total else 0,
            ),
        )

    def restore(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> ApplicationResponse:
        """Allow the deleting user to clear deletion state without changing authorship."""
        application = self._require_application(session, workspace_id, application_id)
        if application.deleted_at is None:
            raise AppError(
                409, "application_not_deleted", "Application is not deleted."
            )
        if application.deleted_by_user_id != current_user.id:
            raise AppError(
                403,
                "application_restore_forbidden",
                "Only the person who deleted this application may restore it.",
            )
        application.deleted_at = None
        application.deleted_by_user_id = None
        application.updated_at = utc_now()
        self._commit(session)
        owner = session.get(User, application.owner_id)
        if owner is None:
            raise AppError(404, "application_not_found", "Application was not found.")
        return ApplicationResponse.from_application(application, owner)

    def permanently_delete(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        payload: PermanentDeleteRequest,
    ) -> PermanentDeleteResponse:
        """Erase only scoped deleted rows authorized for this deleting user."""
        applications = self._repository.list_deleted_for_permanent_deletion(
            session,
            workspace_id,
            application_ids=None if payload.delete_all else payload.application_ids,
            eligible_user_id=current_user.id if payload.delete_all else None,
        )
        if not payload.delete_all and len(applications) != len(payload.application_ids):
            raise AppError(
                404,
                "deleted_application_not_found",
                "One or more selected applications were not found.",
            )
        unauthorized = any(
            application.deleted_by_user_id != current_user.id
            for application in applications
        )
        if unauthorized:
            raise AppError(
                403,
                "permanent_delete_forbidden",
                "You may permanently delete only applications you deleted.",
            )
        for application in applications:
            session.delete(application)
        session.commit()
        return PermanentDeleteResponse(deleted_count=len(applications))

    def _require_application(
        self, session: Session, workspace_id: UUID, application_id: UUID
    ) -> JobApplication:
        """Scope ID lookup by workspace without silently filtering out deletion state."""
        application = self._repository.get_in_workspace(
            session, workspace_id, application_id
        )
        if application is None:
            raise AppError(404, "application_not_found", "Application was not found.")
        return application

    def _require_owner(self, application: JobApplication, current_user: User) -> None:
        """Require authorship independently of workspace moderation privileges."""
        if application.owner_id != current_user.id:
            raise AppError(
                403,
                "application_ownership_required",
                "Only the application owner may perform this action.",
            )

    def _require_owned_active_application(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> JobApplication:
        """Combine author and active-state checks for edit operations."""
        application = self._require_application(session, workspace_id, application_id)
        self._require_owner(application, current_user)
        if application.deleted_at is not None:
            raise AppError(
                409,
                "application_already_deleted",
                "Restore the application before updating it.",
            )
        return application

    def _commit(self, session: Session) -> None:
        """Rollback storage conflicts before converting duplicate-key failures to a
        public error.
        """
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409, "duplicate_application", "You have already recorded this posting."
            ) from error

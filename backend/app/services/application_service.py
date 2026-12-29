"""Apply application ownership, posting identity, validation, moderation,
deletion/restoration, accountability, and "not applied" rules (teammates' postings a
member hasn't recorded or passed on). The repository handles SQL; this service controls
mutations, commits, and response construction. Responses say whether the requester has
their own record of each posting, and whether they passed on it, so the Applications
list can offer "I applied too" and "Not for me" on teammates' postings. They also say
what the posting states about its deadline."""

from collections.abc import Iterable
from datetime import date, timedelta
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import (
    ApplicationStatus,
    ApplicationView,
    EmploymentType,
    MembershipRole,
    WorkArrangement,
)
from app.core.errors import AppError
from app.core.posting_identity import resolve_posting_key
from app.core.time import application_today, utc_now
from app.core.url_normalization import normalize_job_posting_url
from app.models.ai_analysis import ApplicationAiAnalysis
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.repositories.ai_analysis_repository import AiAnalysisRepository
from app.repositories.application_repository import (
    TEAM_ACCOUNTABILITY_SORTS,
    ApplicationRepository,
)
from app.repositories.posting_repository import PostingRepository
from app.schemas.application import (
    ApplicationCreate,
    ApplicationDeadline,
    ApplicationListResponse,
    ApplicationOwner,
    ApplicationOwnerSummary,
    ApplicationResponse,
    ApplicationsOverTimePoint,
    ApplicationSummaryResponse,
    ApplicationUpdate,
    ApplicationViewCounts,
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
from app.services.ai_analysis_service import PROMPT_VERSION
from app.services.application_deadline import application_deadline

# Bounds for the dashboard summary so the payload stays small regardless of how
# many members or applications a workspace holds.
SUMMARY_WEEK_WINDOW = 8
TOP_APPLICANTS_LIMIT = 8
RECENT_ACTIVITY_LIMIT = 5

# The personal snapshot reports exact streaks from full application history,
# while the response sparkline remains bounded to the most recent weeks.
MY_WEEK_RECENT_WEEKS = 8


def _pagination(page: int, page_size: int, total: int) -> Pagination:
    """Describe one page of a server-paginated result."""
    return Pagination(
        page=page,
        page_size=page_size,
        total_items=total,
        total_pages=(total + page_size - 1) // page_size if total else 0,
    )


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

    def __init__(
        self,
        repository: ApplicationRepository | None = None,
        analysis_repository: AiAnalysisRepository | None = None,
        posting_repository: PostingRepository | None = None,
    ) -> None:
        """Allow query behavior to be supplied independently while keeping business rules
        centralized.
        """
        self._repository = repository or ApplicationRepository()
        self._analyses = analysis_repository or AiAnalysisRepository()
        self._postings = posting_repository or PostingRepository()

    def create(
        self,
        session: Session,
        workspace_id: UUID,
        owner: User,
        payload: ApplicationCreate,
        *,
        found_by_user_id: UUID | None = None,
        known_posting_key: str | None = None,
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
        key = known_posting_key or self._posting_key(session, normalized_url)
        self.ensure_posting_available(
            session,
            workspace_id,
            owner,
            normalized_url,
            posting_key=key,
            for_write=True,
        )

        application = JobApplication(
            workspace_id=workspace_id,
            owner_id=owner.id,
            company_name=payload.company_name,
            job_title=payload.job_title,
            job_posting_url=payload.job_posting_url,
            normalized_job_posting_url=normalized_url,
            posting_key=key,
            found_by_user_id=(
                found_by_user_id if found_by_user_id != owner.id else None
            ),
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
        self._save_new(session, application)
        return ApplicationResponse.from_application(
            application,
            owner,
            self._found_by(session, application),
            viewer_applied=True,
            deadline=self._deadline(session, application),
        )

    def apply_too(
        self,
        session: Session,
        workspace_id: UUID,
        source_id: UUID,
        current_user: User,
    ) -> ApplicationResponse:
        """Record the requester's own application for a teammate's visible posting.

        Copies the posting's details (not the teammate's notes, date, or status) and
        credits whoever originally found it. The teammate's record is not changed.
        The requester's résumé analysis of the teammate's record carries over to the
        new record, along with any job description they supplied for it because the
        teammate's record had none.
        """
        source = self._require_application(session, workspace_id, source_id)
        if source.deleted_at is not None:
            raise AppError(404, "application_not_found", "Application was not found.")
        if source.owner_id == current_user.id:
            raise AppError(
                400,
                "own_application",
                "You have already recorded this posting yourself.",
            )
        self.ensure_posting_available(
            session,
            workspace_id,
            current_user,
            source.normalized_job_posting_url,
            posting_key=source.posting_key,
            for_write=True,
        )
        # Credit the original finder when the source was itself copied, but never the
        # requester (their own original may have been erased since).
        finder_id = source.found_by_user_id or source.owner_id
        if finder_id == current_user.id:
            finder_id = source.owner_id
        analysis = self._analyses.get_resume_tailor_analysis(
            session, source.id, current_user.id, PROMPT_VERSION
        )
        job_description = source.job_description
        if not (job_description and job_description.strip()) and analysis is not None:
            job_description = analysis.job_description
        application = JobApplication(
            # Set now so the copied analysis can reference it in the same commit.
            id=uuid4(),
            workspace_id=workspace_id,
            owner_id=current_user.id,
            found_by_user_id=finder_id,
            company_name=source.company_name,
            job_title=source.job_title,
            job_posting_url=source.job_posting_url,
            normalized_job_posting_url=source.normalized_job_posting_url,
            posting_key=source.posting_key
            or self._posting_key(session, source.normalized_job_posting_url),
            location=source.location,
            work_arrangement=source.work_arrangement,
            employment_type=source.employment_type,
            application_date=application_today(),
            status=ApplicationStatus.APPLIED,
            salary_min=source.salary_min,
            salary_max=source.salary_max,
            salary_currency=source.salary_currency,
            salary_period=source.salary_period,
            job_description=job_description,
            posting_highlights=source.posting_highlights,
            notes=None,
        )
        carried = (
            [
                ApplicationAiAnalysis(
                    workspace_id=workspace_id,
                    application_id=application.id,
                    user_id=current_user.id,
                    prompt_version=analysis.prompt_version,
                    provider_name=analysis.provider_name,
                    model_name=analysis.model_name,
                    result=analysis.result,
                )
            ]
            if analysis is not None
            else []
        )
        self._save_new(session, application, *carried)
        return ApplicationResponse.from_application(
            application,
            current_user,
            session.get(User, finder_id),
            viewer_applied=True,
            deadline=self._deadline(session, application),
        )

    def pass_posting(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> None:
        """Drop a teammate's visible posting from the requester's "not applied" view;
        repeatable."""
        application = self._require_application(session, workspace_id, application_id)
        if application.deleted_at is not None:
            raise AppError(404, "application_not_found", "Application was not found.")
        if application.owner_id == current_user.id:
            raise AppError(
                400, "own_application", "You can't pass on a posting you recorded."
            )
        self._lock_posting_mutations(session, workspace_id, current_user.id)
        self._repository.add_pass(
            session,
            workspace_id,
            current_user.id,
            application.normalized_job_posting_url,
            posting_key=application.posting_key,
        )
        session.commit()

    def unpass_posting(
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> None:
        """Return a passed posting to the requester's "not applied" view; a missing
        pass is fine."""
        application = self._require_application(session, workspace_id, application_id)
        self._lock_posting_mutations(session, workspace_id, current_user.id)
        self._repository.remove_pass(
            session,
            workspace_id,
            current_user.id,
            application.normalized_job_posting_url,
            posting_key=application.posting_key,
        )
        session.commit()

    def ensure_posting_available(
        self,
        session: Session,
        workspace_id: UUID,
        owner: User,
        normalized_url: str,
        *,
        posting_key: str | None = None,
        for_write: bool = False,
    ) -> None:
        """Apply the save duplicate rule before work on an already normalized URL.

        Deleted records retain their posting key and must be restored instead.
        """
        # Autofill uses this as a preflight before network work. Only actual
        # application writes hold the admission/duplicate lock until commit.
        if for_write:
            self._lock_posting_mutations(session, workspace_id, owner.id)
        existing = self._repository.find_by_normalized_url(
            session,
            workspace_id,
            owner.id,
            normalized_url,
            posting_key=posting_key or self._posting_key(session, normalized_url),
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

    def _posting_key(self, session: Session, url: str) -> str | None:
        """Trust a downloaded board's identity even when it uses an employer's URL."""
        resolved = resolve_posting_key(url)
        if resolved is not None:
            return resolved
        posting = self._postings.by_url(session, [url]).get(url)
        return posting.posting_key if posting is not None else None

    @staticmethod
    def _lock_posting_mutations(
        session: Session, workspace_id: UUID, user_id: UUID
    ) -> None:
        """Serialize identity checks with membership changes and recheck admission."""
        workspace = session.scalar(
            select(Workspace.id)
            .where(Workspace.id == workspace_id, Workspace.deleted_at.is_(None))
            .with_for_update()
        )
        membership = session.scalar(
            select(WorkspaceMembership.id)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.removed_at.is_(None),
                User.is_active,
            )
            .with_for_update(of=WorkspaceMembership)
        )
        if workspace is None or membership is None:
            raise AppError(
                403, "workspace_access_denied", "Active membership is required."
            )

    def list_active(
        self,
        session: Session,
        workspace_id: UUID,
        current_user: User,
        *,
        view: ApplicationView = ApplicationView.ALL,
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
        """Return one server-filtered page with public owner profiles, total counts,
        and the requester's "not applied" and "passed" counts."""
        rows, total = self._repository.list_active(
            session,
            workspace_id,
            viewer_id=current_user.id,
            view=view,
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
        deadlines = self._deadlines(session, [row[0] for row in rows])
        return ApplicationListResponse(
            items=[
                ApplicationResponse.from_application(
                    application,
                    owner,
                    found_by,
                    viewer_applied=viewer_applied,
                    viewer_passed=viewer_passed,
                    applicant_count=applicant_count,
                    deadline=deadlines[application.id],
                )
                for (
                    application,
                    owner,
                    found_by,
                    viewer_applied,
                    viewer_passed,
                    applicant_count,
                ) in rows
            ],
            pagination=_pagination(page, page_size, total),
            view_counts=ApplicationViewCounts(
                not_applied=self._repository.to_apply_count(
                    session, workspace_id, current_user.id
                ),
                passed=self._repository.passed_count(
                    session, workspace_id, current_user.id
                ),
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
        to_apply_count = self._repository.to_apply_count(session, workspace_id, user_id)
        found_applied_count = self._repository.found_applied_count(
            session, workspace_id, user_id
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
            to_apply_count=to_apply_count,
            found_applied_count=found_applied_count,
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
        self,
        session: Session,
        workspace_id: UUID,
        application_id: UUID,
        current_user: User,
    ) -> ApplicationResponse:
        """Return a visible active record; treat soft-deleted records as unavailable."""
        application = self._require_application(session, workspace_id, application_id)
        if application.deleted_at is not None:
            raise AppError(404, "application_not_found", "Application was not found.")
        owner = session.get(User, application.owner_id)
        if owner is None:
            raise AppError(404, "application_not_found", "Application was not found.")
        return ApplicationResponse.from_application(
            application,
            owner,
            self._found_by(session, application),
            viewer_applied=application.owner_id == current_user.id
            or self._repository.viewer_applied(
                session,
                workspace_id,
                current_user.id,
                application.normalized_job_posting_url,
                posting_key=application.posting_key,
            ),
            deadline=self._deadline(session, application),
        )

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
                self._lock_posting_mutations(session, workspace_id, current_user.id)
                key = self._posting_key(session, normalized_url)
                existing = self._repository.find_by_normalized_url(
                    session,
                    workspace_id,
                    current_user.id,
                    normalized_url,
                    posting_key=key,
                )
                if existing is not None and existing.id != application.id:
                    code = (
                        "deleted_application_exists"
                        if existing.deleted_at is not None
                        else "duplicate_application"
                    )
                    raise AppError(409, code, "You have already recorded this posting.")
                application.normalized_job_posting_url = normalized_url
                application.posting_key = key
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
        return ApplicationResponse.from_application(
            application,
            current_user,
            self._found_by(session, application),
            viewer_applied=True,
            deadline=self._deadline(session, application),
        )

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
                    application,
                    owner,
                    deleted_by,
                    self._found_by(session, application),
                )
                for application, owner, deleted_by in applications
            ],
            pagination=_pagination(page, page_size, total),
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
        return ApplicationResponse.from_application(
            application, owner, self._found_by(session, application)
        )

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

    def _deadlines(
        self, session: Session, applications: Iterable[JobApplication]
    ) -> dict[UUID, ApplicationDeadline]:
        """What each application's posting says about its deadline, by application ID.

        One query finds the postings that were also downloaded from a job board. A saved
        link may carry tracking parameters, so its normalized form is tried too.
        """
        applications = list(applications)
        postings = self._postings.by_url(
            session,
            (
                url
                for item in applications
                for url in (item.job_posting_url, item.normalized_job_posting_url)
            ),
            posting_keys=(
                item.posting_key for item in applications if item.posting_key
            ),
        )
        today = application_today()
        return {
            item.id: application_deadline(
                item,
                postings.get(item.job_posting_url)
                or postings.get(item.normalized_job_posting_url)
                or (postings.get(item.posting_key) if item.posting_key else None),
                today,
            )
            for item in applications
        }

    def _deadline(
        self, session: Session, application: JobApplication
    ) -> ApplicationDeadline:
        """The same for one application."""
        return self._deadlines(session, [application])[application.id]

    def _found_by(self, session: Session, application: JobApplication) -> User | None:
        """Load the credited finder; the identity map usually already holds them."""
        if application.found_by_user_id is None:
            return None
        return session.get(User, application.found_by_user_id)

    def _save_new(
        self, session: Session, application: JobApplication, *dependents: object
    ) -> None:
        """Insert and commit a new record, turning a lost duplicate race into a 409.

        ``dependents`` (rows that reference the new record) are inserted after it, in
        the same commit.
        """
        self._repository.add(session, application)
        try:
            if dependents:
                # Flush first: these rows have no relationship() telling the unit of
                # work to insert the application before them.
                session.flush()
                session.add_all(dependents)
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AppError(
                409,
                "duplicate_application",
                "You have already recorded an application for this posting.",
            ) from error
        session.refresh(application)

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

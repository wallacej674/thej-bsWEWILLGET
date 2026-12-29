"""Build workspace-scoped application queries, duplicate lookups, deleted-bin queries,
bounded dashboard aggregates, paginated accountability rows, and the "not applied" and
"passed" list views with their personal passes. Business authorization stays in
ApplicationService and route dependencies."""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Select,
    and_,
    asc,
    case,
    delete,
    desc,
    exists,
    false,
    func,
    null,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.core.enums import (
    ApplicationStatus,
    ApplicationView,
    EmploymentType,
    WorkArrangement,
)
from app.core.posting_identity import resolve_posting_key
from app.models.application import JobApplication
from app.models.membership import WorkspaceMembership
from app.models.posting_pass import PostingPass
from app.models.user import User

# One list row: the record, its author, the found-by user when credited, whether
# the viewer has their own record of the posting (active or deleted), whether they
# passed on it, and, in the "not applied" and "passed" views, how many active
# teammates recorded it.
ListRow = tuple[JobApplication, User, User | None, bool, bool, int | None]

# Sort keys accepted by the team-accountability endpoint, mapped per-call to the
# aggregate column they order by. Kept here so the route/service can validate
# input against a single source of truth.
TEAM_ACCOUNTABILITY_SORTS = ("active", "this_week", "rejected", "last_applied", "name")


def _posting_identity(model: Any) -> Any:
    """Use board identity when known, retaining exact normalized URLs as fallback."""
    return func.coalesce(model.posting_key, model.normalized_job_posting_url)


def _matches_url(
    model: Any, normalized_url: str, posting_key: str | None = None
) -> ColumnElement[bool]:
    key = posting_key or resolve_posting_key(normalized_url)
    return or_(
        model.normalized_job_posting_url == normalized_url,
        model.posting_key == key if key is not None else false(),
    )


class ApplicationRepository:
    """Query application rows without deciding the caller's permission.

    All workspace views take an explicit workspace UUID. Return rows plus counts
    rather than committing here; ApplicationService owns authorization and transaction
    completion.
    """

    def summarize_totals(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        week_start: date,
        next_week_start: date,
    ) -> tuple[int, int, int, int]:
        """Return (total_active, current_week, recently_updated, deleted).

        Uses two aggregate queries without materializing individual application
        objects. Database work still depends on matching rows and available indexes.
        """
        edited = JobApplication.updated_at >= JobApplication.created_at + timedelta(
            seconds=1
        )
        in_week = and_(
            JobApplication.application_date >= week_start,
            JobApplication.application_date < next_week_start,
        )
        total_active, current_week, recently_updated = session.execute(
            select(
                func.count(JobApplication.id),
                func.count(case((in_week, JobApplication.id))),
                func.count(case((edited, JobApplication.id))),
            ).where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
        ).one()
        deleted = session.scalar(
            select(func.count())
            .select_from(JobApplication)
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_not(None),
                JobApplication.deleted_by_user_id == user_id,
            )
        )
        return (
            int(total_active or 0),
            int(current_week or 0),
            int(recently_updated or 0),
            int(deleted or 0),
        )

    def summarize_status_counts(
        self, session: Session, workspace_id: UUID
    ) -> dict[ApplicationStatus, int]:
        """Return every status key, including zero-count statuses, for active workspace
        rows.
        """
        rows = session.execute(
            select(JobApplication.status, func.count(JobApplication.id))
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
            .group_by(JobApplication.status)
        ).tuples()
        counts = {status: 0 for status in ApplicationStatus}
        for status, count in rows:
            counts[status] = int(count)
        return counts

    def summarize_work_arrangement_counts(
        self, session: Session, workspace_id: UUID
    ) -> dict[WorkArrangement, int]:
        """Return a complete arrangement breakdown so charts do not lose empty
        categories.
        """
        rows = session.execute(
            select(JobApplication.work_arrangement, func.count(JobApplication.id))
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
            .group_by(JobApplication.work_arrangement)
        ).tuples()
        counts = {arrangement: 0 for arrangement in WorkArrangement}
        for arrangement, count in rows:
            counts[arrangement] = int(count)
        return counts

    def applications_over_time(
        self,
        session: Session,
        workspace_id: UUID,
        window_start: date,
        window_end: date,
    ) -> dict[date, int]:
        """Daily active-application counts within [window_start, window_end).

        Bounded by the number of distinct application dates in the window (at
        most one row per day); the service buckets these into weekly totals.
        """
        rows = session.execute(
            select(JobApplication.application_date, func.count(JobApplication.id))
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
                JobApplication.application_date >= window_start,
                JobApplication.application_date < window_end,
            )
            .group_by(JobApplication.application_date)
        ).tuples()
        return {day: int(count) for day, count in rows}

    def owner_daily_counts(
        self,
        session: Session,
        workspace_id: UUID,
        owner_id: UUID,
        window_end: date,
    ) -> dict[date, int]:
        """Daily active-application counts for one owner before ``window_end``.

        The full history keeps weekly and daily streaks exact. The query still
        returns at most one row per distinct application date.
        """
        rows = session.execute(
            select(JobApplication.application_date, func.count(JobApplication.id))
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.owner_id == owner_id,
                JobApplication.deleted_at.is_(None),
                JobApplication.application_date < window_end,
            )
            .group_by(JobApplication.application_date)
        ).tuples()
        return {day: int(count) for day, count in rows}

    def owner_workspace_totals(
        self, session: Session, workspace_id: UUID, owner_id: UUID
    ) -> tuple[int, int]:
        """Return (active, recently_updated) for one owner in one workspace.

        Mirrors ``summarize_totals`` but scoped to a single member, powering the
        personal dashboard KPI cards.
        """
        edited = JobApplication.updated_at >= JobApplication.created_at + timedelta(
            seconds=1
        )
        active, recently_updated = session.execute(
            select(
                func.count(JobApplication.id),
                func.count(case((edited, JobApplication.id))),
            ).where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.owner_id == owner_id,
                JobApplication.deleted_at.is_(None),
            )
        ).one()
        return int(active or 0), int(recently_updated or 0)

    def owner_total_applications(self, session: Session, owner_id: UUID) -> int:
        """The owner's all-time active application count across every workspace."""
        return int(
            session.scalar(
                select(func.count())
                .select_from(JobApplication)
                .where(
                    JobApplication.owner_id == owner_id,
                    JobApplication.deleted_at.is_(None),
                )
            )
            or 0
        )

    def oldest_open_application(
        self, session: Session, workspace_id: UUID, owner_id: UUID
    ) -> JobApplication | None:
        """The owner's oldest still-open (applied) application, if any."""
        return session.scalar(
            select(JobApplication)
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.owner_id == owner_id,
                JobApplication.deleted_at.is_(None),
                JobApplication.status == ApplicationStatus.APPLIED,
            )
            .order_by(asc(JobApplication.application_date), JobApplication.id)
            .limit(1)
        )

    def top_applicants(
        self, session: Session, workspace_id: UUID, limit: int
    ) -> list[tuple[User, int]]:
        # Only active members are ranked — a removed member's historical
        # applications still count in workspace totals but drop off this list,
        # matching the team-accountability member universe.
        """Rank active members by active application count with a deterministic tie-
        break.
        """
        total = func.count(JobApplication.id).label("active_total")
        statement = (
            select(User, total)
            .join(User, User.id == JobApplication.owner_id)
            .join(
                WorkspaceMembership,
                and_(
                    WorkspaceMembership.user_id == User.id,
                    WorkspaceMembership.workspace_id == workspace_id,
                    WorkspaceMembership.removed_at.is_(None),
                ),
            )
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
            .group_by(User.id)
            .order_by(desc(total), User.display_name, User.id)
            .limit(limit)
        )
        return [
            (owner, int(count)) for owner, count in session.execute(statement).tuples()
        ]

    def list_recent_activity(
        self, session: Session, workspace_id: UUID, limit: int
    ) -> list[tuple[JobApplication, User]]:
        """Return a bounded latest-update feed, not a separate persisted audit log."""
        statement = (
            select(JobApplication, User)
            .join(User, User.id == JobApplication.owner_id)
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
            )
            .order_by(
                desc(JobApplication.updated_at),
                desc(JobApplication.created_at),
                JobApplication.id,
            )
            .limit(limit)
        )
        return list(session.execute(statement).tuples())

    def team_accountability(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        week_start: date,
        next_week_start: date,
        sort: str,
        order: str,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[tuple[User, int, int, int, date | None, int | None]], int]:
        """Per-owner accountability rows via one grouped query with SQL pagination.

        The owner universe is the workspace's active members (membership drives
        visibility, so a removed member drops off even if their applications
        remain). Aggregates are computed in one grouped query; pagination and
        sorting happen in SQL so the response is bounded regardless of member
        count. Each owner's weekly goal comes from that same active membership.
        """
        # Start from memberships so members with zero applications still have a row.
        owner_ids = (
            select(WorkspaceMembership.user_id.label("user_id"))
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.removed_at.is_(None),
            )
            .subquery()
        )
        active_join = and_(
            JobApplication.owner_id == User.id,
            JobApplication.workspace_id == workspace_id,
            JobApplication.deleted_at.is_(None),
        )
        active_total = func.count(JobApplication.id).label("active_total")
        this_week_total = func.count(
            case(
                (
                    and_(
                        JobApplication.application_date >= week_start,
                        JobApplication.application_date < next_week_start,
                    ),
                    JobApplication.id,
                )
            )
        ).label("this_week_total")
        rejected_total = func.count(
            case(
                (JobApplication.status == ApplicationStatus.REJECTED, JobApplication.id)
            )
        ).label("rejected_total")
        last_applied = func.max(JobApplication.application_date).label("last_applied")
        goal_join = and_(
            WorkspaceMembership.user_id == User.id,
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.removed_at.is_(None),
        )

        statement = (
            select(
                User,
                active_total,
                this_week_total,
                rejected_total,
                last_applied,
                WorkspaceMembership.weekly_goal,
            )
            .select_from(owner_ids)
            .join(User, User.id == owner_ids.c.user_id)
            # Keep the join outer: an inner join would hide members who have not
            # applied yet.
            .outerjoin(JobApplication, active_join)
            .outerjoin(WorkspaceMembership, goal_join)
            .group_by(User.id, WorkspaceMembership.weekly_goal)
        )
        if search:
            statement = statement.where(
                User.display_name.icontains(search, autoescape=True)
            )

        sort_columns: dict[str, ColumnElement[Any]] = {
            "active": active_total,
            "this_week": this_week_total,
            "rejected": rejected_total,
            "last_applied": last_applied,
        }
        if sort == "name":
            name_order = (
                asc(User.display_name) if order == "asc" else desc(User.display_name)
            )
            statement = statement.order_by(name_order, User.id)
        else:
            column = sort_columns[sort]
            primary = asc(column) if order == "asc" else desc(column)
            # Stable secondary keys prevent tied totals from moving unpredictably
            # between pages.
            statement = statement.order_by(
                primary.nulls_last(), User.display_name, User.id
            )

        statement = statement.offset((page - 1) * page_size).limit(page_size)
        rows: list[tuple[User, int, int, int, date | None, int | None]] = [
            (owner, int(active), int(this_week), int(rejected), last, weekly_goal)
            for owner, active, this_week, rejected, last, weekly_goal in (
                session.execute(statement).tuples()
            )
        ]
        total_stmt = (
            select(func.count())
            .select_from(owner_ids)
            .join(User, User.id == owner_ids.c.user_id)
        )
        if search:
            total_stmt = total_stmt.where(
                User.display_name.icontains(search, autoescape=True)
            )
        total = session.scalar(total_stmt)
        return rows, int(total or 0)

    def viewer_applied(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        normalized_url: str,
        *,
        posting_key: str | None = None,
    ) -> bool:
        """Report whether this user has any record (active or deleted) of the posting."""
        return bool(
            session.scalar(
                select(
                    exists().where(
                        JobApplication.workspace_id == workspace_id,
                        JobApplication.owner_id == user_id,
                        _matches_url(JobApplication, normalized_url, posting_key),
                    )
                )
            )
        )

    def find_by_normalized_url(
        self,
        session: Session,
        workspace_id: UUID,
        owner_id: UUID,
        normalized_url: str,
        *,
        posting_key: str | None = None,
    ) -> JobApplication | None:
        """Find an author's duplicate key, deliberately including soft-deleted records."""
        statement = select(JobApplication).where(
            JobApplication.workspace_id == workspace_id,
            JobApplication.owner_id == owner_id,
            _matches_url(JobApplication, normalized_url, posting_key),
        )
        return session.scalar(statement)

    def add(self, session: Session, application: JobApplication) -> None:
        """Stage an application in the caller's transaction without committing it."""
        session.add(application)

    def get_in_workspace(
        self, session: Session, workspace_id: UUID, application_id: UUID
    ) -> JobApplication | None:
        """Look up an ID within one workspace; lifecycle/ownership checks happen
        afterward.
        """
        return session.scalar(
            select(JobApplication).where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.id == application_id,
            )
        )

    def list_deleted(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[JobApplication, User, User]], int]:
        """Return a page of rows deleted by this user, with distinct author/deleter
        profiles.
        """
        filters = [
            JobApplication.workspace_id == workspace_id,
            JobApplication.deleted_at.is_not(None),
            JobApplication.deleted_by_user_id == user_id,
        ]
        # The same users table plays two roles after moderation: author and deleting
        # actor.
        owner = aliased(User)
        deleter = aliased(User)
        statement = (
            select(JobApplication, owner, deleter)
            .join(owner, owner.id == JobApplication.owner_id)
            .join(deleter, deleter.id == JobApplication.deleted_by_user_id)
            .where(*filters)
            .order_by(desc(JobApplication.deleted_at), JobApplication.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = session.scalar(
            select(func.count()).select_from(JobApplication).where(*filters)
        )
        return list(session.execute(statement).tuples()), total or 0

    def list_deleted_for_permanent_deletion(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        application_ids: list[UUID] | None = None,
        eligible_user_id: UUID | None = None,
    ) -> list[JobApplication]:
        """Select scoped trash rows; the service still authorizes every selected
        deletion.

        The optional eligible_user_id narrows bulk deletion to rows both authored and
        deleted by that user. Explicit-ID selection leaves final authorization to the
        service.
        """
        filters = [
            JobApplication.workspace_id == workspace_id,
            JobApplication.deleted_at.is_not(None),
        ]
        if application_ids is not None:
            filters.append(JobApplication.id.in_(application_ids))
        if eligible_user_id is not None:
            filters.extend(
                [
                    JobApplication.owner_id == eligible_user_id,
                    JobApplication.deleted_by_user_id == eligible_user_id,
                ]
            )
        return list(session.scalars(select(JobApplication).where(*filters)))

    def found_applied_count(
        self, session: Session, workspace_id: UUID, finder_id: UUID
    ) -> int:
        """Count active workspace applications that credit this member as the finder."""
        return int(
            session.scalar(
                select(func.count())
                .select_from(JobApplication)
                .where(
                    JobApplication.workspace_id == workspace_id,
                    JobApplication.found_by_user_id == finder_id,
                    JobApplication.deleted_at.is_(None),
                )
            )
            or 0
        )

    def _queue_candidates(
        self,
        columns: list[Any],
        workspace_id: UUID,
        user_id: UUID,
        *,
        passed: bool,
    ) -> Select[Any]:
        """Select teammates' records that can stand for a posting in this user's
        "not applied" or "passed" view.

        A record qualifies when it is active, owned by an active teammate, and its
        posting is one the user has never recorded in this workspace (active or
        deleted, matching the duplicate rule), that nobody has marked closed, and that
        the user has (``passed=True``) or has not (``passed=False``) passed on.
        """
        url = _posting_identity(JobApplication)
        mine = aliased(JobApplication)
        closed = aliased(JobApplication)
        recorded_by_me = exists().where(
            mine.workspace_id == workspace_id,
            mine.owner_id == user_id,
            _posting_identity(mine) == url,
        )
        # "Closed" says the posting is gone, so one closed record retires it for all.
        closed_by_anyone = exists().where(
            closed.workspace_id == workspace_id,
            closed.deleted_at.is_(None),
            closed.status == ApplicationStatus.CLOSED,
            _posting_identity(closed) == url,
        )
        passed_by_me = exists().where(
            PostingPass.workspace_id == workspace_id,
            PostingPass.user_id == user_id,
            _posting_identity(PostingPass) == url,
        )
        return (
            select(*columns)
            .select_from(JobApplication)
            .join(User, User.id == JobApplication.owner_id)
            .where(
                JobApplication.workspace_id == workspace_id,
                JobApplication.deleted_at.is_(None),
                JobApplication.owner_id != user_id,
                # Deleted accounts are inactive and have anonymized posting URLs.
                User.is_active.is_(True),
                ~recorded_by_me,
                ~closed_by_anyone,
                passed_by_me if passed else ~passed_by_me,
            )
        )

    def to_apply_count(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> int:
        """Count distinct postings in this user's "not applied" view."""
        return self._queue_posting_count(session, workspace_id, user_id, passed=False)

    def passed_count(self, session: Session, workspace_id: UUID, user_id: UUID) -> int:
        """Count distinct postings in this user's "passed" view."""
        return self._queue_posting_count(session, workspace_id, user_id, passed=True)

    def _queue_posting_count(
        self, session: Session, workspace_id: UUID, user_id: UUID, *, passed: bool
    ) -> int:
        url = _posting_identity(JobApplication)
        statement = self._queue_candidates(
            [func.count(func.distinct(url))], workspace_id, user_id, passed=passed
        )
        return int(session.scalar(statement) or 0)

    def add_pass(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        normalized_url: str,
        *,
        posting_key: str | None = None,
    ) -> None:
        """Stage a pass; an existing pass for the same posting is left unchanged."""
        if (
            session.scalar(
                select(PostingPass.id).where(
                    PostingPass.workspace_id == workspace_id,
                    PostingPass.user_id == user_id,
                    _matches_url(PostingPass, normalized_url, posting_key),
                )
            )
            is not None
        ):
            return
        session.execute(
            insert(PostingPass)
            .values(
                workspace_id=workspace_id,
                user_id=user_id,
                normalized_job_posting_url=normalized_url,
                posting_key=posting_key or resolve_posting_key(normalized_url),
            )
            .on_conflict_do_nothing(constraint="uq_posting_passes_workspace_user_url")
        )

    def remove_pass(
        self,
        session: Session,
        workspace_id: UUID,
        user_id: UUID,
        normalized_url: str,
        *,
        posting_key: str | None = None,
    ) -> None:
        """Stage removal of this user's pass, if any, for one workspace posting."""
        session.execute(
            delete(PostingPass).where(
                PostingPass.workspace_id == workspace_id,
                PostingPass.user_id == user_id,
                _matches_url(PostingPass, normalized_url, posting_key),
            )
        )

    def list_active(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        viewer_id: UUID,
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
    ) -> tuple[list[ListRow], int]:
        """Apply filters, stable ordering, and pagination in SQL; return the matching
        total. See ``ListRow`` for what each row carries.

        The "not applied" and "passed" views keep one row per posting: among the
        records the queue rules allow that also match the other filters, the earliest.
        Filtering by a member therefore shows that member's records of those postings.
        """
        filters = [
            JobApplication.workspace_id == workspace_id,
            JobApplication.deleted_at.is_(None),
        ]
        if search:
            # Escape SQL wildcard characters so a literal percent/underscore remains
            # literal search text.
            filters.append(
                or_(
                    JobApplication.company_name.icontains(search, autoescape=True),
                    JobApplication.job_title.icontains(search, autoescape=True),
                )
            )
        if owner_id is not None:
            filters.append(JobApplication.owner_id == owner_id)
        if status is not None:
            filters.append(JobApplication.status == status)
        if work_arrangement is not None:
            filters.append(JobApplication.work_arrangement == work_arrangement)
        if employment_type is not None:
            filters.append(JobApplication.employment_type == employment_type)

        url = _posting_identity(JobApplication)
        applicant_count: ColumnElement[Any] = null()
        if view is not ApplicationView.ALL:
            ranked = (
                self._queue_candidates(
                    [
                        JobApplication.id.label("id"),
                        func.row_number()
                        .over(
                            partition_by=url,
                            order_by=(JobApplication.created_at, JobApplication.id),
                        )
                        .label("rank"),
                    ],
                    workspace_id,
                    viewer_id,
                    passed=view is ApplicationView.PASSED,
                )
                .where(*filters)
                .subquery("ranked")
            )
            filters = [
                JobApplication.id.in_(select(ranked.c.id).where(ranked.c.rank == 1))
            ]
            # Everyone with an active record of the posting; none of them is the
            # viewer, and none is closed, or the posting wouldn't be in this view.
            others = aliased(JobApplication)
            others_owner = aliased(User)
            applicant_count = (
                select(func.count(func.distinct(others.owner_id)))
                .select_from(others)
                .join(others_owner, others_owner.id == others.owner_id)
                .where(
                    others.workspace_id == JobApplication.workspace_id,
                    _posting_identity(others) == url,
                    others.deleted_at.is_(None),
                    others_owner.is_active.is_(True),
                )
                .scalar_subquery()
            )

        sort_column = {
            "application_date": JobApplication.application_date,
            "created_at": JobApplication.created_at,
            "updated_at": JobApplication.updated_at,
            "company_name": JobApplication.company_name,
            "job_title": JobApplication.job_title,
        }[sort_by]
        ordering = asc(sort_column) if sort_order == "asc" else desc(sort_column)
        found_by = aliased(User)
        mine = aliased(JobApplication)
        viewer_applied = (
            exists()
            .where(
                mine.workspace_id == JobApplication.workspace_id,
                mine.owner_id == viewer_id,
                _posting_identity(mine) == url,
            )
            .label("viewer_applied")
        )
        viewer_passed = (
            exists()
            .where(
                PostingPass.workspace_id == JobApplication.workspace_id,
                PostingPass.user_id == viewer_id,
                _posting_identity(PostingPass) == url,
            )
            .label("viewer_passed")
        )
        statement = (
            select(
                JobApplication,
                User,
                found_by,
                viewer_applied,
                viewer_passed,
                applicant_count.label("applicant_count"),
            )
            .join(User, User.id == JobApplication.owner_id)
            .outerjoin(found_by, found_by.id == JobApplication.found_by_user_id)
            .where(*filters)
            .order_by(ordering, JobApplication.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = session.scalar(
            select(func.count()).select_from(JobApplication).where(*filters)
        )
        return list(session.execute(statement).tuples()), total or 0

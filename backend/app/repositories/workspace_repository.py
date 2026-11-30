"""Query accessible workspaces, active members, invitations, and admission counts.
Workspace-row locking lets the service serialize member admission and enforce capacity
under concurrency."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import MembershipRole
from app.models.invitation import WorkspaceInvitation
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace


class WorkspaceRepository:
    """Query memberships/invitations and expose row-locking primitives to
    WorkspaceService.
    """

    def list_active_for_user(
        self, session: Session, user_id: UUID
    ) -> list[tuple[Workspace, WorkspaceMembership]]:
        """Return live workspaces with this user's unremoved membership and role."""
        statement = (
            select(Workspace, WorkspaceMembership)
            .join(
                WorkspaceMembership,
                WorkspaceMembership.workspace_id == Workspace.id,
            )
            .where(
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.removed_at.is_(None),
                Workspace.deleted_at.is_(None),
            )
            .order_by(Workspace.name)
        )
        return list(session.execute(statement).tuples())

    def get_active_for_user(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> tuple[Workspace, WorkspaceMembership] | None:
        """Resolve one accessible workspace/membership pair, or no result."""
        statement = (
            select(Workspace, WorkspaceMembership)
            .join(
                WorkspaceMembership,
                WorkspaceMembership.workspace_id == Workspace.id,
            )
            .where(
                Workspace.id == workspace_id,
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.removed_at.is_(None),
                Workspace.deleted_at.is_(None),
            )
        )
        return session.execute(statement).tuples().one_or_none()

    def count_owned_workspaces(self, session: Session, user_id: UUID) -> int:
        """Workspaces (not deleted) where the user is an active owner."""
        return int(
            session.scalar(
                select(func.count())
                .select_from(WorkspaceMembership)
                .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
                .where(
                    WorkspaceMembership.user_id == user_id,
                    WorkspaceMembership.role == MembershipRole.OWNER,
                    WorkspaceMembership.removed_at.is_(None),
                    Workspace.deleted_at.is_(None),
                )
            )
            or 0
        )

    def count_pending_invitations(self, session: Session, workspace_id: UUID) -> int:
        """Count unanswered invitations for the workspace's abuse allowance."""
        return int(
            session.scalar(
                select(func.count())
                .select_from(WorkspaceInvitation)
                .where(
                    WorkspaceInvitation.workspace_id == workspace_id,
                    WorkspaceInvitation.accepted_at.is_(None),
                    WorkspaceInvitation.declined_at.is_(None),
                )
            )
            or 0
        )

    def list_active_members(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        search: str | None = None,
        search_emails: bool = True,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[tuple[WorkspaceMembership, User]], int]:
        """Page active memberships and profile rows, optionally allowing email search.

        The service decides search_emails from the viewer's role; filtering emails for
        ordinary members would leak hidden addresses even if the response omitted
        them.
        """
        filters = [
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.removed_at.is_(None),
        ]
        if search:
            filters.append(
                or_(
                    User.display_name.icontains(search, autoescape=True),
                    User.email.icontains(search, autoescape=True),
                )
                if search_emails
                else User.display_name.icontains(search, autoescape=True)
            )
        statement = (
            select(WorkspaceMembership, User)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(*filters)
            .order_by(User.display_name, User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = session.scalar(
            select(func.count())
            .select_from(WorkspaceMembership)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(*filters)
        )
        return list(session.execute(statement).tuples()), int(total or 0)

    def lock_workspace_for_admission(
        self, session: Session, workspace_id: UUID
    ) -> bool:
        """Serialize membership admissions for one active workspace."""
        locked_workspace_id = session.scalar(
            select(Workspace.id)
            .where(
                Workspace.id == workspace_id,
                Workspace.deleted_at.is_(None),
            )
            .with_for_update()
        )
        return locked_workspace_id is not None

    def count_active_members(self, session: Session, workspace_id: UUID) -> int:
        """Use the policy helper so an eligible invitee can count capacity before
        joining.
        """
        total = session.scalar(
            select(func.applytogether_active_member_count(workspace_id))
        )
        return int(total or 0)

    def get_active_membership(
        self, session: Session, workspace_id: UUID, user_id: UUID
    ) -> WorkspaceMembership | None:
        """Read an unremoved membership; do not mistake retained removal history for
        access.
        """
        return session.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.removed_at.is_(None),
            )
        )

    def get_workspace(self, session: Session, workspace_id: UUID) -> Workspace | None:
        """Return only a workspace that has not been soft-deleted."""
        return session.scalar(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.deleted_at.is_(None),
            )
        )

    def get_user_by_email(self, session: Session, email: str) -> User | None:
        """Resolve the normalized invitation recipient; account/membership rules stay in
        the service.
        """
        return session.scalar(select(User).where(User.email == email))

    def get_invitation(
        self, session: Session, workspace_id: UUID, email: str
    ) -> WorkspaceInvitation | None:
        """Read the workspace/email invitation even after a response, allowing deliberate
        reuse.
        """
        return session.scalar(
            select(WorkspaceInvitation).where(
                WorkspaceInvitation.workspace_id == workspace_id,
                WorkspaceInvitation.email == email,
            )
        )

    def list_pending_invitations(
        self,
        session: Session,
        workspace_id: UUID,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[WorkspaceInvitation], int]:
        """Page unanswered invitation rows with a matching filtered total."""
        filters = [
            WorkspaceInvitation.workspace_id == workspace_id,
            WorkspaceInvitation.accepted_at.is_(None),
            WorkspaceInvitation.declined_at.is_(None),
        ]
        if search:
            filters.append(WorkspaceInvitation.email.icontains(search, autoescape=True))
        statement = (
            select(WorkspaceInvitation)
            .where(*filters)
            .order_by(WorkspaceInvitation.created_at, WorkspaceInvitation.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = session.scalar(
            select(func.count()).select_from(WorkspaceInvitation).where(*filters)
        )
        return list(session.scalars(statement)), int(total or 0)

    def list_inbox_invitations(
        self, session: Session, email: str
    ) -> list[tuple[WorkspaceInvitation, Workspace, User]]:
        """Join pending recipient invitations to live workspaces and inviter display
        profiles.
        """
        statement = (
            select(WorkspaceInvitation, Workspace, User)
            .join(Workspace, Workspace.id == WorkspaceInvitation.workspace_id)
            .join(User, User.id == WorkspaceInvitation.invited_by_user_id)
            .where(
                WorkspaceInvitation.email == email,
                WorkspaceInvitation.accepted_at.is_(None),
                WorkspaceInvitation.declined_at.is_(None),
                Workspace.deleted_at.is_(None),
            )
            .order_by(
                WorkspaceInvitation.created_at.desc(),
                WorkspaceInvitation.id.desc(),
            )
        )
        return list(session.execute(statement).tuples())

    def get_pending_invitation_for_email(
        self, session: Session, invitation_id: UUID, email: str, *, lock: bool = True
    ) -> WorkspaceInvitation | None:
        """Scope by recipient and optionally lock/reload the still-pending row.

        Admission first locks the workspace, then rechecks the invitation with
        populate_existing so a stale identity-map object cannot supply old response
        state.
        """
        statement = select(WorkspaceInvitation).where(
            WorkspaceInvitation.id == invitation_id,
            WorkspaceInvitation.email == email,
            WorkspaceInvitation.accepted_at.is_(None),
            WorkspaceInvitation.declined_at.is_(None),
        )
        if lock:
            statement = statement.with_for_update().execution_options(
                populate_existing=True
            )
        return session.scalar(statement)

    def get_pending_invitation(
        self, session: Session, workspace_id: UUID, invitation_id: UUID
    ) -> WorkspaceInvitation | None:
        """Lock an unanswered invitation within the managing owner's workspace."""
        return session.scalar(
            select(WorkspaceInvitation)
            .where(
                WorkspaceInvitation.id == invitation_id,
                WorkspaceInvitation.workspace_id == workspace_id,
                WorkspaceInvitation.accepted_at.is_(None),
                WorkspaceInvitation.declined_at.is_(None),
            )
            .with_for_update()
        )

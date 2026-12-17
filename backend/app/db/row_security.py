"""Set transaction-local PostgreSQL identity and narrow bootstrap, invitation,
account-data, job-sync or posting-insight flags. The Session after_begin listener restores identity
and clears temporary exceptions for every new transaction."""

from uuid import UUID

from sqlalchemy import Connection, event, text
from sqlalchemy.orm import Session, SessionTransaction

_SET_INVITATION = text(
    "SELECT set_config('app.responding_invitation', :invitation_id, true)"
)
_SET_PERSONAL_EXPORT = text("SELECT set_config('app.account_data', :enabled, true)")
_SET_USER = text("SELECT set_config('app.user_id', :user_id, true)")
_SET_BOOTSTRAP = text(
    "SELECT set_config('app.bootstrap_workspace', :workspace_id, true)"
)
_SET_JOB_SYNC = text("SELECT set_config('app.job_sync', :enabled, true)")
_SET_POSTING_INSIGHTS = text(
    "SELECT set_config('app.posting_insights', :enabled, true)"
)


def set_workspace_actor(session: Session, user_id: UUID) -> None:
    """Bind the user to this transaction and remember them for later session transactions."""
    value = str(user_id)
    session.info["workspace_actor"] = value
    session.execute(_SET_USER, {"user_id": value})


def allow_invitation_response(session: Session, invitation_id: UUID) -> None:
    """Permit the specific invitation response within the current transaction only."""
    session.execute(_SET_INVITATION, {"invitation_id": str(invitation_id)})


def allow_account_data(session: Session) -> None:
    """Enable the authenticated account-data policy branch for this transaction only."""
    session.execute(_SET_PERSONAL_EXPORT, {"enabled": "true"})


def allow_job_sync(session: Session) -> None:
    """Let this transaction write job boards and postings; only the sync command calls it."""
    session.execute(_SET_JOB_SYNC, {"enabled": "true"})


def allow_posting_insights(session: Session) -> None:
    """Let this transaction save the shared AI reading of a posting, and nothing else."""
    session.execute(_SET_POSTING_INSIGHTS, {"enabled": "true"})


def allow_workspace_bootstrap(session: Session, workspace_id: UUID) -> None:
    """Permit the first owner membership for this new workspace in this transaction."""
    session.execute(_SET_BOOTSTRAP, {"workspace_id": str(workspace_id)})


@event.listens_for(Session, "after_begin")
def _set_transaction_actor(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    """Reapply verified identity at each root transaction and clear narrow one-
    transaction exceptions.
    """
    # Only root BEGIN needs reset; clearing flags at a savepoint would break the
    # surrounding workflow.
    if transaction.parent is None:
        connection.execute(
            _SET_USER, {"user_id": session.info.get("workspace_actor", "")}
        )
        connection.execute(_SET_BOOTSTRAP, {"workspace_id": ""})
        connection.execute(_SET_PERSONAL_EXPORT, {"enabled": ""})
        connection.execute(_SET_INVITATION, {"invitation_id": ""})
        connection.execute(_SET_JOB_SYNC, {"enabled": ""})
        connection.execute(_SET_POSTING_INSIGHTS, {"enabled": ""})

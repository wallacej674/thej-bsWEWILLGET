"""Configure isolated PostgreSQL test fixtures, apply migrations, and override request
sessions. Each test uses an outer rollback transaction with savepoint-joining
sessions, so service commits do not leak fixture data between tests."""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import Session, sessionmaker

from alembic import command

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DEV_IDENTITY_HEADER_ENABLED", "true")
os.environ.setdefault("AUTH_JWT_SECRET_KEY", "test-only-authx-signing-secret-change-me")
os.environ.setdefault("AUTH_COOKIE_SECURE", "false")
# Rate limits and the (networked) breached-password check are switched on
# per test where they're the subject.
os.environ.setdefault("BREACHED_PASSWORD_CHECK_ENABLED", "false")
os.environ.setdefault("RATE_LIMITS_ENABLED", "false")
os.environ.setdefault("JOB_POSTING_EXTRACTION_MODE", "legacy")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://applytogether_test:applytogether_test@127.0.0.1:5433/applytogether_test",
)

from app.api.dependencies.current_user import get_db
from app.core.enums import MembershipRole
from app.db.session import get_engine
from app.main import app
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database() -> Generator[None, None, None]:
    """Apply the real migration graph once against the configured isolated test database."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(config, "head")
    yield


@pytest.fixture
def database_connection() -> Generator[Connection, None, None]:
    """Wrap each test in an outer rollback transaction that survives service-level
    commits.
    """
    connection = get_engine().connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()


@pytest.fixture
def database_session(database_connection: Connection) -> Generator[Session, None, None]:
    """Join the outer transaction with savepoints so commits remain isolated to this
    test.
    """
    testing_session_factory = sessionmaker(
        bind=database_connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    session = testing_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def api_client(database_connection: Connection) -> Generator[TestClient, None, None]:
    """Share the test connection across request sessions and remove dependency overrides
    afterward.
    """
    testing_session_factory = sessionmaker(
        bind=database_connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    def override_get_db() -> Generator[Session, None, None]:
        """Give each request a fresh identity map while keeping it inside the test
        transaction.
        """
        session = testing_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def shared_workspace(database_session: Session) -> Workspace:
    """Flush a live workspace identity before membership/application fixtures reference
    it.
    """
    workspace = Workspace(name="ApplyHuddle")
    database_session.add(workspace)
    database_session.flush()
    return workspace


@pytest.fixture
def active_member(database_session: Session, shared_workspace: Workspace) -> User:
    """Create Jonathan as an owner; permission tests must explicitly supply ordinary-
    member roles.
    """
    user = User(email="jonathan@example.test", display_name="Jonathan")
    database_session.add(user)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
        )
    )
    database_session.flush()
    return user


@pytest.fixture
def second_active_member(
    database_session: Session, shared_workspace: Workspace
) -> User:
    """Create a distinct co-owner to separate workspace authority from application
    authorship.
    """
    user = User(email="kareem@example.test", display_name="Kareem")
    database_session.add(user)
    database_session.flush()
    database_session.add(
        WorkspaceMembership(
            workspace_id=shared_workspace.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
        )
    )
    database_session.flush()
    return user

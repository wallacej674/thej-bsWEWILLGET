"""Apply a main-branch release to production using its dedicated CI login.

The API never receives this credential. The caller supplies one verified direct
Neon connection; a transaction-local role and advisory lock cover the upgrade and
head check together. A failed migration rolls the entire transaction back.
"""

import os
import sys
from pathlib import Path

import certifi
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from alembic import command

DIRECT_HOST = "ep-late-waterfall-aj1lqi7p.c-3.us-east-2.aws.neon.tech"
LOGIN_ROLE = "applytogether_ci_migrator"
OWNER_ROLE = "applytogether_migrator"
MIGRATION_LOCK = 746384292
BACKEND_DIR = Path(__file__).resolve().parents[2]


def validate_database_url(database_url: str) -> None:
    """Reject pooled endpoints, broader logins, and unverified TLS before connecting."""
    url = make_url(database_url)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != DIRECT_HOST
        or url.port not in (None, 5432)
        or url.database != "neondb"
        or url.username != LOGIN_ROLE
        or not url.password
        or dict(url.query) != {"sslmode": "verify-full", "connect_timeout": "15"}
    ):
        raise ValueError("Configure the dedicated direct production migration URL.")


def upgrade_connection(connection: Connection, config: Config) -> None:
    """Run Alembic on the caller's transaction and require exactly the release heads."""
    config.attributes["connection"] = connection
    try:
        command.upgrade(config, "head")
        actual = set(MigrationContext.configure(connection).get_current_heads())
        expected = set(ScriptDirectory.from_config(config).get_heads())
        if actual != expected or len(expected) != 1:
            raise RuntimeError("Production did not reach the release's single head.")
        print("Production migration head: " + ", ".join(sorted(actual)))
    finally:
        config.attributes.pop("connection", None)


def run_production_migrations(database_url: str) -> None:
    """Validate the login, serialize releases, and migrate as the existing schema owner."""
    validate_database_url(database_url)
    engine = create_engine(
        database_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"sslrootcert": certifi.where()},
    )
    try:
        with engine.begin() as connection:
            identity = connection.execute(
                text("""
                    SELECT session_user, current_user, current_database(),
                           rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolinherit
                    FROM pg_roles WHERE rolname = current_user
                """)
            ).one()
            if tuple(identity) != (
                LOGIN_ROLE,
                LOGIN_ROLE,
                "neondb",
                False,
                False,
                False,
                False,
                False,
            ):
                raise RuntimeError("Unexpected production migration login privileges.")
            connection.execute(text("SET LOCAL lock_timeout = '15s'"))
            connection.execute(text("SET LOCAL statement_timeout = '120s'"))
            connection.execute(text("SET LOCAL ROLE applytogether_migrator"))
            if connection.scalar(text("SELECT current_user")) != OWNER_ROLE:
                raise RuntimeError("Could not assume the production schema owner.")
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": MIGRATION_LOCK}
            )
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
            upgrade_connection(connection, config)
        print("Production migration transaction committed.")
    finally:
        engine.dispose()


def main() -> None:
    """Read only the migration secret; never require or print API authentication keys."""
    database_url = os.environ.get("PRODUCTION_MIGRATION_DATABASE_URL")
    if not database_url:
        raise SystemExit("PRODUCTION_MIGRATION_DATABASE_URL is required.")
    try:
        run_production_migrations(database_url)
    except SQLAlchemyError as error:
        # Driver messages can include connection details or migration parameters.
        code = getattr(getattr(error, "orig", None), "sqlstate", None)
        print(
            f"Production migration failed: {type(error).__name__} ({code}).",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
    except Exception as error:
        print(f"Production migration failed: {type(error).__name__}.", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()

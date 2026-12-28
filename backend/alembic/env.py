"""Configure Alembic metadata, logging, and the migration connection for offline SQL

generation or online schema upgrades. Importing app.models registers tables;

app.db.alembic chooses the privileged migration URL."""

from logging.config import fileConfig

from sqlalchemy import Connection, engine_from_config, pool

from alembic import context
from app.db.alembic import configure_database_url
from app.db.base import Base
from app.models import (  # noqa: F401
    User,
    Workspace,
    WorkspaceInvitation,
    WorkspaceMembership,
)

config = context.config

if config.attributes.get("connection") is None:
    configure_database_url(config)


if config.config_file_name is not None:
    # Keep loggers that already exist (e.g. the security log) when migrations

    # run inside the app or test process.

    fileConfig(config.config_file_name, disable_existing_loggers=False)


target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Render migrations as SQL using the configured URL without opening a live database

    connection.

    """

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def apply_on_connection(connection: Connection) -> None:
    """Respect a caller-owned transaction, including its effective role and lock."""
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect with migration credentials and apply the revision graph in Alembic's

    transaction context.

    """

    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        apply_on_connection(supplied_connection)
        return

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        apply_on_connection(connection)


if context.is_offline_mode():
    run_migrations_offline()

else:
    run_migrations_online()

"""Exercise the production runner's real Alembic transaction on isolated schemas.

These tests never connect to Neon. Small revision graphs use the application's
actual env.py, so rollback and connection reuse are checked against PostgreSQL.
"""

from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.schema import CreateSchema, DropSchema

from app.commands import migrate_production
from app.db.session import get_engine

VALID_URL = (
    "postgresql+psycopg://applytogether_ci_migrator:not-a-real-password@"
    f"{migrate_production.DIRECT_HOST}/neondb?sslmode=verify-full&connect_timeout=15"
)


@pytest.fixture
def migration_schema() -> Generator[tuple[Engine, str], None, None]:
    """Keep fixture revisions away from the application's real test schema/version."""
    engine = get_engine()
    schema = "test_release_migration_" + uuid4().hex
    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    try:
        yield engine, schema
    finally:
        with engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))


def revision_config(tmp_path: Path, *, fail: bool = False) -> Config:
    """Load the real env.py with a tiny, independent revision graph."""
    versions = tmp_path / "versions"
    versions.mkdir()
    real_env = migrate_production.BACKEND_DIR / "alembic" / "env.py"
    (tmp_path / "env.py").write_text(
        f"import runpy\nrunpy.run_path({str(real_env)!r})\n", encoding="utf-8"
    )
    (versions / "fixture_a.py").write_text(
        "from alembic import op\n"
        "import sqlalchemy as sa\n"
        "revision = 'fixture_a'\ndown_revision = None\n"
        "def upgrade():\n"
        "    op.create_table('migration_probe', sa.Column('id', sa.Integer(), primary_key=True))\n",
        encoding="utf-8",
    )
    if fail:
        (versions / "fixture_b.py").write_text(
            "from alembic import op\nimport sqlalchemy as sa\n"
            "revision = 'fixture_b'\ndown_revision = 'fixture_a'\n"
            "def upgrade():\n"
            "    op.create_table('failed_probe', sa.Column('id', sa.Integer()))\n"
            "    raise RuntimeError('fixture migration failed')\n",
            encoding="utf-8",
        )
    config = Config()
    config.set_main_option("script_location", str(tmp_path))
    return config


def test_shared_connection_commits_and_upgrade_is_idempotent(
    migration_schema: tuple[Engine, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the supplied transaction even without application connection settings."""
    from app.db import alembic as settings_helper

    def reject_settings(_config: Config) -> None:
        raise AssertionError("Caller-supplied connection must not load API settings")

    monkeypatch.setattr(settings_helper, "configure_database_url", reject_settings)
    engine, schema = migration_schema
    config = revision_config(tmp_path)
    with engine.begin() as connection:
        connection.execute(text(f'SET LOCAL search_path = "{schema}"'))
        migrate_production.upgrade_connection(connection, config)
        assert connection.in_transaction()
        migrate_production.upgrade_connection(connection, config)
        connection.execute(text("INSERT INTO migration_probe (id) VALUES (1)"))
    with engine.connect() as connection:
        assert (
            connection.scalar(text(f'SELECT count(*) FROM "{schema}".migration_probe'))
            == 1
        )
        assert (
            connection.scalar(
                text(f'SELECT version_num FROM "{schema}".alembic_version')
            )
            == "fixture_a"
        )
    assert "connection" not in config.attributes


def test_failed_revision_rolls_back_schema_and_version(
    migration_schema: tuple[Engine, str], tmp_path: Path
) -> None:
    """A later failing revision must undo earlier DDL and its recorded version."""
    engine, schema = migration_schema
    config = revision_config(tmp_path, fail=True)
    with pytest.raises(RuntimeError, match="fixture migration failed"):
        with engine.begin() as connection:
            connection.execute(text(f'SET LOCAL search_path = "{schema}"'))
            migrate_production.upgrade_connection(connection, config)
    with engine.connect() as connection:
        for table in ("migration_probe", "failed_probe", "alembic_version"):
            assert (
                connection.scalar(
                    text("SELECT to_regclass(:name)"), {"name": f"{schema}.{table}"}
                )
                is None
            )
    assert "connection" not in config.attributes


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("applytogether_ci_migrator", "neondb_owner"),
        ("applytogether_ci_migrator", "applytogether_app"),
        (
            migrate_production.DIRECT_HOST,
            migrate_production.DIRECT_HOST.replace(".c-3", "-pooler.c-3"),
        ),
        ("verify-full", "require"),
        ("/neondb?", "/other?"),
        ("connect_timeout=15", "connect_timeout=15&options=-c%20role=neondb_owner"),
    ],
)
def test_rejects_unsafe_migration_connections(old: str, new: str) -> None:
    """Broader logins, other databases, pooled hosts and TLS downgrades fail closed."""
    with pytest.raises(ValueError):
        migrate_production.validate_database_url(VALID_URL.replace(old, new))


def test_accepts_only_the_dedicated_verified_direct_url() -> None:
    migrate_production.validate_database_url(VALID_URL)


def test_wrong_database_identity_cannot_run_migrations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Even a valid-looking URL cannot override the server's actual login identity."""
    engine = get_engine()
    monkeypatch.setattr(
        migrate_production, "create_engine", lambda *args, **kwargs: engine
    )
    with pytest.raises(RuntimeError, match="Unexpected production migration login"):
        migrate_production.run_production_migrations(VALID_URL)

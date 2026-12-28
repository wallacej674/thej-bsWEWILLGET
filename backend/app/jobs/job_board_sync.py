"""Refresh production postings on Vercel even when the GitHub repository is idle."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import certifi
import httpx
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from vercel.schedules import schedule

from app.commands.sync_job_boards import (
    remove_long_closed,
    report_outcomes,
    sync_boards,
)
from app.services.job_boards.sync import HostPacer

SYNC_ROLE = "applytogether_job_sync"
DIRECT_HOST = "ep-late-waterfall-aj1lqi7p.c-3.us-east-2.aws.neon.tech"
SYNC_LOCK = 746384291


def _validate_url(database_url: str) -> None:
    """Reject a broader login, pooled endpoint, or unverified TLS configuration."""
    url = urlsplit(database_url)
    if (
        url.username != SYNC_ROLE
        or url.hostname != DIRECT_HOST
        or url.path != "/neondb"
        or parse_qs(url.query).get("sslmode") != ["verify-full"]
    ):
        raise RuntimeError(
            "Configure the restricted direct production JOB_SYNC_DATABASE_URL."
        )


@contextmanager
def _sync_lease(engine: Engine) -> Iterator[bool]:
    """Keep one session lock across board transactions without an idle transaction."""
    with engine.connect() as connection:
        acquired = bool(
            connection.scalar(
                text("SELECT pg_try_advisory_lock(:key)"), {"key": SYNC_LOCK}
            )
        )
        connection.commit()
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(
                    text("SELECT pg_advisory_unlock(:key)"), {"key": SYNC_LOCK}
                )
                connection.commit()


def run_production_sync(database_url: str) -> None:
    """Use the dedicated login and serialize scheduled and manual refreshes."""
    _validate_url(database_url)
    engine = create_engine(
        database_url,
        poolclass=NullPool,
        connect_args={
            "sslrootcert": certifi.where(),
            "options": "-c statement_timeout=5000 -c idle_in_transaction_session_timeout=10000",
        },
    )
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                text("""
                SELECT current_user, rolsuper, rolbypassrls,
                    has_table_privilege(current_user, 'public.users', 'SELECT'),
                    has_schema_privilege(current_user, 'public', 'CREATE')
                FROM pg_roles WHERE rolname = current_user
            """)
            ).one()
            if tuple(identity) != (SYNC_ROLE, False, False, False, False):
                raise RuntimeError(
                    "The production sync login has unexpected privileges."
                )
        with _sync_lease(engine) as acquired:
            if not acquired:
                print("Another job board sync is running; skipped this invocation.")
                return
            factory = sessionmaker(bind=engine, expire_on_commit=False)
            with httpx.Client(event_hooks={"request": [HostPacer()]}) as client:
                outcomes = sync_boards(factory, client)
            failed = report_outcomes(outcomes)
            # Boards are already committed, so a failure here loses no refresh.
            remove_long_closed(factory)
            if failed:
                raise RuntimeError(
                    "One or more job boards failed; see the per-board report."
                )
    finally:
        engine.dispose()


@schedule(
    cron="17 */6 * * *",
    name="refresh",
    timezone="UTC",
    max_duration=timedelta(minutes=5),
)
def refresh_job_boards() -> None:
    """Vercel invokes this private handler; previews never refresh production."""
    target = os.getenv("VERCEL_TARGET_ENV") or os.getenv("VERCEL_ENV")
    if target is not None and target != "production":
        print("Skipped production job board sync outside production.")
        return
    database_url = os.getenv("JOB_SYNC_DATABASE_URL")
    if not database_url:
        raise RuntimeError("JOB_SYNC_DATABASE_URL is required for the production sync.")
    run_production_sync(database_url)


if __name__ == "__main__":
    refresh_job_boards()

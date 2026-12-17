"""Private scheduler credential checks, preview isolation, and cross-run exclusion."""

from datetime import timedelta

import pytest
from vercel.schedules import get_registered_schedules

from app.db.session import get_engine
from app.jobs import job_board_sync

URL = (
    "postgresql+psycopg://applytogether_job_sync:fake-password@"
    f"{job_board_sync.DIRECT_HOST}/neondb?sslmode=verify-full"
)


@pytest.mark.parametrize(
    "database_url",
    [
        "",
        URL.replace("applytogether_job_sync", "applytogether_app"),
        URL.replace("verify-full", "require"),
        URL.replace(".c-3", "-pooler.c-3"),
    ],
)
def test_rejects_a_broad_login_or_unsafe_connection_before_connecting(database_url):
    with pytest.raises(RuntimeError, match="restricted direct production"):
        job_board_sync.run_production_sync(database_url)


def test_the_registered_private_schedule_runs_every_six_hours():
    registered = next(
        item
        for item in get_registered_schedules()
        if item.func is job_board_sync.refresh_job_boards
    )
    assert registered.name == "refresh"
    assert str(registered.cron) == "17 */6 * * *"
    assert registered.timezone == "UTC"
    assert registered.max_duration == timedelta(minutes=5)


def test_previews_do_not_touch_the_production_database(monkeypatch, capsys):
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.delenv("VERCEL_TARGET_ENV", raising=False)
    monkeypatch.setenv("JOB_SYNC_DATABASE_URL", URL)
    job_board_sync.refresh_job_boards()
    assert "outside production" in capsys.readouterr().out


def test_a_missing_sync_secret_fails_before_connecting(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.delenv("VERCEL_TARGET_ENV", raising=False)
    monkeypatch.delenv("JOB_SYNC_DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="JOB_SYNC_DATABASE_URL is required"):
        job_board_sync.refresh_job_boards()


def test_only_one_refresh_can_hold_the_database_lease():
    engine = get_engine()
    with job_board_sync._sync_lease(engine) as first:
        assert first
        with job_board_sync._sync_lease(engine) as second:
            assert not second
    with job_board_sync._sync_lease(engine) as after:
        assert after


def test_a_failed_refresh_releases_the_database_lease():
    engine = get_engine()
    with pytest.raises(RuntimeError, match="download failed"):
        with job_board_sync._sync_lease(engine) as acquired:
            assert acquired
            raise RuntimeError("download failed")
    with job_board_sync._sync_lease(engine) as after:
        assert after

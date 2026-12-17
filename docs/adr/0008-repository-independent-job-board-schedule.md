# ADR 0008: Job board scheduling independent of repository activity

## Status

Accepted. Supersedes the scheduler choice in ADR 0007; its restricted database
login and table privileges remain in effect.

## Context

The production sync must continue after 60 days without repository activity.
GitHub Actions automatically disables native scheduled workflows in an inactive
public repository. Vercel now supports private Python schedules on the existing
hosting plan. The production sync normally completes in less than a minute.

## Decision

Declare `job-sync.refresh` as a static private Python schedule in
`backend/vercel.json`, backed by `app.jobs.job_board_sync`. Its cron expression is
`17 */6 * * *` in UTC. The schedule remains active without GitHub activity and
has no public HTTP route. Vercel's scheduler invokes it directly. Preview
schedules start inactive, and the handler also skips non-production Vercel
environments.

Store the existing dedicated `applytogether_job_sync` connection as
`JOB_SYNC_DATABASE_URL` in the backend project's production environment. The job
builds a separate engine with verified TLS and the trusted certifi CA bundle;
the API keeps its own connection settings. The worker validates the exact
production endpoint and restricted role before fetching boards.

One PostgreSQL advisory lock serializes scheduled and manual runs. It is held on
a separate connection outside a transaction while each board commits separately.
An overlapping invocation skips its download, and the lock is released on failure
or connection closure. The role's existing two-connection limit covers the guard
and the sync session. The job reports every board and fails if any board failed.

Remove the native GitHub cron and retain `.github/workflows/job-sync.yml` as an
on-demand fallback using the same worker, secret, and lock. No activity-generating
commits or workflow self-enabling calls are needed.

## Consequences

Repository inactivity no longer controls the production schedule. Vercel applies
the schedule at deployment and exposes run history and a Run now control. The
Hobby plan can add up to 15 minutes of jitter. The handler has a five-minute
execution limit; successful board transactions survive a later failure. Runs
that fail are visible in schedule history and are not automatically retried.

Deployment rollback restores the schedule configuration of the restored release.
Pause automatic refreshes in the backend project's Schedules controls; the manual
GitHub fallback remains available. The sync still does not call AI or modify
applications.

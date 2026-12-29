# ADR 0010: Migrate main releases before production promotion

## Status

Accepted. Adds a CI-only migration login to the production role separation in
the root README. The maintenance login remains on the trusted maintenance machine.

## Context

Vercel promotes main-branch builds independently of GitHub Actions. Two releases
required manual schema updates; deploying their API first caused missing-column
errors. Running a migration workflow without a promotion gate would retain that race.

## Decision

- Every push to `main`, including frontend-only merges, runs
  `.github/workflows/production-migrations.yml`. The same workflow supports manual
  reruns from `main`. It first calls Backend CI, then runs the uniquely named
  **Production database migrations** job. Pull requests and feature branches never
  receive the production secret.
- Require that GitHub check as a Vercel Deployment Check on **both** projects:
  `thej-bs-wewillget` (API) and `thej-bs-wewillget-lss1` (frontend). Keep automatic
  production aliasing enabled. A failed or missing migration check holds promotion;
  Vercel continues serving the previous release.
- Store `PRODUCTION_MIGRATION_DATABASE_URL` only in GitHub's existing **Production**
  environment, whose deployment branch policy allows `main`. Use the direct Neon
  endpoint, `sslmode=verify-full`, and `connect_timeout=15`. Do not add this secret
  to Vercel, the API runtime, repository variables, or frontend configuration.
- The dedicated `applytogether_ci_migrator` login has no superuser, database/role
  creation, replication, inherited owner privileges, or RLS bypass. Its only role
  membership permits explicit `SET ROLE applytogether_migrator`, the existing
  schema owner. Provision it once with `backend/scripts/provision_ci_migrator.sql`.
  This necessarily permits schema changes as that owner; access to the workflow
  and production secret is privileged access.
- `python -m app.commands.migrate_production` validates the exact endpoint/login,
  assumes the schema owner inside one transaction, takes a PostgreSQL advisory
  lock, runs the checked-out release's Alembic graph, and verifies its single head
  before commit. GitHub concurrency also serializes migration jobs without
  cancelling a running migration. Errors fail closed and roll back PostgreSQL DDL.
- Backend CI remains the reusable source for audit, lint, typing, migrations and
  tests. Feature pushes and backend pull requests run it directly; main runs it
  through the production workflow to avoid duplicate main jobs.
- An independent `workflow_run` notifier observes completed **Production migrations**
  runs from this repository's `main`. Unsuccessful runs create one issue per attempt,
  assigned to `wallacej674`, so notification does not depend on who triggered the
  release or on a notification step surviving inside a failed workflow. Account
  participation notifications deliver both GitHub and email alerts. The notifier
  reads only run metadata, checks out trusted default-branch code, and has job-scoped
  issue write permission without production secrets. A manual run sends a labeled
  test alert. GitHub/Actions outages can delay delivery; this is not independent
  external uptime monitoring.
- A separate **Production deployment alerts** workflow listens for Vercel's
  `vercel.deployment.error` and `vercel.deployment.failed` repository dispatch
  events for the two production projects. It uses the same assigned-issue delivery
  as migration alerts, filters the Vercel bot and production environment, and
  deduplicates by project/deployment ID (project/commit for pre-deployment failures).
  Healthy events verify integration delivery without sending alerts. Manual tests
  are labeled and do not deploy. No Vercel token or production secret is required.

## Activation verification

Activated through [PR #126](https://github.com/wallacej674/thej-bsWEWILLGET/pull/126).
The dedicated login is provisioned, and its connection credential is stored in
GitHub's main-restricted **Production** environment. Both Vercel projects list
**Production database migrations** as a required production deployment check.

The [first production workflow run](https://github.com/wallacej674/thej-bsWEWILLGET/actions/runs/52214755828)
passed backend validation and committed its migration transaction after verifying
Alembic head `20261222_0019`. New releases verify their own checked-out migration
head; this recorded revision is an activation reference, not a pinned target.

## Consequences

Existing code must work with the next schema while migration runs. Use additive
changes and a separate later release to remove old fields. Database upgrades are
not automatically downgraded if deployment or application checks fail. Revert code
only when it remains compatible with the upgraded schema.

CI does not receive the `neondb_owner` maintenance credential. Provider operations,
new roles, and privileges requiring that login remain explicit maintenance work;
ordinary schema changes and grants by the schema owner belong in versioned Alembic
migrations rather than untracked post-deploy SQL files.

Keep Neon's restore window available before merging migrations. Review potentially
destructive changes before merging; the main workflow runs them automatically.
Unexpected or newer database revisions fail rather than stamping or downgrading.
To pause releases, disable the production migration workflow while leaving the
Vercel check required. To rotate the CI login, update its password and the GitHub
environment secret together. Never force-promote a build whose migrations failed.

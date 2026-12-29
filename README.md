# ApplyHuddle

## Understand the codebase

Start with the [codebase reading guide](docs/codebase/README.md). It explains
the vocabulary, follows requests through the frontend and backend, and links
to a [file-by-file index](docs/codebase/file-index.md), including tests,
migrations, configuration, and assets. Source-file introductions explain local
responsibilities; the guides explain how those responsibilities fit together.

ApplyHuddle is a shared job-application accountability workspace for Jonathan
and Kareem. Milestone 1, the FastAPI/PostgreSQL foundation, is complete.
Milestone 2 integrates the React/Vite frontend with that API for shared
visibility, owner-only editing, moderated soft deletion, restoration, filtering, and
pagination. Milestone 3 replaces the normal development identity flow with
secure email/password authentication. Google login remains a future enhancement
that can link to the existing `users` records.

## Shared search

- **Jobs → Shared with me / Sent:** recommend public posting details with a reason,
  save/pass privately, and confirm an actual submission before creating an application.
- **Huddle → Résumé reviews:** preview selected résumé text for one teammate or the
  current workspace. Discuss it with comments; the requester can close the review
  to keep a readable history, or delete it and its shared text/comments. Direct reviews
  also support acceptance, completion and acknowledgement.
- **Home:** act on real outstanding shares/reviews and private optional-date actions.
  **Huddle → Weekly check-ins** previews progress, a blocker and the next commitment
  before sharing it with the huddle.
- **Huddle → Chat:** one general conversation for the whole workspace. Members can
  delete their own messages, and owners can delete any message.

Apply migrations through `20261228_0024` before using these features. No new external
service credentials are needed. See [ADR 0012](docs/adr/0012-shared-search-and-private-reviews.md)
for posting identity, privacy, retention and membership revocation, and
[ADR 0013](docs/adr/0013-workspace-review-discussions.md) for workspace discussions, and
[ADR 0014](docs/adr/0014-huddle-chat.md) for chat.

## Production security headers

The API sends HSTS, disables MIME sniffing and framing, and sends
`Cache-Control: no-store` for authenticated and user-data responses.
`frontend/vercel.json` sets the browser policy for the SPA. The production
frontend uses `VITE_API_BASE_URL=/api` so all browser API calls stay on the
same origin. Use those response headers on other static hosts and add an
explicit `connect-src` origin if the browser calls a separately hosted API.

## AI quota

Résumé tailoring reserves one request against per-user and per-workspace UTC
daily quotas and a global UTC monthly ceiling before contacting the provider.
Set `AI_TAILOR_MONTHLY_REQUEST_LIMIT` from the monthly budget and the
configured model's worst-case cost per request. Set it to zero to pause
tailoring. Each request admitted to the tailoring provider counts, including
requests the provider adapter rejects before sending and upstream failures.

## Database row security

Run migrations as the table owner and configure the API to connect as a
separate DML-only role with no `BYPASSRLS`. Migrations grant the required
`applytogether_*` policy/lifecycle functions to the existing `applytogether_app` role.
If you provision that role later or use a different runtime role, use
`app.commands.create_db_roles` to grant the current set of functions. A superuser or table owner
bypasses these policies. Use the privileged connection for seed and migration
commands. The API binds verified user identity to each transaction. Application
owners can export or anonymize their own records through the account endpoints.

## Verification email deployment

Configure the backend `TURNSTILE_SECRET_KEY` and the frontend
`VITE_TURNSTILE_SITE_KEY` for the public signup hostname. Use the same
hostname in `FRONTEND_BASE_URL`. The server checks the signup action and
hostname before creating a registration. Signup and resend share hourly
request budgets by client IP and delivery budgets by recipient domain. Configure
forwarded-address trust at the API server for known ingress proxies only. Session
prefixes and signup limits both use the resulting client address.

Before enabling production signup, check that SPF authorizes the SMTP provider,
DKIM signatures pass, and the sending domain aligns with the From address under
DMARC. Inspect a test delivery's authentication results.

## Authentication

The backend uses AuthX 1.7 for short-lived access JWTs, longer-lived rotating
refresh JWTs, HTTP-only cookies, and CSRF claims. pwdlib 0.3 with Argon2id
hashes local passwords; plaintext passwords are never stored. Server-side
`authentication_sessions` records hold the active-session, expiration,
revocation, and hashed refresh-token identifier state needed for logout,
rotation, and password-change revocation.

New accounts are created through `/signup` and remain in
`pending_registrations` until the email owner follows a one-time verification
link. Only the token digest is stored. Verification creates the user and the
requested workspace with an owner membership. Incoming workspace invitations
are accepted separately through the invitation inbox after signing in.

Verification email is sent by the backend through Google SMTP. Configure
`SMTP_USERNAME`, `SMTP_APP_PASSWORD`, `SMTP_FROM_EMAIL`, and
`FRONTEND_BASE_URL` in `backend/.env`. Use the Google app password generated
for the sending account, not its normal account password. Keep these values
server-side and never expose them through a `VITE_` variable or other frontend
configuration. A missing development email configuration produces a retryable
delivery error while preserving the pending registration.

Set `AUTH_JWT_SECRET_KEY` to a long random value in `backend/.env`; do not add
it to Git or frontend configuration. Assign an initial password only through
the interactive administrative command (the password is never accepted as a
command-line argument):

```powershell
cd backend
python -m app.commands.set_password --email jonathan@example.test
```

The frontend sends credentialed requests and never reads JWTs. Unsafe access
requests use `X-CSRF-Token`; refresh uses `X-Refresh-CSRF-Token`. The
development `X-User-Id` fallback is disabled by default and can only be enabled
in development or test with an explicit backend setting and frontend flag.

## Prerequisites

- Docker Desktop with Docker Compose
- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Node.js 22.22 or newer in the 22.x release line
- npm (the frontend package manager)

## Run the integrated application

For the usual local development flow, use two VS Code terminals from the
repository root so backend and frontend logs stay visible.

Terminal 1:

```powershell
.\dev-backend.ps1
```

Terminal 2:

```powershell
.\dev-frontend.ps1
```

The backend script starts PostgreSQL, runs `uv sync --locked`, applies
migrations, checks that port 8000 is not already occupied, and starts Uvicorn.
The frontend script runs `npm ci`, points Vite at `http://localhost:8000`, and
starts Vite.

Start PostgreSQL from the repository root. The project database uses host port
5434 to avoid colliding with locally installed PostgreSQL services:

```powershell
docker compose up -d db
```

Configure, migrate, and seed the backend:

```powershell
cd backend
Copy-Item .env.example .env
uv sync --locked
uv run alembic upgrade head
uv run python -m app.db.seed --with-sample-applications
uv run uvicorn app.main:app --reload
```

The seed command prints the Jonathan and Kareem UUIDs.

To validate large-workspace behaviour (Milestone 6), seed a workspace with many
members and applications. It prints the new workspace and owner UUIDs:

```powershell
uv run python -m app.db.seed_scale --members 150 --apps-per-member 3
```

To try team numbers and the Applications "Not applied" view with a realistic
crowd, add ten fictional teammates and their applications to the seeded workspace
(development only, safe to rerun). Set `SEED_TEAM_PASSWORD` to give them a shared
password so you can sign in as them; it is never printed:

```powershell
$env:SEED_TEAM_PASSWORD = "<a password you choose>"
uv run python -m app.db.seed_team
```

In a second terminal, configure and start the frontend:

```powershell
cd frontend
Copy-Item .env.example .env.local
```

Set the seeded UUID values in `frontend/.env.local`:

```dotenv
VITE_API_BASE_URL=/api
VITE_JONATHAN_USER_ID=<Jonathan UUID printed by the seed command>
VITE_KAREEM_USER_ID=<Kareem UUID printed by the seed command>
```

Then install locked npm dependencies and run Vite:

```powershell
npm ci
npm run dev
```

Open `http://localhost:5173`. The backend permits that origin through
`CORS_ORIGINS` in `backend/.env`; the example also permits
`http://127.0.0.1:5173`. API documentation is at
`http://127.0.0.1:8000/docs`.

## Development identity

The optional development identity adapter lets the user choose one of the
configured seeded identities, stores that selection in local storage, and
sends its UUID as `X-User-Id` on API requests. Normal authentication uses
email/password sessions instead. The backend resolves
the user and workspace; request bodies never choose application ownership.
`DEV_IDENTITY_HEADER_ENABLED=true` is valid only in development or test, and
the header is honoured only for requests from the same machine.

## Production database

Set the API's `DATABASE_URL` to the restricted `applytogether_app` login. It
can read and write application rows subject to RLS. It cannot run DDL or
change `alembic_version`. In production Neon, `applytogether_migrator` is the
non-login role that owns the application tables and RLS functions. The
`neondb_owner` maintenance login can assume it with `SET ROLE`.

For a new self-managed database, its owner or a superuser can provision the
roles with the helper below. The existing Neon production roles are already
provisioned.

```powershell
$env:DATABASE_ADMIN_URL = "postgresql+psycopg://postgres:...@db-host/applytogether"
$env:MIGRATOR_DB_PASSWORD = "..."
$env:APP_DB_PASSWORD = "..."
uv run python -m app.commands.create_db_roles
```

Use `sslmode=verify-full` on both production connection URLs. Every API
connection sets `statement_timeout` (5 seconds) and
`idle_in_transaction_session_timeout` (10 seconds); tune them with
`DB_STATEMENT_TIMEOUT_MS` and `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`.

### Run Alembic migrations in production

Normal releases migrate automatically on every push/merge to `main`, after
Backend CI passes. The **Production database migrations** GitHub check is required
by both Vercel projects before they promote a production build. A failed migration
keeps the previous release serving traffic. The workflow can also be rerun manually
from `main` through **Actions → Production migrations**.

The workflow uses the dedicated `applytogether_ci_migrator` login, held only in
GitHub's **Production** environment secret `PRODUCTION_MIGRATION_DATABASE_URL`.
Its URL must have this form (with the password URL-encoded):

```text
postgresql+psycopg://applytogether_ci_migrator:<password>@ep-late-waterfall-aj1lqi7p.c-3.us-east-2.aws.neon.tech/neondb?sslmode=verify-full&connect_timeout=15
```

Provision that login once with `backend/scripts/provision_ci_migrator.sql` using
the trusted maintenance connection below and a process-only
`CI_MIGRATOR_PASSWORD`. Keep the Production environment restricted to `main`.
Never place the migration secret in Vercel or the API's runtime environment.
Require **Production database migrations** under **Deployment Checks → GitHub**
on `thej-bs-wewillget` and `thej-bs-wewillget-lss1`; keep automatic production
aliasing enabled. This Vercel setting is required in addition to the workflow.

The command verifies its database identity, holds one transaction/advisory lock
through upgrade and head verification, and rolls back on failure. Run only
backward-compatible migrations while the previous API remains live. New schema
owner grants should be versioned in Alembic; provider/role provisioning remains a
maintenance task. See [ADR 0010](docs/adr/0010-automatic-production-migrations.md).

### Production migration failure alerts

The independent **Production migration alerts** workflow watches completed
**Production migrations** runs on `main`. A failed, timed-out, canceled, or otherwise
unsuccessful release creates an issue assigned to `wallacej674`, including the run
link, release commit, and recovery instructions. This also covers backend validation
failures that prevent migration from starting, regardless of who merged the release.
Successful releases do not send alerts. Each run attempt gets one issue; rerunning
the notifier does not duplicate it. Close the issue after recovery.

GitHub delivers the assignment and mention through the account's notification
preferences. Keep **Settings → Notifications → Participating, @mentions and custom**
set to both **On GitHub** and **Email**, and keep the repository unmuted. The email
destination is the account's **Default notifications email**. Native Actions failure
notifications are an additional signal for runs you trigger, not the sole alert.

To test delivery without failing a production migration or touching the database:

```powershell
gh workflow run production-migration-alerts.yml --ref main
```

The resulting assigned issue starts with **[TEST]**. Check GitHub notifications and
the notification email inbox, then close it. The notifier uses only a job-scoped
GitHub token with issue write permission; it has no production environment, database
credential, or SMTP password. It runs independently so a failed migration workflow
cannot skip an in-workflow notification step. Alert delivery still depends on
GitHub Actions and GitHub's email service being available.

### Manual migration recovery

Run from `backend/` in a fresh shell on a trusted maintenance machine. Check
out the release commit whose migrations you intend to apply and confirm that
Neon can restore to a point before the change. Use the direct Neon endpoint
and the `neondb_owner` maintenance login. Keep the password in a protected
libpq password file with a matching `hostname:5432:database:neondb_owner:password`
entry and set `PGPASSFILE` to its path. Set
`MIGRATION_DATABASE_URL` to a URL of this form, with the actual direct hostname
and database name:

```text
postgresql+psycopg://neondb_owner@<direct-neon-host>/<database>?sslmode=verify-full&sslrootcert=system
```

Use `sslrootcert=system` with a working local CA store, or supply a trusted local
CA bundle path. Keep the maintenance connection and password file on the
maintenance machine. Vercel's production `DATABASE_URL` uses the app login.

The settings loader also requires `ENVIRONMENT`, `DATABASE_URL` and
`AUTH_JWT_SECRET_KEY`. The example supplies process-local values for the
Alembic command. The role check uses the same migration URL as Alembic. Leave
`options` out of that URL so `PGOPTIONS` can set the role when each connection
opens.

```powershell
if (-not $env:MIGRATION_DATABASE_URL) { throw 'Load MIGRATION_DATABASE_URL first.' }
if (-not $env:PGPASSFILE -or -not (Test-Path -LiteralPath $env:PGPASSFILE -PathType Leaf)) {
    throw 'Set PGPASSFILE to the protected maintenance password file.'
}

$env:ENVIRONMENT = 'production'
$env:DATABASE_URL = $env:MIGRATION_DATABASE_URL
$env:AUTH_JWT_SECRET_KEY = [guid]::NewGuid().ToString('N')
$env:PGOPTIONS = '-c role=applytogether_migrator'

try {
    @'
from sqlalchemy import create_engine, text

from app.core.settings import get_settings

with create_engine(str(get_settings().migration_database_url)).connect() as connection:
    login, role = connection.execute(text("SELECT session_user, current_user")).one()
    if (login, role) != ("neondb_owner", "applytogether_migrator"):
        raise SystemExit("Unexpected migration login or effective role")
    print(f"{login} is acting as {role}")
'@ | uv run --locked python -
    if ($LASTEXITCODE) { throw 'Migration role preflight failed.' }

    uv run --locked alembic current
    if ($LASTEXITCODE) { throw 'Could not read the current Alembic revision.' }
    uv run --locked alembic upgrade head
    if ($LASTEXITCODE) { throw 'Migration failed. Check the current revision and error before retrying.' }
    uv run --locked alembic current --check-heads
    if ($LASTEXITCODE) { throw 'The database is missing one or more Alembic heads.' }
} finally {
    Remove-Item Env:PGOPTIONS, Env:PGPASSFILE, Env:MIGRATION_DATABASE_URL, Env:DATABASE_URL, `
        Env:AUTH_JWT_SECRET_KEY, Env:ENVIRONMENT -ErrorAction SilentlyContinue
}
```

After the upgrade, check the [production database health endpoint](https://thej-bs-wewillget.vercel.app/health/db)
and confirm a fresh sign-in can load a workspace. For connection details, see
[Neon direct connections](https://neon.com/docs/connect/connection-pooling#when-to-use-pooled-vs-direct-connections)
and the libpq documentation for [password files](https://www.postgresql.org/docs/current/libpq-pgpass.html)
and [`PGOPTIONS`](https://www.postgresql.org/docs/current/libpq-envars.html).

### Automatic job board refresh

Production job boards refresh through the private Vercel schedule
`job-sync.refresh` every six hours, at 00:17, 06:17, 12:17, and 18:17 UTC. The
schedule continues when the GitHub repository is idle. Vercel may add up to
15 minutes of jitter on Hobby. The handler has no public HTTP route, skips
preview environments, and has a five-minute execution limit. A database advisory
lock prevents overlapping refreshes. Failed boards make the run visibly fail
after successful boards have committed. Board downloads do not call AI. Each run ends
by deleting postings that closed more than 90 days ago.

The backend Vercel project's production environment holds
`JOB_SYNC_DATABASE_URL`. It uses the dedicated `applytogether_job_sync` login on
Neon's direct endpoint, with `sslmode=verify-full` and `connect_timeout=15`. The
worker uses the trusted certifi root certificate bundle. The API retains its own
database settings. The same secret remains in GitHub's `Production` environment
for the manual fallback; neither scheduler uses the API or maintenance login.

To provision that login once, use the trusted maintenance connection described
above. Load a generated random password into the process-only
`JOB_SYNC_DB_PASSWORD` environment variable and run
`backend/scripts/provision_job_sync_role.sql` with `psql`. The script reads the
password from that variable and gives the login only the privileges listed in
[ADR 0007](docs/adr/0007-production-job-board-sync.md) and
[ADR 0009](docs/adr/0009-posting-deadlines-and-retention.md). A login provisioned
before ADR 0009 needs `backend/scripts/grant_job_sync_delete.sql` once, run the same
way. Store the matching
connection URL in the backend Vercel project's production
`JOB_SYNC_DATABASE_URL` and GitHub's `Production` / `JOB_SYNC_DATABASE_URL`, then
clear the local password and connection variables. Rotate the login password and
both stored secrets together when needed. See
[ADR 0008](docs/adr/0008-repository-independent-job-board-schedule.md) for the
scheduler and concurrency decision.

Use the backend project's **Schedules** page to inspect `job-sync.refresh`,
review execution history, run it immediately, or pause automatic refreshes. New
preview schedules start inactive. The manual GitHub fallback uses the same worker
and lock:

```powershell
gh workflow run job-sync.yml --ref main
gh run list --workflow job-sync.yml --limit 5
```

Inspect the per-board report in Vercel's execution history or the manual Actions
run when a refresh fails. Pausing the GitHub workflow only pauses the manual
fallback; pause the Vercel schedule to stop automatic refreshes. The production
schedule has no dependency on GitHub's 60-day inactivity policy.

### Database operations checklist

- **Backups.** Daily encrypted backups plus point-in-time recovery (WAL
  archiving, or the provider's PITR) with at least 7 days' retention.
- **Restore drill.** Restore a backup to a scratch database at least once a
  quarter and run `python -m alembic current` against it.
- **Network.** Only the API's hosts may reach the database port.
- **Retention.** Schedule `python -m app.commands.purge` to run daily from a
  maintenance environment with the migration connection and effective migrator
  role so it can purge across workspaces. It
  deletes expired sessions, stale pending registrations (which hold password
  hashes), and old throttle and rate-limit rows. Soft-deleted applications are
  only erased if `PURGE_DELETED_APPLICATIONS_AFTER_DAYS` is set.

## Production deployment failure alerts

The **Production deployment alerts** workflow listens to Vercel's GitHub
`repository_dispatch` events for build errors and failed production deployments,
including failed deployment checks and domain promotion. It covers both projects:

- `thej-bs-wewillget` — API
- `thej-bs-wewillget-lss1` — frontend

Each failure creates an issue assigned to `wallacej674`, with the project,
deployment link, release commit, and recovery guidance. The existing GitHub and
email participation notification settings deliver these alerts, as described in
[migration failure alerts](#production-migration-failure-alerts). Preview deployments,
successful releases, normal cancellations/skips, and deleted deployments do not
send alerts. Keep Vercel's GitHub integration connected so it can dispatch events.

Alerts deduplicate by Vercel project and deployment ID. For failures before Vercel
creates a deployment ID, they group by project and commit instead. Replaying an
event does not repeat the issue, including after the issue is closed. Runtime outages
after deployment use the [uptime monitor](#production-uptime-alerts). Delivery depends
on Vercel, GitHub Actions, and email.

To test each project's GitHub/email delivery without triggering a deployment:

```powershell
gh workflow run production-deployment-alerts.yml --ref main -f project=thej-bs-wewillget
gh workflow run production-deployment-alerts.yml --ref main -f project=thej-bs-wewillget-lss1
```

Test issues start with **[TEST]**. Verify both GitHub and email delivery, then close
the issues. On a real alert, inspect Vercel's build logs and deployment checks,
correct the cause, and redeploy. Keep both migration promotion gates required.
The notifier runs trusted default-branch code and needs no Vercel token, database
credential, or SMTP password. It never copies provider error text or build logs
into issues. See [Vercel's documented dispatch events](https://vercel.com/docs/git/vercel-for-github#repository-dispatch-events).

## Production uptime alerts

**Production uptime monitor** runs from GitHub about every five minutes, including
when no deployment happens. It also checks immediately after Vercel reports a
successful production deployment or promotion. It runs outside Vercel, without
application credentials, and checks:

- Website: `https://www.applyhuddle.com` must serve the ApplyHuddle HTML shell and
  its current same-origin JavaScript entry asset.
- API liveness and database readiness: `/health` and `/health/db` on
  `https://thej-bs-wewillget.vercel.app` must return HTTP 200 with `{"status":"ok"}`.
- Website-to-API routing: an unauthenticated GET to
  `https://www.applyhuddle.com/api/v1/users/me` must return the expected HTTP 401
  JSON `authentication_required` response. This reads no account data.

Requests verify TLS, refuse redirects, have a 15-second timeout and bounded body
reads, and send no cookies or application secrets. A failing Website or API check
retries after 20 seconds. Two failed attempts create an issue assigned to
`wallacej674`, using the same GitHub/email participation notifications as migration
and deployment alerts. The issue includes the failing component, safe error code,
and monitoring run link. Response bodies and exception details are not published.

An ongoing outage sends no repeated alerts. A healthy check posts one recovery
notice mentioning Jonathan and automatically closes the incident. A later outage
opens a new incident. GitHub issues hold durable incident state; manually closing
an issue does not reset an unresolved outage. Do not edit the hidden monitor-state
comments. Keep the workflow and bot incident history available for deduplication.

Run a real check or test both outage and recovery delivery without taking production
down or touching live incident state:

```powershell
gh workflow run production-uptime.yml --ref main -f mode=check
gh workflow run production-uptime.yml --ref main -f mode=test-alert
```

The test creates clearly labeled **[TEST]** Website and API incidents, sends their
simulated recovery notices, and closes them. Verify GitHub and email delivery.
During planned maintenance, disable **Production uptime monitor** in Actions and
re-enable it afterward, then run a manual real check.

This is best-effort availability monitoring: GitHub can delay or drop scheduled
runs, and public-repository schedules pause after 60 days without repository
activity. Re-enable the workflow in Actions if that happens. There is no guaranteed
five-minute detection time. See [GitHub's schedule limitations](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
GitHub/Actions or email outages can delay notifications. These public probes do not
execute the React app or test authenticated user journeys. See
[ADR 0011](docs/adr/0011-production-uptime-monitoring.md).

## Validation

Frontend, from `frontend/`:

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

Backend, from `backend/`:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run python -m pytest
```

Backend tests require the isolated PostgreSQL service:

```powershell
docker compose up -d db-test
```

See [frontend/README.md](frontend/README.md) for frontend details and
[docs/frontend-backend-integration.md](docs/frontend-backend-integration.md)
for the integration contract and manual smoke checklist.

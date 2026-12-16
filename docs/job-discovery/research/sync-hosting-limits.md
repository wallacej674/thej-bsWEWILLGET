# Where the job-board sync can run: GitHub Actions, Vercel and Neon limits

Research for issue #99 on the Job Discovery map (#97). Sources were read on 15 December 2026.
Some Vercel features below are in beta, and their limits may change.

## The job being placed

The plan's "Backend" step 4 proposes `python -m app.commands.sync_job_sources`, run every 6 hours, following the pattern of `app/commands/purge.py` ([plan.md](../plan.md)). Each run is expected to download 15 to 100 public job boards (a few MB each at most) and upsert a few thousand rows. The plan proposes a GitHub Actions cron workflow with a restricted database URL in a repository secret, "preferred over Vercel Cron because of Vercel's function time limits".

## Short answer

- **GitHub Actions** can run it every 6 hours for free, because this repository is public. A job may run for up to 6 hours. The `schedule` event can be late or dropped under load, and it is switched off after 60 days without repository activity.
- **Vercel Cron Jobs** cannot run every 6 hours on Hobby (once a day only). Pro can. Cron Jobs are now marked legacy.
- **Vercel Schedules** (beta, all plans) can run every 6 hours even on Hobby, with a 15-minute jitter window. This is newer than the plan's assumption.
- **Vercel's time limit** for Python functions is 300 seconds on Hobby and 800 seconds on Pro (1,800 seconds in beta). That is the real constraint on Vercel, not the schedule.
- **The repo does not say** which Vercel or Neon plan the project uses. Both are reported below.
- **A sync role on Neon** should be created with SQL, not in the Neon Console. An upsert needs `SELECT`, `INSERT` and `UPDATE` on the postings tables. If row-level security is on for those tables, the role also needs matching policies.
- **Two repo facts matter wherever it runs.** The API engine passes `statement_timeout` and `idle_in_transaction_session_timeout` as a startup `options` parameter, which Neon's pooled endpoint rejects. And the repo's grant pattern gives `applytogether_app` full write access to each new table, so the API could write postings unless a migration revokes that.

## 1. GitHub Actions scheduled workflows

### How reliably `schedule` fires

From [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows):

- "The `schedule` event can be delayed during periods of high loads of GitHub Actions workflow runs. High load times include the start of every hour."
- "If the load is sufficiently high enough, some queued jobs may be dropped." GitHub advises scheduling at a different time of the hour.
- The shortest interval is once every 5 minutes. Schedules run in UTC unless a `timezone` is given.
- "Scheduled workflows run on the latest commit on the default branch." Here that is `main` (`gh repo view` reports the repository as public, default branch `main`).
- "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." A commit by someone with write access that changes the `cron` line re-enables it.
- "Notifications for scheduled workflows are sent to the user who last modified the cron syntax in the workflow file."

The docs give no numbers for how late a run can be or how often runs are dropped.

Two workflow settings help with this. A `concurrency` group allows "at most one running job or workflow in a concurrency group at any time", so a slow run cannot overlap the next one. `workflow_dispatch` allows a manual run after a missed one ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). The repo's CodeQL workflow already pairs `schedule` with `workflow_dispatch` (`.github/workflows/codeql.yml`).

### Time limits

From [Actions limits](https://docs.github.com/en/actions/reference/limits) and [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax):

- "Each job in a workflow can run for up to 6 hours of execution time" on GitHub-hosted runners.
- `timeout-minutes` defaults to 360. The repo's existing workflows set lower values (10 for Backend CI, 30 for CodeQL).
- GitHub Free allows 20 concurrent jobs on standard hosted runners.
- The standard Linux runner for public repositories has 4 CPUs, 16 GB RAM and 14 GB SSD ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)).

### Cost

"The use of standard GitHub-hosted runners is free: In public repositories" ([Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). If the repository became private, GitHub Free includes $12 of compute a month, and Linux 2-core minutes cost $0.006 after that (same page).

### How secrets reach the job

- A secret reaches a job only when the workflow references it, for example as a step's `env` value (`${{ secrets.NAME }}`) ([Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)).
- Secrets are not passed to workflows triggered from forks (except `GITHUB_TOKEN`), and are not available to Dependabot-triggered workflows (same page). A scheduled run on `main` does get them.
- "Any user with write access to your repository has read access to all secrets configured in your repository" ([Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)).
- Environment secrets are "only available to workflow jobs that reference the environment". An environment can restrict which branches may use it, and can require a reviewer. All of these are available in public repositories on GitHub Free ([Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)). A required reviewer would block an unattended schedule, so a branch restriction to `main` is the relevant control.
- Log redaction of secrets "is not guaranteed" ([Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)).
- Run logs need a signed-in GitHub account and read access ([Using workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)). In a public repository every signed-in user has read access, so the sync's logs are public.

### Network

GitHub-hosted runner IP ranges change weekly, are "not dedicated to GitHub Actions", and GitHub does "not recommend" adding them to an allowlist ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)). This matters only if Neon's IP Allow is turned on (see section 3). The README's operations checklist says "Only the API's hosts may reach the database port" (`README.md`, "Database operations checklist"), but nothing in the repo says whether that is enforced on Neon.

## 2. Vercel

### Which plan this project is on

The repo does not say. `frontend/vercel.json` holds only headers and rewrites, there is no `vercel.json` for the backend, and `docs/security/SECURITY_AUDIT.md` links a team called `jonathan-s-team1` without naming its plan. Both Hobby and Pro are covered below. The plan can be checked in the Vercel dashboard. Nothing in Vercel was changed or queried for this research.

### Cron Jobs (legacy)

From [Cron Jobs](https://vercel.com/docs/cron-jobs), [Usage and pricing](https://vercel.com/docs/cron-jobs/usage-and-pricing) and [Managing Cron Jobs](https://vercel.com/docs/cron-jobs/manage-cron-jobs):

- "Cron Jobs are a legacy feature and will be migrated to Schedules in the future."
- Hobby: once per day, and a job may fire anywhere within the hour (±59 minutes). "Cron expressions that would run more frequently will fail during deployment." So `0 */6 * * *` cannot deploy on Hobby.
- Pro and Enterprise: once per minute at most, run within the scheduled minute. 100 cron jobs per project on every plan.
- Vercel sends an HTTP GET to the production deployment, with `CRON_SECRET` in the `Authorization` header if that variable is set. Cron Jobs run only on production.
- "Vercel will not retry an invocation if a cron job fails." Delivery is "best effort", and the same run can occasionally arrive twice.
- "The duration limits for Cron jobs are identical to those of Vercel Functions."

### Schedules (beta)

Schedules replace Cron Jobs and are "available in Beta on all plans" ([Schedules](https://vercel.com/docs/schedules)). From [Schedules limits](https://vercel.com/docs/schedules/limits), [Concepts](https://vercel.com/docs/schedules/concepts) and [Handling scheduled runs](https://vercel.com/docs/schedules/handle-runs):

- Hobby's jitter window is always 15 minutes, so the most frequent Hobby schedule is every 15 minutes. Every 6 hours is allowed. Pro and Enterprise can run every minute.
- Hobby can run schedules up to 5,000 times per billing period. Over that limit, Vercel skips scheduled runs until the next period. Four runs a day is about 124 a month.
- A schedule can target a public path (like a Cron Job, protected by `CRON_SECRET`), a private function with no public URL, a queue topic, a Python module of `@schedule` handlers, or a container command built from a Dockerfile.
- Only queue targets retry. Function, path, Python module and command runs that fail or time out are not retried.
- "Runs are independent. A slow run doesn't delay the next one, so two runs of the same schedule can overlap."
- A late run is still delivered until its occurrence expires (jitter window plus the shortest interval). Duplicates are possible, and each run carries an execution ID that stays the same across deliveries.
- "Schedules are in beta, and these limits may change before general availability."

The Python `@schedule` decorator takes a `max_duration` that "Defaults to the platform default" ([Python SDK](https://vercel.com/docs/schedules/sdk/python)). The docs do not say whether Python module or command targets can run longer than the function limits below. The limits page says function and path targets "create Vercel Functions invocations".

### Function time limit for Python

From [Functions limits](https://vercel.com/docs/functions/limitations) and [Configuring maximum duration](https://vercel.com/docs/functions/configuring-functions/duration), with fluid compute (on by default for projects created since 23 April 2025, per [Fluid compute](https://vercel.com/docs/fluid-compute)):

| Plan | Default | Maximum | Extended maximum |
| --- | --- | --- | --- |
| Hobby | 300 s | 300 s | none |
| Pro | 300 s | 800 s | 1,800 s (beta, Python 3.12 to 3.15 listed) |
| Enterprise | 300 s | 800 s | 1,800 s (beta) |

- A function that runs past its limit is terminated and returns a 504 `FUNCTION_INVOCATION_TIMEOUT`.
- For a Python framework app, `maxDuration` goes in `vercel.json` under `functions`, keyed on the app's entrypoint file.
- Memory is 2 GB on Hobby and up to 4 GB on Pro. Python bundles may be 500 MB uncompressed.
- The docs no longer list limits for projects without fluid compute. The repo does not say whether fluid compute is on.
- For work with no time limit, Vercel points to [Workflows](https://vercel.com/docs/workflows), which supports Python "in beta" through the `vercel-workflow` package.

The plan has no measured run time yet. As a rough guide, if the sync allows one request per second per host (an assumption made here, not a number from the plan), 100 boards on Greenhouse's single API host need at least 100 seconds just to fetch. That fits under 300 seconds, but without much room for slow responses, retries or writes.

### Usage allowances, and a risk on Hobby

Hobby includes 4 hours of Active CPU, 360 GB-hours of provisioned memory and 1 million invocations a month. Active CPU is not billed while code waits on I/O, but memory is. When a Hobby team goes over, "all new and existing deployments will be paused", and a paused Hobby team "doesn't resume on its own" ([Fluid compute pricing](https://vercel.com/docs/functions/usage-and-pricing)). A sync on Vercel Hobby shares that allowance with the production API, so a heavy sync could take the whole app down. Pro bills usage on demand instead.

## 3. Neon

### A role that can write only the postings tables

**Create it with SQL, not in the Console.** Roles made in the Neon Console, API or CLI (unless `--access` is passed) are granted membership in `neon_superuser`. Neon calls these "administrator roles", with `CREATEROLE`, `CREATEDB` and, in projects created after 15 August 2023, `BYPASSRLS`. Roles created with SQL "are only granted the basic public schema privileges" ([Manage roles](https://neon.com/docs/manage/roles), [Database access](https://neon.com/docs/manage/database-access)). A password set in SQL needs at least 60 bits of entropy (about 12 mixed characters), sent as plain text ([Manage roles](https://neon.com/docs/manage/roles)). The repo's existing roles follow the SQL route: `applytogether_app` has no `BYPASSRLS` and is not a member of the migrator (`docs/security/SECURITY_AUDIT.md`, SEC-12 production verification).

**Grants an upsert needs.** `INSERT ... ON CONFLICT DO UPDATE` needs `INSERT` and `UPDATE`, plus `SELECT` on every column it reads, including the conflict target ([PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html)). The repo's existing models generate UUIDs in Python (`default=uuid4`), so if the new tables do the same, no sequence grants are needed. Closing a posting by setting `closed_at` is an `UPDATE`, so the sync role needs no `DELETE` while purge remains a separate job.

**The API role gets write access to new tables by default.** `create_db_roles.py` runs `ALTER DEFAULT PRIVILEGES FOR ROLE <migrator> ... GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO <app role>`. Migration `20261211_0015` also grants these explicitly on its new table, "so an existing runtime role can use the table immediately". If the postings migrations follow either pattern, `job_postings` and `job_sources` will be writable by `applytogether_app`. Making only the sync role able to write postings takes an explicit `REVOKE` in the migration.

**How row-level security interacts with such a role.** From [Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and [CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html):

- RLS works "in addition to" the grant system. A role without the grant gets "permission denied", whatever the policies say.
- With RLS on and no policy, "a default-deny policy is used". Table owners, superusers and `BYPASSRLS` roles skip RLS. The tables here are owned by `applytogether_migrator` (README, "Production database").
- A policy without a `TO` clause applies to `PUBLIC`, meaning every role. Policies can be limited with `TO role_name`.
- An `INSERT ... ON CONFLICT DO UPDATE` is checked against the table's `SELECT`, `INSERT` and `UPDATE` policies. A row that fails raises an error rather than being skipped.

So if postings are global data without RLS (ticket 5 decides), grants alone limit the sync role. If RLS is turned on for them, the sync role needs its own `SELECT`, `INSERT` and `UPDATE` policies, or its upserts fail.

**The sync role could not read saved applications.** The existing policies on `job_applications` have no `TO` clause and depend on `app.user_id` through `applytogether_workspace_role()`. `EXECUTE` on that function is revoked from `PUBLIC` and granted only to `applytogether_app` (`alembic/versions/20261113_sec13_workspace_rls.py`). A sync role connecting without a user identity would see no applications, even with a `SELECT` grant. Growing the company list "from posting URLs already saved in applications" (plan step 5) therefore needs a different path. Options include a narrow `SECURITY DEFINER` function that returns only provider and board pairs, or recording the board when the API saves an application.

A sketch of the SQL, if postings have no RLS (names are placeholders, nothing here is decided):

```sql
-- Run as an owner-level login, not from the Neon Console role form.
CREATE ROLE applytogether_sync LOGIN PASSWORD '<generated, 60+ bits>';
GRANT CONNECT ON DATABASE <database> TO applytogether_sync;
GRANT USAGE ON SCHEMA public TO applytogether_sync;
GRANT SELECT, INSERT, UPDATE ON public.job_postings, public.job_sources TO applytogether_sync;
-- Keep the API read-only on postings if that is the decision:
REVOKE INSERT, UPDATE, DELETE ON public.job_postings, public.job_sources FROM applytogether_app;
```

### Connecting from outside Vercel

- **Pooled or direct.** Neon's pooled endpoint is PgBouncer in transaction mode, with `max_client_conn=10000` and a pool of 90% of `max_connections` (112 at 0.25 CU, 450 at 1 CU). It does not support session `SET`/`RESET`, session advisory locks, `LISTEN`, SQL-level `PREPARE` and a few others. Neon recommends direct connections for work that needs "a single, continuous session" ([Connection pooling](https://neon.com/docs/connect/connection-pooling)).
- **The repo's engine needs the direct endpoint.** `backend/app/db/session.py` passes `-c statement_timeout=... -c idle_in_transaction_session_timeout=...` as the `options` startup parameter. Neon's pooler accepts only `client_encoding`, `datestyle`, `timezone`, `standard_conforming_strings` and `application_name` at startup. Anything else fails with "unsupported startup parameter"; the fix is to remove it or use the unpooled string ([Connection errors](https://neon.com/docs/connect/connection-errors)). A sync that reuses `get_engine()` must use the direct host. A pooled alternative is `ALTER ROLE ... SET statement_timeout`, which applies "at login time" ([ALTER ROLE](https://www.postgresql.org/docs/current/sql-alterrole.html)).
- **One short job uses one connection.** That is far below any of these limits. Note that the API engine allows `pool_size` 5 plus `max_overflow` 10 per process (`backend/app/core/settings.py`).
- **The API's timeouts would apply if the sync shares its engine.** Each statement gets 5 seconds and an idle open transaction 10 seconds (README, "Production database"). A sync that keeps a transaction open while it downloads a board would be cut off. Writes need to be batched so each statement finishes in time.
- **Distance adds latency.** Neon lists "the physical distance between your application and database" as a latency factor ([Connection latency](https://neon.com/docs/connect/connection-latency)). Row-by-row upserts from a runner in another region would be slow, which is another reason to batch.
- **TLS.** The README requires `sslmode=verify-full` on production URLs and documents `sslrootcert=system` (README, "Production database").
- **IP Allow** exists only on Neon's Scale plan ([Plans](https://neon.com/docs/introduction/plans)). If it is ever turned on, GitHub-hosted runners cannot be reliably allowlisted (section 1).

### Scale to zero

- A compute "scales to zero after an inactive period of 5 minutes". On the Free plan this "is fixed"; paid plans can turn it off ([Scale to zero](https://neon.com/docs/introduction/scale-to-zero)). Scale makes it configurable from 1 minute to 1 week ([Plans](https://neon.com/docs/introduction/plans)).
- Waking takes "a few hundred milliseconds" ([Scale to zero](https://neon.com/docs/introduction/scale-to-zero)), though another page says "typically happens within a few seconds" ([Connection errors](https://neon.com/docs/connect/connection-errors)). Neon's examples use a 10-second connect timeout and retries with backoff ([Connection latency](https://neon.com/docs/connect/connection-latency)). A sync every 6 hours will usually find the compute asleep unless the app is in use, so its first connection needs that timeout and a retry.
- The Neon docs do not say what counts as activity.
- **Compute cost.** The Free plan includes 100 CU-hours per project per month, at up to 2 CU ([Plans](https://neon.com/docs/introduction/plans)). As a rough estimate (not from Neon): a 3-minute run plus the 5-minute idle tail at 0.25 CU, four times a day, is about 4 CU-hours a month. That is less where the app already keeps the compute awake, and more if autoscaling grows the compute during writes. Launch bills $0.106 per CU-hour.

## 4. Repo facts that apply wherever the sync runs

- `get_settings()` needs `ENVIRONMENT`, `DATABASE_URL` and `AUTH_JWT_SECRET_KEY`, which have no defaults (`backend/app/core/settings.py`). The stricter production checks (`validate_configuration`) run only when the API starts (`backend/app/main.py`), so a command does not need SMTP or host settings.
- `purge.py` connects with `MIGRATION_DATABASE_URL` when set. That is the table owner, which bypasses RLS. The README says to run purge "from a maintenance environment". Reusing that pattern for the sync would put an owner-level credential wherever the sync runs.
- Production migrations are applied by hand from a maintenance machine (README, "Run Alembic migrations in production"). A scheduled sync, like the API, runs whatever is on `main`, so it will fail between merging a schema change and applying its migration.

## What this means for the decision

| | GitHub Actions | Vercel Cron Jobs | Vercel Schedules (beta) |
| --- | --- | --- | --- |
| Every 6 hours allowed | Yes | Pro only (Hobby: daily) | Yes, on all plans |
| Timing | Can be late, or dropped under load | Pro: within the minute | Within the jitter window (15 min on Hobby) |
| Time limit per run | 6 hours | 300 s Hobby, 800 s Pro | Same as functions (not stated for Python module or command targets) |
| Retries | None (manual `workflow_dispatch`) | None | None, except queue targets |
| Extra cost | None for a public repo | Shares the function allowance; on Hobby, going over pauses the app | Same as Cron Jobs |
| Database secret lives in | GitHub secret, readable by anyone with write access | Vercel env var, next to the API's | Same as Cron Jobs |
| Who can read run logs | Any signed-in GitHub user | Only the Vercel project dashboard | Only the Vercel project dashboard |
| Main failure modes | 60-day inactivity disable; runner IPs can't be allowlisted | Timeout on a slow run; Hobby can't schedule it | Beta limits may change; timeout on a slow run |

How the options compare for this job:

- **Time is the main difference.** GitHub Actions has room to spare. Vercel Hobby's 300 seconds is enough only if fetching stays fast. On Vercel, the sync would need to be split into batches or be shown to finish well inside the limit.
- **The plan's reason for GitHub Actions is still about time, not scheduling.** Vercel Schedules now allows a 6-hour cadence on Hobby, so "Vercel can't schedule it" is no longer true. Schedules is in beta, though.
- **Every option needs idempotent runs.** None of them retries a failed run (apart from Vercel queue targets), and all can deliver a run late, twice or not at all. The plan's rules already cover this: upserts are safe to repeat, and postings are closed only after a complete snapshot.
- **The database role question is the same for every option.** It needs a new SQL-created role, a decision on RLS for postings (ticket 5), a `REVOKE` if the API should not write postings, the direct Neon endpoint (or role-level timeouts), and a different route for reading boards from saved applications.
- **Facts still unknown:** the Vercel plan, whether fluid compute is on, the Neon plan and whether IP Allow is on, and a measured sync run time. The grilling half of ticket 6 should settle these.

## Sources

GitHub
- [Events that trigger workflows: schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [Actions limits](https://docs.github.com/en/actions/reference/limits)
- [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- [Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
- [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)
- [Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
- [Using workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)
- [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

Vercel
- [Cron Jobs](https://vercel.com/docs/cron-jobs), [Usage and pricing](https://vercel.com/docs/cron-jobs/usage-and-pricing), [Managing Cron Jobs](https://vercel.com/docs/cron-jobs/manage-cron-jobs)
- [Schedules](https://vercel.com/docs/schedules), [Limits](https://vercel.com/docs/schedules/limits), [Concepts](https://vercel.com/docs/schedules/concepts), [Handling runs](https://vercel.com/docs/schedules/handle-runs), [Python SDK](https://vercel.com/docs/schedules/sdk/python)
- [Functions limits](https://vercel.com/docs/functions/limitations), [Configuring maximum duration](https://vercel.com/docs/functions/configuring-functions/duration), [Fluid compute](https://vercel.com/docs/fluid-compute), [Fluid compute pricing](https://vercel.com/docs/functions/usage-and-pricing)
- [Workflows](https://vercel.com/docs/workflows)

Neon and PostgreSQL
- [Manage roles](https://neon.com/docs/manage/roles), [Database access](https://neon.com/docs/manage/database-access)
- [Connection pooling](https://neon.com/docs/connect/connection-pooling), [Connection errors](https://neon.com/docs/connect/connection-errors), [Connection latency](https://neon.com/docs/connect/connection-latency)
- [Scale to zero](https://neon.com/docs/introduction/scale-to-zero), [Plans](https://neon.com/docs/introduction/plans)
- [Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html), [INSERT](https://www.postgresql.org/docs/current/sql-insert.html), [ALTER ROLE](https://www.postgresql.org/docs/current/sql-alterrole.html)

This repository
- `docs/job-discovery/plan.md` (Backend step 4 and step 5)
- `README.md` ("Database row security", "Production database", "Database operations checklist")
- `backend/app/commands/purge.py`, `backend/app/commands/create_db_roles.py`
- `backend/app/db/session.py`, `backend/app/core/settings.py`, `backend/app/main.py`
- `backend/alembic/versions/20261113_sec13_workspace_rls.py`, `backend/alembic/versions/20261211_0015_to_apply_queue.py`
- `docs/security/SECURITY_AUDIT.md` (SEC-12)
- `.github/workflows/backend-ci.yml`, `.github/workflows/codeql.yml`, `frontend/vercel.json`

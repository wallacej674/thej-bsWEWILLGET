# ApplyHuddle backend

This Python service implements authentication, shared workspaces, application
tracking, accountability summaries, private resume profiles, and personal AI
resume analysis over PostgreSQL.

For a human reading the implementation, start with the
[backend walkthrough](../docs/codebase/backend.md), then use the
[complete file index](../docs/codebase/file-index.md#backend-application).
[Tests and migrations](../docs/codebase/tests-and-migrations.md) explain the
behavioral examples and database history.

## Start locally

From the repository root, `./dev-backend.ps1` starts the development database,
installs locked dependencies, applies migrations, and launches Uvicorn. The
[root README](../README.md) has the complete environment and startup instructions.
Use `backend/.env.example` as the configuration template; real `.env` values
remain local. Python 3.12 and uv are required by this project.

## Navigate the code

| Path | Read it to understand |
| --- | --- |
| `app/main.py` | App construction, startup validation, middleware, and route installation |
| `app/api/routes/` | HTTP contracts, cookie transport, and request dependencies |
| `app/api/dependencies/` | Current identity, workspace access, shared session and adapter injection |
| `app/services/` | Business rules, permission checks, workflow coordination, and commits |
| `app/repositories/` | Scoped SQLAlchemy queries and aggregates |
| `app/schemas/` | Accepted request fields and public response shapes |
| `app/models/` | Tables, constraints, relationships, and indexes |
| `app/core/` | Settings, authentication setup, errors, clocks, and security helpers |
| `app/db/` | Engine/session lifecycle, RLS context, and explicit development seeds |
| `app/commands/` | Explicit administrative/retention commands |
| `alembic/` | Versioned schema migration graph |
| `tests/` | Behavioral examples, with isolated database sessions in `conftest.py` |

Routes and dependencies establish identity/membership; services enforce the
specific action's rules. Models are database tables; schemas are API contracts.
A workspace owner and the author of an application are different roles.

## Validate changes

From `backend/`:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run python -m pytest
```

Tests require the isolated PostgreSQL service (`docker compose up -d db-test`
from the repository root). The default test connection uses local port 5433;
development uses 5434. Tests apply Alembic migrations and isolate most test data
with an outer rollback transaction; some role/concurrency tests create their own
connections. Read the fixture and the relevant test before running against a
custom database URL.

Seed, migration, role-provisioning, and purge commands intentionally change data
or schema. Their entry modules and the root operational instructions explain
their scope; none is implicit application startup behavior.

## Production releases

Every merge to `main` runs the **Production migrations** workflow. Backend CI
must pass before its **Production database migrations** job upgrades and verifies
the release's Alembic head. Both Vercel projects require that check before
promoting a production build. Failed migrations leave the previous release serving.

The dedicated migration credential lives only in GitHub's **Production**
environment, restricted to `main`. The API does not run migrations at startup.
Use backward-compatible schema changes because the previous release continues
serving during the upgrade.

To retry after correcting a failure, rerun the failed workflow in GitHub Actions,
or start a fresh run from the current `main`:

```powershell
gh workflow run production-migrations.yml --ref main
gh run list --workflow production-migrations.yml
gh run view <run-id> --log-failed
```

See the [production database runbook](../README.md#production-database) and
[ADR 0010](../docs/adr/0010-automatic-production-migrations.md) for provisioning,
credential rotation, recovery, and promotion requirements.

API and frontend production deployment failures also send GitHub/email alerts
through issues assigned to Jonathan. The [deployment alert runbook](../README.md#production-deployment-failure-alerts)
explains recovery and safe delivery tests for either project.

The [uptime monitor](../README.md#production-uptime-alerts) also checks the public
website, API, database, and frontend API routing about every five minutes. It sends
outage and recovery notices through the same GitHub/email delivery.

## Job-posting LLM autofill

Set `OPENAI_API_KEY` in the local backend `.env`. `JOB_POSTING_EXTRACTION_MODE=llm`
is the default; `legacy` explicitly selects the previous extractor for rollback.
LLM mode never silently falls back when credentials, quota, or the provider fail.
The existing URL-only endpoint, authentication, rate limits, protected fetcher,
DNS pinning, redirect checks, fetch deadline, and body limits remain in place.
The model receives prepared public posting content, with no browsing tools,
authentication cookies, or resumes. Requests use `store=False` and no retries.

Before fetching, autofill uses the same normalized-URL duplicate check as application
creation, scoped to the signed-in user and current workspace. Existing active records
return `duplicate_application`; soft-deleted records return `deleted_application_exists`
and must be restored. These checks run even when extraction results are cached and
reject the request before reserving AI quota or calling the model. Save-time validation
and database uniqueness remain in place for changes made after the autofill check.

`OPENAI_JOB_POSTING_MODEL` defaults to `gpt-5.4`, selected after broader real-posting
checks showed omissions and evidence-reference errors with the smaller model.
It has higher per-call cost and latency than the earlier mini default; the model
remains configurable and is never escalated or retried automatically. The example environment
documents independent input/output limits, a 45-second model deadline, per-process
concurrency, bounded workspace-scoped caching, and user/workspace/global quotas.
The input limit conservatively counts UTF-8 bytes, so it may reject a document
before its actual model-token count would reach the configured limit. No database
migration is needed; autofill quotas use separate existing quota-bucket scopes.

Jobs postings are read with `OPENAI_POSTING_READING_MODEL` (default `gpt-5.4-mini`),
not the autofill model. Board postings arrive as clean text, and on a sample posting
mini found the same skills, qualifications and responsibilities as `gpt-5.4` in half
the time at about a third of the cost (about 0.9¢ against 2.9¢ a reading). Its weak
spot, a pay range with no stated period, is covered by rules: `job_boards/salary.py`
reads the stated range first, without AI, and the model's salary is used only when the
rules find no period. Each posting is read once for everyone and saved, so the cost
scales with the number of distinct postings opened, not with members or visits.

The processing path is `job_posting_document.py` →
`job_posting_extraction_provider.py` → `job_posting_extraction_validation.py`.
The schema is in `app/schemas/job_posting_extraction.py`; the existing autofill
response adds optional `posting_details`. Evidence is checked against document
sections; monetary values are checked against quoted numbers. These checks do
not establish perfect semantic accuracy, so the form retains a review step.

Partial salary amounts can populate the draft even if a period or currency is
missing. Confirm them before saving: existing save-time and database constraints
still require a salary period. Multiple base bands require the user to select a
band. Structured qualifications are review-only in this first version; their
wording remains in the saved job description. No application is created by autofill.

Offline tests mock the provider and do not spend API credits. To explicitly run
two live public-posting/model checks (Scale AI and Affirm), from `backend/`:

```powershell
uv run python -m scripts.check_job_posting_llm --output ../docs/autofill-llm-live-checks-2026-11-29.json
```

This command makes paid model calls, saves a comparison report, and records only
public posting sections and model results under ignored `.pytest_cache/llm_live/`
for diagnosis. It does not write applications, print credentials, or run in CI.

The broader LinkedIn, Indeed, and Workday check uses reviewed field expectations:

```powershell
uv run python -m scripts.check_job_posting_sources_llm --output ../docs/autofill-llm-source-checks-2026-11-29.json
```

Use `--case NAME` to limit the check. `--replay` validates captured model output
without network access or API charges. `--cached-fetch` makes a new paid model
call using a payload already obtained by the protected fetcher; its report clearly
labels that method and retains any subsequent fetch failure. It is a diagnostic
option only, not an application fallback for blocked or throttled websites.
These checks keep public payloads and results in ignored
`.pytest_cache/llm_source_checks/`. Blocked pages are reported separately and do
not reach the model. Dollar signs without a verified currency code remain for
manual confirmation. Compensation-only regions are kept out of workplace fields.

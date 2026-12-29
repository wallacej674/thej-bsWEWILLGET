# Run and maintain the repository

The shared-search release requires `alembic upgrade head` through
`20261228_0024`. Migrations add board identity indexes, durable shares/recipient
grants/private choices, reviews/actions/check-ins, row policies and narrow lifecycle
functions. Migration 0023 adds explicit review audiences, fixed member grants and
comment discussions while retaining existing private reviews as teammate-only.
Migration 0024 adds the workspace chat.
Existing applications and historical duplicate records are preserved.
Run migrations as the schema owner/migrator. `app.commands.create_db_roles` covers
both roles provisioned before migration and roles provisioned afterward, including
the new function grants. The internal review snapshot trigger transfers to the
migrator without a runtime EXECUTE grant. No additional external service or notification
credentials are required. See [ADR 0012](../adr/0012-shared-search-and-private-reviews.md)
[ADR 0013](../adr/0013-workspace-review-discussions.md) and
[ADR 0014](../adr/0014-huddle-chat.md).

Downgrading 0024 permanently deletes the chat. Downgrading 0023 removes workspace discussions/comments and converts closed direct
reviews to cancelled records. Back up data before a rollback; ordinary updates use
`upgrade head` and preserve existing private reviews.

The root README is the operational source for full startup and production
database procedures. This guide explains the files that make those procedures
work. Every script/config/document is also listed in the
[file index](file-index.md#configuration-operations-and-existing-documentation).

## Local development

| File | What it controls |
| --- | --- |
| `compose.yaml` | Separate PostgreSQL development/test services, loopback ports, health checks, persistent volumes, and a pinned image digest |
| `dev-backend.ps1` | Database startup, backend port check, locked uv install, migrations, and visible Uvicorn logs |
| `dev-frontend.ps1` | Locked npm install and Vite startup with a local backend target/base configuration |
| `dev.ps1` | Compatibility entry point that prints the supported two-terminal workflow; it does not start servers |
| `stop-dev.ps1` | Stop processes listening on local development ports 8000/5173 and recheck those ports; it identifies listeners by port, not by project ownership |
| `backend/.env.example` | Backend configuration names and development-safe examples; copy to local `.env` |
| `frontend/.env.example` | Public browser-build configuration examples; copy to local `.env.local` |

Development PostgreSQL is exposed on `127.0.0.1:5434`; the isolated test service
uses `127.0.0.1:5433`. Both map to PostgreSQL's port 5432 inside their containers.
They use different database names, credentials, and volumes. A backend test URL
must point at an intentionally disposable test database.

Running a seed is explicit. `app/db/seed.py` creates the normal demonstration
workspace/users; `seed_scale.py` creates synthetic larger workspaces. Neither is
part of importing the app or normal server startup.

## Environment boundaries

Backend `core/settings.py` is the canonical typed configuration definition.
It loads server settings and validates production requirements during app
startup. Real `.env` files are ignored by Git. A browser variable prefixed
`VITE_` is compiled into public client code and is not a secret store.

The browser normally uses `VITE_API_BASE_URL=/api`. Its API client expands that to
`/api/v1`; Vite proxies `/api` to the local API in development. The static host
rewrites `/api` to the configured deployed backend in production. Review the
checked-in `frontend/vercel.json` destination for the actual deployment.

SMTP passwords, JWT signing material, database credentials, Turnstile secret,
and provider API keys belong on the backend. The Turnstile site key is public.
The frontend needs matching cookie/CSRF configuration, not JWT access.

Changing an environment example does not update a running process or deployed
configuration. Backend settings and providers may be cached in-process; restart
after changing settings. Vite build-time values require a new frontend build.

## Dependency and compiler files

| File | How it is used |
| --- | --- |
| `backend/pyproject.toml` | Python version/dependencies, development tools, pytest discovery, Ruff and strict MyPy configuration |
| `backend/uv.lock` | Generated resolution used by `uv sync --locked`; change through uv when intentionally updating dependencies |
| `frontend/package.json` | npm scripts, declared dependencies, runtime version requirement, and targeted dependency overrides |
| `frontend/package-lock.json` | Generated exact dependency tree used by `npm ci`; regenerate with npm rather than hand-editing transitive entries |
| `frontend/tsconfig.json` | TypeScript compiler/module/JSX and source inclusion rules |
| `frontend/eslint.config.js` | JavaScript/TypeScript/React hook lint rules and generated-output exclusions |
| `frontend/vite.config.ts` | React/Tailwind plugins, aliases, imported asset handling, development API proxy, font asset output, and Vitest setup |
| `frontend/postcss.config.mjs` | CSS post-processing plugin configuration |
| `frontend/src/vite-env.d.ts` | Compile-time declarations for public environment values and Vite types |

The typecheck script invokes the `typescript-compiler` package alias rather than
assuming the default `typescript` binary. Read package scripts before replacing
them with a command from another project.

### Files whose format does not support inline comments

`frontend/package.json` and `frontend/vercel.json` must remain strict JSON.
Their annotations live here and in the file index rather than in invented
configuration fields. In `package.json`, `scripts` defines the local/CI entry
points, `engines` declares the Node requirement, `dependencies` and
`devDependencies` identify the two dependency groups, and `overrides` constrains
a selected transitive dependency. The committed lockfile records the actual
resolved tree.

In `vercel.json`, `headers` supplies the browser security policy and `rewrites`
first forwards API requests, then falls back to `index.html` for browser routes.
Ordering matters: the SPA fallback must not turn API requests into HTML.
`tsconfig.json` supports JSON-with-comments through TypeScript and contains
inline explanations of its compiler boundaries.

Generated lockfiles, binary images, raw posting fixtures, and recorded JSON
reports retain their original artifact formats. The file index explains their
purpose; fixture notes explain how samples are consumed without changing the
source text under test.

## Checks and automation

Backend checks run Ruff lint/format, MyPy, Alembic migration, and pytest against
PostgreSQL. Frontend checks run dependency audit, ESLint, typechecking, Vitest,
Node audit-policy tests, and the production bundle build.

| Workflow | Purpose |
| --- | --- |
| `.github/workflows/backend-ci.yml` | Reusable backend validation: install locked dependencies, audit, check code, migrate the test database, and run backend tests; also runs directly on feature pushes and backend pull requests |
| `.github/workflows/production-migrations.yml` | Run backend validation on every main commit, then migrate production using the protected Production environment; its unique migration check gates both Vercel projects |
| `.github/workflows/production-migration-alerts.yml` | Independently watch completed production migration runs and create failure issues assigned to Jonathan for GitHub/email delivery; manual runs send labeled test alerts |
| `.github/workflows/production-deployment-alerts.yml` | Watch Vercel production error/failed events for both projects and use the same GitHub/email delivery; successful and preview deployments never alert |
| `.github/workflows/production-uptime.yml` | Probe the production website, entry script, API routing, and database about every five minutes and after production deployments; send one outage issue and one recovery notice per incident |
| `.github/workflows/frontend-ci.yml` | Install locked npm dependencies, audit them, and run lint/type/test/build checks |
| `.github/workflows/supply-chain.yml` | Scan full Git history for secrets and review dependency changes in pull requests |
| `.github/workflows/codeql.yml` | Analyze Python and JavaScript/TypeScript security patterns, including on its configured weekly schedule |
| `.github/workflows/job-sync.yml` | Manually refresh production job boards using the restricted sync login and the same worker as Vercel |
| `backend/vercel.json` | Declare the private Vercel Python service that refreshes production job boards every six hours without relying on repository activity |
| `.github/dependabot.yml` | Request weekly dependency/image/Actions updates with configured grouping |
| `.pre-commit-config.yaml` | Optional local Ruff lint/fix and formatting hooks for backend files |
| `.gitleaksignore` | Exact accepted finding fingerprints; not a general exemption for new secrets |
| `.gitignore` | Keep local credentials, dependencies, caches, generated output, and editor files out of version control |

Migration alert selection and duplicate prevention are tested with Node's built-in
test runner in `.github/scripts/production-migration-alert.test.cjs`. The workflow
runs these tests before notification and on relevant pull requests. See the root
README's production migration failure alert runbook for delivery settings and tests.

Deployment alerts use `.github/scripts/production-deployment-alert.cjs` and its
Node tests. Both notifiers share `assigned-alert.cjs` for assignment and duplicate
prevention. Their workflows execute trusted default-branch code for provider events,
without production credentials. The deployment workflow also records minimal routing
metadata on healthy Vercel events so integration delivery can be checked safely.
The root deployment failure alert runbook covers both project-specific test runs.

Uptime probes and incident transitions live in `.github/scripts/production-uptime-*.cjs`,
with mocked HTTP/GitHub behavioral tests in `production-uptime.test.cjs`. Incident
state persists in bot-authored issues rather than a production database or runner
cache. The test delivery mode has an isolated namespace and simulates recovery.
See the root uptime runbook and ADR 0011 for maintenance, GitHub schedule delays,
60-day inactivity suspension, and the limits of unauthenticated public probes.

The frontend audit runner parses npm's report and applies the explicit policy in
`frontend/scripts/audit-policy.mjs`. Its check file tests that exceptions stay
narrow and transitive blocking reports are handled. See that directory's README
for the reason and scope of its recorded exception.

## Schema and database operations

Alembic loads metadata and connection settings in `backend/alembic/env.py`.
`app/db/alembic.py` prefers `MIGRATION_DATABASE_URL`; the API engine uses
`DATABASE_URL`. Production CI supplies a validated existing connection so Alembic
reuses the caller's transaction, role and advisory lock without loading API secrets.
The `migrate_production` command checks the release head before committing. Its
dedicated CI login is stored only in GitHub's main-restricted Production environment;
both Vercel projects require its check before promotion. See ADR 0010. Production
procedures use a schema-owning migration role and a separate restricted application
role. `app/commands/create_db_roles.py` is the
explicit helper for new self-managed databases, not an API startup operation.

`alembic.ini` configures script location and logging. Its visible example URL is
overridden by the settings helper. `script.py.mako` is the template for newly
generated migrations. The version graph has merge revisions, so file timestamps
and lexical names alone do not tell you upgrade order.

The `purge` command removes expired session/registration/reset/counter data.
Soft-deleted application retention is opt-in. A scheduler that runs this command
must be provisioned separately; the repository does not run it as an in-process
background timer. Use the maintenance credentials described in the root README
when purging across workspaces.

## Existing documents and assets

`docs/product-requirements.md`, `milestones.md`, `domain-model.md`, and the
`docs/adr/` records explain product intent and earlier design decisions.
`docs/superpowers/specs/` contains historical frontend/milestone designs.
`docs/architecture.md` and `frontend-backend-integration.md` provide the shorter
system overview and integration checklist. When those documents describe a
future milestone, compare it with current source and tests before treating it
as an implemented endpoint or feature.

`docs/security/SECURITY_AUDIT.md` is a recorded assessment, not a runtime policy
engine or a guarantee about every future change. The autofill live-check JSON
records observations at its named date; fixture-based tests cover deterministic
examples without contacting those live sites.

The four checked-in autofill reports have different JSON shapes:

| Report | How to read it |
| --- | --- |
| `autofill-live-checks-2026-11-28.json` | Ten `samples` with a `result`, expected/actual/before fields, warnings, mismatches, and notes. Root `result_definitions` and `totals` describe the parser-check outcomes. |
| `autofill-llm-live-checks-2026-11-29.json` | Two `reports` from the configured `gpt-5.4-mini` check, with boolean `checks`, token `usage`, proposed `fields`, and reviewed `posting_details`. |
| `autofill-llm-control-checks-2026-11-29.json` | Two control `reports` with the same structure, recording `gpt-5.4` rather than the mini model. |
| `autofill-llm-source-checks-2026-11-29.json` | Eight source `reports`, with each row's fetch/extraction `status`, reviewed `review_result`, method, model/prompt, and available field/check data; root `totals` summarize results. Some rows record rechecks or previously fetched content, so inspect `method`/notes before counting new network/model calls. |

The live/control files carry their date in the filename rather than a
`checked_on` property. The parser/source reports include that property. These
are saved observations, not scripts to run or evidence that a blocked posting
was successfully extracted. Read boolean checks and manual-confirmation warnings
alongside a successful extraction status.

`frontend/ATTRIBUTIONS.md` records third-party/design attribution.
`frontend/guidelines/Guidelines.md` is design guidance, and
`src/imports/pasted_text/` retains the imported dashboard design brief.
`src/assets/applyhuddle-logo.png` is a binary brand asset consumed by auth,
navigation, and landing components. Edit its source image when changing the logo;
do not try to document its binary bytes as code.

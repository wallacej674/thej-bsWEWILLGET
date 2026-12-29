# Understand tests and migrations

Tests explain expected behavior; migrations explain how persistent storage
evolved. The complete inventory below links to each test and migration file in
[the file index](file-index.md). This document explains how to read them safely.

## Backend test setup

`backend/tests/conftest.py` sets test-only configuration, applies Alembic
migrations once, opens an outer database transaction per test, and provides
sessions using `join_transaction_mode="create_savepoint"`. A service can call
`commit()` inside a test without making its fixture data survive the outer
rollback. `api_client` overrides the FastAPI database dependency to use that
connection and clears the override afterward.

The default seeded test members are workspace owners. Tests of ordinary-member
or admin restrictions add/change roles explicitly. Read fixture roles before
interpreting a passing test as evidence about all membership roles.

Most tests use synchronous FastAPI `TestClient` and a real PostgreSQL database.
External mail, provider, challenge, breach-check, and posting-fetch boundaries are
replaced where relevant. Role and concurrency tests sometimes create independent
connections/roles to test behavior an ordinary savepoint fixture cannot model.
The full suite is not a mock-only test suite.

## Find an example of a rule

| Topic | Particularly useful files under `backend/tests/` |
| --- | --- |
| Application field/storage validation | `test_application_creation.py`, `test_application_queries.py` |
| Shared access versus mutation permissions | `test_application_lifecycle.py`, `test_workspace_access.py`, `test_workspace_rls.py` |
| Moderation, deleting-user restoration, permanent erasure | `test_application_lifecycle.py` |
| Workspace roles and invitations | `test_workspace_administration.py`, `test_workspace_invitation_inbox.py` |
| Capacity races | `test_member_cap.py`, `test_member_cap_concurrency.py` |
| Large workspace response bounds | `test_large_workspace_scale.py`, `test_member_pagination.py`, `test_team_accountability.py` |
| Weekly/day streak boundaries | `test_my_week.py`, `test_my_week_long_streak.py`, `test_team_accountability_weekly_goal.py` |
| Source-specific login pauses | `test_login_throttling.py` |
| Cookie session lifecycle | `test_auth_service.py`, `test_logout.py`, `test_sessions.py` |
| Signup/email/reset | `test_registration.py`, `test_email_delivery.py`, `test_password_reset.py` |
| Password hashing/breach policy | `test_passwords.py`, `test_breached_passwords.py` |
| Input/network boundaries | `test_job_posting_autofill.py`, `test_resume_upload_limits.py`, `test_production_configuration.py` |
| Reject duplicates before network/provider work | `test_autofill_eligibility.py` |
| Private analysis and quota | `test_ai_resume_tailor.py`, `test_openai_ai_provider.py` |
| Export/deletion/retention | `test_account_data.py`, `test_purge.py` |
| Posting aliases, duplicates and private queue decisions | `test_posting_identity.py` |
| Share-before-apply, fixed audiences, RLS and purge survival | `test_posting_shares.py` |
| Review privacy/retention, account lifecycle, actions and week boundaries | `test_collaboration.py` |
| Workspace review audiences, discussions, close/delete and grant privacy | `test_workspace_reviews.py` |
| Shared abuse budgets and event logs | `test_abuse_caps.py`, `test_rate_limits.py`, `test_security_events.py` |

The file index also lists representative individual test names, making it easier
to jump to a behavior without knowing which implementation function owns it.

## Frontend tests

Frontend tests sit beside the source they exercise. `*.test.ts` generally tests
pure computations or the transport/model boundary; `*.test.tsx` usually renders
a component with Testing Library. `src/test/setup.ts` installs jest-dom matchers,
cleanup, a `scrollTo` stub, and an `IntersectionObserver` shim for jsdom.

Fake clients expose the same typed interface as feature code. Component tests
exercise accessible controls, navigation, loading/errors, focus/close behavior,
and updates after requests resolve. Deferred promises help prove that an older
response cannot overwrite newer selection/filter/form state. The browser API
client tests cover credentialed requests, CSRF, refresh sharing, and errors.

`frontend/scripts/audit-policy.check.mjs` uses Node's built-in test runner and is
included by `npm test` after Vitest. It is deliberately separate from browser
component tests because its subject is dependency-report policy.

## Posting fixtures

`backend/tests/fixtures/job_postings/` contains deterministic samples for
Greenhouse, Lever, Ashby, Workday, LinkedIn, Indeed, generic employer markup, and
regional compensation. Most are HTML; `workday_cxs.json` represents the public
Workday job-data response. They model selected extraction edge cases, not an
up-to-date snapshot of every employer page. `test_job_posting_autofill.py` reads
them while fake transports exercise redirects, DNS, body limits, and failures.

## Migration graph

Alembic follows each module's `revision` and `down_revision`, including tuples
for merges. `upgrade()` applies a change and `downgrade()` describes reversal.
A merge revision joins branches and may intentionally perform no schema work.
Never infer ordering solely from a filename: authentication branched from the
early application revision, and later security work branched and merged again.

| Milestone/revision family | Storage change |
| --- | --- |
| `20260619_0001` | Users, workspaces, memberships |
| `20260619_0002` | Job applications and initial constraints |
| `20260619_0003` / `0004` | Workspace administration/deletion attribution and invitations |
| `20260620_0003` | Local password and revocable authentication sessions on a parallel branch |
| `20260620_0005`, `a40908e3b1e6` | Admin role and merge of authentication/workspace histories |
| `20260621_0006` | Pending verified-email signup state |
| `20260622_0007` | Explicit invitation responses |
| `20260623_0008` | Private resume profiles and per-user application analysis |
| `20260625_0009` | Composite indexes for workspace-scale aggregates |
| `20260701_0010` | Per-membership weekly goals |
| `20261113_0011` | Source-specific login throttle buckets replacing account-wide lock state |
| `20261113_sec07` / `sec23` / `sec11` / `sec13` | AI quotas, session metadata, verification-email budgets, workspace RLS branch |
| `20261113_merge_odd` | Merge login-throttle and that security branch |
| `20261114_0012` / `0013` | Shared request-rate counters and single-use password reset tokens |
| `20261114_merge_security` | Merge the security branches |
| `20261228_0020` | Conservative application/pass posting-key backfill and nonunique identity indexes |
| `20261228_0021` | Durable shared postings, fixed recipient grants, private choices and row security |
| `20261228_0022` | Private reviews/actions, weekly publication and guarded lifecycle functions |
| `20261228_0023` | Optional workspace review audiences, fixed recipient grants, comments and closed state |
| `20261228_0024` | One shared chat per workspace, with delete-only updates |

The per-file index records each exact revision and parent, not just the grouped
summary above. Existing migrations describe history; add a new revision to
change a deployed schema. Do not edit an old migration to make it agree with a
new model and assume existing databases will rerun it.

## What checks establish

Lint/type/format checks catch static mistakes. Tests establish behavior for the
cases and fixture configuration they exercise. Migration checks require the
isolated database and compatible credentials. A passing local suite does not
inspect production DNS, SMTP authentication, secrets, current external page
markup, or actual deployment roles. Those operational checks are described in
the root README and integration checklist when applicable.

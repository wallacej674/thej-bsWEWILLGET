# Understand the backend

The backend turns authenticated HTTP requests into workspace-scoped database
operations. Read [the file index](file-index.md#backend-application) for every
Python module; this guide explains the responsibilities and contracts between them.

## Follow one request

Shared-search routes use the same authentication and workspace dependency. Posting
recommendations go through `PostingShareService` and `PostingShareRepository`;
reviews/actions/check-ins use `CollaborationService`. Their new models are registered
in `app/models/__init__.py`; routers are mounted in `app/api/router.py`.

Reviews choose a named teammate or fixed current-workspace audience. `ReviewRecipient`
stores persistent grants; `ReviewComment` stores authored replies and retry markers.
The existing help-request routes expose bounded comments and requester close/delete.
Closing keeps the chosen audience's readable history; deletion scrubs child comments
before hiding the parent. Comment permissions are checked against parent visibility
and active membership, including after a workspace lock is acquired.

Chat routes use `CollaborationService` with workspace membership as the only read rule.
Posting is rate limited per user. The row policy's update check permits only blanking a
message, so neither authors nor owners can rewrite one.

Both services lock the workspace before admission-sensitive mutations and recheck
membership after locking. Private content access depends on participants/authorship,
never administrator rank. PostgreSQL policies enforce the same boundaries for the
restricted runtime role. Narrow definer functions revoke grants without returning
content, and let a helper decline a request while revoking their own read grant.
`create_db_roles` grants these functions when runtime roles are provisioned later.

Application duplicate checks and personal queue grouping use posting keys where
known, normalized URLs otherwise. Trusted board metadata may supply a key for an
employer URL; the API never accepts a user-supplied finder or posting key. Legacy
duplicate rows survive migration. Workspace locks serialize new duplicate checks.

Account lifecycle hooks export authored collaboration data, exclude another person's
résumé excerpt from helper exports, revoke old grants, and scrub requester-owned
material on deletion. Completed helper-authored feedback remains with its requester.

For `POST /api/v1/workspaces/{workspace_id}/applications`:

1. `app/main.py` installs request context, browser security, trusted-host, CORS,
   and body-size handling, then dispatches to `api/router.py`.
2. `api/routes/applications.py` parses the `ApplicationCreate` body and resolves
   the database, current-user, and workspace-access dependencies.
3. `api/dependencies/current_user.py` verifies cookie JWT/CSRF/session state and
   binds the authenticated UUID to database row security. A mutation locks the
   active user to coordinate with account deletion and revocation-sensitive work.
4. `api/dependencies/workspace_access.py` verifies a live workspace and active
   membership. A request body cannot select a different application owner.
5. `services/application_service.py:create` rejects future application dates and
   duplicates using a normalized posting URL, then constructs the database model.
6. `repositories/application_repository.py` performs scoped persistence/query work.
   The service commits and maps integrity conflicts to a domain error.
7. `schemas/application.py` constructs the public response. FastAPI serializes
   it; the browser's client receives the same shape described in frontend types.

```mermaid
sequenceDiagram
  participant UI as Browser form
  participant Route as Applications route
  participant Access as Identity/membership dependencies
  participant Service as ApplicationService
  participant DB as PostgreSQL
  UI->>Route: POST body + cookies + CSRF header
  Route->>Access: Resolve user and workspace membership
  Access->>DB: Check session and bind actor
  Route->>Service: create(session, workspace_id, user, payload)
  Service->>DB: Check duplicate, insert, commit
  DB-->>Service: Saved record
  Service-->>Route: ApplicationResponse
  Route-->>UI: 201 JSON or structured error
```

## Layers and transaction boundaries

| Directory | Responsibility | What belongs elsewhere |
| --- | --- | --- |
| `api/routes/` | HTTP parameters, response status, cookies, request-level logging/dependencies | Detailed business rules and SQL query construction |
| `api/dependencies/` | Reusable identity/membership checks and adapter/session injection | UI-specific state |
| `schemas/` | Input/output types, bounds, normalization, serialization | Database connection or ownership decisions |
| `services/` | Business invariants, workflow coordination, mutation transactions | Browser interaction state |
| `repositories/` | SQLAlchemy lookups, aggregates, pagination, locking queries | Final authorization decisions |
| `models/` | Tables, columns, keys, constraints, indexes | Public response design |
| `core/` | Cross-cutting configuration, auth setup, errors, time, security | Feature page code |
| `db/` | Engine/session setup, metadata, RLS context, explicit seeds | Automatic production data creation |
| `commands/` | Explicit administrator/maintenance entry points | Public HTTP endpoints |

`get_db` yields and closes a session; it does not automatically commit all work.
Services usually commit their mutations. Authentication has route-controlled
commit paths because failures can still change counters or revoke a replayed
refresh token. Read the calling route before reusing a service method.

`session.flush()` sends pending changes inside the transaction; it does not
make them durable. `commit()` does. `rollback()` undoes the transaction. Nested
transactions/savepoints isolate a partial operation such as quota reservation
or competing user creation without assuming the outer workflow has finished.

## Stored data and relationships

```mermaid
erDiagram
  USERS ||--o{ WORKSPACE_MEMBERSHIPS : joins
  WORKSPACES ||--o{ WORKSPACE_MEMBERSHIPS : contains
  WORKSPACES ||--o{ JOB_APPLICATIONS : contains
  USERS ||--o{ JOB_APPLICATIONS : authors
  WORKSPACES ||--o{ WORKSPACE_INVITATIONS : offers
  USERS ||--o{ AUTHENTICATION_SESSIONS : authenticates
  USERS ||--o| USER_RESUMES : stores
  USERS ||--o{ APPLICATION_AI_ANALYSES : requests
  JOB_APPLICATIONS ||--o{ APPLICATION_AI_ANALYSES : informs
  USERS ||--o{ PASSWORD_RESET_TOKENS : resets
  USERS ||--o{ JOB_APPLICATIONS : "found (credit)"
  USERS ||--o{ POSTING_PASSES : passes
  WORKSPACES ||--o{ POSTING_PASSES : scopes
```

| Model/file | What to understand |
| --- | --- |
| `user.py` | Identity and local password state. Safe API profiles omit password hashes. Optional Google fields do not implement Google OAuth. |
| `workspace.py` | Shared container; `deleted_at` hides it without deleting its memberships/applications. This model does not store the deleting actor. |
| `membership.py` | Unique user/workspace pair, `owner`/`admin`/`member`, optional goal, and removal history. A null goal means unset. |
| `application.py` | Original and normalized URLs, immutable author/workspace identity, salary decimals, status, notes, deletion attribution, and optional `found_by_user_id` credit for a posting copied from a teammate. URL uniqueness includes soft-deleted rows. |
| `posting_pass.py` | One member's private "Not for me" on a workspace posting, keyed by normalized URL. Only its own user can read it. |
| `invitation.py` | Email recipient, inviter, acceptance/decline state; a pending invitation grants no membership. |
| `auth_session.py` | Active/revoked session state, hashed rotating refresh identifier, expiration, and device metadata. |
| `pending_registration.py` | Signup data and hashed password/token before email verification; no live user yet. |
| `password_reset.py` | Expiring single-use reset-token digests. |
| `resume.py` | One private extracted-text profile per user, with filename and parser warnings. |
| `ai_analysis.py` | Private result keyed by application, requesting user, and prompt version, plus provider/model metadata and, when the record had none, the job description the requester supplied. |
| `ai_quota.py` | Shared durable reservations by user/workspace/global scope and date window. |
| `login_throttle.py` | Source-specific failed-login counts and progressive lock history using keyed identities. |
| `rate_limit.py` | Shared fixed-window request counters. |

All model paths above are under `backend/app/models/`. Runtime models describe
the intended current schema; migrations define how a database reaches it.

## Permission rules that are easy to confuse

| Action | Authority checked by current service code |
| --- | --- |
| Read active workspace applications | Active workspace membership |
| Create an application | Active membership; owner comes from authenticated user |
| Edit an application | Its author |
| Soft-delete an application | Its author, workspace owner, or workspace admin |
| Restore/permanently delete a deleted application | The user recorded in `deleted_by_user_id` |
| Manage members, invitations, roles, or delete workspace | Workspace owner |
| View other members' email addresses/search by email | Workspace owner/admin; ordinary members see their own email only |
| Generate/fetch personal resume analysis | Active membership and a visible application; analysis belongs to requesting user |
| "I applied" on a teammate's posting (`apply-too`) | Active membership and a visible active record the requester does not own; creates the requester's own record and leaves the teammate's unchanged |
| Pass / bring back a posting | Active membership and a visible record; the pass belongs to the requester and nobody else can read it |
| Delete account | Correct current password and no active workspace for which this user is the sole active owner |

Routes first check identity/membership; the service then applies action-specific
rules. Hiding a button in React is useful feedback but does not grant or enforce
permission. Application ownership and workspace role are separate concepts.

`GET /applications?view=not_applied` lists, per workspace posting (normalized
URL), one active record owned by an active teammate when the requester has never
recorded that posting (active or deleted, matching the duplicate rule), nobody
has marked it `closed`, and the requester has not passed on it; `view=passed`
lists the postings they passed on. Both combine with the list's other filters,
showing the earliest matching record per posting with `applicant_count`, and
every list response carries unfiltered `view_counts`. `apply-too` copies the
posting's details (not notes, date, or status) into the requester's own record,
dated today with status `applied`, and credits the original finder in
`found_by_user_id`. If the requester tailored their résumé to the source first,
their analysis is copied to the new record, and a description they supplied
fills the new record when the source had none. `my-week` reports the "not
applied" count (`to_apply_count`) and how many teammate records credit the member
(`found_applied_count`). List, detail, create, and apply-too responses set
`viewer_applied`: whether the requester has any record of that posting; list
responses also set `viewer_passed`.

`POST .../ai/resume-tailor` accepts an optional `{"job_description": ...}` for a
record without one; the record's own description always wins. The supplied text
is stored on the requester's analysis only and reused on regeneration.

The deleted-bin repository shows records the requester deleted. This includes
records they moderated for another author. `delete_all` currently selects records
both authored and deleted by the requester. Explicitly selected IDs can also
include their moderation deletions, but every selected row must exist in that
workspace's trash and pass the deleting-user check. A restore clears deletion
state and leaves application authorship unchanged.

## Authentication and account lifecycle

`core/auth.py` configures AuthX. The browser transports tokens in HTTP-only
cookies and sends readable CSRF cookie values in dedicated headers for unsafe
requests. `AuthenticationSession` lets the backend revoke a signed token before
its encoded expiry.

Login normalizes email, chooses a remembered-device or IP source, checks
throttling, verifies the password, locks the current account, and creates a
session. Unknown accounts take a dummy password-verification path. The route
commits failure counters as well as successful sessions and writes cookies only
after a successful result.

Refresh locks the session and compares the token's `jti` digest with the stored
current digest. Rotation replaces it. Reuse revokes the session rather than
accepting an already-consumed refresh credential. Logout and explicit revocation
update server state; password changes revoke sessions as well.

Signup validates a password and the configured Turnstile challenge, reserves
email delivery capacity, and stores a pending registration before attempting
SMTP. Failed delivery leaves recoverable registration state. Verification
consumes the digest-backed token idempotently and creates a user and fallback
owner workspace. Existing invitations remain explicit inbox actions.

Forgot-password responses are generic so requesting a reset does not disclose
account existence. A valid reset applies password policy, consumes outstanding
links, revokes sessions, clears throttling, and sends a notice.

Account deletion locks the active user and owned workspaces, checks password and
co-ownership, removes private resume/analysis/session/token data, removes access,
and anonymizes personal identity and free text/URLs in retained team history.
It does not simply drop every application row.

## Row security and concurrency

`db/row_security.py` sets `app.user_id` on the current PostgreSQL transaction.
Its SQLAlchemy `after_begin` listener reapplies the actor on subsequent
transactions and clears temporary invitation/bootstrap/account-export flags.
The RLS migration defines policies for applications, analyses, invitations, and
memberships. Table owners/superusers can bypass policies, so deployment must use
a restricted runtime role and separate migration credentials as described in
the root README.

Membership admission locks the workspace before counting members. Otherwise two
concurrent acceptances could both observe one free slot. Account deletion and
mutations coordinate through active-user locks; role checks and locking are
part of the contract, not incidental query optimizations.

RLS complements service checks. Do not assume every model/table has an RLS
policy, or remove explicit workspace query filters because policies exist.

## Validation, errors, and PATCH

Pydantic schemas trim/normalize appropriate fields and enforce bounds. Passwords
preserve their exact user input. Database checks enforce storage invariants such
as salary precision/order and allowed enum strings.

`ApplicationUpdate` distinguishes omitted fields from explicitly supplied values.
The service merges supplied fields with the saved record and validates the
combined `ApplicationCreate` shape, catching cross-field failures that a partial
body alone cannot reveal. Changing a posting URL also changes its normalized
duplicate key.

Expected failures use `AppError(status, code, message, details)`. The installed
handlers produce `{ "error": { "code": ..., "message": ..., "details": ... } }`.
The frontend preserves this structure in `ApiError`. Inspect error codes in
tests before changing them; pages depend on several codes for targeted feedback.

## Resume analysis, quotas, and untrusted documents

Resume uploads have an API-wide body ceiling and a tighter 3 MiB file ceiling.
Filename, media type, and PDF signature are checked before extraction. Parsing
keeps at most ten pages and 50,000 characters, checks a cooperative time budget
between pages, and returns structured parser warnings. The budget is not a
process-level preemption mechanism. The database retains text, not the PDF.

Resume tailoring validates job-description/resume readiness, reserves all quota
scopes atomically, commits that reservation, then calls a configured provider.
The commit intentionally releases locks and keeps admitted provider attempts
counted even when upstream work fails. The validated result updates the private
analysis for that application/user/prompt version.

Job autofill is a separate workflow: safe fetching followed by extraction and
reviewable form proposals. It never creates an application. Public URL fetching
rejects local/private addresses, checks redirect targets, pins connections to
validated resolved addresses, limits redirects/decompressed bytes, and shares
a timeout across the fetch. Provider-specific URL rewriting is still subject to
the same network checks.

Before fetching, the route applies the same normalized-URL duplicate rule as
creation, scoped to the current author and workspace. An existing active record
returns `duplicate_application`; a deleted one returns
`deleted_application_exists` so the user can restore it. This check also runs
before a cached extraction is reused. It prevents spending network/provider
work on a posting the user cannot save as another application.

The posting extraction modules split document preparation, asynchronous provider
calls, and evidence validation into readable boundaries. The current settings
default to `job_posting_extraction_mode="llm"`; `legacy` selects the retained
heuristic extraction path. The LLM branch requires a configured provider/key,
prepares section-addressable source text, and validates returned evidence before
proposing fields. Salary bands and required/preferred qualifications remain
separate review details. Workplaces, remote eligibility, and regions mentioned
only for pay disclosure have different roles; the last group does not establish
the job's actual location. The route passes configuration and the quota callback.

The service bounds concurrent AI work per process and caches successful reviewed
results using workspace, content hash, model, prompt version, and schema version.
An in-flight entry shares work for the same key. These caches/counters are
process-local; durable quotas are database-backed. Read the service when changing
cancellation or quota behavior, since already-started provider work and a
disconnected HTTP request have different lifetimes. This extraction pipeline was
being developed alongside the documentation, so its current tests/configuration
are the most precise reference for evolving details.

## Dashboard calculations

Repository SQL performs totals, grouped status/arrangement counts, personal
daily history, and paginated member rollups. The workspace summary keeps eight
weekly points, at most eight top applicants, and five recent activities so
payload size does not grow with the number of workspace members.

Personal streaks use complete relevant history even though the visible sparkline
is bounded. Weeks start Monday. An incomplete current week does not break a
completed weekly streak; an empty today does not break yesterday's day streak.
`application_today()` uses configured local time, while quota windows use UTC.
`weekly_goal=None` means unset rather than a target of zero.

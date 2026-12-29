# Complete project file index

This inventory documents project files in the current checkout. It includes tracked files and meaningful new source/fixtures/reports present while documenting; it excludes installed dependencies, caches, build output, local secret files, and Git internals.

Each heading links directly to the source. “Uses” and “Used by” show selected direct local imports, not every runtime call or dependency-injection relationship. “Entry points” names useful symbols to search for. Test names are representative examples; open the test file for all cases.

[Start with the reading guide](README.md) · [Backend](backend.md) · [Frontend](frontend.md) · [Tests and migrations](tests-and-migrations.md) · [Operations](operations.md)

## Shared search additions

These additions use the existing model registry/API router, account lifecycle,
workspace removal, authenticated client and App composition. See
[ADR 0012](../adr/0012-shared-search-and-private-reviews.md) for the access and retention decisions.

| File | Responsibility |
| --- | --- |
| [posting_identity.py](../../backend/app/core/posting_identity.py) | Resolve supported board links without network calls; preserve normalized URL fallback. |
| [posting_share models](../../backend/app/models/posting_share.py) | Durable SharedPosting snapshots, sender reasons, fixed recipient grants and private choices. |
| [collaboration models](../../backend/app/models/collaboration.py) | HelpRequest audience/text/lifecycle, fixed ReviewRecipient grants, ReviewComment discussions, workspace ChatMessage, private PersonalAction and WeeklyCheckin snapshots. |
| [posting_share schemas](../../backend/app/schemas/posting_share.py) | Reviewed public intake, exclusive source/audience and safe recipient responses. |
| [collaboration schemas](../../backend/app/schemas/collaboration.py) | Review text/feedback, optional-date actions, deliberate publication and server week contracts. |
| [posting_share repository](../../backend/app/repositories/posting_share_repository.py) | Audience queries, identity, private choices and pre-pagination attention filtering. |
| [posting_share service](../../backend/app/services/posting_share_service.py) | Snapshot intake/retries, fixed audiences, choices, revocation and actual application creation. |
| [collaboration service](../../backend/app/services/collaboration_service.py) | Participant lifecycles/retention, private actions, server weeks, context and account hooks. |
| [posting_shares routes](../../backend/app/api/routes/posting_shares.py) | Authenticated workspace sharing, decisions, explicit apply and sender revocation. |
| [help_requests routes](../../backend/app/api/routes/help_requests.py) | Chosen-audience review feed/detail, bounded comments, accept/decline/cancel, feedback, acknowledgement and requester close/deletion. |
| [chat routes](../../backend/app/api/routes/chat.py) | Read, send and delete messages in the workspace chat. |
| [personal_actions routes](../../backend/app/api/routes/personal_actions.py) | Private action create/list/update/delete, independent of application counts. |
| [weekly_checkins routes](../../backend/app/api/routes/weekly_checkins.py) | Current server week, published history, PUT publication and author deletion. |
| [migration 0020](../../backend/alembic/versions/20261228_0020_posting_identity.py) | Follows 0019; conservative key backfill/nonunique indexes without merging history. |
| [migration 0021](../../backend/alembic/versions/20261228_0021_posting_shares.py) | Follows 0020; durable shares/audiences/private choices, policies and guarded revocation. |
| [migration 0022](../../backend/alembic/versions/20261228_0022_collaboration.py) | Follows 0021; private reviews/actions, weekly publication and guarded decline/revocation. |
| [migration 0023](../../backend/alembic/versions/20261228_0023_workspace_reviews.py) | Follows 0022; preserves old teammate-only reviews, adds workspace review grants, comments and closed state/policies. |
| [migration 0024](../../backend/alembic/versions/20261228_0024_huddle_chat.py) | Follows 0023; adds chat messages and policies that allow deletion but not editing. |
| [test_posting_identity.py](../../backend/tests/test_posting_identity.py) | Alternate links, deleted duplicates, unknown identities, URL edit conflicts and private queue decisions via HTTP. |
| [test_posting_shares.py](../../backend/tests/test_posting_shares.py) | Share-before-apply/retries, audience/privacy/RLS, alias grouping, readmission, purge survival and attention pagination. |
| [test_collaboration.py](../../backend/tests/test_collaboration.py) | Review snapshots/retention, member/account lifecycle, restricted roles, actions, week boundaries and context survival. |
| [test_workspace_reviews.py](../../backend/tests/test_workspace_reviews.py) | Workspace publication, comment permissions/retries, close/delete, participant revocation and account cleanup through HTTP and runtime row security. |
| [test_huddle_chat.py](../../backend/tests/test_huddle_chat.py) | Chat ordering, paging, retries, deletion rights, rate limit, access and account cleanup through HTTP and runtime row security. |
| [huddle/types.ts](../../frontend/src/features/huddle/types.ts) | Typed posting, review/action and weekly publication contracts. |
| [huddle/api.ts](../../frontend/src/features/huddle/api.ts) | Workspace adapters using the shared cookie/CSRF client. |
| [huddle/hooks.ts](../../frontend/src/features/huddle/hooks.ts) | Active teammates, stable retry UUIDs and stale-response handling. |
| [huddle/common.tsx](../../frontend/src/features/huddle/common.tsx) | Accessible modal, pagination, loading/errors and controls. |
| [SharePostingDialog.tsx](../../frontend/src/features/huddle/SharePostingDialog.tsx) | Exact public details/reason/audience preview and existing pasted-link extraction/review. |
| [SharedPostings.tsx](../../frontend/src/features/huddle/SharedPostings.tsx) | Jobs received/sent views, private choices, known deadline warnings and submission confirmation. |
| [HelpRequests.tsx](../../frontend/src/features/huddle/HelpRequests.tsx) | Audience/text preview, audience filter, and the review list beside (or, on narrow screens, before) the selected review. |
| [ReviewList.tsx](../../frontend/src/features/huddle/ReviewList.tsx) | Compact review rows grouped into waiting for the viewer, open and finished. |
| [ReviewDetail.tsx](../../frontend/src/features/huddle/ReviewDetail.tsx) | One review's selected text beside its feedback, discussion and lifecycle controls. |
| [huddleParts.tsx](../../frontend/src/features/huddle/huddleParts.tsx) | Avatar and segmented control shared by the Huddle views. |
| [ReviewComments.tsx](../../frontend/src/features/huddle/ReviewComments.tsx) | Bounded discussion pages, safe-retry comment composition and author/requester deletion. |
| [reviewModel.ts](../../frontend/src/features/huddle/reviewModel.ts) | Compute review open state and readable author/time labels without altering permissions. |
| [WeeklyCheckins.tsx](../../frontend/src/features/huddle/WeeklyCheckins.tsx) | Preview current-week publication, captured metrics/history and author controls. |
| [PersonalActions.tsx](../../frontend/src/features/huddle/PersonalActions.tsx) | Private optional-date next steps, completion/edit/deletion and public context. |
| [NextActionsHome.tsx](../../frontend/src/features/huddle/NextActionsHome.tsx) | Bounded source-state cards plus personal actions; no inferred follow-up deadlines. |
| [HuddlePage.tsx](../../frontend/src/features/huddle/HuddlePage.tsx) | This week's check-in roster and reviews/check-ins/chat URL tabs; Jobs remains the posting inbox. |
| [HuddleChat.tsx](../../frontend/src/features/huddle/HuddleChat.tsx) | The general chat: message list, composer, reading position and deletion. |
| [useChat.ts](../../frontend/src/features/huddle/useChat.ts) | Polls the conversation and the Chat tab's unread dot while the page is visible. |
| [chatModel.ts](../../frontend/src/features/huddle/chatModel.ts) | Merge polled pages, group messages by person and day, and remember what was read on this device. |
| [huddle.test.tsx](../../frontend/src/features/huddle/huddle.test.tsx) | Sharing/text previews, explicit publication/transitions, private actions, home cards and async responses. |
| [reviews.test.tsx](../../frontend/src/features/huddle/reviews.test.tsx) | Review audience previews, multi-author discussions, closure/retention, deletion permissions, comment retry identity and stale-response isolation. |
| [chat.test.tsx](../../frontend/src/features/huddle/chat.test.tsx) | Chat sending, retry identity, polling, history, deletion, links and unread state. |
| [ADR 0012](../adr/0012-shared-search-and-private-reviews.md) | Identity/lifetime, fixed audiences, review retention, persistent revocation and source-derived home decisions. |
| [ADR 0013](../adr/0013-workspace-review-discussions.md) | Deliberately chosen review audiences, workspace discussion grants, comment ownership, close/retention and deletion decisions. |
| [ADR 0014](../adr/0014-huddle-chat.md) | Why chat is one workspace-wide conversation and uses polling. |

## Backend application

Backend source modules; shared-search additions are indexed above.

### [backend/app/__init__.py](../../backend/app/__init__.py)

ApplyHuddle backend package.

### [backend/app/api/dependencies/ai_provider.py](../../backend/app/api/dependencies/ai_provider.py)

Choose the resume-tailoring provider and the posting reader from server configuration. Route dependency injection makes fakes replaceable in tests without changing the services.

Entry points: `get_ai_provider`, `get_posting_reader`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/services/ai_provider.py](../../backend/app/services/ai_provider.py).

Used by: [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/tests/test_ai_resume_tailor.py](../../backend/tests/test_ai_resume_tailor.py).

### [backend/app/api/dependencies/client.py](../../backend/app/api/dependencies/client.py)

Read the client address supplied by the ASGI server for abuse controls. Forwarded- address trust belongs in the server or ingress configuration, not arbitrary request headers.

Entry points: `client_ip`.

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py).

### [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py)

Resolve cookie authentication, check CSRF on mutations, validate server-side session revocation, and bind the user to database row security. A separately enabled local development header can resolve a seeded identity.

Entry points: `CookieIdentity`, `require_cookie_identity`, `get_current_user`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/db/row_security.py](../../backend/app/db/row_security.py).

Used by: [backend/app/api/dependencies/rate_limits.py](../../backend/app/api/dependencies/rate_limits.py), [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py) (additional imports in source).

### [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py)

Provide the SMTP email sender through a cached, replaceable FastAPI dependency. Authentication routes use this boundary for verification and password-related mail.

Entry points: `get_email_sender`.

Uses: [backend/app/services/email_delivery.py](../../backend/app/services/email_delivery.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/tests/test_breached_passwords.py](../../backend/tests/test_breached_passwords.py), [backend/tests/test_login_throttling.py](../../backend/tests/test_login_throttling.py), [backend/tests/test_password_reset.py](../../backend/tests/test_password_reset.py) (additional imports in source).

### [backend/app/api/dependencies/rate_limits.py](../../backend/app/api/dependencies/rate_limits.py)

Build route dependencies that count requests against a signed-in user. Each dependency reads its rate from Settings and delegates shared counters to services/rate_limit.py.

Entry points: `limit_per_user`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/services/rate_limit.py](../../backend/app/services/rate_limit.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py).

### [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py)

Require a live workspace and an unremoved membership for the authenticated user before workspace-scoped routes run. Membership visibility does not by itself grant ownership of an application.

Entry points: `require_active_workspace_membership`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/workspace.py](../../backend/app/models/workspace.py).

Used by: [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/api/routes/workspaces.py](../../backend/app/api/routes/workspaces.py).

### [backend/app/api/index.py](../../backend/app/api/index.py)

Expose the FastAPI app through a serverless-compatible API entry module. The application itself is assembled in app/main.py.

Uses: [backend/app/main.py](../../backend/app/main.py).

### [backend/app/api/router.py](../../backend/app/api/router.py)

Combine authentication, applications, resume analysis, postings (and their AI routes), profile, users, invitations, and workspaces routers. app/main.py mounts this collection under the configured API version prefix.

Uses: [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/invitations.py](../../backend/app/api/routes/invitations.py), [backend/app/api/routes/profile.py](../../backend/app/api/routes/profile.py).

Used by: [backend/app/main.py](../../backend/app/main.py).

### [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py)

Expose retrieval and generation of personal resume-tailoring analysis for a visible workspace application. Membership and provider dependencies are resolved before AiAnalysisService runs.

Entry points: `get_resume_tailor_analysis`, `generate_resume_tailor_analysis`.

Uses: [backend/app/api/dependencies/ai_provider.py](../../backend/app/api/dependencies/ai_provider.py), [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/schemas/ai_analysis.py](../../backend/app/schemas/ai_analysis.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py)

Translate application CRUD, autofill, deleted-bin, dashboard, and weekly-goal HTTP requests into service calls. Workspace access and route-specific rate limits are enforced here before business rules run.

Entry points: `summarize_applications`, `team_accountability`, `my_week`, `set_weekly_goal`, `list_applications`, `list_deleted_applications`, `permanently_delete_applications`, `autofill_job_posting`, `get_application`, `update_application`, `delete_application`, `restore_application` (additional symbols in source).

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/rate_limits.py](../../backend/app/api/dependencies/rate_limits.py), [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py)

Handle login, signup, verification, password reset/change, refresh, logout, and session management. This HTTP layer sets or clears cookies, applies abuse controls, commits authentication state, and records security events.

Entry points: `login`, `signup`, `verify_email`, `resend_verification`, `forgot_password`, `reset_password`, `refresh`, `logout`, `list_sessions`, `revoke_other_sessions`, `revoke_one_session`, `change_password`.

Uses: [backend/app/api/dependencies/client.py](../../backend/app/api/dependencies/client.py), [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/health.py](../../backend/app/api/routes/health.py)

Expose process liveness and database readiness outside the versioned API. Database failures are mapped to the standard application error envelope.

Entry points: `health`, `database_health`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/schemas/health.py](../../backend/app/schemas/health.py).

Used by: [backend/app/main.py](../../backend/app/main.py).

### [backend/app/api/routes/invitations.py](../../backend/app/api/routes/invitations.py)

Expose the current user's invitation inbox and explicit accept/decline actions. WorkspaceService matches the invitation recipient to the authenticated email.

Entry points: `list_invitation_inbox`, `accept_invitation`, `decline_invitation`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py), [backend/app/schemas/workspace.py](../../backend/app/schemas/workspace.py), [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/postings.py](../../backend/app/api/routes/postings.py)

Expose open job-board postings to signed-in members: the Jobs page's list (search, level, remote, company and hide "May be closed" filters, newest first) and one posting with its description and AI reading, not workspace-scoped. Workspace-scoped AI routes read a posting and run your résumé match, so the AI quota has a workspace to count against.

Entry points: `list_postings`, `get_posting`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py), [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).


### [backend/app/api/routes/profile.py](../../backend/app/api/routes/profile.py)

Expose the signed-in user's resume profile, capped PDF upload, and deletion. Upload reads are bounded before ResumeService validates and extracts text.

Entry points: `get_resume`, `upload_resume`, `delete_resume`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/schemas/resume.py](../../backend/app/schemas/resume.py), [backend/app/services/rate_limit.py](../../backend/app/services/rate_limit.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/users.py](../../backend/app/api/routes/users.py)

Expose the current safe user profile, personal data export, and password-confirmed account deletion. Cookie cleanup follows successful deletion.

Entry points: `get_current_user`, `get_account_export`, `remove_account`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/schemas/user.py](../../backend/app/schemas/user.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/api/routes/workspaces.py](../../backend/app/api/routes/workspaces.py)

Expose workspace discovery/creation, member search, role changes, invitations, removals, and soft deletion. WorkspaceService decides which management actions require owner privileges.

Entry points: `create_workspace`, `list_workspaces`, `get_workspace`, `list_workspace_members`, `update_workspace_member_role`, `invite_workspace_member`, `list_workspace_invitations`, `revoke_workspace_invitation`, `remove_workspace_member`, `delete_workspace`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py), [backend/app/schemas/workspace.py](../../backend/app/schemas/workspace.py), [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py).

Used by: [backend/app/api/router.py](../../backend/app/api/router.py).

### [backend/app/commands/__init__.py](../../backend/app/commands/__init__.py)

Administrative commands that are intentionally not exposed over HTTP.

### [backend/app/commands/create_db_roles.py](../../backend/app/commands/create_db_roles.py)

Set up least-privilege database roles (SEC-12). Creates two login roles in the target database: - a *migrator* that owns the schema and is the only role Alembic uses; - an *app* role with SELECT/INSERT/UPDATE/DELETE on the tables and no DDL,   which is the role the running API connects as. Run once per database as its owner or a superuser, then point MIGRATION_DATABASE_URL at the migrator and DATABASE_URL at the app role:     DATABASE_ADMIN_URL=postgresql+psycopg://postgres:...@host/applytogether \     MIGRATOR_DB_PASSWORD=... APP_DB_PASSWORD=... \     python -m app.commands.create_db_roles Safe to run again: existing roles keep working and get their passwords reset only when a new one is supplied.

Entry points: `apply_roles`, `main`.

Used by: [backend/tests/test_database_roles.py](../../backend/tests/test_database_roles.py).

### [backend/app/commands/purge.py](../../backend/app/commands/purge.py)

Delete data that has outlived its purpose (SEC-14). Run daily (cron, a scheduled task, or the host's job runner):     python -m app.commands.purge It removes: - sign-in sessions 30 days after they expired or were revoked; - pending registrations 7 days after they expired or were used (they hold   password hashes), and password reset links likewise; - sign-in throttle buckets idle for a day (their history is forgotten by   then anyway) and rate-limit windows older than a day; - soft-deleted applications after PURGE_DELETED_APPLICATIONS_AFTER_DAYS,   only if that is set. It's off by default because users can restore   deleted applications, so turning it on is a product decision that should   come with a notice in the "Recently deleted" bin. Safe to run repeatedly.

Entry points: `purge`, `main`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/auth_session.py](../../backend/app/models/auth_session.py).

Used by: [backend/tests/test_purge.py](../../backend/tests/test_purge.py).

### [backend/app/commands/set_password.py](../../backend/app/commands/set_password.py)

Interactively assign a local password to an existing user without exposing it in command-line arguments. AuthenticationService also revokes sessions and clears login throttling.

Entry points: `parse_args`, `main`.

Uses: [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/models/user.py](../../backend/app/models/user.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py).

### [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py)

Download every active job board and record the results, one transaction per board so one failure never undoes another. Production runs every six hours through the private Vercel handler in `app/jobs/job_board_sync.py`, declared in `backend/vercel.json`. The GitHub workflow is a manual fallback using that same worker. Direct maintenance runs use `python -m app.commands.sync_job_boards` (optionally `--board greenhouse:stripe`); `--fail-on-error` reports any board failure with a failing exit code. Requests to one host are a second apart and unchanged boards answer 304.

Entry points: `sync_boards`, `main`.

Uses: [backend/app/db/row_security.py](../../backend/app/db/row_security.py), [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/services/job_boards/fetch.py](../../backend/app/services/job_boards/fetch.py), [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py).

Used by: [backend/tests/test_job_postings.py](../../backend/tests/test_job_postings.py).


### [backend/app/core/auth.py](../../backend/app/core/auth.py)

Configure the cached AuthX JWT/cookie integration from Settings. This defines token lifetimes, cookie behavior, and CSRF cookie/header names shared with the frontend client.

Entry points: `get_authx`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/users.py](../../backend/app/api/routes/users.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py) (additional imports in source).

### [backend/app/core/body_limit.py](../../backend/app/core/body_limit.py)

Reject request bodies over a size limit before they're buffered (SEC-06). Checks Content-Length up front, and counts the bytes of bodies that don't declare one (chunked uploads) as they stream in. Either way the client gets 413 request_too_large rather than the server reading the whole body.

Entry points: `BodySizeLimitMiddleware`.

Used by: [backend/app/main.py](../../backend/app/main.py), [backend/tests/test_resume_upload_limits.py](../../backend/tests/test_resume_upload_limits.py).

### [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py)

Refuse passwords already exposed in data breaches (SEC-24). Uses Have I Been Pwned's Pwned Passwords range API with k-anonymity: only the first five hex characters of the password's SHA-1 are sent, and the match happens here, so neither the password nor its full hash leaves the server. Responses are padded, so even the size of the answer reveals nothing. If the service can't be reached, the check fails open (the password is allowed and a warning is logged), so an outage never blocks sign-up or password changes.

Entry points: `breach_count`, `check_not_breached`.

Uses: [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py), [backend/app/services/password_reset_service.py](../../backend/app/services/password_reset_service.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py), [backend/tests/test_breached_passwords.py](../../backend/tests/test_breached_passwords.py).

### [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py)

Signed "device cookies" that let a browser prove it has signed in before. Following OWASP's device-cookie defence against lockout attacks: a browser that has completed a sign-in for an account carries a cookie naming that account and a random device id, signed with a server key. Sign-in attempts from such a browser are throttled on their own, so a stranger hammering the account can't lock its owner out of devices they already use. The cookie is not a credential: it only changes which throttle bucket a failed attempt counts against.

Entry points: `keyed_digest`, `DeviceClaim`, `issue_device_cookie`, `read_device_cookie`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/users.py](../../backend/app/api/routes/users.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py) (additional imports in source).

### [backend/app/core/enums.py](../../backend/app/core/enums.py)

Define the string values shared by membership roles and application status, work arrangement, employment type, and salary period, plus the applications list views (all, not applied, passed), job board providers and posting levels. Schemas and database checks must agree with these values.

Entry points: `MembershipRole`, `ApplicationStatus`, `WorkArrangement`, `EmploymentType`, `SalaryPeriod`, `ApplicationView`.

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py), [backend/app/models/application.py](../../backend/app/models/application.py) (additional imports in source).

### [backend/app/core/errors.py](../../backend/app/core/errors.py)

Represent domain failures as AppError and install consistent HTTP/validation exception handlers. The frontend ApiError consumes the resulting error code, message, and details envelope.

Entry points: `AppError`, `error_payload`, `app_error_handler`, `validation_error_handler`, `install_error_handlers`.

Uses: [backend/app/core/security_events.py](../../backend/app/core/security_events.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/health.py](../../backend/app/api/routes/health.py) (additional imports in source).

### [backend/app/core/passwords.py](../../backend/app/core/passwords.py)

Enforce local password length rules and hash/verify passwords with pwdlib Argon2. Dummy verification reduces unknown-account timing differences; successful verification may return an upgraded hash.

Entry points: `PasswordPolicyError`, `validate_password`, `hash_password`, `verify_and_upgrade`, `dummy_verify`.

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py) (additional imports in source).

### [backend/app/core/security_events.py](../../backend/app/core/security_events.py)

Structured security event logging (SEC-08). Every security-relevant action (sign in, sign out, password change, token reuse, role change, member removal, deletions, rate limits …) is written as one JSON line to the "applytogether.security" logger, e.g.     {"time": "...", "level": "warning", "event": "auth.refresh_reuse",      "outcome": "blocked", "request_id": "...", "ip": "...",      "user_agent": "...", "user_id": "..."} Request id, IP and user agent come from RequestContextMiddleware, so call sites only add what's specific to the event. Never pass passwords, tokens, résumé text or raw email addresses: use email_hash() for emails.

Entry points: `SecurityJsonFormatter`, `configure_security_logging`, `email_hash`, `security_event`, `RequestContextMiddleware`.

Uses: [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/invitations.py](../../backend/app/api/routes/invitations.py), [backend/app/api/routes/workspaces.py](../../backend/app/api/routes/workspaces.py) (additional imports in source).

### [backend/app/core/security_headers.py](../../backend/app/core/security_headers.py)

Attach browser security and cache-control headers to API responses. Frontend static- host headers are configured separately in frontend/vercel.json.

Entry points: `add_security_headers`.

Used by: [backend/app/main.py](../../backend/app/main.py).

### [backend/app/core/settings.py](../../backend/app/core/settings.py)

Load typed environment settings, cache them per process, and reject unsafe startup configuration. This is the complete list of runtime settings, including separate AI models for autofill (`openai_job_posting_model`), Jobs readings (`openai_posting_reading_model`) and résumé tailoring; .env.example is the editable setup template.

Entry points: `Settings`, `jwt_secret_is_strong`, `database_ssl_mode`, `get_settings`.

Used by: [backend/app/api/dependencies/ai_provider.py](../../backend/app/api/dependencies/ai_provider.py), [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/dependencies/rate_limits.py](../../backend/app/api/dependencies/rate_limits.py), [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py) (additional imports in source).

### [backend/app/core/time.py](../../backend/app/core/time.py)

Provide timezone-aware UTC timestamps and the configured local application date. Quotas use UTC windows while dashboard application-day calculations use app_timezone.

Entry points: `utc_now`, `application_today`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/db/seed.py](../../backend/app/db/seed.py) (additional imports in source).

### [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py)

Validate and canonicalize job posting URLs for duplicate detection, removing fragments and known tracking parameters. Autofill adds its own network-address restrictions before fetching.

Entry points: `normalize_job_posting_url`.

Used by: [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/schemas/application.py](../../backend/app/schemas/application.py), [backend/app/services/application_service.py](../../backend/app/services/application_service.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py) (additional imports in source).

### [backend/app/db/alembic.py](../../backend/app/db/alembic.py)

Point Alembic at the migration connection when configured, falling back to the regular database URL. This keeps schema-owning maintenance credentials separate from API credentials.

Entry points: `configure_database_url`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/alembic/env.py](../../backend/alembic/env.py), [backend/tests/test_alembic_configuration.py](../../backend/tests/test_alembic_configuration.py), [backend/tests/test_database_roles.py](../../backend/tests/test_database_roles.py).

### [backend/app/db/base.py](../../backend/app/db/base.py)

Define the shared SQLAlchemy declarative metadata. Models inherit Base so Alembic sees one coherent schema.

Entry points: `Base`.

Used by: [backend/alembic/env.py](../../backend/alembic/env.py), [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py), [backend/app/models/ai_quota.py](../../backend/app/models/ai_quota.py), [backend/app/models/application.py](../../backend/app/models/application.py) (additional imports in source).

### [backend/app/db/row_security.py](../../backend/app/db/row_security.py)

Set transaction-local PostgreSQL identity and narrow bootstrap, invitation, account-data, job-sync or posting-insight flags. The Session after_begin listener restores identity and clears temporary exceptions for every new transaction.

Entry points: `set_workspace_actor`, `allow_invitation_response`, `allow_account_data`, `allow_workspace_bootstrap`.

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py), [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py) (additional imports in source).

### [backend/app/db/seed.py](../../backend/app/db/seed.py)

Create the local ApplyHuddle development workspace without startup seeding.

Entry points: `seed`, `main`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py), [backend/app/db/session.py](../../backend/app/db/session.py).

### [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py)

Seed a large workspace for validating 100+ member scale. Generates a workspace with many members and applications using bulk inserts so that 100–200 members (and a ~1k smoke run) populate quickly. Used by the manual CLI and by the scale smoke test. Development/test only.

Entry points: `seed_large_workspace`, `main`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/models/application.py](../../backend/app/models/application.py).

Used by: [backend/tests/test_large_workspace_scale.py](../../backend/tests/test_large_workspace_scale.py).

### [backend/app/db/seed_team.py](../../backend/app/db/seed_team.py)

Add ten fictional teammates (with optional shared password) and their applications to the seeded workspace, so team numbers and the Applications "Not applied" view can be tried with a realistic crowd: shared postings with several applicants and found-by credit, postings without descriptions, and a closed one. Idempotent; refuses non-development environments. Development/test only.

Entry points: `seed_team`, `TeamSeedResult`, `TEAMMATES`, `POSTINGS`, `main`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/models/application.py](../../backend/app/models/application.py) (additional imports in source).

Used by: [backend/tests/test_seed_team.py](../../backend/tests/test_seed_team.py).

### [backend/app/db/session.py](../../backend/app/db/session.py)

Cache the SQLAlchemy engine/session factory and yield one request session with guaranteed close. PostgreSQL statement and idle-transaction timeouts constrain long- running work.

Entry points: `get_engine`, `get_session_factory`, `get_db`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/routes/health.py](../../backend/app/api/routes/health.py), [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/commands/set_password.py](../../backend/app/commands/set_password.py) (additional imports in source).

### [backend/app/main.py](../../backend/app/main.py)

Build the FastAPI application and install its middleware, error handlers, health routes, and versioned API. Configuration is validated during lifespan startup; importing this module does not seed the database.

Entry points: `lifespan`, `create_app`.

Uses: [backend/app/api/router.py](../../backend/app/api/router.py), [backend/app/api/routes/health.py](../../backend/app/api/routes/health.py), [backend/app/core/body_limit.py](../../backend/app/core/body_limit.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py).

Used by: [backend/app/api/index.py](../../backend/app/api/index.py), [backend/tests/conftest.py](../../backend/tests/conftest.py), [backend/tests/test_ai_resume_tailor.py](../../backend/tests/test_ai_resume_tailor.py), [backend/tests/test_production_configuration.py](../../backend/tests/test_production_configuration.py).

### [backend/app/models/__init__.py](../../backend/app/models/__init__.py)

Import mapped model classes so shared SQLAlchemy metadata includes every table. Alembic imports this registry before inspecting the schema.

Uses: [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py), [backend/app/models/ai_quota.py](../../backend/app/models/ai_quota.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/auth_session.py](../../backend/app/models/auth_session.py), [backend/app/models/invitation.py](../../backend/app/models/invitation.py).

### [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py)

Map personal AI analysis results to application_ai_analyses, unique per application, requesting user, and prompt version. JSONB stores validated output together with provider/model provenance and, when the application had no description, the one the requester fetched or pasted.

Entry points: `ApplicationAiAnalysis`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/repositories/ai_analysis_repository.py](../../backend/app/repositories/ai_analysis_repository.py), [backend/app/schemas/ai_analysis.py](../../backend/app/schemas/ai_analysis.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py) (additional imports in source).

### [backend/app/models/ai_quota.py](../../backend/app/models/ai_quota.py)

Map persisted AI request reservations by scope, subject, and calendar window. services/ai_quota.py atomically increments these buckets across API workers.

Entry points: `AiQuotaBucket`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/ai_quota.py](../../backend/app/services/ai_quota.py), [backend/tests/test_job_posting_llm.py](../../backend/tests/test_job_posting_llm.py).

### [backend/app/models/application.py](../../backend/app/models/application.py)

Map job_applications, including ownership, workspace scope, salary constraints, duplicate URL uniqueness, indexes, and deletion attribution. API schemas describe the public representation separately.

Entry points: `JobApplication`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py) (additional imports in source).

### [backend/app/models/auth_session.py](../../backend/app/models/auth_session.py)

Map revocable server-side authentication sessions backing JWT pairs. Hashed refresh identifiers, expiration, revocation, and browser metadata allow rotation and session management.

Entry points: `AuthenticationSession`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py) (additional imports in source).

### [backend/app/models/invitation.py](../../backend/app/models/invitation.py)

Map invitations by workspace and email with inviter and response timestamps. An invitation remains pending until accepted, declined, or revoked; it does not immediately grant membership.

Entry points: `WorkspaceInvitation`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/repositories/workspace_repository.py](../../backend/app/repositories/workspace_repository.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py) (additional imports in source).

### [backend/app/models/job_board.py](../../backend/app/models/job_board.py)

Map one company's public board on a hiring system (Greenhouse or Lever) and the health of its downloads: the ETag for 304 caching, the classifier version that produced its postings, and consecutive failures. Only the sync may read or write boards.

Entry points: `JobBoard`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py), [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py).


### [backend/app/models/job_posting.py](../../backend/app/models/job_posting.py)

Map one downloaded software posting: its posting key (provider, board token and job number), title, place, plain-text description, the level, work arrangement and employment type the classifier read, and first-seen, last-seen and closed times. Any signed-in member may read postings; only the sync writes them.

Entry points: `JobPosting`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py).


### [backend/app/models/job_posting_insight.py](../../backend/app/models/job_posting_insight.py)

Map job_posting_insights: the AI's reading of one Jobs posting (skills, qualifications, responsibilities and any stated salary), tied to the description it came from. Shared by every member; only the reading service, which sets `app.posting_insights`, writes it.

Entry points: `JobPostingInsight`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/services/job_boards/reading.py](../../backend/app/services/job_boards/reading.py), [backend/tests/test_posting_ai.py](../../backend/tests/test_posting_ai.py).

### [backend/app/models/login_throttle.py](../../backend/app/models/login_throttle.py)

Map login-failure buckets for an email/source digest pair and progressive lock history. Digests avoid storing the typed email or address as counter keys.

Entry points: `LoginThrottleBucket`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/services/login_throttle.py](../../backend/app/services/login_throttle.py), [backend/tests/test_login_throttling.py](../../backend/tests/test_login_throttling.py) (additional imports in source).

### [backend/app/models/membership.py](../../backend/app/models/membership.py)

Map the unique user/workspace relationship, role, optional weekly goal, and removal timestamp. Removed memberships remain recorded while no longer granting workspace access.

Entry points: `WorkspaceMembership`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py) (additional imports in source).

### [backend/app/models/password_reset.py](../../backend/app/models/password_reset.py)

Map single-use password-reset token digests with expiration and consumption timestamps. Plaintext emailed reset secrets are not stored.

Entry points: `PasswordResetToken`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/password_reset_service.py](../../backend/app/services/password_reset_service.py) (additional imports in source).

### [backend/app/models/pending_registration.py](../../backend/app/models/pending_registration.py)

Map unverified signup details, a password hash, verification-token digest, and send/expiry state. Verification creates an active user and workspace through RegistrationService.

Entry points: `PendingRegistration`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py) (additional imports in source).

### [backend/app/models/posting_ai_analysis.py](../../backend/app/models/posting_ai_analysis.py)

Map posting_ai_analyses: one member's private résumé match for a Jobs posting, unique per posting, member and prompt version. Row security shows each row to its member only.

Entry points: `PostingAiAnalysis`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/services/posting_ai_service.py](../../backend/app/services/posting_ai_service.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py).

### [backend/app/models/posting_pass.py](../../backend/app/models/posting_pass.py)

Map one member's private "Not for me" on a teammate's posting, keyed by workspace, user, and normalized posting URL so every teammate record of that posting leaves the member's "Not applied" view. Row security limits each row to its own user.

Entry points: `PostingPass`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/repositories/application_repository.py](../../backend/app/repositories/application_repository.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py).

### [backend/app/models/rate_limit.py](../../backend/app/models/rate_limit.py)

Map shared fixed-window request counters keyed by a hashed identity. services/rate_limit.py performs atomic updates rather than keeping worker-local counters.

Entry points: `RateLimitCounter`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/services/rate_limit.py](../../backend/app/services/rate_limit.py), [backend/tests/test_purge.py](../../backend/tests/test_purge.py).

### [backend/app/models/resume.py](../../backend/app/models/resume.py)

Map one private resume profile per user, retaining extracted text, original filename, and parser warnings. Uploaded PDF bytes are not retained by the profile service.

Entry points: `UserResume`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/models/__init__.py](../../backend/app/models/__init__.py), [backend/app/repositories/resume_repository.py](../../backend/app/repositories/resume_repository.py), [backend/app/schemas/resume.py](../../backend/app/schemas/resume.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py) (additional imports in source).

### [backend/app/models/user.py](../../backend/app/models/user.py)

Map account identity, local password state, activity flags, and optional external identity fields. Google-related columns are preparation for a future integration, not a shipped sign-in flow.

Entry points: `User`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/commands/set_password.py](../../backend/app/commands/set_password.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py) (additional imports in source).

### [backend/app/models/workspace.py](../../backend/app/models/workspace.py)

Map a shared workspace and its soft-deletion state. Memberships and applications refer to this row; deleted workspaces are excluded from normal access.

Entry points: `Workspace`.

Uses: [backend/app/db/base.py](../../backend/app/db/base.py).

Used by: [backend/app/api/dependencies/workspace_access.py](../../backend/app/api/dependencies/workspace_access.py), [backend/app/db/seed.py](../../backend/app/db/seed.py), [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py), [backend/app/models/__init__.py](../../backend/app/models/__init__.py) (additional imports in source).

### [backend/app/repositories/ai_analysis_repository.py](../../backend/app/repositories/ai_analysis_repository.py)

Find a user's saved analysis for one application and prompt version. The service validates workspace visibility and decides when to generate or replace results.

Entry points: `AiAnalysisRepository`.

Uses: [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py).

Used by: [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py).

### [backend/app/repositories/application_repository.py](../../backend/app/repositories/application_repository.py)

Build workspace-scoped application queries, duplicate lookups, deleted-bin queries, bounded dashboard aggregates, paginated accountability rows, and the list's "not applied" and "passed" views (one row per posting) with their personal passes. Business authorization stays in ApplicationService and route dependencies.

Entry points: `ApplicationRepository`, `list_active`, `to_apply_count`, `passed_count`, `add_pass`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/posting_pass.py](../../backend/app/models/posting_pass.py), [backend/app/models/user.py](../../backend/app/models/user.py).

Used by: [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/application_service.py](../../backend/app/services/application_service.py).

### [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py)

Queries over job boards and postings: add missing seed boards, upsert a board's postings (reopening any that reappear), close what a complete download no longer lists, page through open postings with the Jobs page's filters and company counts, and read or save a posting's AI reading and a member's résumé match.

Entry points: `PostingRepository`.

Uses: [backend/app/models/job_board.py](../../backend/app/models/job_board.py), [backend/app/models/job_posting.py](../../backend/app/models/job_posting.py).

Used by: [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py), [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py), [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py).


### [backend/app/repositories/resume_repository.py](../../backend/app/repositories/resume_repository.py)

Find the private resume row belonging to one user. ResumeService owns upload validation, parsing, replacement, and transaction decisions.

Entry points: `ResumeRepository`.

Uses: [backend/app/models/resume.py](../../backend/app/models/resume.py).

Used by: [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/resume_service.py](../../backend/app/services/resume_service.py).

### [backend/app/repositories/workspace_repository.py](../../backend/app/repositories/workspace_repository.py)

Query accessible workspaces, active members, invitations, and admission counts. Workspace-row locking lets the service serialize member admission and enforce capacity under concurrency.

Entry points: `WorkspaceRepository`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/invitation.py](../../backend/app/models/invitation.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py), [backend/app/models/workspace.py](../../backend/app/models/workspace.py).

Used by: [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py).

### [backend/app/schemas/ai_analysis.py](../../backend/app/schemas/ai_analysis.py)

Validate the structured resume-tailoring result, the optional supplied job description in a generation request, and convert persisted analyses to API responses. Provider output must pass this schema before it is saved.

Entry points: `ResumeTailorResult`, `ResumeTailorRequest`, `ResumeTailorAnalysisResponse`.

Uses: [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py).

Used by: [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/ai_provider.py](../../backend/app/services/ai_provider.py).

### [backend/app/schemas/application.py](../../backend/app/schemas/application.py)

Define application create/patch/read contracts, salary and URL validation, autofill proposals, dashboard summaries, pagination, weekly goals, and deletion requests. PATCH fields are merged and revalidated by ApplicationService.

Entry points: `ApplicationCreate`, `JobPostingAutofillRequest`, `JobPostingAutofillFields`, `JobPostingSalaryOption`, `JobPostingAutofillResponse`, `ApplicationUpdate`, `ApplicationOwner`, `ApplicationResponse`, `Pagination`, `ApplicationListResponse`, `ApplicationOwnerSummary`, `ApplicationsOverTimePoint` (additional symbols in source).

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/user.py](../../backend/app/models/user.py), [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/services/application_service.py](../../backend/app/services/application_service.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/app/services/job_posting_extraction_validation.py](../../backend/app/services/job_posting_extraction_validation.py).

### [backend/app/schemas/auth.py](../../backend/app/schemas/auth.py)

Define login, signup, verification, password-reset, password-change, and session response payloads. Email normalization and input limits live at this API boundary.

Entry points: `SessionInfo`, `LoginRequest`, `ChangePasswordRequest`, `SignupRequest`, `SignupResponse`, `VerifyEmailRequest`, `VerifyEmailResponse`, `ResendVerificationRequest`, `ResendVerificationResponse`, `ForgotPasswordRequest`, `ForgotPasswordResponse`, `ResetPasswordRequest` (additional symbols in source).

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py).

### [backend/app/schemas/health.py](../../backend/app/schemas/health.py)

Define the small typed health response used by process and database readiness endpoints.

Entry points: `HealthResponse`.

Used by: [backend/app/api/routes/health.py](../../backend/app/api/routes/health.py).

### [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py)

Define strict evidence-linked job extraction facts and reviewed details, including separate salary bands and required/preferred qualifications. These contracts support the model-based extraction pipeline.

Entry points: `ExtractionModel`, `PostingEvidence`, `PostingFact`, `PostingLocation`, `PostingCompensation`, `PostingQualification`, `JobPostingExtraction`, `ReviewedCompensation`, `ReviewedQualification`, `JobPostingDetails`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/schemas/application.py](../../backend/app/schemas/application.py), [backend/app/services/job_posting_extraction_provider.py](../../backend/app/services/job_posting_extraction_provider.py), [backend/app/services/job_posting_extraction_validation.py](../../backend/app/services/job_posting_extraction_validation.py), [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py) (additional imports in source).

### [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py)

Response shapes for the Jobs page: posting summaries for the list, one posting with its description and AI reading (highlights and stated salary), the company filter's choices, and a member's résumé match for a posting.

Entry points: `PostingSummary`, `PostingDetail`, `PostingListResponse`.

Uses: [backend/app/schemas/application.py](../../backend/app/schemas/application.py).

Used by: [backend/app/api/routes/postings.py](../../backend/app/api/routes/postings.py), [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py).


### [backend/app/schemas/resume.py](../../backend/app/schemas/resume.py)

Describe resume parser status, warnings, upload extraction output, and safe profile responses. Persistence conversion avoids exposing PDF bytes.

Entry points: `ResumeProfileResponse`, `ResumeUploadResult`.

Uses: [backend/app/models/resume.py](../../backend/app/models/resume.py).

Used by: [backend/app/api/routes/profile.py](../../backend/app/api/routes/profile.py), [backend/app/services/resume_service.py](../../backend/app/services/resume_service.py).

### [backend/app/schemas/user.py](../../backend/app/schemas/user.py)

Describe the safe current-user response, personal data export (including résumé matches on Jobs postings), and password-confirmed deletion request. Secret authentication fields are excluded from the public profile.

Entry points: `DeleteAccountRequest`, `AccountExport`, `CurrentUserResponse`.

Uses: [backend/app/models/user.py](../../backend/app/models/user.py).

Used by: [backend/app/api/routes/users.py](../../backend/app/api/routes/users.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py).

### [backend/app/schemas/workspace.py](../../backend/app/schemas/workspace.py)

Describe workspace creation, memberships, role edits, invitations, inbox items, and paginated responses. Service authorization determines which fields and email addresses are visible.

Entry points: `WorkspaceSummary`, `WorkspaceListResponse`, `WorkspaceMemberUser`, `WorkspaceMember`, `Pagination`, `WorkspaceCreate`, `WorkspaceMemberListResponse`, `WorkspaceMemberRoleUpdate`, `WorkspaceInvitationCreate`, `WorkspaceInvitationResponse`, `WorkspaceInvitationListResponse`, `InvitationWorkspace` (additional symbols in source).

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/api/routes/invitations.py](../../backend/app/api/routes/invitations.py), [backend/app/api/routes/workspaces.py](../../backend/app/api/routes/workspaces.py), [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py).

### [backend/app/services/account_data.py](../../backend/app/services/account_data.py)

Coordinate account export and password-confirmed deletion with user/workspace locks. Export and deletion cover résumé matches on Jobs postings too. Deletion clears private data, revokes access, and anonymizes retained shared history while preventing removal of a sole active workspace owner.

Entry points: `lock_active_user`, `export_account`, `delete_account`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/db/row_security.py](../../backend/app/db/row_security.py).

Used by: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/api/routes/users.py](../../backend/app/api/routes/users.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/resume_service.py](../../backend/app/services/resume_service.py).

### [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py)

Generate or retrieve per-user resume analysis for a visible application. Resolve the job description (saved or supplied), run the shared match in resume_tailor.py, and save provider/model provenance.

Entry points: `ResumeTailorPrompt`, `AiAnalysisService`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/ai_analysis.py](../../backend/app/models/ai_analysis.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/user.py](../../backend/app/models/user.py).

Used by: [backend/app/api/routes/ai_analysis.py](../../backend/app/api/routes/ai_analysis.py), [backend/tests/test_openai_ai_provider.py](../../backend/tests/test_openai_ai_provider.py).

### [backend/app/services/ai_provider.py](../../backend/app/services/ai_provider.py)

Isolate resume-tailoring provider calls behind a protocol and an explicit unconfigured implementation. The OpenAI adapter bounds input/output, treats source text as data, requests structured output, and maps upstream failures.

Entry points: `ResumeTailorPrompt`, `AiProvider`, `UnconfiguredAiProvider`, `OpenAiResumeTailorProvider`, `estimate_tokens`, `strict_resume_tailor_schema`, `extract_response_text`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/schemas/ai_analysis.py](../../backend/app/schemas/ai_analysis.py).

Used by: [backend/app/api/dependencies/ai_provider.py](../../backend/app/api/dependencies/ai_provider.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/tests/test_openai_ai_provider.py](../../backend/tests/test_openai_ai_provider.py).

### [backend/app/services/ai_quota.py](../../backend/app/services/ai_quota.py)

Reserve daily user/workspace and monthly global AI capacity in PostgreSQL, in separate buckets for résumé tailoring, job autofill and reading Jobs postings. Reservations commit before provider calls.

Entry points: `reserve_ai_request`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/ai_quota.py](../../backend/app/models/ai_quota.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/tests/test_job_posting_llm.py](../../backend/tests/test_job_posting_llm.py).

### [backend/app/services/application_deadline.py](../../backend/app/services/application_deadline.py)

Work out what an application's posting says about its deadline: from the downloaded posting with the same link when there is one, including whether its board dropped it, otherwise from the saved description. Nothing is stored (ADR 0009).

Entry points: `application_deadline`.

Uses: [backend/app/services/job_boards/deadline.py](../../backend/app/services/job_boards/deadline.py), [backend/app/schemas/application.py](../../backend/app/schemas/application.py).

Used by: [backend/app/services/application_service.py](../../backend/app/services/application_service.py).

### [backend/app/services/application_service.py](../../backend/app/services/application_service.py)

Apply application ownership, duplicate URL, validation, moderation, deletion/restoration, and accountability rules. The repository handles SQL; this service controls mutations, commits, and response construction.

Entry points: `compute_week_streak`, `compute_day_streak`, `ApplicationService`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py), [backend/app/models/application.py](../../backend/app/models/application.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py).

### [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py)

Implement password login, rotating refresh tokens, revocation, and password changes over server-side sessions. HTTP routes handle cookie transport and commit outcomes, including failed-login counters and refresh-reuse revocation.

Entry points: `InvalidCredentialsError`, `InvalidSessionError`, `RefreshTokenReuseError`, `CurrentPasswordInvalidError`, `TokenPair`, `AuthenticationResult`, `normalize_email`, `AuthenticationService`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py), [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/commands/set_password.py](../../backend/app/commands/set_password.py), [backend/app/services/password_reset_service.py](../../backend/app/services/password_reset_service.py), [backend/tests/test_auth_service.py](../../backend/tests/test_auth_service.py) (additional imports in source).

### [backend/app/services/email_delivery.py](../../backend/app/services/email_delivery.py)

Define the replaceable email sender protocol and SMTP implementation for verification, login-pause, reset, and password-change messages. Links use the configured frontend base URL and secrets remain server-side.

Entry points: `EmailDeliveryError`, `EmailSender`, `SmtpEmailSender`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

Used by: [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/services/password_reset_service.py](../../backend/app/services/password_reset_service.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py) (additional imports in source).

### [backend/app/services/job_boards/__init__.py](../../backend/app/services/job_boards/__init__.py)

Package for Job Discovery's board downloads, classifier and sync.


### [backend/app/services/job_boards/classifier.py](../../backend/app/services/job_boards/classifier.py)

Rules (no AI) that read facts from a posting: whether the title names a software role, the level the title states (descriptions are ignored, per the skill-rule research), and remote or hybrid work. Bump `CLASSIFIER_VERSION` when a rule changes so the sync reclassifies every board.

Entry points: `classify`, `is_software_title`, `level_from_title`, `CLASSIFIER_VERSION`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py), [backend/tests/test_job_board_classifier.py](../../backend/tests/test_job_board_classifier.py).


### [backend/app/services/job_boards/deadline.py](../../backend/app/services/job_boards/deadline.py)

Read the application deadline a description states with rules, no AI ("Applications will be accepted until November 25, 2026"), ignoring ambiguous dates, and judge whether a listed posting is past its deadline or old enough that it may be closed. Neither closes a posting (ADR 0009).

Entry points: `deadline_from_text`, `deadline_sentence`, `availability`, `may_be_closed_before`, `StatedDeadline`, `MAY_BE_CLOSED_AFTER`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py), [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py), [backend/app/services/application_deadline.py](../../backend/app/services/application_deadline.py), [backend/app/services/job_posting_extraction_validation.py](../../backend/app/services/job_posting_extraction_validation.py), [backend/tests/test_job_board_deadline.py](../../backend/tests/test_job_board_deadline.py).

### [backend/app/services/job_boards/fetch.py](../../backend/app/services/job_boards/fetch.py)

Download one Greenhouse or Lever board and return a complete `BoardSnapshot` or a named `BoardFailure`, never a partial list. Sends the stored ETag, tries Lever's EU host after a 404, treats 429, 5xx, timeouts and odd bodies as temporary, refuses tokens that could change the URL, and turns HTML descriptions into plain text.

Entry points: `fetch_board`, `html_to_text`, `BoardSnapshot`, `BoardFailure`, `RawPosting`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py), [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py), [backend/tests/test_job_board_fetch.py](../../backend/tests/test_job_board_fetch.py).


### [backend/app/services/job_boards/reading.py](../../backend/app/services/job_boards/reading.py)

Turn a downloaded posting into the section document autofill's AI reads (bullets become list items), decide whether a saved reading is current, and convert the checked reading into saved highlights, the salary (the rules' range first, the AI's as the fallback) and the API shape.

Entry points: `posting_document`, `is_current`, `highlights_from_details`, `reading_salary`, `stated_salary`, `insight_response`, `READING_VERSION`.

Uses: [backend/app/services/job_boards/salary.py](../../backend/app/services/job_boards/salary.py), [backend/app/services/job_posting_document.py](../../backend/app/services/job_posting_document.py), [backend/app/services/job_posting_extraction_provider.py](../../backend/app/services/job_posting_extraction_provider.py), [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py).

Used by: [backend/app/services/posting_ai_service.py](../../backend/app/services/posting_ai_service.py), [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py).

### [backend/app/services/job_boards/salary.py](../../backend/app/services/job_boards/salary.py)

Read the pay range a posting states with rules, no AI: "$212,000—$265,000 USD" under an "Annual Salary Range" heading, "Estimated annual salary of $166,000 - $208,000", "$29 to $46 per hour". One range per location becomes a span, US dollars win over other currencies, and a period is taken only from words on the pay line or the short heading above it, never guessed. Bonus, stipend and funding amounts are skipped.

Entry points: `salary_from_text`, `StatedSalary`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/services/job_boards/reading.py](../../backend/app/services/job_boards/reading.py).

### [backend/app/services/job_boards/seed.py](../../backend/app/services/job_boards/seed.py)

The 14 job boards ApplyHuddle starts with (13 Greenhouse, 1 Lever), taken from Resume Skill Builder and checked on 2026-12-15.

Entry points: `SEED_BOARDS`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py).

Used by: [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py).


### [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py)

Record one board download: store its software postings, close the ones a complete snapshot no longer lists, keep failures from closing anything, and track board health. Also paces requests a second apart per host.

Entry points: `record_board_result`, `ensure_seed_boards`, `usable_etag`, `HostPacer`, `BoardOutcome`.

Uses: [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/services/job_boards/classifier.py](../../backend/app/services/job_boards/classifier.py), [backend/app/services/job_boards/fetch.py](../../backend/app/services/job_boards/fetch.py), [backend/app/services/job_boards/seed.py](../../backend/app/services/job_boards/seed.py).

Used by: [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py), [backend/tests/test_job_postings.py](../../backend/tests/test_job_postings.py).


### [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py)

Safely fetch a public job posting and propose form fields without saving an application. URL/address validation, pinned DNS connections, redirect/body/deadline limits, and evidence-sensitive extraction protect this untrusted-input boundary.

Entry points: `ExtractedSalary`, `FieldCandidate`, `ExtractionResult`, `PostingFetchTarget`, `PinnedJobPostingTransport`, `SafeHttpJobPostingFetcher`, `JobPostingAutofillService`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py), [backend/app/schemas/application.py](../../backend/app/schemas/application.py).

Used by: [backend/app/api/routes/applications.py](../../backend/app/api/routes/applications.py), [backend/scripts/check_job_posting_llm.py](../../backend/scripts/check_job_posting_llm.py), [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py), [backend/tests/test_autofill_eligibility.py](../../backend/tests/test_autofill_eligibility.py) (additional imports in source).

### [backend/app/services/job_posting_document.py](../../backend/app/services/job_posting_document.py)

Prepare a deduplicated, section-addressable posting document from HTML and structured metadata. Size checks and content hashing support model extraction with references back to original evidence.

Entry points: `PostingSection`, `PostingDocument`, `prepare_posting_document`, `collect`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py).

Used by: [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/app/services/job_posting_extraction_provider.py](../../backend/app/services/job_posting_extraction_provider.py), [backend/app/services/job_posting_extraction_validation.py](../../backend/app/services/job_posting_extraction_validation.py), [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py) (additional imports in source).

### [backend/app/services/job_posting_extraction_provider.py](../../backend/app/services/job_posting_extraction_provider.py)

Request strict evidence-linked job extraction through an asynchronous OpenAI adapter. Provider instructions separate untrusted page text from extraction rules and map incomplete or invalid output to domain errors.

Entry points: `JobPostingExtractionProvider`, `extraction_input`, `OpenAiJobPostingExtractionProvider`, `close_extraction_provider`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py), [backend/app/services/job_posting_document.py](../../backend/app/services/job_posting_document.py).

Used by: [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/scripts/check_job_posting_llm.py](../../backend/scripts/check_job_posting_llm.py), [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py), [backend/tests/test_job_posting_llm.py](../../backend/tests/test_job_posting_llm.py).

### [backend/app/services/job_posting_extraction_validation.py](../../backend/app/services/job_posting_extraction_validation.py)

Validate model extraction against original document sections before proposing form fields. Reject unverifiable or inferred facts, keep distinct compensation/location evidence separate, and return review details without saving an application.

Entry points: `normalize_evidence`, `validate_posting_extraction`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/schemas/application.py](../../backend/app/schemas/application.py), [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py), [backend/app/services/job_posting_document.py](../../backend/app/services/job_posting_document.py).

Used by: [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py).

### [backend/app/services/login_throttle.py](../../backend/app/services/login_throttle.py)

Sign-in throttling that a stranger can't use to lock someone out (SEC-03). Failed attempts are counted per *source*, not per account: - a recognised device (a browser carrying a valid device cookie for the   account, see app/core/device_cookie.py), or - otherwise the client IP. So someone hammering your email from their machine only slows themselves down. Attempts from unrecognised devices are also counted together in an account-wide "untrusted" backstop with a higher limit, which catches guessing spread across many IPs. When that trips it pauses unrecognised devices only, so browsers you already use keep working, and you get one email about it. Locks grow progressively (1, 2, 4, 8 … minutes, capped) and a lock that has run out starts a fresh count, so one typo afterwards doesn't re-lock (SEC-19). Buckets are keyed by the typed email, whether or not an account exists, so throttling behaves the same for unknown emails and reveals nothing.

Entry points: `LoginSource`, `LoginThrottledError`, `FailureOutcome`, `lock_duration`, `count_failure`, `LoginThrottle`.

Uses: [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/login_throttle.py](../../backend/app/models/login_throttle.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/services/account_data.py](../../backend/app/services/account_data.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py), [backend/tests/test_login_throttling.py](../../backend/tests/test_login_throttling.py).

### [backend/app/services/password_reset_service.py](../../backend/app/services/password_reset_service.py)

Forgot-password flow (SEC-10). request_reset() emails a single-use link valid for PASSWORD_RESET_MINUTES, but only if an active account with a password exists. Callers always answer the same way, so the endpoint doesn't reveal which emails have accounts. reset() checks the token, applies the password policy, sets the new password (revoking every session and lifting any sign-in throttle), uses up all of the user's outstanding reset links, and emails a notice.

Entry points: `InvalidResetTokenError`, `PasswordResetService`.

Uses: [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/password_reset.py](../../backend/app/models/password_reset.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py).

### [backend/app/services/posting_ai_service.py](../../backend/app/services/posting_ai_service.py)

Bring Applications' two AI features to Jobs postings: read a posting once for everyone (same prompt and evidence checks as autofill, on the smaller `openai_posting_reading_model`, salary by rules first, its own quota bucket, in-flight readings shared in the process) and run a member's private résumé match.

Entry points: `PostingAiService.read`, `PostingAiService.get_match`, `PostingAiService.run_match`.

Uses: [backend/app/services/job_boards/reading.py](../../backend/app/services/job_boards/reading.py), [backend/app/services/resume_tailor.py](../../backend/app/services/resume_tailor.py), [backend/app/services/ai_quota.py](../../backend/app/services/ai_quota.py), [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py).

Used by: [backend/app/api/routes/postings.py](../../backend/app/api/routes/postings.py).

### [backend/app/services/posting_service.py](../../backend/app/services/posting_service.py)

Serve the Jobs page: one page of open postings with pagination and the company filter's choices, or one open posting with its description and, when current, its AI reading (404 once it has closed).

Entry points: `PostingService`.

Uses: [backend/app/repositories/posting_repository.py](../../backend/app/repositories/posting_repository.py), [backend/app/schemas/posting.py](../../backend/app/schemas/posting.py).

Used by: [backend/app/api/routes/postings.py](../../backend/app/api/routes/postings.py).


### [backend/app/services/rate_limit.py](../../backend/app/services/rate_limit.py)

Request rate limits shared by every API worker (SEC-02). Counts live in Postgres, in fixed windows aligned to the clock, so limits hold across processes without extra infrastructure. Each limit counts one thing: an IP address, an email address, a user or a session. Keys are stored as keyed hashes. Limits are written like "10/minute" in Settings, and switched off with RATE_LIMITS_ENABLED=false (the test suite does this by default).

Entry points: `Rate`, `parse_rate`, `window_start`, `rate_limited`, `enforce`.

Uses: [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py).

Used by: [backend/app/api/dependencies/rate_limits.py](../../backend/app/api/dependencies/rate_limits.py), [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/api/routes/profile.py](../../backend/app/api/routes/profile.py), [backend/tests/test_rate_limits.py](../../backend/tests/test_rate_limits.py).

### [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py)

Persist pending signup with hashed credentials/token, send or resend verification, and consume verification links idempotently. Verification creates a fallback owner workspace; workspace invitations still require explicit acceptance.

Entry points: `RegistrationService`, `InvalidVerificationTokenError`.

Uses: [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py), [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py).

### [backend/app/services/resume_service.py](../../backend/app/services/resume_service.py)

Validate capped PDF uploads, extract bounded text, report parser/ATS warnings, and replace a user's private resume profile. Parsing checks pages, text length, and a cooperative time budget; original PDF bytes are not persisted.

Entry points: `ResumeService`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/resume.py](../../backend/app/models/resume.py), [backend/app/models/user.py](../../backend/app/models/user.py), [backend/app/repositories/resume_repository.py](../../backend/app/repositories/resume_repository.py).

Used by: [backend/app/api/routes/profile.py](../../backend/app/api/routes/profile.py), [backend/tests/test_resume_upload_limits.py](../../backend/tests/test_resume_upload_limits.py).

### [backend/app/services/resume_tailor.py](../../backend/app/services/resume_tailor.py)

Run one résumé match: check the member's résumé, reserve tailoring quota, call the provider and validate the result. Applications and Jobs share it; each saves the result its own way.

Entry points: `run_resume_tailor`, `ResumeTailorPrompt`, `PROMPT_VERSION`.

Uses: [backend/app/repositories/resume_repository.py](../../backend/app/repositories/resume_repository.py), [backend/app/services/ai_quota.py](../../backend/app/services/ai_quota.py), [backend/app/schemas/ai_analysis.py](../../backend/app/schemas/ai_analysis.py).

Used by: [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/posting_ai_service.py](../../backend/app/services/posting_ai_service.py).

### [backend/app/services/signup_abuse.py](../../backend/app/services/signup_abuse.py)

Share signup/resend budgets across workers and validate the Turnstile signup challenge. IP request limits and recipient-domain delivery limits protect distinct parts of the email flow.

Entry points: `limit_verification_request`, `reserve_verification_delivery`, `verify_signup_challenge`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py).

Used by: [backend/app/api/routes/auth.py](../../backend/app/api/routes/auth.py), [backend/app/services/registration_service.py](../../backend/app/services/registration_service.py).

### [backend/app/services/workspace_service.py](../../backend/app/services/workspace_service.py)

Enforce workspace ownership, invitation lifecycle, member caps, role management, email visibility, and soft deletion. Membership admission locks the workspace before counting or inserting members.

Entry points: `WorkspaceService`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/db/row_security.py](../../backend/app/db/row_security.py).

Used by: [backend/app/api/routes/invitations.py](../../backend/app/api/routes/invitations.py), [backend/app/api/routes/workspaces.py](../../backend/app/api/routes/workspaces.py), [backend/tests/test_member_cap_concurrency.py](../../backend/tests/test_member_cap_concurrency.py).

## Backend tests and fixtures

63 files.

### [backend/tests/conftest.py](../../backend/tests/conftest.py)

Configure isolated PostgreSQL test fixtures, apply migrations, and override request sessions. Each test uses an outer rollback transaction with savepoint-joining sessions, so service commits do not leak fixture data between tests.

Entry points: `migrated_test_database`, `database_connection`, `database_session`, `api_client`, `shared_workspace`, `active_member`, `second_active_member`.

Uses: [backend/app/api/dependencies/current_user.py](../../backend/app/api/dependencies/current_user.py), [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/main.py](../../backend/app/main.py), [backend/app/models/membership.py](../../backend/app/models/membership.py).

### [backend/tests/fixtures/job_postings/affirm_regional_salary.html](../../backend/tests/fixtures/job_postings/affirm_regional_salary.html)

Regional compensation and prior-internship-experience sample; ensures unrelated employment/benefit evidence does not classify the current role. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/ashby.html](../../backend/tests/fixtures/job_postings/ashby.html)

Ashby embedded-job-data sample for title/company/location/description extraction. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/employer.html](../../backend/tests/fixtures/job_postings/employer.html)

Generic employer page sample for main-content and metadata extraction fallback. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/greenhouse.html](../../backend/tests/fixtures/job_postings/greenhouse.html)

Greenhouse posting sample for company/title, complete locations, description, and compensation evidence. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/indeed_detail.html](../../backend/tests/fixtures/job_postings/indeed_detail.html)

Indeed selected-job detail sample; distinct from unrelated recommendations/search results. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/lever.html](../../backend/tests/fixtures/job_postings/lever.html)

Lever posting sample that keeps company and role title in the right fields. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/linkedin.html](../../backend/tests/fixtures/job_postings/linkedin.html)

LinkedIn page sample used to identify the requested public posting. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/linkedin_guest.html](../../backend/tests/fixtures/job_postings/linkedin_guest.html)

LinkedIn public guest-detail sample for job fields without authenticated page navigation. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/workday.html](../../backend/tests/fixtures/job_postings/workday.html)

Workday HTML sample for posting extraction and JavaScript-shell warning behavior. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/fixtures/job_postings/workday_cxs.json](../../backend/tests/fixtures/job_postings/workday_cxs.json)

Workday public job-data API sample, converted into a bounded structured posting document by the fetcher. Read with test_job_posting_autofill.py and the extraction service.

### [backend/tests/test_abuse_caps.py](../../backend/tests/test_abuse_caps.py)

SEC-18: caps on workspaces per owner and pending invitations per workspace.

Behavior examples: `test_one_person_can_only_own_so_many_workspaces`, `test_deleted_workspaces_free_up_the_allowance`, `test_a_workspace_can_only_have_so_many_invitations_waiting`.

Entry points: `caps`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py).

### [backend/tests/test_account_data.py](../../backend/tests/test_account_data.py)

Exercise requester-only export, password/sole-owner deletion checks, and anonymization of retained history. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_account_export_only_contains_requesters_data`, `test_sole_owner_and_wrong_password_block_account_deletion`, `test_account_deletion_clears_private_data_and_anonymizes_shared_history`.

Entry points: `login`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/application.py](../../backend/app/models/application.py).

### [backend/tests/test_ai_resume_tailor.py](../../backend/tests/test_ai_resume_tailor.py)

Exercise per-user analysis generation, readiness errors, schema validation, unconfigured providers, and durable quota windows. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_tailor_quota_rejects_21st_request_and_resets_at_utc_midnight`, `test_monthly_quota_rolls_back_partial_reservations`, `test_application_owner_can_generate_and_fetch_resume_tailor_analysis`, `test_workspace_member_can_tailor_resume_for_another_members_application`.

Entry points: `FakeAiProvider`, `MalformedAiProvider`, `fake_ai_provider`, `create_application`, `upload_resume`.

Uses: [backend/app/api/dependencies/ai_provider.py](../../backend/app/api/dependencies/ai_provider.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/main.py](../../backend/app/main.py).

### [backend/tests/test_alembic_configuration.py](../../backend/tests/test_alembic_configuration.py)

Exercise migration URL configuration rather than an unrelated hard-coded connection. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_alembic_uses_database_url_from_application_settings`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/db/alembic.py](../../backend/app/db/alembic.py).

### [backend/tests/test_application_creation.py](../../backend/tests/test_application_creation.py)

Exercise authenticated ownership, required application data, and database-safe salary values. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_active_member_can_create_an_owned_application`, `test_application_creation_rejects_an_invalid_salary_currency_code`, `test_application_creation_rejects_salary_outside_database_precision`.

### [backend/tests/test_application_deadline.py](../../backend/tests/test_application_deadline.py)

Check that applications report their posting's deadline from the saved description or the downloaded posting, follow edits, and say when the job's board dropped it.

Behavior examples: `test_the_saved_description_states_the_deadline`, `test_the_job_board_outranks_the_saved_description`, `test_a_job_its_board_dropped_is_closed_until_it_is_listed_again`.

Uses: [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py).

### [backend/tests/test_application_lifecycle.py](../../backend/tests/test_application_lifecycle.py)

Exercise owner edits, owner/admin moderation, deleting-user restoration, and scoped permanent deletion. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_only_the_owner_can_change_and_restore_an_application`, `test_owner_must_restore_a_deleted_duplicate_posting`, `test_owner_can_list_their_deleted_applications`, `test_workspace_owner_can_moderate_another_members_application`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_application_listing.py](../../backend/tests/test_application_listing.py)

Exercise shared active application visibility for active workspace members. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_active_members_can_view_shared_active_applications`.

### [backend/tests/test_application_queries.py](../../backend/tests/test_application_queries.py)

Exercise literal search escaping, filtering/sorting/pagination, ownership, and merged PATCH validation. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_application_search_treats_wildcards_as_literals`, `test_application_list_filters_sorts_and_paginates`, `test_application_list_filters_by_owner`, `test_owner_can_partially_update_an_active_application`.

### [backend/tests/test_application_summary.py](../../backend/tests/test_application_summary.py)

Exercise active workspace dashboard totals and breakdowns. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_workspace_member_can_view_active_application_summary`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_auth_service.py](../../backend/tests/test_auth_service.py)

Exercise password login creating the server-side session that backs a JWT pair. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_successful_login_creates_a_server_side_session`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py).

### [backend/tests/test_breached_passwords.py](../../backend/tests/test_breached_passwords.py)

SEC-24: passwords exposed in known breaches are refused.

Behavior examples: `test_only_a_five_character_hash_prefix_leaves_the_server`, `test_unbreached_and_padding_entries_count_as_safe`, `test_breached_passwords_are_refused`, `test_an_outage_fails_open`.

Entry points: `sha1`, `FakeHibp`, `hibp`, `signup`, `NoMail`.

Uses: [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/core/breached_passwords.py](../../backend/app/core/breached_passwords.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py).

### [backend/tests/test_current_user.py](../../backend/tests/test_current_user.py)

Exercise safe authenticated profile responses and inactive-account rejection. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_current_user_returns_safe_profile`, `test_inactive_user_is_rejected`.

### [backend/tests/test_database_roles.py](../../backend/tests/test_database_roles.py)

SEC-12: least-privilege roles, a separate migration URL, and timeouts.

Behavior examples: `test_the_app_role_can_use_data_but_not_change_the_schema`, `test_tables_the_migrator_creates_are_usable_by_the_app`, `test_running_twice_is_safe`, `test_alembic_prefers_the_migration_url`.

Entry points: `roles`.

Uses: [backend/app/commands/create_db_roles.py](../../backend/app/commands/create_db_roles.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/db/alembic.py](../../backend/app/db/alembic.py), [backend/app/db/session.py](../../backend/app/db/session.py).

### [backend/tests/test_email_delivery.py](../../backend/tests/test_email_delivery.py)

Exercise SMTP STARTTLS and configured app-password authentication through a recording fake. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_google_smtp_sender_uses_starttls_and_app_password`.

Entry points: `RecordingSmtp`.

### [backend/tests/test_health.py](../../backend/tests/test_health.py)

Exercise process liveness and database readiness endpoints. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_health_endpoints_report_process_and_database_readiness`.

### [backend/tests/test_job_board_classifier.py](../../backend/tests/test_job_board_classifier.py)

Check the Job Discovery classifier against real titles from the seed boards: software roles kept, sales, support, hardware and other roles dropped, levels read from the title, and remote or hybrid read from the location unless the board states it.

Behavior examples: `test_software_roles_are_kept`, `test_other_roles_are_dropped`, `test_level_comes_from_the_title`.

Uses: [backend/app/services/job_boards/classifier.py](../../backend/app/services/job_boards/classifier.py).


### [backend/tests/test_job_board_deadline.py](../../backend/tests/test_job_board_deadline.py)

Check the deadline rules against sentences real postings use, dates that must not be guessed, and when a posting counts as past its deadline or possibly closed.

Behavior examples: `test_reads_stated_deadlines`, `test_states_no_deadline_rather_than_guessing`, `test_availability`.

Uses: [backend/app/services/job_boards/deadline.py](../../backend/app/services/job_boards/deadline.py).

### [backend/tests/test_job_board_fetch.py](../../backend/tests/test_job_board_fetch.py)

Check board downloads with faked responses (no network): complete snapshots, 304 for an unchanged board, Lever's EU fallback, failures that are never empty boards, refused tokens, plain-text descriptions, and request pacing.

Behavior examples: `test_a_greenhouse_board_becomes_a_complete_snapshot`, `test_a_board_is_missing_only_when_every_host_says_404`, `test_server_errors_timeouts_and_odd_bodies_are_failures_not_empty_boards`.

Uses: [backend/app/services/job_boards/fetch.py](../../backend/app/services/job_boards/fetch.py), [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py).


### [backend/tests/test_job_board_salary.py](../../backend/tests/test_job_board_salary.py)

Check the salary rules against the formats real board postings use: headings that name the period, the period on the pay line, ranges with no period (kept, not guessed), other currencies, one range per location, and bonus, stipend, funding and nonsense ranges that are not pay.

Behavior examples: `test_reads_the_stated_range`, `test_one_range_per_location_becomes_a_span`, `test_us_dollars_win_over_other_currencies`, `test_no_salary_when_none_is_stated`.

Uses: [backend/app/services/job_boards/salary.py](../../backend/app/services/job_boards/salary.py).

### [backend/tests/test_job_posting_autofill.py](../../backend/tests/test_job_posting_autofill.py)

Exercise posting identity, provider markup, salary/location evidence, safe public fetching, DNS pinning, and request/body limits. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_greenhouse_matching_salary_bands_supply_currency_and_period`, `test_greenhouse_deduplicates_complete_locations`, `test_workday_office_flexible_is_hybrid`, `test_workday_salary_in_selected_description_is_read`.

Entry points: `restore_autofill_service`, `RecordingStream`, `mock_fetch_network`, `autofill_request`.

Uses: [backend/app/models/user.py](../../backend/app/models/user.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py).

### [backend/tests/test_job_posting_llm.py](../../backend/tests/test_job_posting_llm.py)

Exercise evidence-linked model extraction, distinct compensation bands, required/preferred qualifications, caching, concurrency, quota reservations, and provider failures. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_llm_preserves_salary_without_period_locations_and_preferred_qualifications`, `test_document_preserves_structured_description_and_omits_scripts_and_recommendations`, `test_document_rejects_oversize_instead_of_silently_losing_sections`, `test_document_keeps_text_outside_paragraph_tags_and_screening_questions`.

Entry points: `output_for`, `FakeProvider`, `run`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/models/ai_quota.py](../../backend/app/models/ai_quota.py), [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py), [backend/app/services/ai_quota.py](../../backend/app/services/ai_quota.py).

### [backend/tests/test_job_postings.py](../../backend/tests/test_job_postings.py)

Check how downloads are recorded (only software stored, missing postings closed, failures never close, reappearing postings reopen), the sync command, the postings API and its filters, and the row security that lets members read postings while only the sync writes them.

Behavior examples: `test_a_later_snapshot_closes_what_it_no_longer_lists`, `test_a_failed_download_never_closes_postings`, `test_jobs_list_filters`, `test_members_read_postings_but_only_the_sync_writes_them`.

Uses: [backend/app/commands/sync_job_boards.py](../../backend/app/commands/sync_job_boards.py), [backend/app/services/job_boards/sync.py](../../backend/app/services/job_boards/sync.py), [backend/tests/test_workspace_rls.py](../../backend/tests/test_workspace_rls.py).


### [backend/tests/test_large_workspace_scale.py](../../backend/tests/test_large_workspace_scale.py)

Scale smoke test: a 1k-member workspace stays bounded and paginated. Validates the Milestone 6 guarantees end-to-end against a large workspace: the summary payload is bounded regardless of member count, per-member data is served through pagination, and the dashboard's data needs are met by a small, fixed number of requests (summary + team-accountability), not a per-member fan-out.

Behavior examples: `test_large_workspace_summary_is_bounded_and_paginated`.

Uses: [backend/app/db/seed_scale.py](../../backend/app/db/seed_scale.py).

### [backend/tests/test_login_throttling.py](../../backend/tests/test_login_throttling.py)

SEC-03: sign-in throttling that a stranger can't use to lock someone out.

Behavior examples: `test_an_attacker_on_one_ip_cannot_lock_the_owner_out`, `test_guessing_spread_across_ips_pauses_only_unrecognised_devices`, `test_the_owner_is_emailed_at_most_once_a_day`, `test_unknown_emails_are_throttled_exactly_like_real_ones`.

Entry points: `Clock`, `clock`, `member`, `sign_in`, `fail`, `throttled`, `bucket`, `RecordingEmailSender`.

Uses: [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/core/device_cookie.py](../../backend/app/core/device_cookie.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/models/login_throttle.py](../../backend/app/models/login_throttle.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py).

### [backend/tests/test_logout.py](../../backend/tests/test_logout.py)

Exercise server-side revocation even when the access token has expired. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_logout_revokes_session_without_a_live_access_token`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/models/auth_session.py](../../backend/app/models/auth_session.py).

### [backend/tests/test_member_cap.py](../../backend/tests/test_member_cap.py)

Exercise capacity enforcement when inviting and accepting. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_invite_is_blocked_when_member_cap_is_reached`, `test_accept_is_blocked_when_member_cap_is_reached`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/models/invitation.py](../../backend/app/models/invitation.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_member_cap_concurrency.py](../../backend/tests/test_member_cap_concurrency.py)

Exercise serialized concurrent invitation acceptance at the workspace member limit. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_concurrent_acceptances_never_exceed_the_member_cap`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/db/session.py](../../backend/app/db/session.py), [backend/app/models/invitation.py](../../backend/app/models/invitation.py).

### [backend/tests/test_member_email_visibility.py](../../backend/tests/test_member_email_visibility.py)

SEC-16: only owners and admins see (or search) other members' emails.

Behavior examples: `test_owners_see_every_members_email`, `test_plain_members_see_only_their_own_email`, `test_plain_members_cannot_probe_emails_by_searching`.

Entry points: `plain_member`, `members`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_member_pagination.py](../../backend/tests/test_member_pagination.py)

Exercise member pages, name search, total counts, and page-size bounds. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_members_are_paginated_with_member_count`, `test_members_search_filters_but_member_count_is_total`, `test_members_reject_oversized_page_size`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_my_week.py](../../backend/tests/test_my_week.py)

Exercise weekly goals, day/week streak boundaries, oldest open application, and personal totals. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_my_week_reports_this_week_count_and_unset_goal`, `test_setting_weekly_goal_persists_and_is_reflected`, `test_invalid_weekly_goal_is_rejected`, `test_streak_is_one_when_only_current_week_meets_goal`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_my_week_long_streak.py](../../backend/tests/test_my_week_long_streak.py)

Exercise complete streak history even when the recent sparkline is bounded. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_incomplete_current_week_preserves_the_full_completed_week_streak`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/application.py](../../backend/app/models/application.py).

### [backend/tests/test_openai_ai_provider.py](../../backend/tests/test_openai_ai_provider.py)

Exercise structured provider requests, prompt escaping, input bounds, invalid responses, and upstream error mapping. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_openai_provider_requests_structured_resume_tailor_output`, `test_openai_provider_escapes_prompt_blocks_and_strips_controls`, `test_openai_provider_rejects_oversized_input_before_api_call`, `test_openai_provider_maps_invalid_json_to_provider_error`.

Entry points: `FakeResponses`, `FakeClient`, `prompt`, `valid_result`, `provider`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/services/ai_analysis_service.py](../../backend/app/services/ai_analysis_service.py), [backend/app/services/ai_provider.py](../../backend/app/services/ai_provider.py).

### [backend/tests/test_password_reset.py](../../backend/tests/test_password_reset.py)

SEC-10: a secure forgot-password flow.

Behavior examples: `test_a_reset_link_sets_a_new_password`, `test_unknown_emails_get_the_same_answer_and_no_email`, `test_a_link_works_only_once`, `test_expired_links_are_refused`.

Entry points: `RecordingEmailSender`, `mail`, `member`, `forgot`, `reset`, `login`.

Uses: [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/password_reset.py](../../backend/app/models/password_reset.py).

### [backend/tests/test_passwords.py](../../backend/tests/test_passwords.py)

Exercise Argon2 verification and password policy preserving the user's exact spaces and Unicode. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_argon2_hash_verifies_the_original_unicode_password`, `test_password_policy_preserves_spaces_and_rejects_short_passwords`.

Uses: [backend/app/core/passwords.py](../../backend/app/core/passwords.py).

### [backend/tests/test_posting_ai.py](../../backend/tests/test_posting_ai.py)

Jobs postings get Applications' AI: a posting is read once for every member and again when its description changes, the salary comes from rules when the reading misses it, readings use their own quota and need membership, only the reading service writes readings, and résumé matches are private, replaceable and covered by account export and deletion.

Entry points: `test_reading_a_posting_finds_what_it_asks_for_and_its_salary`, `test_a_posting_is_read_once_for_every_member`, `test_a_match_is_private_to_its_member`.

### [backend/tests/test_production_configuration.py](../../backend/tests/test_production_configuration.py)

SEC-04: production refuses to start with unsafe settings.

Behavior examples: `test_a_safe_production_configuration_starts`, `test_unsafe_production_settings_refuse_to_start`, `test_environment_must_be_set_explicitly`, `test_secret_strength_rules`.

Entry points: `production`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/main.py](../../backend/app/main.py).

### [backend/tests/test_purge.py](../../backend/tests/test_purge.py)

SEC-14: the purge job removes only data past its retention.

Behavior examples: `test_purge_removes_only_rows_past_retention`, `test_purge_is_safe_to_run_again`, `test_deleted_applications_are_purged_only_when_enabled`.

Entry points: `seeded`.

Uses: [backend/app/commands/purge.py](../../backend/app/commands/purge.py), [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/auth_session.py](../../backend/app/models/auth_session.py).

### [backend/tests/test_rate_limits.py](../../backend/tests/test_rate_limits.py)

SEC-02: request rate limits for auth and expensive endpoints.

Behavior examples: `test_rates_parse_and_windows_align`, `test_one_ip_cannot_spray_logins_across_many_emails`, `test_resending_to_one_email_is_capped_whatever_the_ip`, `test_limits_reset_when_the_window_turns_over`.

Entry points: `limits`, `Clock`, `assert_rate_limited`.

Uses: [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/services/rate_limit.py](../../backend/app/services/rate_limit.py).

### [backend/tests/test_registration.py](../../backend/tests/test_registration.py)

Exercise pending signup, challenge/email budgets, verification, idempotency, resend cooldowns, and retryable mail failures. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_verification_limits_share_ip_budget_between_signup_and_resend`, `test_domain_delivery_limit_keeps_resend_response_generic`, `test_signup_requires_valid_challenge_before_sending`, `test_signup_persists_pending_registration_and_sends_verification_email`.

Entry points: `RecordingEmailSender`, `FailingEmailSender`.

Uses: [backend/app/api/dependencies/email_delivery.py](../../backend/app/api/dependencies/email_delivery.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/pending_registration.py](../../backend/app/models/pending_registration.py), [backend/app/services/email_delivery.py](../../backend/app/services/email_delivery.py).

### [backend/tests/test_resume_profile.py](../../backend/tests/test_resume_profile.py)

Exercise PDF validation, text-only persistence, replacement, and deletion. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_user_can_upload_pdf_resume_and_store_extracted_text_only`, `test_user_can_replace_and_delete_their_resume`, `test_resume_upload_rejects_non_pdf_files`, `test_resume_upload_rejects_unreadable_pdf`.

Entry points: `resume_pdf_bytes`.

Uses: [backend/app/models/resume.py](../../backend/app/models/resume.py).

### [backend/tests/test_resume_upload_limits.py](../../backend/tests/test_resume_upload_limits.py)

SEC-06: résumé uploads and PDF parsing are bounded.

Behavior examples: `test_bodies_over_the_api_limit_are_refused_before_reading`, `test_streamed_bodies_are_cut_off_at_the_limit`, `test_uploads_over_three_megabytes_are_refused`, `test_a_renamed_non_pdf_is_refused`.

Entry points: `pdf_with_pages`, `upload`.

Uses: [backend/app/core/body_limit.py](../../backend/app/core/body_limit.py), [backend/app/services/resume_service.py](../../backend/app/services/resume_service.py).

### [backend/tests/test_security_events.py](../../backend/tests/test_security_events.py)

SEC-08: security events are logged as structured JSON without secrets.

Behavior examples: `test_a_successful_sign_in_is_logged_with_request_context`, `test_failures_log_a_pseudonym_never_the_email_or_password`, `test_refresh_token_reuse_raises_a_warning`, `test_password_changes_are_logged`.

Entry points: `Capture`, `log`, `member`, `login`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/core/security_events.py](../../backend/app/core/security_events.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/models/membership.py](../../backend/app/models/membership.py).

### [backend/tests/test_seed_team.py](../../backend/tests/test_seed_team.py)

Seed the ten-teammate workspace into a test database and check members, applications, found-by credit, the resulting "Not applied" view, and that a rerun adds nothing.

Behavior examples: `test_seed_team_adds_ten_teammates_with_credited_overlapping_applications`.

Uses: [backend/app/db/seed_team.py](../../backend/app/db/seed_team.py).

### [backend/tests/test_sessions.py](../../backend/tests/test_sessions.py)

Exercise current-user scoping of session listings and revocation. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_session_list_and_revocation_are_scoped_to_the_signed_in_user`.

Uses: [backend/app/core/auth.py](../../backend/app/core/auth.py), [backend/app/core/passwords.py](../../backend/app/core/passwords.py), [backend/app/services/auth_service.py](../../backend/app/services/auth_service.py).

### [backend/tests/test_team_accountability.py](../../backend/tests/test_team_accountability.py)

Exercise member rollups, stable pagination/sorting, name search, and membership boundaries. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_team_accountability_groups_per_owner`, `test_team_accountability_pagination_and_sort`, `test_team_accountability_rejects_oversized_page_size`, `test_team_accountability_requires_membership`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/core/time.py](../../backend/app/core/time.py), [backend/app/models/application.py](../../backend/app/models/application.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_team_accountability_weekly_goal.py](../../backend/tests/test_team_accountability_weekly_goal.py)

Exercise each member's own weekly goal in accountability rows. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_team_accountability_includes_each_members_weekly_goal`.

### [backend/tests/test_to_apply_queue.py](../../backend/tests/test_to_apply_queue.py)

Exercise the Applications list's "not applied" and "passed" views: which teammates' postings appear (one row per posting, led by its earliest matching record), how they combine with the other filters, one-click "I applied too" copies with found-by credit, private passes, and their account export/deletion. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_queue_skips_deleted_closed_inactive_and_other_workspace_postings`, `test_not_applied_view_combines_with_the_other_filters`, `test_apply_too_copies_the_posting_and_credits_the_finder`, `test_pass_hides_a_posting_for_me_only_and_bring_back_returns_it`, `test_list_and_detail_say_whether_i_have_applied`, `test_apply_too_carries_my_analysis_and_supplied_description`.

Uses: [backend/app/models/posting_pass.py](../../backend/app/models/posting_pass.py), [backend/tests/test_account_data.py](../../backend/tests/test_account_data.py), [backend/tests/test_ai_resume_tailor.py](../../backend/tests/test_ai_resume_tailor.py).

### [backend/tests/test_url_normalization.py](../../backend/tests/test_url_normalization.py)

Exercise canonical job URLs with fragments and tracking parameters removed. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_normalize_job_posting_url_removes_fragments_and_tracking_parameters`.

Uses: [backend/app/core/url_normalization.py](../../backend/app/core/url_normalization.py).

### [backend/tests/test_workspace_access.py](../../backend/tests/test_workspace_access.py)

Exercise denial of application access without an active workspace membership. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_active_user_without_workspace_membership_cannot_list_applications`.

Uses: [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_workspace_administration.py](../../backend/tests/test_workspace_administration.py)

Exercise workspace creation, owner management, role changes, soft deletion, and explicit invitation admission. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_workspace_members_include_identity_and_role`, `test_owner_can_remove_a_member_and_member_loses_workspace_access`, `test_member_cannot_remove_members_and_owner_cannot_remove_an_owner`, `test_owner_can_soft_delete_workspace_and_members_lose_access`.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_workspace_discovery.py](../../backend/tests/test_workspace_discovery.py)

Exercise discovery of workspaces available to an active member. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_active_member_can_discover_a_shared_workspace`.

### [backend/tests/test_workspace_invitation_inbox.py](../../backend/tests/test_workspace_invitation_inbox.py)

Exercise recipient-only inbox visibility and explicit accept/decline/revoke behavior. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_invited_user_sees_pending_invitation_with_inviter_display_name`, `test_invited_user_can_accept_workspace_invitation`, `test_invited_user_can_decline_workspace_invitation`, `test_invitation_cannot_be_answered_by_a_different_email`.

Uses: [backend/app/models/user.py](../../backend/app/models/user.py).

### [backend/tests/test_workspace_rls.py](../../backend/tests/test_workspace_rls.py)

Exercise runtime-role isolation and invitation admission under PostgreSQL row security. Read the test names as behavioral examples; shared database and API fixtures live in tests/conftest.py.

Behavior examples: `test_runtime_role_cannot_read_another_workspaces_application`, `test_guest_can_accept_own_invite_under_rls_while_member_cap_applies`.

Entry points: `runtime_role`.

Uses: [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/db/row_security.py](../../backend/app/db/row_security.py).

### [backend/tests/fixtures/job_postings/README.md](../../backend/tests/fixtures/job_postings/README.md)

Explain what each raw posting fixture preserves, why its bytes are left unchanged, and how parser inputs differ from fake network transport and model-output tests.

### [backend/tests/test_autofill_eligibility.py](../../backend/tests/test_autofill_eligibility.py)

Check duplicate eligibility before fetching or reserving paid AI work. Test live/deleted canonical URL matches and allow the same posting for a different author or workspace; recording fakes prove rejected requests never cross the fetch/quota boundaries.

Uses: [backend/app/core/enums.py](../../backend/app/core/enums.py), [backend/app/models/membership.py](../../backend/app/models/membership.py), [backend/app/models/workspace.py](../../backend/app/models/workspace.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py).

## Database migrations

25 files.

### [backend/alembic/env.py](../../backend/alembic/env.py)

Configure Alembic metadata, logging, and the migration connection for offline SQL generation or online schema upgrades. Importing app.models registers tables; app.db.alembic chooses the privileged migration URL.

Entry points: `run_migrations_offline`, `run_migrations_online`.

Uses: [backend/app/db/alembic.py](../../backend/app/db/alembic.py), [backend/app/db/base.py](../../backend/app/db/base.py).

### [backend/alembic/script.py.mako](../../backend/alembic/script.py.mako)

Template new Alembic revisions, including revision ancestry and upgrade/downgrade functions. Generated migrations become separate version files.

### [backend/alembic/versions/20260619_0001_workspace_foundation.py](../../backend/alembic/versions/20260619_0001_workspace_foundation.py)

Create workspace foundation tables. Revision ID: 20260619_0001 Revises: Create Date: 2026-06-19

Revision `20260619_0001`; parent(s) `None`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260619_0002_job_applications.py](../../backend/alembic/versions/20260619_0002_job_applications.py)

Create job applications table. Revision ID: 20260619_0002 Revises: 20260619_0001 Create Date: 2026-06-19

Revision `20260619_0002`; parent(s) `20260619_0001`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260619_0003_workspace_administration.py](../../backend/alembic/versions/20260619_0003_workspace_administration.py)

Add workspace administration and deletion attribution. Revision ID: 20260619_0003 Revises: 20260619_0002 Create Date: 2026-06-19

Revision `20260619_0003`; parent(s) `20260619_0002`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260619_0004_workspace_invitations.py](../../backend/alembic/versions/20260619_0004_workspace_invitations.py)

Add workspace invitations. Revision ID: 20260619_0004 Revises: 20260619_0003 Create Date: 2026-06-19

Revision `20260619_0004`; parent(s) `20260619_0003`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260620_0003_authentication_sessions.py](../../backend/alembic/versions/20260620_0003_authentication_sessions.py)

Add local-password and revocable authentication-session state. Revision ID: 20260620_0003 Revises: 20260619_0002 Create Date: 2026-06-20

Revision `20260620_0003`; parent(s) `20260619_0002`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260620_0005_workspace_admin_role.py](../../backend/alembic/versions/20260620_0005_workspace_admin_role.py)

Add workspace admin role. Revision ID: 20260620_0005 Revises: 20260619_0004 Create Date: 2026-06-20

Revision `20260620_0005`; parent(s) `20260619_0004`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260621_0006_pending_registrations.py](../../backend/alembic/versions/20260621_0006_pending_registrations.py)

Add pending email registrations. Revision ID: 20260621_0006 Revises: a40908e3b1e6 Create Date: 2026-06-21

Revision `20260621_0006`; parent(s) `a40908e3b1e6`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260622_0007_invitation_responses.py](../../backend/alembic/versions/20260622_0007_invitation_responses.py)

Add explicit workspace invitation responses. Revision ID: 20260622_0007 Revises: 20260621_0006 Create Date: 2026-06-22

Revision `20260622_0007`; parent(s) `20260621_0006`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260623_0008_ai_resume_tailor.py](../../backend/alembic/versions/20260623_0008_ai_resume_tailor.py)

Add resume profiles and application AI analyses. Revision ID: 20260623_0008 Revises: 20260622_0007 Create Date: 2026-06-23

Revision `20260623_0008`; parent(s) `20260622_0007`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260625_0009_scale_indexes.py](../../backend/alembic/versions/20260625_0009_scale_indexes.py)

Add composite indexes for large-workspace dashboard aggregates. Revision ID: 20260625_0009 Revises: 20260623_0008 Create Date: 2026-06-25

Revision `20260625_0009`; parent(s) `20260623_0008`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20260701_0010_membership_weekly_goal.py](../../backend/alembic/versions/20260701_0010_membership_weekly_goal.py)

Add per-member weekly application goal. Revision ID: 20260701_0010 Revises: 20260625_0009 Create Date: 2026-07-01

Revision `20260701_0010`; parent(s) `20260625_0009`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_0011_login_throttle_buckets.py](../../backend/alembic/versions/20261113_0011_login_throttle_buckets.py)

Throttle sign-in failures per source instead of locking whole accounts. Replaces users.failed_login_attempts / users.locked_until (a lock anyone could trigger by typing a victim's email) with per-source buckets. Revision ID: 20261113_0011 Revises: 20260701_0010 Create Date: 2026-11-13

Revision `20261113_0011`; parent(s) `20260701_0010`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_merge_odd_security.py](../../backend/alembic/versions/20261113_merge_odd_security.py)

Join the login-throttling and odd security migration histories. Revision ID: 20261113_merge_odd Revises: 20261113_0011, 20261113_sec13

Revision `20261113_merge_odd`; parent(s) `('20261113_0011', '20261113_sec13')`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_sec07_ai_quota.py](../../backend/alembic/versions/20261113_sec07_ai_quota.py)

Persist AI usage reservations. Revision ID: 20261113_sec07 Revises: 20260701_0010

Revision `20261113_sec07`; parent(s) `20260701_0010`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_sec11_email_limits.py](../../backend/alembic/versions/20261113_sec11_email_limits.py)

Track verification email abuse across workers. Revision ID: 20261113_sec11 Revises: 20261113_sec23

Revision `20261113_sec11`; parent(s) `20261113_sec23`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_sec13_workspace_rls.py](../../backend/alembic/versions/20261113_sec13_workspace_rls.py)

Protect workspace data using transaction-local authenticated identity. Revision ID: 20261113_sec13 Revises: 20261113_sec11

Revision `20261113_sec13`; parent(s) `20261113_sec11`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261113_sec23_sessions.py](../../backend/alembic/versions/20261113_sec23_sessions.py)

Store metadata for session management. Revision ID: 20261113_sec23 Revises: 20261113_sec07

Revision `20261113_sec23`; parent(s) `20261113_sec07`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261114_0012_rate_limit_counters.py](../../backend/alembic/versions/20261114_0012_rate_limit_counters.py)

Fixed-window request counters for rate limiting (SEC-02). Revision ID: 20261114_0012 Revises: 20261113_0011 Create Date: 2026-11-14

Revision `20261114_0012`; parent(s) `20261113_0011`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261114_0013_password_reset_tokens.py](../../backend/alembic/versions/20261114_0013_password_reset_tokens.py)

Single-use password reset tokens (SEC-10). Revision ID: 20261114_0013 Revises: 20261114_0012 Create Date: 2026-11-14

Revision `20261114_0013`; parent(s) `20261114_0012`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261114_merge_security.py](../../backend/alembic/versions/20261114_merge_security.py)

Join the odd and even security migration histories. Revision ID: 20261114_merge_security Revises: 20261113_merge_odd, 20261114_0013

Revision `20261114_merge_security`; parent(s) `('20261113_merge_odd', '20261114_0013')`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261211_0015_to_apply_queue.py](../../backend/alembic/versions/20261211_0015_to_apply_queue.py)

Add `job_applications.found_by_user_id` (credit for the teammate whose posting was copied with "I applied too"), a workspace/normalized-URL index for the "not applied" view's anti-joins, and the `posting_passes` table with an owner-only row-security policy.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261211_0016_supplied_job_description.py](../../backend/alembic/versions/20261211_0016_supplied_job_description.py)

Add nullable `application_ai_analyses.job_description`: the job description a member fetched or pasted for their own analysis when the application had none.

Entry points: `upgrade`, `downgrade`.

### [backend/alembic/versions/20261216_0017_job_postings.py](../../backend/alembic/versions/20261216_0017_job_postings.py)

Create `job_boards` and `job_postings` for Job Discovery, with row security: any signed-in member reads postings, and only a transaction that set `app.job_sync` (the sync command) writes boards or postings.

Entry points: `upgrade`, `downgrade`.


### [backend/alembic/versions/20261216_0018_posting_ai.py](../../backend/alembic/versions/20261216_0018_posting_ai.py)

Create job_posting_insights (shared AI readings; members read, only `app.posting_insights` writes) and posting_ai_analyses (each member's private résumé match), with their row security and grants.

### [backend/alembic/versions/20261222_0019_posting_deadlines.py](../../backend/alembic/versions/20261222_0019_posting_deadlines.py)

Add the stated `application_deadline` and `deadline_may_change` to job_postings; the next sync fills them.

### [backend/alembic/versions/a40908e3b1e6_merge_authentication_and_workspace_.py](../../backend/alembic/versions/a40908e3b1e6_merge_authentication_and_workspace_.py)

Merge authentication and workspace administration heads Revision ID: a40908e3b1e6 Revises: 20260620_0003, 20260620_0005 Create Date: 2026-06-20 16:45:22.030523

Revision `a40908e3b1e6`; parent(s) `('20260620_0003', '20260620_0005')`. Read ancestry rather than filename order.

Entry points: `upgrade`, `downgrade`.

## Frontend application

168 files.

### [frontend/src/api/client.test.ts](../../frontend/src/api/client.test.ts)

Check credentialed requests, CSRF headers, shared refresh/retry behavior, and error handling with a fake fetch. Seeded identity headers are allowed only through the explicit development adapter.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts).

### [frontend/src/api/client.ts](../../frontend/src/api/client.ts)

Shared HTTP transport used by feature API adapters. Builds versioned URLs, sends cookies and CSRF proofs, preserves backend error details, and shares one refresh attempt across concurrent 401 responses. It does not store JWTs in JavaScript.

Entry points: `ApiErrorEnvelope`, `ApiError`, `createApiClient`.

Used by: [frontend/src/api/client.test.ts](../../frontend/src/api/client.test.ts), [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/app/ApplicationFormPage.test.tsx](../../frontend/src/app/ApplicationFormPage.test.tsx), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts) (additional imports in source).

### [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx)

Application composition and page orchestration. App installs the router and toast host; SecureIntegratedApp builds the cookie-aware client; AuthenticatedApp restores identity and selects a workspace; AppShell hosts the signed-in routes. Dashboard, list, detail, form, and workspace page controllers also live here; the Jobs page lives in features/jobs, and the add form can start from one of its postings, including its AI highlights and salary. Feature folders contain their reusable views and pure rules.

Entry points: `TeamAccountabilityCard`, `ExpandableText`, `ApplicationFormPage`, `WorkspacePage`, `LegacyDevelopmentIdentityApp`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx), [frontend/src/app/components/DarkSelect.tsx](../../frontend/src/app/components/DarkSelect.tsx), [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/app/theme/themeStore.ts](../../frontend/src/app/theme/themeStore.ts).

Used by: [frontend/src/app/ApplicationFormPage.test.tsx](../../frontend/src/app/ApplicationFormPage.test.tsx), [frontend/src/app/ExpandableText.test.tsx](../../frontend/src/app/ExpandableText.test.tsx), [frontend/src/app/TeamAccountabilityCard.test.tsx](../../frontend/src/app/TeamAccountabilityCard.test.tsx), [frontend/src/app/WorkspacePage.test.tsx](../../frontend/src/app/WorkspacePage.test.tsx) (additional imports in source).

### [frontend/src/app/ApplicationFormPage.test.tsx](../../frontend/src/app/ApplicationFormPage.test.tsx)

Check application dates, reviewable autofill results, salary-band selection, and protection of manual edits. Delayed responses must not replace fields for a newer URL or overwrite newer user input.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

### [frontend/src/app/ExpandableText.test.tsx](../../frontend/src/app/ExpandableText.test.tsx)

Check that a responsive height change recalculates text overflow and whether the expand control is needed.

Uses: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/app/SignedOutRoutes.test.tsx](../../frontend/src/app/SignedOutRoutes.test.tsx)

Check public landing/login routes and the sign-in prompt shown when a signed-out visitor opens an application page.

Uses: [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx).

### [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx)

Public route table used when session restoration reports no authenticated user. Connects landing, login, signup, and reset-request pages to callbacks supplied by AuthProvider; unknown private paths lead to login. Token-link pages are handled separately in App.tsx.

Entry points: `SignedOutRoutes`.

Uses: [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx), [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx), [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/app/SignedOutRoutes.test.tsx](../../frontend/src/app/SignedOutRoutes.test.tsx).

### [frontend/src/app/TeamAccountabilityCard.test.tsx](../../frontend/src/app/TeamAccountabilityCard.test.tsx)

Resolve search requests out of order to check that the newest team result stays visible when an older request finishes last.

Uses: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

### [frontend/src/app/WorkspacePage.test.tsx](../../frontend/src/app/WorkspacePage.test.tsx)

Check that typing member search waits briefly before requesting results and does not reload the separate invitation list.

Uses: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts).

### [frontend/src/app/components/DarkSelect.tsx](../../frontend/src/app/components/DarkSelect.tsx)

App-styled Radix dropdown. Adapts optional empty values through a sentinel and supplies labels, selected indicators, and optional header/footer content for callers.

Entry points: `DarkSelect`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx), [frontend/src/features/applications/wall/WallFilterBar.tsx](../../frontend/src/features/applications/wall/WallFilterBar.tsx).

### [frontend/src/app/components/SideSheet.tsx](../../frontend/src/app/components/SideSheet.tsx)

Reusable animated side panel for profile tools. Owns backdrop dismissal, Escape handling, and temporary page-scroll locking; callers own its open state and content.

Entry points: `SideSheet`.

Used by: [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/app/components/figma/ImageWithFallback.tsx](../../frontend/src/app/components/figma/ImageWithFallback.tsx)

Image adapter retained from the design export. Renders a built-in placeholder after an image load fails and keeps the requested source on the fallback for inspection.

Entry points: `ImageWithFallback`.

### [frontend/src/app/components/ui/accordion.tsx](../../frontend/src/app/components/ui/accordion.tsx)

Shared UI primitive: Expandable sections built on Radix, with shared trigger and content styling. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/alert-dialog.tsx](../../frontend/src/app/components/ui/alert-dialog.tsx)

Shared UI primitive: Radix confirmation-dialog parts, including separate action and cancel controls. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/alert.tsx](../../frontend/src/app/components/ui/alert.tsx)

Shared UI primitive: Inline status or error message surfaces with selectable visual variants. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/aspect-ratio.tsx](../../frontend/src/app/components/ui/aspect-ratio.tsx)

Shared UI primitive: Radix wrapper that keeps media at a caller-specified width-to- height ratio. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

### [frontend/src/app/components/ui/avatar.tsx](../../frontend/src/app/components/ui/avatar.tsx)

Shared UI primitive: Radix avatar image and fallback initials slots with consistent sizing. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/badge.tsx](../../frontend/src/app/components/ui/badge.tsx)

Shared UI primitive: Compact label variants, optionally rendered through a caller-owned child element. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/breadcrumb.tsx](../../frontend/src/app/components/ui/breadcrumb.tsx)

Shared UI primitive: Breadcrumb navigation parts, including separators and collapsed- path indicators. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx)

Shared UI primitive: Button sizes and variants, with Radix Slot support for links styled as buttons. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/alert-dialog.tsx](../../frontend/src/app/components/ui/alert-dialog.tsx), [frontend/src/app/components/ui/calendar.tsx](../../frontend/src/app/components/ui/calendar.tsx), [frontend/src/app/components/ui/carousel.tsx](../../frontend/src/app/components/ui/carousel.tsx), [frontend/src/app/components/ui/pagination.tsx](../../frontend/src/app/components/ui/pagination.tsx) (additional imports in source).

### [frontend/src/app/components/ui/calendar.tsx](../../frontend/src/app/components/ui/calendar.tsx)

Shared UI primitive: Styled react-day-picker calendar and navigation buttons; callers own selection. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/card.tsx](../../frontend/src/app/components/ui/card.tsx)

Shared UI primitive: Card layout parts: header, title, description, actions, content, and footer. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/carousel.tsx](../../frontend/src/app/components/ui/carousel.tsx)

Shared UI primitive: Embla carousel context, slides, and previous/next controls with keyboard navigation. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/chart.tsx](../../frontend/src/app/components/ui/chart.tsx)

Shared UI primitive: Recharts container, per-series theme variables, tooltips, and legends from chart configuration. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Entry points: `ChartConfig`.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/checkbox.tsx](../../frontend/src/app/components/ui/checkbox.tsx)

Shared UI primitive: Styled Radix checkbox and checked-state indicator. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/collapsible.tsx](../../frontend/src/app/components/ui/collapsible.tsx)

Shared UI primitive: Radix open/closed container, trigger, and content exports. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

### [frontend/src/app/components/ui/command.tsx](../../frontend/src/app/components/ui/command.tsx)

Shared UI primitive: cmdk command-palette parts, with optional dialog hosting and search input. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/dialog.tsx](../../frontend/src/app/components/ui/dialog.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/context-menu.tsx](../../frontend/src/app/components/ui/context-menu.tsx)

Shared UI primitive: Radix right-click menu parts, including submenus, checkbox items, and radio groups. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/dialog.tsx](../../frontend/src/app/components/ui/dialog.tsx)

Shared UI primitive: Radix modal dialog parts with overlay, close button, title, and description. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/command.tsx](../../frontend/src/app/components/ui/command.tsx).

### [frontend/src/app/components/ui/drawer.tsx](../../frontend/src/app/components/ui/drawer.tsx)

Shared UI primitive: Vaul drawer parts with overlay and shared header/footer typography. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/dropdown-menu.tsx](../../frontend/src/app/components/ui/dropdown-menu.tsx)

Shared UI primitive: Radix trigger-based dropdown menus with submenus and selectable items. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/form.tsx](../../frontend/src/app/components/ui/form.tsx)

Shared UI primitive: React Hook Form field adapters that connect labels, descriptions, and validation messages by ID. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/label.tsx](../../frontend/src/app/components/ui/label.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/hover-card.tsx](../../frontend/src/app/components/ui/hover-card.tsx)

Shared UI primitive: Radix hover-triggered content preview with shared positioning and styling. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/input-otp.tsx](../../frontend/src/app/components/ui/input-otp.tsx)

Shared UI primitive: Segmented one-time-code input using input-otp context for active slots and caret state. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/input.tsx](../../frontend/src/app/components/ui/input.tsx)

Shared UI primitive: Styled native input forwarding native HTML props to its caller. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/label.tsx](../../frontend/src/app/components/ui/label.tsx)

Shared UI primitive: Styled Radix label for associating visible text with form controls. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/form.tsx](../../frontend/src/app/components/ui/form.tsx).

### [frontend/src/app/components/ui/menubar.tsx](../../frontend/src/app/components/ui/menubar.tsx)

Shared UI primitive: Radix application-menu bar parts with nested menus and selectable items. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/navigation-menu.tsx](../../frontend/src/app/components/ui/navigation-menu.tsx)

Shared UI primitive: Radix navigation menu with trigger variants, content viewport, and indicator. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/pagination.tsx](../../frontend/src/app/components/ui/pagination.tsx)

Shared UI primitive: Pagination navigation links and ellipsis; data loading and page state belong to the caller. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/popover.tsx](../../frontend/src/app/components/ui/popover.tsx)

Shared UI primitive: Radix anchored popup content and trigger with shared positioning defaults. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/progress.tsx](../../frontend/src/app/components/ui/progress.tsx)

Shared UI primitive: Radix progress track and fill based on the supplied value. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/radio-group.tsx](../../frontend/src/app/components/ui/radio-group.tsx)

Shared UI primitive: Radix mutually exclusive choices with styled circular indicators. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/resizable.tsx](../../frontend/src/app/components/ui/resizable.tsx)

Shared UI primitive: react-resizable-panels adapters for panel groups and draggable resize handles. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/scroll-area.tsx](../../frontend/src/app/components/ui/scroll-area.tsx)

Shared UI primitive: Radix scroll viewport and styled horizontal/vertical scrollbars. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/select.tsx](../../frontend/src/app/components/ui/select.tsx)

Shared UI primitive: Radix select parts with trigger, scrollable option list, and selected indicators. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/separator.tsx](../../frontend/src/app/components/ui/separator.tsx)

Shared UI primitive: Radix horizontal or vertical visual divider with decorative defaults. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/sheet.tsx](../../frontend/src/app/components/ui/sheet.tsx)

Shared UI primitive: Side-positioned modal panel variants built on Radix Dialog. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx)

Shared UI primitive: Composable sidebar with provider-owned expansion, mobile handling, persistence cookie, and keyboard shortcut. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/button.tsx](../../frontend/src/app/components/ui/button.tsx), [frontend/src/app/components/ui/input.tsx](../../frontend/src/app/components/ui/input.tsx), [frontend/src/app/components/ui/separator.tsx](../../frontend/src/app/components/ui/separator.tsx), [frontend/src/app/components/ui/sheet.tsx](../../frontend/src/app/components/ui/sheet.tsx), [frontend/src/app/components/ui/skeleton.tsx](../../frontend/src/app/components/ui/skeleton.tsx).

### [frontend/src/app/components/ui/skeleton.tsx](../../frontend/src/app/components/ui/skeleton.tsx)

Shared UI primitive: Pulsing placeholder surface for loading views. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/slider.tsx](../../frontend/src/app/components/ui/slider.tsx)

Shared UI primitive: Radix range slider with track, filled range, and draggable thumbs. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/sonner.tsx](../../frontend/src/app/components/ui/sonner.tsx)

Shared UI primitive: Sonner toast-host adapter using next-themes; the active App.tsx also configures its own Sonner host. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

### [frontend/src/app/components/ui/switch.tsx](../../frontend/src/app/components/ui/switch.tsx)

Shared UI primitive: Radix boolean switch with a sliding thumb and checked-state styles. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/table.tsx](../../frontend/src/app/components/ui/table.tsx)

Shared UI primitive: Native HTML table parts inside a horizontally scrollable wrapper. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/tabs.tsx](../../frontend/src/app/components/ui/tabs.tsx)

Shared UI primitive: Radix tab list, triggers, and content panels with shared active- state styles. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/textarea.tsx](../../frontend/src/app/components/ui/textarea.tsx)

Shared UI primitive: Styled native multiline input forwarding caller-provided props. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/toggle-group.tsx](../../frontend/src/app/components/ui/toggle-group.tsx)

Shared UI primitive: Radix groups of toggle buttons sharing size/variant configuration through context. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/toggle.tsx](../../frontend/src/app/components/ui/toggle.tsx), [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

### [frontend/src/app/components/ui/toggle.tsx](../../frontend/src/app/components/ui/toggle.tsx)

Shared UI primitive: Radix pressed/unpressed button with shared size and style variants. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/toggle-group.tsx](../../frontend/src/app/components/ui/toggle-group.tsx).

### [frontend/src/app/components/ui/tooltip.tsx](../../frontend/src/app/components/ui/tooltip.tsx)

Shared UI primitive: Radix tooltip provider, trigger, and positioned content. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Uses: [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts).

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/use-mobile.ts](../../frontend/src/app/components/ui/use-mobile.ts)

Shared UI primitive: React matchMedia hook for the shared sidebar mobile breakpoint; subscribes to viewport changes. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Entry points: `useIsMobile`.

Used by: [frontend/src/app/components/ui/sidebar.tsx](../../frontend/src/app/components/ui/sidebar.tsx).

### [frontend/src/app/components/ui/utils.ts](../../frontend/src/app/components/ui/utils.ts)

Shared UI primitive: Class-name composition helper: clsx handles conditional classes and tailwind-merge resolves utility conflicts. Feature code supplies business data and callbacks; see docs/codebase/frontend.md for the component layer.

Entry points: `cn`.

Used by: [frontend/src/app/components/ui/accordion.tsx](../../frontend/src/app/components/ui/accordion.tsx), [frontend/src/app/components/ui/alert-dialog.tsx](../../frontend/src/app/components/ui/alert-dialog.tsx), [frontend/src/app/components/ui/alert.tsx](../../frontend/src/app/components/ui/alert.tsx), [frontend/src/app/components/ui/avatar.tsx](../../frontend/src/app/components/ui/avatar.tsx) (additional imports in source).

### [frontend/src/app/theme/AppearancePicker.tsx](../../frontend/src/app/theme/AppearancePicker.tsx)

Profile appearance control: previews the light and dark palettes and writes the same themeStore setting as the compact ThemeToggle.

Entry points: `AppearancePicker`.

Uses: [frontend/src/app/theme/themeStore.ts](../../frontend/src/app/theme/themeStore.ts).

Used by: [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx)

Compact appearance control for the shell and public pages. Reads the shared themeStore and saves the opposite mode on click.

Entry points: `ThemeToggle`.

Uses: [frontend/src/app/theme/themeStore.ts](../../frontend/src/app/theme/themeStore.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/AuthLayout.tsx](../../frontend/src/features/auth/AuthLayout.tsx), [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx) (additional imports in source).

### [frontend/src/app/theme/color.ts](../../frontend/src/app/theme/color.ts)

A translucent version of any CSS colour, including `var(--token)` colours, so tints follow the active light or dark theme.

Entry points: `tint`.

Used by: [frontend/src/features/dashboard/DashboardCharts.tsx](../../frontend/src/features/dashboard/DashboardCharts.tsx), [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx).

### [frontend/src/app/theme/themeStore.ts](../../frontend/src/app/theme/themeStore.ts)

External React store for the saved light/dark preference. Synchronizes the HTML class, native color scheme, local storage, and subscribers. public/theme-init.js applies the same saved choice before React starts.

Entry points: `ThemeMode`, `THEME_STORAGE_KEY`, `getTheme`, `setTheme`, `useTheme`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/app/theme/AppearancePicker.tsx](../../frontend/src/app/theme/AppearancePicker.tsx), [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/features/profile/ProfileHub.test.tsx](../../frontend/src/features/profile/ProfileHub.test.tsx).

### [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png)

Binary ApplyHuddle brand image imported by navigation, landing, and authentication components. Replace or regenerate the image asset when changing branding.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/AuthGoalRing.tsx](../../frontend/src/features/auth/AuthGoalRing.tsx), [frontend/src/features/auth/AuthLayout.tsx](../../frontend/src/features/auth/AuthLayout.tsx), [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx) (additional imports in source).

### [frontend/src/features/applications/DeadlineNote.tsx](../../frontend/src/features/applications/DeadlineNote.tsx)

A posting's deadline as Jobs and Applications show it: a tag for list rows and a sentence for previews and details.

Entry points: `DeadlineTag`, `DeadlineBanner`.

Uses: [frontend/src/features/applications/deadlineModel.ts](../../frontend/src/features/applications/deadlineModel.ts).

Used by: [frontend/src/features/jobs/PostingRow.tsx](../../frontend/src/features/jobs/PostingRow.tsx), [frontend/src/features/jobs/PostingPreview.tsx](../../frontend/src/features/jobs/PostingPreview.tsx), [frontend/src/features/jobs/PostingDrawer.tsx](../../frontend/src/features/jobs/PostingDrawer.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/features/applications/deadlineModel.test.ts](../../frontend/src/features/applications/deadlineModel.test.ts)

Check how a deadline is worded on the Jobs page, on a teammate's posting, and on one you've applied to.

Uses: [frontend/src/features/applications/deadlineModel.ts](../../frontend/src/features/applications/deadlineModel.ts).

### [frontend/src/features/applications/deadlineModel.ts](../../frontend/src/features/applications/deadlineModel.ts)

Word a posting's deadline for whoever is reading: someone browsing Jobs, someone who could apply to a teammate's posting, or someone who already applied.

Entry points: `deadlineNote`, `applicationDeadlineNote`, `DeadlineNote`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/features/applications/DeadlineNote.tsx](../../frontend/src/features/applications/DeadlineNote.tsx), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx), [frontend/src/features/jobs/PostingRow.tsx](../../frontend/src/features/jobs/PostingRow.tsx), [frontend/src/features/jobs/PostingPreview.tsx](../../frontend/src/features/jobs/PostingPreview.tsx), [frontend/src/features/jobs/PostingDrawer.tsx](../../frontend/src/features/jobs/PostingDrawer.tsx), [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/features/applications/JobPostingReview.tsx](../../frontend/src/features/applications/JobPostingReview.tsx)

Review views for structured posting suggestions returned by autofill. Keep compensation bands and their source wording separate; only base-salary bands offer a selection callback. Locations, qualifications, and responsibilities remain reviewable evidence, with persistence handled by the application form.

Entry points: `JobPostingCompensation`, `JobPostingReview`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts)

Typed feature adapters over api/client.ts. Groups session discovery, workspace administration, invitations, resume uploads, application lifecycle, dashboard statistics, autofill, and resume-tailoring endpoints. Backend services remain responsible for authorization and persistence.

Entry points: `ApiClient`, `sessionApi`, `workspaceApi`, `invitationApi`, `profileApi`, `applicationsApi`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/query.ts](../../frontend/src/features/applications/query.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/app/ApplicationFormPage.test.tsx](../../frontend/src/app/ApplicationFormPage.test.tsx), [frontend/src/app/TeamAccountabilityCard.test.tsx](../../frontend/src/app/TeamAccountabilityCard.test.tsx), [frontend/src/app/WorkspacePage.test.tsx](../../frontend/src/app/WorkspacePage.test.tsx) (additional imports in source).

### [frontend/src/features/applications/formValidation.test.ts](../../frontend/src/features/applications/formValidation.test.ts)

Check that empty or valid salary inputs pass while amounts outside PostgreSQL NUMERIC(12,2) fail before submission.

Uses: [frontend/src/features/applications/formValidation.ts](../../frontend/src/features/applications/formValidation.ts).

### [frontend/src/features/applications/formValidation.ts](../../frontend/src/features/applications/formValidation.ts)

Early form feedback for salary inputs. Checks finite, nonnegative amounts against the database NUMERIC(12,2) upper bound; backend schemas still enforce the full saved-record contract.

Entry points: `MAX_SALARY_AMOUNT`, `validateSalaryAmount`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/formValidation.test.ts](../../frontend/src/features/applications/formValidation.test.ts).

### [frontend/src/features/applications/query.test.ts](../../frontend/src/features/applications/query.test.ts)

Check the translation from browser filter names to API query parameters, including omission of empty values.

Uses: [frontend/src/features/applications/query.ts](../../frontend/src/features/applications/query.ts).

### [frontend/src/features/applications/query.ts](../../frontend/src/features/applications/query.ts)

Translates application-list filters from UI camelCase into backend query parameter names. Empty optional filters are omitted; sorting and pagination are sent explicitly.

Entry points: `buildApplicationQuery`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/query.test.ts](../../frontend/src/features/applications/query.test.ts).

### [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts)

Frontend contracts for backend JSON: users, workspace roles, applications, pagination, dashboard aggregates, autofill suggestions, and resume analyses. Date and decimal salary fields retain the API string representation; changing these types alone does not validate server responses.

Entry points: `ApplicationStatus`, `WorkArrangement`, `EmploymentType`, `SalaryPeriod`, `SortField`, `CurrentUser`, `OwnerSummary`, `Workspace`, `WorkspaceMember`, `WorkspaceInvitation`, `InvitationInboxItem`, `JobApplication` (additional symbols in source).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/app/ApplicationFormPage.test.tsx](../../frontend/src/app/ApplicationFormPage.test.tsx), [frontend/src/app/TeamAccountabilityCard.test.tsx](../../frontend/src/app/TeamAccountabilityCard.test.tsx), [frontend/src/features/applications/JobPostingReview.tsx](../../frontend/src/features/applications/JobPostingReview.tsx) (additional imports in source).

### [frontend/src/features/applications/postingActions.ts](../../frontend/src/features/applications/postingActions.ts)

Run "I applied too", "Not for me" (with Undo) and "Bring back" on a teammate's posting and show the matching toasts. Shared by the Applications page and the full record page.

Entry points: `applyTooWithToast`, `passWithUndo`, `bringBackWithToast`, `UNDO_TOAST_MS`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx)

Expanded application details opened from the Applications list. Shows posting details, the résumé tailor beside them, permitted actions using the wall permission helpers, and caller-supplied actions ("I applied too", "Not for me"); the parent performs mutations and updates the list.

Entry points: `ApplicationDrawer`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

### [frontend/src/features/applications/wall/CompanyWall.test.tsx](../../frontend/src/features/applications/wall/CompanyWall.test.tsx)

Check the application list, the wide-screen posting preview, filters and the view switch, drawer interactions, author/moderator action controls, and the posting actions using supplied application data and callbacks. jsdom has no matchMedia, so tests run in the narrow (no preview) layout unless they opt into a wide screen.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

### [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx)

Application-list presentation: composes filters (including the All / Not applied / Passed view switch), the list with its posting preview, result states (including a caught-up state), pagination (the pager is shared with the Jobs page), and the detail drawer with "I applied too" / "Not for me" / "Bring back". Receives data and mutation callbacks from its page controller in App.tsx.

Entry points: `WallFacets`, `CompanyWall`.

Uses: [frontend/src/app/components/DarkSelect.tsx](../../frontend/src/app/components/DarkSelect.tsx), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationSplitView.tsx](../../frontend/src/features/applications/wall/ApplicationSplitView.tsx), [frontend/src/features/applications/wall/WallFilterBar.tsx](../../frontend/src/features/applications/wall/WallFilterBar.tsx).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/wall/CompanyWall.test.tsx](../../frontend/src/features/applications/wall/CompanyWall.test.tsx).

### [frontend/src/features/applications/wall/WallFilterBar.tsx](../../frontend/src/features/applications/wall/WallFilterBar.tsx)

Interactive application-list filters: the All / Not applied / Passed view switch with counts, a search box the Jobs page reuses, search, status, member, arrangement, employment, and sort controls. Emits filter changes to its parent rather than querying the API directly.

Entry points: `WallFilterBar`.

Uses: [frontend/src/app/components/DarkSelect.tsx](../../frontend/src/app/components/DarkSelect.tsx), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts).

Used by: [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

### [frontend/src/features/applications/wall/wallModel.test.ts](../../frontend/src/features/applications/wall/wallModel.test.ts)

Check salary/date labels, author versus moderator permissions, and filter counts independently of React rendering.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts).

### [frontend/src/features/applications/wall/PostingActions.tsx](../../frontend/src/features/applications/wall/PostingActions.tsx)

The buttons for a teammate's posting you have no record of: "Not for me" or "Bring back", and "I applied too". Shared by the preview and the details drawer; reports the chosen action to CompanyWall.

Entry points: `PostingActions`, `PostingAction`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

### [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts)

Pure wall display and permission helpers: compact salary formatting (one figure when both ends match), relative dates, filter counts, newest-tile rules, and when "I applied too", "Not for me" and "Bring back" fit a teammate's posting. UI edit/delete checks mirror expected permissions; backend authorization is authoritative.

Entry points: `EMPLOYMENT_LABELS`, `SORT_OPTIONS`, `compactSalary`, `sentAgo`, `canEditApplication`, `canApplyToo`, `canPass`, `canBringBack`, `postingMarker`, `canDeleteApplication`, `featuresNewest`, `activeFilterCount`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts).

Used by: [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx) (additional imports in source).

### [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx)

Small shared wall visuals: company monograms, owner avatars, status badges, "Not applied" / "Passed" pills, and tags. Uses common avatar and dashboard metadata so names and colors stay consistent.

Entry points: `Monogram`, `OwnerAvatar`, `StatusBadge`, `PostingMarkerPill`, `Tag`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/members/avatar.ts](../../frontend/src/features/members/avatar.ts).

Used by: [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx), [frontend/src/features/applications/wall/WallFilterBar.tsx](../../frontend/src/features/applications/wall/WallFilterBar.tsx) (additional imports in source).

### [frontend/src/features/auth/AuthGoalRing.tsx](../../frontend/src/features/auth/AuthGoalRing.tsx)

Render the auth logo inside an animated goal ring that shows form progress, checking, and successful completion. Its props control progress, tone, and the completed check mark.

Entry points: `AuthGoalRing`.

Uses: [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png), [frontend/src/features/auth/signInModel.ts](../../frontend/src/features/auth/signInModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx).

### [frontend/src/features/auth/AuthLayout.tsx](../../frontend/src/features/auth/AuthLayout.tsx)

Shared public authentication layout with brand navigation, theme control, title, content, and footer slots. Form behavior belongs to the page rendered inside it.

Entry points: `AuthLayout`.

Uses: [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png).

Used by: [frontend/src/features/auth/VerifyEmailPage.tsx](../../frontend/src/features/auth/VerifyEmailPage.tsx).

### [frontend/src/features/auth/AuthProvider.test.tsx](../../frontend/src/features/auth/AuthProvider.test.tsx)

Check session restoration failure and the point when accepted credentials can update the login screen before user/workspace discovery finishes.

Uses: [frontend/src/features/auth/AuthProvider.tsx](../../frontend/src/features/auth/AuthProvider.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts).

### [frontend/src/features/auth/AuthProvider.tsx](../../frontend/src/features/auth/AuthProvider.tsx)

Shared authentication state machine and action context. Restores the user before requesting workspaces, distinguishes signed-out from recoverable connection failures, and invalidates stale restoration results after logout or a newer attempt.

Entry points: `AuthStatus`, `AuthState`, `LoginOptions`, `AuthContextValue`, `AuthProvider`, `useAuth`.

Uses: [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/AuthProvider.test.tsx](../../frontend/src/features/auth/AuthProvider.test.tsx), [frontend/src/features/auth/LoginPage.test.tsx](../../frontend/src/features/auth/LoginPage.test.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx).

### [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx)

The page frame for the smaller auth pages (forgot / reset password), in the same look as the sign-in page: soft glow, drifting company wall on wide screens, the logo linking home, and a card that rises in.

Entry points: `AuthShell`.

Uses: [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png), [frontend/src/features/auth/WallBackdrop.tsx](../../frontend/src/features/auth/WallBackdrop.tsx), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx).

### [frontend/src/features/auth/FloatingField.tsx](../../frontend/src/features/auth/FloatingField.tsx)

Render a controlled text/password input with a floating label, optional completion tick, and trailing controls such as password visibility. The parent supplies the value, change handler, and completion state.

Entry points: `FloatingField`.

Used by: [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx), [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx).

### [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx)

"Forgot your password?": ask for a reset link. The answer is the same whether or not the email has an account (SEC-10).

Entry points: `ForgotPasswordPage`.

Uses: [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx), [frontend/src/features/auth/FloatingField.tsx](../../frontend/src/features/auth/FloatingField.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts), [frontend/src/features/auth/authStyles.ts](../../frontend/src/features/auth/authStyles.ts), [frontend/src/features/auth/signInModel.ts](../../frontend/src/features/auth/signInModel.ts).

Used by: [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx), [frontend/src/features/auth/PasswordReset.test.tsx](../../frontend/src/features/auth/PasswordReset.test.tsx).

### [frontend/src/features/auth/LoginPage.test.tsx](../../frontend/src/features/auth/LoginPage.test.tsx)

Check login submission, password visibility, feedback, and progress-ring states. A pending request must not submit twice, and credential errors must remain visible to the user.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/auth/AuthProvider.tsx](../../frontend/src/features/auth/AuthProvider.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts).

### [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx)

Coordinate the sign-in form, credential submission, pending/success/error feedback, and retry messages. Compose the goal ring, coaching text, password visibility, theme control, and decorative wall while delegating authentication to the auth provider.

Entry points: `LoginPage`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/features/auth/AuthGoalRing.tsx](../../frontend/src/features/auth/AuthGoalRing.tsx), [frontend/src/features/auth/AuthProvider.tsx](../../frontend/src/features/auth/AuthProvider.tsx), [frontend/src/features/auth/FloatingField.tsx](../../frontend/src/features/auth/FloatingField.tsx).

Used by: [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx), [frontend/src/features/auth/LoginPage.test.tsx](../../frontend/src/features/auth/LoginPage.test.tsx).

### [frontend/src/features/auth/PasswordReset.test.tsx](../../frontend/src/features/auth/PasswordReset.test.tsx)

Check forgot/reset-password interactions, retry feedback, local password checks, and removal of the emailed token from the browser address bar.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx).

### [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx)

Choose a new password from an emailed link (SEC-10). The token is read once and removed from the address bar straight away (SEC-20).

Entry points: `ResetPasswordPage`.

Uses: [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx), [frontend/src/features/auth/FloatingField.tsx](../../frontend/src/features/auth/FloatingField.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts), [frontend/src/features/auth/authStyles.ts](../../frontend/src/features/auth/authStyles.ts), [frontend/src/features/auth/signupModel.ts](../../frontend/src/features/auth/signupModel.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/PasswordReset.test.tsx](../../frontend/src/features/auth/PasswordReset.test.tsx).

### [frontend/src/features/auth/SignupChallenge.tsx](../../frontend/src/features/auth/SignupChallenge.tsx)

Cloudflare Turnstile integration for signup. Shares script loading, mounts and removes the widget, and reports challenge tokens or expiry to the form; the backend verifies the proof.

Entry points: `SignupChallenge`.

Used by: [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx).

### [frontend/src/features/auth/SignupPage.test.tsx](../../frontend/src/features/auth/SignupPage.test.tsx)

Check the three signup steps, retained input when going back, single submission, and the check-email/resend states.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts).

### [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx)

Guide signup through identity, password, and workspace steps, validating each step and retaining input when moving back. Submit challenge proof with the completed form, then show the verification-email confirmation and resend/cooldown controls.

Entry points: `SignupPage`.

Uses: [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png), [frontend/src/features/auth/SignupChallenge.tsx](../../frontend/src/features/auth/SignupChallenge.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts), [frontend/src/features/auth/authStyles.ts](../../frontend/src/features/auth/authStyles.ts).

Used by: [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx), [frontend/src/features/auth/SignupPage.test.tsx](../../frontend/src/features/auth/SignupPage.test.tsx).

### [frontend/src/features/auth/VerifyEmailPage.test.tsx](../../frontend/src/features/auth/VerifyEmailPage.test.tsx)

Check verification from a URL token, removal of that token from the address bar, and recovery when no token was supplied.

Uses: [frontend/src/features/auth/VerifyEmailPage.tsx](../../frontend/src/features/auth/VerifyEmailPage.tsx).

### [frontend/src/features/auth/VerifyEmailPage.tsx](../../frontend/src/features/auth/VerifyEmailPage.tsx)

Consumes the emailed verification token, shows pending/success/invalid states, and offers resend recovery. useUrlToken removes the secret from the address bar after capturing it.

Entry points: `VerifyEmailPage`.

Uses: [frontend/src/features/auth/AuthLayout.tsx](../../frontend/src/features/auth/AuthLayout.tsx), [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts), [frontend/src/features/auth/authStyles.ts](../../frontend/src/features/auth/authStyles.ts), [frontend/src/features/auth/useUrlToken.ts](../../frontend/src/features/auth/useUrlToken.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/VerifyEmailPage.test.tsx](../../frontend/src/features/auth/VerifyEmailPage.test.tsx).

### [frontend/src/features/auth/WallBackdrop.tsx](../../frontend/src/features/auth/WallBackdrop.tsx)

Render decorative columns of company cards beside auth pages on wide screens. The cards use illustrative landing-page data rather than the signed-in user's applications.

Entry points: `WallBackdrop`.

Uses: [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/landing/landingData.ts](../../frontend/src/features/landing/landingData.ts), [frontend/src/features/landing/landingParts.tsx](../../frontend/src/features/landing/landingParts.tsx).

Used by: [frontend/src/features/auth/AuthShell.tsx](../../frontend/src/features/auth/AuthShell.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx).

### [frontend/src/features/auth/auth-motion.css](../../frontend/src/features/auth/auth-motion.css)

Ambient keyframes for the auth pages. Every animation is opt-in under prefers-reduced-motion: no-preference.

### [frontend/src/features/auth/authApi.test.ts](../../frontend/src/features/auth/authApi.test.ts)

Check that credential and public signup/verification requests use the intended CSRF and refresh-retry options.

Uses: [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts).

### [frontend/src/features/auth/authApi.ts](../../frontend/src/features/auth/authApi.ts)

Authentication endpoint contracts and adapters. Accepts a small client interface so pages and AuthProvider can use cookie-backed login, signup, email verification, password reset, and password changes without handling JWTs.

Entry points: `AuthClient`, `AuthRequestBehavior`, `LoginCredentials`, `ChangePasswordInput`, `SignupInput`, `ResetPasswordInput`, `MessageResponse`, `VerificationResponse`, `AuthenticatedSession`, `authApi`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/auth/AuthProvider.test.tsx](../../frontend/src/features/auth/AuthProvider.test.tsx), [frontend/src/features/auth/AuthProvider.tsx](../../frontend/src/features/auth/AuthProvider.tsx), [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx) (additional imports in source).

### [frontend/src/features/auth/authStyles.ts](../../frontend/src/features/auth/authStyles.ts)

Shared class names for the auth pages (sign in, sign up, email verification), so every form inside the AuthLayout card matches.

Entry points: `authLabelClass`, `authInputClass`, `authPrimaryButtonClass`, `authLinkClass`.

Used by: [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx), [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx), [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx) (additional imports in source).

### [frontend/src/features/auth/signInModel.test.ts](../../frontend/src/features/auth/signInModel.test.ts)

Check email-shape hints and how input plus request phase choose ring progress, color, and coaching text. These hints do not authenticate an account.

Uses: [frontend/src/features/auth/signInModel.ts](../../frontend/src/features/auth/signInModel.ts).

### [frontend/src/features/auth/signInModel.ts](../../frontend/src/features/auth/signInModel.ts)

Calculate sign-in email-shape hints, ring progress/tone, and coaching text from input and request phase. These pure display rules do not authenticate an account or replace server validation.

Entry points: `SignInPhase`, `looksLikeEmail`, `signInProgress`, `RingTone`, `ringTone`, `coachingLine`.

Used by: [frontend/src/features/auth/AuthGoalRing.tsx](../../frontend/src/features/auth/AuthGoalRing.tsx), [frontend/src/features/auth/ForgotPasswordPage.tsx](../../frontend/src/features/auth/ForgotPasswordPage.tsx), [frontend/src/features/auth/LoginPage.tsx](../../frontend/src/features/auth/LoginPage.tsx), [frontend/src/features/auth/signInModel.test.ts](../../frontend/src/features/auth/signInModel.test.ts) (additional imports in source).

### [frontend/src/features/auth/signupModel.test.ts](../../frontend/src/features/auth/signupModel.test.ts)

Check whole-form and per-step signup validation, selection of the first failing step, and password hints without rendering the page.

Uses: [frontend/src/features/auth/signupModel.ts](../../frontend/src/features/auth/signupModel.ts).

### [frontend/src/features/auth/signupModel.ts](../../frontend/src/features/auth/signupModel.ts)

Define signup fields and step ownership, validate whole-form and per-step input, and identify the first step needing correction. Also calculate password requirements, match checks, strength indicators, and hints for the signup UI.

Entry points: `SignupFieldName`, `SignupFields`, `SignupErrors`, `MIN_PASSWORD_LENGTH`, `STRONG_PASSWORD_LENGTH`, `EMPTY_SIGNUP`, `SignupStep`, `SIGNUP_STEPS`, `SIGNUP_STAGES`, `validateSignup`, `stepErrors`, `firstStepWithError` (additional symbols in source).

Uses: [frontend/src/features/auth/signInModel.ts](../../frontend/src/features/auth/signInModel.ts).

Used by: [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx), [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx), [frontend/src/features/auth/signupModel.test.ts](../../frontend/src/features/auth/signupModel.test.ts), [frontend/src/features/auth/signupParts.tsx](../../frontend/src/features/auth/signupParts.tsx).

### [frontend/src/features/auth/signupParts.tsx](../../frontend/src/features/auth/signupParts.tsx)

Provide the signup stepper, field messages, password meter/checks, workspace preview, mail badge, and resend button. SignupPage owns form state and network requests; these pieces display the supplied state and actions.

Entry points: `SignupStepper`, `FieldMessage`, `PasswordMeter`, `Requirement`, `WorkspacePreview`, `MailBadge`, `ResendButton`.

Uses: [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/auth/signupModel.ts](../../frontend/src/features/auth/signupModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/members/avatar.ts](../../frontend/src/features/members/avatar.ts).

Used by: [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx), [frontend/src/features/auth/SignupPage.tsx](../../frontend/src/features/auth/SignupPage.tsx).

### [frontend/src/features/auth/useUrlToken.ts](../../frontend/src/features/auth/useUrlToken.ts)

Read a one-time token from the URL, then remove it from the address bar (SEC-20), so it doesn't linger in history, screenshots or analytics. The value read on first render is kept for the page's lifetime.

Entry points: `useUrlToken`.

Used by: [frontend/src/features/auth/ResetPasswordPage.tsx](../../frontend/src/features/auth/ResetPasswordPage.tsx), [frontend/src/features/auth/VerifyEmailPage.tsx](../../frontend/src/features/auth/VerifyEmailPage.tsx).

### [frontend/src/features/dashboard/BentoDashboard.test.tsx](../../frontend/src/features/dashboard/BentoDashboard.test.tsx)

Check personal/team dashboard content, weekly-goal editing and save failures, and navigation to team members beyond the displayed rings.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/BentoDashboard.tsx](../../frontend/src/features/dashboard/BentoDashboard.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts).

### [frontend/src/features/dashboard/BentoDashboard.tsx](../../frontend/src/features/dashboard/BentoDashboard.tsx)

Signed-in dashboard presentation for personal weekly progress, editable goals, team activity, and application statistics. Receives loaded data and goal-saving callbacks from App.tsx.

Entry points: `BentoDashboard`, `BentoDashboardSkeleton`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/DashboardCharts.tsx](../../frontend/src/features/dashboard/DashboardCharts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/dashboard/BentoDashboard.test.tsx](../../frontend/src/features/dashboard/BentoDashboard.test.tsx).

### [frontend/src/features/dashboard/DashboardCharts.tsx](../../frontend/src/features/dashboard/DashboardCharts.tsx)

Render dashboard goal rings, sparklines, weekly bars, status strips, and work-arrangement donuts from supplied data. The charts use SVG and shared animation/style helpers rather than loading records themselves.

Entry points: `GoalRing`, `Sparkline`, `WeekBars`, `StatusStrip`, `ArrangementDonut`.

Uses: [frontend/src/app/theme/color.ts](../../frontend/src/app/theme/color.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx).

Used by: [frontend/src/features/dashboard/BentoDashboard.tsx](../../frontend/src/features/dashboard/BentoDashboard.tsx).

### [frontend/src/features/dashboard/dashboardModel.test.ts](../../frontend/src/features/dashboard/dashboardModel.test.ts)

Check dates, goal pacing, progress sentences, and which members appear in dashboard rings using explicit input data.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts).

### [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts)

Pure dashboard calculations and display metadata. Handles local calendar-day formatting, Monday-based weeks, pace labels, stable team ordering, and selecting visible member rings without API calls.

Entry points: `DashboardData`, `parseDay`, `mondayOf`, `isoDay`, `dayOfWeek`, `shortDate`, `weekRange`, `daysSince`, `lastAppliedLabel`, `appliedAgo`, `isQuiet`, `timeAgo` (additional symbols in source).

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx) (additional imports in source).

### [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts)

Share the dashboard animation easing curve and utility-class strings for panels, section labels, and primary buttons. Dashboard and other feature components reuse these presentation constants.

Entry points: `EASE_OUT`, `PANEL`, `EYEBROW`, `PRIMARY_BUTTON`.

Used by: [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx) (additional imports in source).

### [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx)

Provide reusable animated counters, growing percentage bars, and panels with entrance/hover/cursor-glow effects. Dashboard and landing components supply the values, styling, and surrounding motion configuration.

Entry points: `CountUp`, `GrowBar`, `SpotlightTile`.

Uses: [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx), [frontend/src/features/dashboard/BentoDashboard.tsx](../../frontend/src/features/dashboard/BentoDashboard.tsx), [frontend/src/features/dashboard/DashboardCharts.tsx](../../frontend/src/features/dashboard/DashboardCharts.tsx), [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx) (additional imports in source).

### [frontend/src/features/invitations/InvitationInbox.test.tsx](../../frontend/src/features/invitations/InvitationInbox.test.tsx)

Check inviter display names and explicit invitation acceptance. The inbox should load through its interaction flow rather than repeatedly polling in the background.

Uses: [frontend/src/features/invitations/InvitationInbox.tsx](../../frontend/src/features/invitations/InvitationInbox.tsx).

### [frontend/src/features/invitations/InvitationInbox.tsx](../../frontend/src/features/invitations/InvitationInbox.tsx)

Loads incoming workspace invitations and offers accept/decline actions. Notifies the parent after acceptance so available workspaces can refresh; it does not continuously poll.

Entry points: `InvitationInbox`.

Uses: [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/invitations/InvitationInbox.test.tsx](../../frontend/src/features/invitations/InvitationInbox.test.tsx).

### [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx)

The Jobs page (top-bar tab, `/jobs`): software postings from company job boards with search, level, remote, company and hide "May be closed" filters in the URL, laid out like Applications: the filters in a sticky panel, then posting rows beside a preview of the selected one (↑/↓ move it), or the preview in place of the list on narrow screens. An unread posting is read with AI once the selection rests, one at a time; "Open details" opens the drawer with the résumé match.

Entry points: `JobsPage`.

Uses: [frontend/src/features/jobs/api.ts](../../frontend/src/features/jobs/api.ts), [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts), [frontend/src/features/applications/wall/WallFilterBar.tsx](../../frontend/src/features/applications/wall/WallFilterBar.tsx), [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).


### [frontend/src/features/jobs/PostingDrawer.tsx](../../frontend/src/features/jobs/PostingDrawer.tsx)

A posting's details in the same slide-out frame as an application's: facts, everything the posting asks for, the full description, and the résumé tailor matching your résumé against the posting.

Entry points: `PostingDrawer`.

Uses: [frontend/src/features/jobs/usePostingMatch.ts](../../frontend/src/features/jobs/usePostingMatch.ts), [frontend/src/features/resume/ResumeTailorWorkspace.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.tsx), [frontend/src/features/jobs/jobsParts.tsx](../../frontend/src/features/jobs/jobsParts.tsx).

Used by: [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx).

### [frontend/src/features/jobs/PostingPreview.tsx](../../frontend/src/features/jobs/PostingPreview.tsx)

The selected posting in the same frame as an application's preview: level badge and posted date in the hero, location, salary, work and team facts, what the posting asks for (read by AI) above the full description, and "Job posting", "Add to my applications" and "Open details".

Entry points: `PostingPreview`.

Uses: [frontend/src/features/applications/wall/previewParts.tsx](../../frontend/src/features/applications/wall/previewParts.tsx), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts).

Used by: [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx).

### [frontend/src/features/jobs/PostingRow.tsx](../../frontend/src/features/jobs/PostingRow.tsx)

One posting in the Jobs list, built like an application row: monogram, company, role and place, when it went up and its level, with a level-coloured edge and the same selection highlight and chevron.

Entry points: `PostingRow`.

Uses: [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts).

Used by: [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx).

### [frontend/src/features/jobs/api.ts](../../frontend/src/features/jobs/api.ts)

Read open postings and one posting's details from the postings API, have AI read a posting, and load or run your résumé match for it.

Entry points: `postingsApi`.

Uses: [frontend/src/features/jobs/types.ts](../../frontend/src/features/jobs/types.ts).

Used by: [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx), [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).


### [frontend/src/features/jobs/jobsModel.test.ts](../../frontend/src/features/jobs/jobsModel.test.ts)

Check the Jobs page's URL filters (round trip, defaults left out, unknown values ignored), filter counts, posted-ago wording, the add-application link, salary wording and why a posting couldn't be read.

Uses: [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts).


### [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts)

The Jobs page's pure helpers: filters to and from the URL, level labels and colours, how long ago and on what date a posting went up, its stated salary, what to say when AI couldn't read it, and the link that opens the add form filled in from a posting.

Entry points: `postingFiltersFromParams`, `paramsFromPostingFilters`, `postedAgo`, `postedOn`, `addApplicationLink`, `LEVEL_META`.

Uses: [frontend/src/features/jobs/types.ts](../../frontend/src/features/jobs/types.ts).

Used by: [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx).


### [frontend/src/features/jobs/jobsParts.tsx](../../frontend/src/features/jobs/jobsParts.tsx)

Pieces the Jobs preview and drawer share: the level badge, the reading state type, and the note shown while AI reads a posting or when it couldn't.

Entry points: `LevelBadge`, `ReadingNote`, `PostingReading`.

Uses: [frontend/src/features/jobs/jobsModel.ts](../../frontend/src/features/jobs/jobsModel.ts).

Used by: [frontend/src/features/jobs/PostingPreview.tsx](../../frontend/src/features/jobs/PostingPreview.tsx), [frontend/src/features/jobs/PostingDrawer.tsx](../../frontend/src/features/jobs/PostingDrawer.tsx).

### [frontend/src/features/jobs/types.ts](../../frontend/src/features/jobs/types.ts)

Frontend contracts for postings downloaded from job boards: summaries, details with a plain-text description and AI reading, the list envelope with company counts, your résumé match, and the Jobs page's filters.

Entry points: `PostingSummary`, `PostingDetail`, `PostingList`, `PostingFilters`, `PostingLevel`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/features/jobs/api.ts](../../frontend/src/features/jobs/api.ts), [frontend/src/features/jobs/JobsPage.tsx](../../frontend/src/features/jobs/JobsPage.tsx).


### [frontend/src/features/jobs/usePostingMatch.ts](../../frontend/src/features/jobs/usePostingMatch.ts)

Load and run your résumé match for a Jobs posting in the tailor's shared state shape; a missing match (404) is the empty state, and only the résumé can be missing.

Entry points: `usePostingMatch`.

Uses: [frontend/src/features/jobs/api.ts](../../frontend/src/features/jobs/api.ts), [frontend/src/features/resume/useResumeTailor.ts](../../frontend/src/features/resume/useResumeTailor.ts).

Used by: [frontend/src/features/jobs/PostingDrawer.tsx](../../frontend/src/features/jobs/PostingDrawer.tsx).

### [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx)

Compose the public mission headline and an illustrative crew orbiting a shared weekly goal. Coordinate avatar positions, timed application-count cues, and shared landing animation helpers without reading live workspace activity.

Entry points: `LandingHero`.

Uses: [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx), [frontend/src/features/landing/landingHooks.ts](../../frontend/src/features/landing/landingHooks.ts), [frontend/src/features/landing/landingModel.ts](../../frontend/src/features/landing/landingModel.ts), [frontend/src/features/landing/landingParts.tsx](../../frontend/src/features/landing/landingParts.tsx).

Used by: [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx).

### [frontend/src/features/landing/LandingPage.test.tsx](../../frontend/src/features/landing/LandingPage.test.tsx)

Check the public message, signup/login links, section navigation, product explanation, and interactive weekly pledge.

Uses: [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx).

### [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx)

Assemble the signed-out public page from the hero, sample activity stack, product promises/demos, toolkit, weekly pledge, navigation, and signup/login calls to action. Displayed activity and demonstrations are illustrative.

Entry points: `LandingPage`.

Uses: [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx), [frontend/src/features/landing/Pledge.tsx](../../frontend/src/features/landing/Pledge.tsx), [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx), [frontend/src/features/landing/landingData.ts](../../frontend/src/features/landing/landingData.ts), [frontend/src/features/landing/landingHooks.ts](../../frontend/src/features/landing/landingHooks.ts).

Used by: [frontend/src/app/SignedOutRoutes.tsx](../../frontend/src/app/SignedOutRoutes.tsx), [frontend/src/features/landing/LandingPage.test.tsx](../../frontend/src/features/landing/LandingPage.test.tsx).

### [frontend/src/features/landing/Pledge.tsx](../../frontend/src/features/landing/Pledge.tsx)

"Make a pledge": visitors drag a weekly goal and see what keeping it for twelve weeks looks like.

Entry points: `Pledge`.

Uses: [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx), [frontend/src/features/landing/landingModel.ts](../../frontend/src/features/landing/landingModel.ts), [frontend/src/features/landing/landingParts.tsx](../../frontend/src/features/landing/landingParts.tsx).

Used by: [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx).

### [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx)

Render looping sample demonstrations of posting autofill, the application wall, goals, team progress, and resume tailoring. Use local sample values and shared timing helpers to explain features without making real application or provider requests.

Entry points: `AutofillDemo`, `WallDemo`, `GoalDemo`, `TeamDemo`, `TailorDemo`.

Uses: [frontend/src/app/theme/color.ts](../../frontend/src/app/theme/color.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx), [frontend/src/features/landing/landingData.ts](../../frontend/src/features/landing/landingData.ts).

Used by: [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx).

### [frontend/src/features/landing/landing.css](../../frontend/src/features/landing/landing.css)

Ambient keyframes for the landing page. Every animation is opt-in under prefers-reduced-motion: no-preference.

### [frontend/src/features/landing/landingData.ts](../../frontend/src/features/landing/landingData.ts)

Sample people, companies and activity that drive the landing page demos. Everything here is illustrative, not real usage data.

Entry points: `CrewMember`, `CREW`, `crew`, `WallEntry`, `WALL`, `ActivityItem`, `ACTIVITY`, `PILLARS`.

Used by: [frontend/src/features/auth/WallBackdrop.tsx](../../frontend/src/features/auth/WallBackdrop.tsx), [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx), [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx), [frontend/src/features/landing/landingParts.tsx](../../frontend/src/features/landing/landingParts.tsx).

### [frontend/src/features/landing/landingHooks.ts](../../frontend/src/features/landing/landingHooks.ts)

Share spin/counter-spin angles, viewport-aware demo steps, and timed item rotation for landing animations. Each hook handles its timer or motion values and chooses a still state for reduced-motion preferences.

Entry points: `useSpin`, `useStepper`, `useRotation`.

Used by: [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx), [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx), [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx).

### [frontend/src/features/landing/landingModel.test.ts](../../frontend/src/features/landing/landingModel.test.ts)

Check the calculations behind illustrative landing animations and pledge estimates: wrapping indices, ring positions, pace, and score bands.

Uses: [frontend/src/features/landing/landingModel.ts](../../frontend/src/features/landing/landingModel.ts).

### [frontend/src/features/landing/landingModel.ts](../../frontend/src/features/landing/landingModel.ts)

Calculate looping indices, ring positions, goal pace, match-score bands, and clamped pledge estimates for landing illustrations. These pure helpers turn supplied inputs into display values without React state or API calls.

Entry points: `wrapIndex`, `ringPoint`, `Pace`, `paceOf`, `MatchVerdict`, `matchVerdict`, `PLEDGE_MIN`, `PLEDGE_MAX`, `PLEDGE_WEEKS`, `PledgeStats`, `pledgeStats`.

Used by: [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx), [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx), [frontend/src/features/landing/Pledge.tsx](../../frontend/src/features/landing/Pledge.tsx), [frontend/src/features/landing/demos.tsx](../../frontend/src/features/landing/demos.tsx) (additional imports in source).

### [frontend/src/features/landing/landingParts.tsx](../../frontend/src/features/landing/landingParts.tsx)

Provide shared landing branding, navigation/footer links, signup/login buttons, avatars, decorative goal/streak visuals, demo frames, labels, and section reveals. LandingPage and its sections compose these presentation pieces.

Entry points: `Logo`, `LandingNav`, `CtaButtons`, `LandingFooter`, `Avatar`, `AvatarStack`, `GoalRing`, `StreakFlame`, `DemoFrame`, `Kicker`, `Reveal`.

Uses: [frontend/src/app/theme/ThemeToggle.tsx](../../frontend/src/app/theme/ThemeToggle.tsx), [frontend/src/assets/applyhuddle-logo.png](../../frontend/src/assets/applyhuddle-logo.png), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/landing/landingData.ts](../../frontend/src/features/landing/landingData.ts), [frontend/src/features/members/avatar.ts](../../frontend/src/features/members/avatar.ts).

Used by: [frontend/src/features/auth/WallBackdrop.tsx](../../frontend/src/features/auth/WallBackdrop.tsx), [frontend/src/features/landing/LandingHero.tsx](../../frontend/src/features/landing/LandingHero.tsx), [frontend/src/features/landing/LandingPage.tsx](../../frontend/src/features/landing/LandingPage.tsx), [frontend/src/features/landing/Pledge.tsx](../../frontend/src/features/landing/Pledge.tsx) (additional imports in source).

### [frontend/src/features/members/avatar.ts](../../frontend/src/features/members/avatar.ts)

Member avatar helpers shared by the app shell and the dashboard, so a person's initials and colour are the same everywhere they appear.

Entry points: `AVATAR_COLORS`, `avatarColor`, `initials`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/applications/wall/ApplicationDrawer.tsx](../../frontend/src/features/applications/wall/ApplicationDrawer.tsx), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx) (additional imports in source).

### [frontend/src/features/privacy/PrivacyPage.tsx](../../frontend/src/features/privacy/PrivacyPage.tsx)

Public explanation of stored account/application data, workspace visibility, and account data controls. App.tsx allows access regardless of authentication state.

Entry points: `PrivacyPage`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/features/profile/AccountData.tsx](../../frontend/src/features/profile/AccountData.tsx)

Account export and deletion controls. Calls account-data endpoints and asks the parent to clear the session after deletion; backend code owns the actual export and anonymization rules.

Entry points: `AccountData`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/features/profile/DeletedBin.test.tsx](../../frontend/src/features/profile/DeletedBin.test.tsx)

Check restore and confirmed permanent-deletion requests, selected versus all-row actions, cancellation, and the smaller preview without bulk actions.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/profile/DeletedBin.tsx](../../frontend/src/features/profile/DeletedBin.tsx).

### [frontend/src/features/profile/DeletedBin.tsx](../../frontend/src/features/profile/DeletedBin.tsx)

Current-user deleted-application view, usable as a short preview or paginated full bin. Supports restoration and confirmed permanent deletion, including an explicit all-pages selection.

Entry points: `BIN_SECONDARY_BUTTON`, `DeletedBin`.

Uses: [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts).

Used by: [frontend/src/features/profile/DeletedBin.test.tsx](../../frontend/src/features/profile/DeletedBin.test.tsx), [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/features/profile/PasswordForm.tsx](../../frontend/src/features/profile/PasswordForm.tsx)

Signed-in password-change form. Checks minimum length and confirmation for immediate feedback and delegates the authenticated change to its parent callback.

Entry points: `PasswordForm`.

Uses: [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/features/profile/ProfileHub.test.tsx](../../frontend/src/features/profile/ProfileHub.test.tsx)

Check profile/workspace information, deleted-bin navigation, password validation, and appearance controls through the profile screen.

Uses: [frontend/src/app/theme/themeStore.ts](../../frontend/src/app/theme/themeStore.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx)

Profile page composition: member identity, workspaces, weekly summary, appearance, password change, and recently deleted applications. Coordinates the full bin panel and legacy links through URL search parameters.

Entry points: `ProfileHub`.

Uses: [frontend/src/app/components/SideSheet.tsx](../../frontend/src/app/components/SideSheet.tsx), [frontend/src/app/theme/AppearancePicker.tsx](../../frontend/src/app/theme/AppearancePicker.tsx), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/profile/ProfileHub.test.tsx](../../frontend/src/features/profile/ProfileHub.test.tsx).

### [frontend/src/features/profile/SessionList.tsx](../../frontend/src/features/profile/SessionList.tsx)

Session-management view: loads active account sessions and lets a user revoke another session through the authentication API. Marks the current session using server-provided metadata.

Entry points: `SessionList`.

Uses: [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts).

Used by: [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx).

### [frontend/src/features/resume/ResumeProfilePanel.test.tsx](../../frontend/src/features/resume/ResumeProfilePanel.test.tsx)

Check loading, replacing, and removing a resume profile through the fake API, including multipart PDF upload and displayed parser findings.

Uses: [frontend/src/features/resume/ResumeProfilePanel.tsx](../../frontend/src/features/resume/ResumeProfilePanel.tsx).

### [frontend/src/features/resume/ResumeProfilePanel.tsx](../../frontend/src/features/resume/ResumeProfilePanel.tsx)

Resume profile controls: loads the current parsed resume, uploads a replacement PDF, deletes it, and presents parsing/ATS diagnostics returned by the backend.

Entry points: `ResumeProfilePanel`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/features/profile/ProfileHub.tsx](../../frontend/src/features/profile/ProfileHub.tsx), [frontend/src/features/resume/ResumeProfilePanel.test.tsx](../../frontend/src/features/resume/ResumeProfilePanel.test.tsx).

### [frontend/src/features/resume/ResumeTailorWorkspace.test.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.test.tsx)

Check saved analysis, generation, prerequisite/provider errors, and the links offered when resume or job-description input is missing.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/resume/ResumeTailorWorkspace.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.tsx).

### [frontend/src/features/resume/ResumeTailorWorkspace.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.tsx)

Résumé analysis view: readiness checks, generation state, match score, keyword gaps, suggested sections, and copy controls. On a teammate's record with no description, offers to fetch it from the posting or paste it, for the member's analysis only. TailorPanel and Readiness are shared with the Jobs details drawer.

Entry points: `ResumeTailorWorkspace`.

Uses: [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts), [frontend/src/features/dashboard/motion.tsx](../../frontend/src/features/dashboard/motion.tsx).

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/resume/ResumeTailorWorkspace.test.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.test.tsx).

### [frontend/src/features/resume/tailorModel.test.ts](../../frontend/src/features/resume/tailorModel.test.ts)

Check score labels, ordered nonempty analysis sections, and rejection of whitespace- only job descriptions.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/resume/tailorModel.ts](../../frontend/src/features/resume/tailorModel.ts).

### [frontend/src/features/resume/tailorModel.ts](../../frontend/src/features/resume/tailorModel.ts)

Pure presentation rules for resume-tailoring output: score labels, ordered nonempty result sections, and job-description readiness. The backend provider creates and validates the analysis.

Entry points: `MatchVerdict`, `matchVerdict`, `TailorSection`, `tailorSections`, `hasJobDescription`.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts).

Used by: [frontend/src/features/resume/ResumeTailorWorkspace.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.tsx), [frontend/src/features/resume/tailorModel.test.ts](../../frontend/src/features/resume/tailorModel.test.ts), [frontend/src/features/resume/useResumeTailor.ts](../../frontend/src/features/resume/useResumeTailor.ts).

### [frontend/src/features/resume/useResumeTailor.ts](../../frontend/src/features/resume/useResumeTailor.ts)

Loads saved application-specific analysis and resume availability, then exposes generation state/actions to ResumeTailorWorkspace, including a fetched or pasted job description sent with the request when the record has none. Defines TailorState, the shape the Jobs match hook also returns. A missing analysis (404) is an empty state.

Entry points: `useResumeTailor`, `ResumeTailor`.

Uses: [frontend/src/api/client.ts](../../frontend/src/api/client.ts), [frontend/src/features/applications/api.ts](../../frontend/src/features/applications/api.ts), [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/resume/tailorModel.ts](../../frontend/src/features/resume/tailorModel.ts).

Used by: [frontend/src/features/resume/ResumeTailorWorkspace.tsx](../../frontend/src/features/resume/ResumeTailorWorkspace.tsx).

### [frontend/src/features/session/identity.test.ts](../../frontend/src/features/session/identity.test.ts)

Check that the development identity store persists only configured seeded UUIDs and discards a saved identity that is no longer allowed.

Uses: [frontend/src/features/session/identity.ts](../../frontend/src/features/session/identity.ts).

### [frontend/src/features/session/identity.ts](../../frontend/src/features/session/identity.ts)

Explicit development-only identity adapter. Persists only configured seeded user IDs and discards stale selections. SecureIntegratedApp enables it only with development mode and an opt-in flag; normal login uses cookies.

Entry points: `DevelopmentIdentity`, `createIdentityStore`, `configuredDevelopmentIdentities`.

Used by: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx), [frontend/src/features/session/identity.test.ts](../../frontend/src/features/session/identity.test.ts).

### [frontend/src/imports/pasted_text/applyhuddle-dashboard-overvi.md](../../frontend/src/imports/pasted_text/applyhuddle-dashboard-overvi.md)

Preserve the imported dashboard design brief and intended presentation. Runtime behavior is implemented by app/features code rather than this reference prose.

### [frontend/src/main.tsx](../../frontend/src/main.tsx)

Browser entry point: loads the shared styles and mounts App into index.html's root element. Routing, authentication, and page composition begin in app/App.tsx.

Uses: [frontend/src/app/App.tsx](../../frontend/src/app/App.tsx).

### [frontend/src/styles/fonts.css](../../frontend/src/styles/fonts.css)

Loads locally packaged variable fonts and italic variants. Imported first by index.css so UI typography can use the font families defined in theme.css.

### [frontend/src/styles/globals.css](../../frontend/src/styles/globals.css)

Reserved global stylesheet, currently without style rules. The active entry point imports index.css, which composes fonts, Tailwind, and theme styles.

### [frontend/src/styles/index.css](../../frontend/src/styles/index.css)

Stylesheet entry imported by main.tsx. Loads fonts, generated Tailwind utilities, and theme tokens in their intended order.

### [frontend/src/styles/tailwind.css](../../frontend/src/styles/tailwind.css)

Tailwind v4 entry point. Explicitly scans source JavaScript/TypeScript files for utility classes and loads the animation utility extension.

### [frontend/src/styles/theme.css](../../frontend/src/styles/theme.css)

Shared light/dark CSS tokens, base styles, and ambient animations. The dark class comes from themeStore or the pre-paint theme script; components consume these tokens through Tailwind and CSS variables.

### [frontend/src/test/setup.ts](../../frontend/src/test/setup.ts)

Shared Vitest/jsdom setup. Adds DOM assertions, cleans rendered React trees between tests, and supplies scrolling/intersection behavior needed by animation components in a simulated browser.

### [frontend/src/vite-env.d.ts](../../frontend/src/vite-env.d.ts)

Type declarations for Vite client globals and project environment variables. These declarations assist TypeScript; Vite still loads the actual values at development startup or build time.

### [frontend/src/features/applications/wall/previewParts.tsx](../../frontend/src/features/applications/wall/previewParts.tsx)

The frame both wide-screen previews share, so Applications and Jobs look the same: a hero that tilts toward the pointer (not for reduced motion) with the company's initials, an accent bar, a badge and date, company and role; labelled facts that settle in one after another; and the secondary button style.

Entry points: `PreviewHero`, `PreviewFact`, `SECONDARY_ACTION`.

Uses: [frontend/src/features/members/avatar.ts](../../frontend/src/features/members/avatar.ts).

Used by: [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/jobs/PostingPreview.tsx](../../frontend/src/features/jobs/PostingPreview.tsx).

### [frontend/src/features/applications/wall/useMediaQuery.ts](../../frontend/src/features/applications/wall/useMediaQuery.ts)

Subscribe to a CSS media query through React useSyncExternalStore. Recreate the change subscription when the query changes, remove its listener on cleanup, and return false when matchMedia is unavailable or during server rendering. The responsive wall layouts use it to keep React choices aligned with CSS breakpoints.

Entry points: `useMediaQuery`.

Used by: [frontend/src/features/applications/wall/ApplicationSplitView.tsx](../../frontend/src/features/applications/wall/ApplicationSplitView.tsx).

### [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx)

Show the selected posting's saved description, notes, facts (including who found it and how many teammates applied), and links in the split layout. The parent supplies canEdit, extra actions, and the shared drawer opener; the hero and facts come from previewParts.tsx, which Jobs uses too. This presentation component does not fetch, save, or authorize records.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/applications/wall/ApplicationSplitView.tsx](../../frontend/src/features/applications/wall/ApplicationSplitView.tsx).

### [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx)

Render one row with author-supplied data, status, salary, relative date, selection styling, a "Not applied" or "Passed" pill, and how many teammates applied when known. previews determines whether a click selects a preview or opens the drawer; the forwarded list-item ref lets AnimatePresence measure exiting rows.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/wallModel.ts](../../frontend/src/features/applications/wall/wallModel.ts), [frontend/src/features/applications/wall/wallParts.tsx](../../frontend/src/features/applications/wall/wallParts.tsx), [frontend/src/features/dashboard/dashboardModel.ts](../../frontend/src/features/dashboard/dashboardModel.ts), [frontend/src/features/dashboard/dashboardStyles.ts](../../frontend/src/features/dashboard/dashboardStyles.ts).

Used by: [frontend/src/features/applications/wall/ApplicationSplitView.tsx](../../frontend/src/features/applications/wall/ApplicationSplitView.tsx).

### [frontend/src/features/applications/wall/ApplicationSplitView.tsx](../../frontend/src/features/applications/wall/ApplicationSplitView.tsx)

Compose ApplicationRow and ApplicationPreview using the same server page and shared opener, with caller-supplied row pills and preview actions. useMediaQuery follows the CSS lg breakpoint; keyboard arrows move focus, and filtering/paging falls back to the first visible row when selection is absent. CompanyWall determines whether this new layout is active.

Uses: [frontend/src/features/applications/types.ts](../../frontend/src/features/applications/types.ts), [frontend/src/features/applications/wall/ApplicationPreview.tsx](../../frontend/src/features/applications/wall/ApplicationPreview.tsx), [frontend/src/features/applications/wall/ApplicationRow.tsx](../../frontend/src/features/applications/wall/ApplicationRow.tsx), [frontend/src/features/applications/wall/useMediaQuery.ts](../../frontend/src/features/applications/wall/useMediaQuery.ts).

Used by: [frontend/src/features/applications/wall/CompanyWall.tsx](../../frontend/src/features/applications/wall/CompanyWall.tsx).

## Configuration, operations, and existing documentation

70 files.

### [.github/dependabot.yml](../../.github/dependabot.yml)

Configure weekly npm, uv, GitHub Actions, and Docker Compose updates, grouping compatible application dependency upgrades to reduce review noise.

### [.github/workflows/backend-ci.yml](../../.github/workflows/backend-ci.yml)

Run locked Python installation, dependency audit, Ruff, MyPy, migrations, and pytest against an isolated PostgreSQL service. Feature pushes and backend pull requests use path filters; main calls this reusable workflow through the production migration workflow.

### [.github/workflows/production-migrations.yml](../../.github/workflows/production-migrations.yml)

Validate every main commit with Backend CI, then run the protected Production database migrations check. Its secret is available only to the migration step. Both Vercel projects must require this check before promotion.

### [backend/app/commands/migrate_production.py](../../backend/app/commands/migrate_production.py)

Validate the dedicated direct Neon login, assume the existing schema owner, and run Alembic plus release-head verification under one transaction/advisory lock. Failures roll back and avoid exposing connection details. Tested with real PostgreSQL by [test_production_migrations.py](../../backend/tests/test_production_migrations.py), including failed revision rollback, idempotency, and rejection of unsafe URLs and identities.

### [backend/scripts/provision_ci_migrator.sql](../../backend/scripts/provision_ci_migrator.sql)

Provision the dedicated NOINHERIT CI login once as neondb_owner, allowing explicit SET ROLE to the existing schema owner. The password comes from a process variable. See [ADR 0010](../adr/0010-automatic-production-migrations.md) for the GitHub secret and Vercel promotion gates.

### [.github/workflows/production-migration-alerts.yml](../../.github/workflows/production-migration-alerts.yml)

Watch completed production migration workflows independently, test notification behavior, and create issues assigned to Jonathan for unsuccessful main releases. A manual run creates a clearly labeled test issue without database access.

### [.github/scripts/production-migration-alert.cjs](../../.github/scripts/production-migration-alert.cjs)

Select trusted unsuccessful main releases, build metadata-only alerts, and deduplicate issues by workflow run and attempt. Require assignment to the intended recipient and fail visibly when notification cannot be delivered.

### [.github/scripts/production-migration-alert.test.cjs](../../.github/scripts/production-migration-alert.test.cjs)

Exercise failure and timeout alerts, successful/untrusted-run exclusions, duplicate prevention, labeled manual tests, and notification errors using Node's built-in test runner and a recording GitHub API fake.

### [.github/workflows/production-deployment-alerts.yml](../../.github/workflows/production-deployment-alerts.yml)

Listen for Vercel production deployment errors/failures, test deployment and migration notification behavior, and send assigned-issue alerts. Healthy events verify routing without alerting; manual runs test either project without deploying.

### [.github/scripts/production-deployment-alert.cjs](../../.github/scripts/production-deployment-alert.cjs)

Filter Vercel's documented dispatch metadata to the two production projects, build deployment-specific recovery links, and use shared assigned-issue delivery. Handle failures before a deployment ID exists without copying provider error text or logs.

### [.github/scripts/production-deployment-alert.test.cjs](../../.github/scripts/production-deployment-alert.test.cjs)

Cover both projects, early failures, preview/lifecycle exclusions, trusted-event selection, duplicate prevention, manual delivery tests, malformed metadata, and visible notification errors with recording GitHub API fakes.

### [.github/scripts/assigned-alert.cjs](../../.github/scripts/assigned-alert.cjs)

Deliver deployment and migration alerts as issues assigned to Jonathan. Scan bot-authored issues across pages and closed state to suppress replays; verify assignment and propagate API failures without extra credentials.

### [.github/workflows/production-uptime.yml](../../.github/workflows/production-uptime.yml)

Run production public-availability checks about every five minutes and after Vercel production success/promotion. Use a serialized main-only job for incident delivery, with isolated outage/recovery tests and no production credentials.

### [.github/scripts/production-uptime-probes.cjs](../../.github/scripts/production-uptime-probes.cjs)

Validate website HTML and entry JavaScript, direct API/database readiness, and unauthenticated frontend API routing. Bound time and body size, verify content/status, refuse redirects, and retry transient failures before reporting safe codes.

### [.github/scripts/production-uptime-monitor.cjs](../../.github/scripts/production-uptime-monitor.cjs)

Persist Website/API incident state in bot-authored issues, suppress repeat outage alerts, and deliver one recovery comment before closing. Isolate simulated delivery tests and preserve idempotency after interrupted recovery.

### [.github/scripts/production-uptime.test.cjs](../../.github/scripts/production-uptime.test.cjs)

Exercise healthy, transient, and persistent HTTP failures, content validation, destination restrictions, incident recurrence, partial recovery, manual closure, delivery retries, and isolated tests using recording HTTP/GitHub fakes.

### [docs/adr/0011-production-uptime-monitoring.md](../adr/0011-production-uptime-monitoring.md)

Record the owner's GitHub monitoring choice, public probe scope, durable incident lifecycle, credential boundaries, and accepted schedule/inactivity limitations.

### [.github/workflows/codeql.yml](../../.github/workflows/codeql.yml)

Run security-extended CodeQL analysis for Python and JavaScript/TypeScript on PRs, main pushes, manual dispatch, and the configured weekly schedule.

### [.github/workflows/frontend-ci.yml](../../.github/workflows/frontend-ci.yml)

Run locked npm installation, dependency audit, lint, typecheck, tests, and bundle build. Frontend paths and workflow changes trigger this job.

### [.github/workflows/supply-chain.yml](../../.github/workflows/supply-chain.yml)

Scan full repository history for secrets and review newly introduced dependencies for high-severity vulnerabilities. This complements language-specific CI.

### [.gitignore](../../.gitignore)

Exclude generated output, installed dependencies, caches, local environment secrets, and editor files while allowing example environment templates.

### [.gitleaksignore](../../.gitleaksignore)

Record exact accepted secret-scanner finding fingerprints. These suppressions are specific historical matches, not permission to commit credentials.

### [.pre-commit-config.yaml](../../.pre-commit-config.yaml)

Configure optional local Ruff lint/fix and formatting hooks limited to backend files; CI remains the shared validation gate.

### [AGENTS.md](../../AGENTS.md)

Tell coding agents where this repo tracks issues (GitHub Issues), which triage labels it uses, and where its domain docs live, each pointing to a file under docs/agents/. Claude Code loads it automatically while no CLAUDE.md exists.

### [CONTEXT.md](../../CONTEXT.md)

Define the project's domain terms (Posting, Posting key, Application, Job board) and the words to avoid. A glossary only, with no implementation detail; terms are added as decisions settle them.

### [README.md](../../README.md)

Start the project, configure authentication/email/database roles, run validation, and find production migration/retention procedures. Its documentation entry links to the new reading guide.

### [backend/.env.example](../../backend/.env.example)

Provide non-secret backend setup examples and configuration names. Copy into a local .env and consult app/core/settings.py for canonical types/defaults.

### [backend/README.md](../../backend/README.md)

Orient backend readers to layers, local startup, and checks, with links to the detailed backend walkthrough and per-file index.

### [backend/alembic.ini](../../backend/alembic.ini)

Configure Alembic script location and logging. The application settings helper overrides the visible example connection URL at runtime.

### [backend/pyproject.toml](../../backend/pyproject.toml)

Declare Python 3.12 support, runtime/development dependencies, pytest discovery, Ruff checks, and strict MyPy settings. uv resolves these declarations into uv.lock.

### [backend/scripts/check_job_posting_llm.py](../../backend/scripts/check_job_posting_llm.py)

Explicit live check: two public postings, two model calls, no application writes. Run from backend: python -m scripts.check_job_posting_llm --output ../docs/autofill-llm-live-checks.json

Entry points: `RecordingProvider`, `main`.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/app/services/job_posting_extraction_provider.py](../../backend/app/services/job_posting_extraction_provider.py).

### [backend/uv.lock](../../backend/uv.lock)

Generated exact Python dependency resolution used by uv sync --locked. Regenerate through uv when intentionally changing dependencies; do not hand-edit transitive resolution records.

### [compose.yaml](../../compose.yaml)

Define separate pinned-image PostgreSQL development/test containers, local-only ports 5434/5433, health checks, and persistent volumes. Root development scripts and backend tests use these services.

### [dev-backend.ps1](../../dev-backend.ps1)

Start/check the development PostgreSQL service, install locked backend dependencies, migrate, check port availability, and run Uvicorn with visible logs.

### [dev-frontend.ps1](../../dev-frontend.ps1)

Install locked frontend dependencies and run Vite in the current terminal. The script sets the process-local API base for the local launch.

### [dev.ps1](../../dev.ps1)

Print the supported two-terminal development workflow. This compatibility entry point does not start servers; use dev-backend.ps1 and dev-frontend.ps1.

### [docs/adr/0001-lightweight-layered-backend.md](../../docs/adr/0001-lightweight-layered-backend.md)

Record why the backend uses routes, services, repositories, schemas, and models instead of route-centric CRUD or a heavier generic architecture.

### [docs/adr/0002-development-identity-header.md](../../docs/adr/0002-development-identity-header.md)

Record the original local development identity seam and why request bodies must not choose owners. Current cookie authentication and gated fallback add later constraints.

### [docs/adr/0003-workspace-ownership-model.md](../../docs/adr/0003-workspace-ownership-model.md)

Record why workspace roles and application authorship are separate, including shared visibility and retained history after removal.

### [docs/adr/0004-workspace-owner-administration.md](../../docs/adr/0004-workspace-owner-administration.md)

Record owner authority over membership and moderation while preserving application authorship and deletion attribution.

### [docs/adr/0005-workspace-creation-and-email-invitations.md](../../docs/adr/0005-workspace-creation-and-email-invitations.md)

Record user-created workspaces and owner-issued email invitations, including how unknown recipients can be represented before registration.

### [docs/adr/0006-workspace-admin-moderation-role.md](../../docs/adr/0006-workspace-admin-moderation-role.md)

Record the admin role as application moderation authority without owner-only workspace/member/invitation management.

### [docs/agents/domain.md](../../docs/agents/domain.md)

Tell agents to read CONTEXT.md, docs/domain-model.md, and the relevant ADRs before exploring, to use the glossary's terms, and to call out any conflict with an ADR.

### [docs/agents/issue-tracker.md](../../docs/agents/issue-tracker.md)

Record the gh commands agents use for issues, and how /wayfinder represents its map, child tickets, blocking, and claims on GitHub. Pull requests are not treated as triage requests.

### [docs/agents/triage-labels.md](../../docs/agents/triage-labels.md)

Map the five triage roles used by the engineering skills to this repo's label names, which are the defaults.

### [docs/architecture.md](../../docs/architecture.md)

Provide the concise current architecture, request flow, identity/membership/ownership distinctions, and links to the deeper codebase guide.

### [docs/autofill-live-checks-2026-11-28.json](../../docs/autofill-live-checks-2026-11-28.json)

Store ten parser-check samples with result, expected_fields, actual_fields, before_fields, warnings, mismatches, and notes. Root checked_on/timezone/method, result_definitions, and totals describe the saved observations; samples differs from the reports collection used by later LLM checks.

### [docs/autofill-llm-live-checks-2026-11-29.json](../../docs/autofill-llm-live-checks-2026-11-29.json)

Store two gpt-5.4-mini reports with boolean checks, usage, proposed fields, warnings, and posting_details. Root method/model identify the run; the filename carries its date. This is recorded extraction evidence, not a script or a claim about current site availability.

### [docs/codebase/README.md](../../docs/codebase/README.md)

Begin the human-oriented reading path: system diagram, glossary, product journeys, change-location map, and documentation scope.

### [docs/codebase/backend.md](../../docs/codebase/backend.md)

Explain a request end to end, backend layers, stored relationships, permissions, transactions/RLS, account lifecycle, extraction, quotas, and dashboards.

### [docs/codebase/file-index.md](../../docs/codebase/file-index.md)

Index every first-party project file with its purpose, notable symbols/examples, and nearby dependencies or callers. Update this index when adding/removing files.

### [docs/codebase/frontend.md](../../docs/codebase/frontend.md)

Explain browser entry/routing, state ownership, credentialed transport, form/autofill behavior, feature boundaries, styles, and testing patterns.

### [docs/codebase/operations.md](../../docs/codebase/operations.md)

Explain development/configuration files, environment boundaries, dependency tools, CI, database operations, and historical documents/assets.

### [docs/codebase/tests-and-migrations.md](../../docs/codebase/tests-and-migrations.md)

Explain isolated database fixtures, how tests express rules, frontend shims, posting samples, and Alembic branch/merge history.

### [docs/domain-model.md](../../docs/domain-model.md)

Explain current user/workspace/application relationships, explicit invitation acceptance, per-membership goals, URL uniqueness, roles, and deletion/restoration rules in product language. Detailed authentication/private-analysis storage lives in the backend guide.

### [docs/frontend-backend-integration.md](../../docs/frontend-backend-integration.md)

Explain the browser/API connection, cookie/CSRF behavior, local startup, route flow, and manual integration smoke checklist.

### [docs/job-discovery/plan.md](../../docs/job-discovery/plan.md)

Plan Job Discovery, the feature that finds postings matching each member: its destination and v1 scope, proposed design, design review, and the seed decision tickets for the /wayfinder map. Once the map exists on GitHub, the map is the source of truth.

### [docs/job-discovery/resume-skill-builder-notes.md](../../docs/job-discovery/resume-skill-builder-notes.md)

Record what Job Discovery can reuse from the earlier Resume Skill Builder project, what to fix rather than copy, and the starting list of 14 checked company job boards.

### [docs/milestones.md](../../docs/milestones.md)

Track the evolving delivery roadmap from backend foundation through authentication, assistant features, production readiness, and workspace scale. It is planning/history, not an endpoint registry.

### [docs/product-requirements.md](../../docs/product-requirements.md)

Record initial product goals, milestone-one scope, application expectations, non-goals, and future direction. Compare historical scope statements with current source for implemented features.

### [docs/security/SECURITY_AUDIT.md](../../docs/security/SECURITY_AUDIT.md)

Retain the numbered security assessment/task record and reported priorities. Consult implemented source/tests for remediation status and current enforcement.

### [docs/superpowers/specs/2026-06-19-apply-huddle-milestone-1-design.md](../../docs/superpowers/specs/2026-06-19-apply-huddle-milestone-1-design.md)

Preserve the initial backend design: entity/storage boundaries, request flow, explicit seed, validation, and tests. Later features extend this historical specification.

### [docs/superpowers/specs/2026-06-19-authentication-frontend-design.md](../../docs/superpowers/specs/2026-06-19-authentication-frontend-design.md)

Preserve the authentication frontend design, including credentialed requests, restoration, public screens, and development fallback containment.

### [frontend/.env.example](../../frontend/.env.example)

Show public browser-build settings for API routing, CSRF cookie/header names, Turnstile, and gated seeded development identities. VITE_ values are public, not backend secrets.

### [frontend/ATTRIBUTIONS.md](../../frontend/ATTRIBUTIONS.md)

Retain attribution notices for imported design/component resources. Keep it with distributions that include those resources.

### [frontend/README.md](../../frontend/README.md)

Provide frontend configuration, cookie-authenticated integrated behavior, checks, and current implementation boundaries, with links to the detailed guide.

### [frontend/default_shadcn_theme.css](../../frontend/default_shadcn_theme.css)

Retain the default shadcn token stylesheet as a design/reference artifact. The active stylesheet chain starts at src/styles/index.css; this file has effect only if imported.

### [frontend/eslint.config.js](../../frontend/eslint.config.js)

Frontend lint rules for TypeScript, React Hooks, and component exports. Generated shared UI primitives allow variant co-exports; build output is excluded.

### [frontend/guidelines/Guidelines.md](../../frontend/guidelines/Guidelines.md)

Record general/design-system guidance for layout and component variants from the imported design scaffold. Treat examples as design guidance rather than executable application behavior.

### [frontend/index.html](../../frontend/index.html)

Supply the root mount element, metadata, early saved-theme script, and module entry for Vite/React. Browser route fallback ultimately serves this page.

### [frontend/package-lock.json](../../frontend/package-lock.json)

Generated exact npm dependency graph for reproducible npm ci installs and audit policy inspection. Update through npm rather than hand-editing transitive records.

### [frontend/package.json](../../frontend/package.json)

Declare the frontend dependency set, Node requirement, npm scripts, compiler package alias, and dependency override. npm ci uses the paired generated lockfile.

### [frontend/postcss.config.mjs](../../frontend/postcss.config.mjs)

PostCSS Configuration  Tailwind CSS v4 (via @tailwindcss/vite) automatically sets up all required PostCSS plugins — you do NOT need to include `tailwindcss` or `autoprefixer` here.  This file only exists for adding additional PostCSS plugins, if needed. For example:  import postcssNested from 'postcss-nested' export default { plugins: [postcssNested()] }  Otherwise, you can leave this file empty.

### [frontend/public/theme-init.js](../../frontend/public/theme-init.js)

Apply the saved colour mode before first paint.

### [frontend/scripts/README.md](../../frontend/scripts/README.md)

Explain the dependency audit runner and its narrowly approved advisory exception. The policy/check modules implement and test that documented rule.

### [frontend/scripts/audit-policy.check.mjs](../../frontend/scripts/audit-policy.check.mjs)

Check that the dependency-audit exception applies only to the approved development advisory and its permitted dependency paths. Different advisories and affected production copies must still fail the policy.

Uses: [frontend/scripts/audit-policy.mjs](../../frontend/scripts/audit-policy.mjs).

### [frontend/scripts/audit-policy.mjs](../../frontend/scripts/audit-policy.mjs)

Pure dependency-audit acceptance policy. Follows transitive advisory causes, rejects unknown report shapes and severities, and permits only the documented advisory exception when every affected installed copy is development-only.

Entry points: `auditFailures`.

Used by: [frontend/scripts/audit-policy.check.mjs](../../frontend/scripts/audit-policy.check.mjs), [frontend/scripts/audit.mjs](../../frontend/scripts/audit.mjs).

### [frontend/scripts/audit.mjs](../../frontend/scripts/audit.mjs)

Runs npm audit as a subprocess, reads the committed lockfile, and applies audit-policy.mjs. Keeps the full audit report visible and fails closed on malformed output or unaccepted high/critical findings.

Uses: [frontend/scripts/audit-policy.mjs](../../frontend/scripts/audit-policy.mjs).

### [frontend/tsconfig.json](../../frontend/tsconfig.json)

Configure TypeScript target/module/JSX semantics and source coverage for frontend typechecking. The npm typecheck script selects the compiler implementation.

### [frontend/vercel.json](../../frontend/vercel.json)

Configure static-host security headers, same-origin API rewrite, and SPA history fallback. This is separate from API response middleware.

### [frontend/vite.config.ts](../../frontend/vite.config.ts)

React/Tailwind build and test configuration. Resolves exported Figma assets, defines the source alias, keeps fonts as files, and configures Vitest with jsdom.

### [stop-dev.ps1](../../stop-dev.ps1)

Force-stop processes listening on development ports 8000/5173, then verify availability. It identifies processes by port and does not prove project ownership.

### [backend/scripts/check_job_posting_sources_llm.py](../../backend/scripts/check_job_posting_sources_llm.py)

Run explicitly selected public-source/model checks or replay saved evidence offline. Recording/replay adapters retain document identity, review() compares expected source facts, and check() distinguishes fetch blocks from extraction failures. Live mode can invoke the configured paid provider; replay uses .pytest_cache artifacts without model calls or application writes.

Uses: [backend/app/core/errors.py](../../backend/app/core/errors.py), [backend/app/core/settings.py](../../backend/app/core/settings.py), [backend/app/schemas/job_posting_extraction.py](../../backend/app/schemas/job_posting_extraction.py), [backend/app/services/job_posting_autofill_service.py](../../backend/app/services/job_posting_autofill_service.py), [backend/app/services/job_posting_document.py](../../backend/app/services/job_posting_document.py).

### [docs/autofill-llm-source-checks-2026-11-29.json](../../docs/autofill-llm-source-checks-2026-11-29.json)

Store eight per-source reports with status, review_result, method, model/prompt, and available expected_fields/checks/output details. Root checked_on/timezone/note and totals explain the run. Per-row methods distinguish rechecks or saved source from new fetch/model work; blocked rows do not establish extraction correctness.

### [docs/autofill-llm-control-checks-2026-11-29.json](../../docs/autofill-llm-control-checks-2026-11-29.json)

Store two gpt-5.4 control reports under reports, with boolean checks, token usage, proposed fields, warnings, and posting_details. Root method/model identify the run; its date is encoded in the filename, not a checked_on property.

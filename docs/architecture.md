# ApplyHuddle architecture

For the guided reading order and every file's role, start with
[the codebase guide](codebase/README.md) and [file index](codebase/file-index.md).
This page describes the current implementation; dated milestone specs and ADRs
record the decisions made at the time they were written.

## What runs where

ApplyHuddle is a shared job-application workspace. React and TypeScript render
the browser application; FastAPI handles HTTP requests; SQLAlchemy reads and
writes PostgreSQL. Alembic changes the database schema. SMTP delivers account
verification and password-reset links. The backend's AI provider adapter supports
resume tailoring; provider selection and limits come from server settings.

```mermaid
flowchart LR
    Browser[React pages] --> Features[Typed feature API adapters]
    Features --> Client[Cookie and CSRF HTTP client]
    Client --> Routes[FastAPI routes and dependencies]
    Routes --> Services[Business services]
    Services --> Repositories[SQLAlchemy repositories or direct queries]
    Repositories --> DB[(PostgreSQL with row security)]
    Services --> Email[SMTP delivery]
    Services --> AI[AI provider adapter]
```

Development uses Vite on port 5173, FastAPI on port 8000, and the Compose
PostgreSQL service on host port 5434. The default browser base URL is `/api`:
Vite forwards those requests to FastAPI. Versioned endpoints live under
`/api/v1`; health checks live at `/health` and `/health/db`.
`frontend/vercel.json` contains hosting headers and rewrites, including the
configured API destination and SPA fallback. A different deployment needs
matching routing, cookie, origin, and server settings.

## Follow one request

1. `frontend/src/main.tsx` mounts `App`. `App.tsx` creates the router, API
   client, authentication boundary, selected workspace, and page controllers.
2. A feature adapter in `features/applications/api.ts` or `features/auth/authApi.ts`
   builds the endpoint path and request payload.
3. `api/client.ts` adds browser credentials, applicable CSRF headers, JSON or
   multipart bodies, and query parameters. Eligible 401 failures share one
   refresh operation and retry once. Backend error envelopes become `ApiError`.
4. `backend/app/main.py` installs middleware, error handlers, and routes.
   Dependencies resolve the database session, authenticated user, and workspace
   access before the route delegates business work.
5. Services enforce business rules and control mutation commits. Repositories
   encapsulate much of the querying; some services query their own supporting
   tables directly. Models describe stored rows; Pydantic schemas describe
   accepted input and returned JSON.
6. The page presents the response or maps error details to form/page feedback.
   A TypeScript response type assists callers but does not itself validate JSON.

## Identity, membership, and ownership

Normal authentication uses HTTP-only access and rotating refresh cookies,
CSRF proofs, and server-side session records. The browser never reads JWTs.
`AuthProvider` distinguishes session initialization, authenticated,
unauthenticated, and recoverable-error states. Stale restoration results are
ignored after a newer attempt or logout.

Signup holds a pending registration until email verification. Verification
creates the user and requested workspace with an owner membership. Invitations
are handled separately through the invitation inbox. Password reset uses emailed
one-time tokens. Session and password controls can revoke existing access.

A workspace membership grants visibility to active workspace applications.
Application ownership grants editing. Application owners and workspace
owners/admins can soft-delete. Deleted-bin listing, restoration, and permanent
deletion are tied to the person who deleted the application. These checks are
implemented in backend services, with PostgreSQL row security as another
boundary when using the restricted runtime database role. UI controls provide
feedback but do not grant authority.

The optional seeded-identity adapter requires explicit frontend and backend
development settings. It is separate from normal sign-in. Workspace selection
and administration, invitations, weekly goals, team statistics, resume upload,
resume tailoring, account data controls, and the deleted bin are implemented.

## Frontend organization

`app/App.tsx` still contains several page controllers and form helpers, making
it larger than a router-only module. `features/` holds feature views, hooks,
API adapters, and pure calculations. `app/components/ui/` contains shared
presentation primitives; their presence does not mean every primitive is used.
`styles/index.css` loads fonts, Tailwind, and theme tokens. The pre-paint theme
script and React theme store share a saved preference.

Job-posting autofill returns suggestions for review. The form tracks manual
edits separately from suggested values, preserves deliberate clearing, and
ignores outdated responses after URL/workspace changes. Saving remains a
separate action. Read the current autofill service alongside its tests for
fetching, extraction, and supported page behavior.

## Data, startup, and validation

Migrations change schema; explicit seed commands create development data.
API startup does not seed users or applications. Runtime database credentials
and migration credentials have different privileges; follow the root README
for provisioning and maintenance commands.

Frontend checks are ESLint, TypeScript, Vitest, audit-policy tests, and the
Vite build. Backend checks are Ruff, MyPy, migration checks, and Pytest against
the isolated PostgreSQL test service. CI definitions live in `.github/workflows`.
See [the integration guide](frontend-backend-integration.md) for local setup
and a current manual smoke checklist.

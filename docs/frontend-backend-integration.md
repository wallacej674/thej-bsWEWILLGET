# Frontend and backend integration

Read [architecture.md](architecture.md) for the request flow and
[codebase/README.md](codebase/README.md) for a guided source tour.
The root [README](../README.md) has the full environment and database runbook.

## Default local connection

| Component | Local address | Configuration |
| --- | --- | --- |
| Browser/Vite | `http://localhost:5173` | `frontend/vite.config.ts` |
| FastAPI | `http://127.0.0.1:8000` | backend settings and Uvicorn |
| Development PostgreSQL | host port `5434` | `compose.yaml` |
| Browser API base | `/api` | `VITE_API_BASE_URL` |

`frontend/src/api/client.ts` turns the base `/api` into `/api/v1` endpoint
paths. Vite forwards `/api` to FastAPI without stripping the prefix. This
keeps development requests and authentication cookies on the browser origin.
Do not include `/api/v1` in `VITE_API_BASE_URL`; the client adds it.

An explicitly separate API origin requires matching backend CORS and cookie
settings. Production frontend rewrites and headers live in
`frontend/vercel.json`; its API destination must match the deployed backend.
Frontend `VITE_` values are public build configuration. SMTP credentials, JWT
signing keys, database URLs, and provider secrets belong on the backend.

## Start locally

From the repository root, run the supported two-terminal workflow:

```powershell
# Terminal 1
.\dev-backend.ps1
```

```powershell
# Terminal 2
.\dev-frontend.ps1
```

Prepare the local environment files from `backend/.env.example` and
`frontend/.env.example` before starting; preserve existing local values.
The backend script starts PostgreSQL, syncs locked dependencies, applies
migrations, checks port 8000, and starts Uvicorn. The frontend script installs
locked dependencies and starts Vite with `/api` as its browser API base.
The root README also documents equivalent manual commands and explicit seeds.
`dev.ps1` prints this workflow; it does not launch servers itself.
`stop-dev.ps1` stops listeners on ports 8000 and 5173, so confirm those
listeners belong to this project before using it.

Open `http://localhost:5173`. The normal flow is email/password sign-in.
For a new account, configure verification email and complete signup. Seeded
users need passwords assigned through the administrative command documented
in the root README before normal password login can work.

## Cookies, errors, and workspace state

The API client sends `credentials: "include"`. Unsafe requests use the access
CSRF proof; refresh uses the refresh proof; logout can send both. Access
JWTs remain HTTP-only. Concurrent eligible 401 failures share a refresh
request, then each original request retries once. A failed refresh informs
the authentication boundary and preserves the original request error.

`AuthProvider` asks for `/users/me` before listing workspaces. A missing
session leads to public routes; a connection/server failure produces a retry
state. `AuthenticatedApp` maintains the available workspace list and active
selection. Invitations and workspace changes can refresh this list.

Requests for applications include the active workspace ID in the path.
Creation assigns ownership on the server. Editing requires application
ownership. Soft deletion also permits workspace owners/admins. The deleted
bin, restore, and permanent-delete rules use the deleting user's identity.
Field-level validation details are preserved by `ApiError` and mapped where
possible; network and access failures appear as page/form states or toasts.

## Routes and development identity

Signed-out visitors can reach `/`, `/login`, `/signup`, and
`/forgot-password`. `/verify-email`, `/reset-password`, and `/privacy` are
handled independently of sign-in state. Signed-in routes include `/`,
`/applications`, `/applications/new`, `/applications/:applicationId`,
`/applications/:applicationId/edit`, `/workspace`, and `/profile`.
The old `/deleted` route redirects to `/profile?bin=open`.

The optional development identity adapter is enabled only in a development
build with `VITE_ENABLE_DEV_IDENTITY_SWITCHER=true`, configured seeded IDs,
and the matching backend `DEV_IDENTITY_HEADER_ENABLED=true` setting. The
backend restricts its use to development/test and same-machine requests.
Normal authentication does not require seeded identity variables.

## Validation

From `frontend/`:

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

From `backend/`, after starting the isolated test database with
`docker compose up -d db-test` from the repository root:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run python -m pytest
```

These are documented project commands, not evidence that they were run in
any particular session. Backend tests require their own PostgreSQL database;
never point them at production. CI workflows define the automated gates.

## Manual smoke checklist

These checks exercise the running browser/API integration. Use disposable
local accounts and application records; permanent deletion cannot be undone.

1. Open the signed-out landing page and follow sign-in/signup links. Confirm
   a protected route requests authentication.
2. Complete verification for a local test registration, sign in, reload, and
   confirm the cookie session restores. An unconfigured email sender should
   produce a recoverable delivery error rather than silently verify anyone.
3. Create an application manually, then try posting-URL autofill on a second
   form. Confirm typed values survive and suggestions require review/save.
4. With another member, confirm shared active visibility and owner-only
   editing. With an admin, confirm moderation deletion is available.
5. Check the deleting user's profile bin, restore the disposable record, and
   confirm it returns to the active list. Test permanent deletion only on
   disposable data after reviewing the confirmation.
6. Invite another local account, accept from its inbox, and switch workspaces.
   Confirm the active workspace scopes applications and member administration.
7. Change a weekly goal and check dashboard/team results. Upload a disposable
   resume and try tailoring only with the required provider setup and quotas.
8. Sign out, try a password-reset link, and confirm missing/expired links offer
   recovery. Check light/dark appearance persists across reloads.
9. Stop the local API and retry a data load. Confirm a connection error is
   shown, rather than an empty successful result.

There is no browser end-to-end suite in this repository. Component and API
unit/integration tests do not replace these full browser checks.

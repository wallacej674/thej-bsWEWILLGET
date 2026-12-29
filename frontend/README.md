# ApplyHuddle frontend

The frontend is a React, TypeScript, Vite application integrated
with the ApplyHuddle FastAPI backend. npm is the package manager; use the
committed `package-lock.json` and `npm ci`.

Start with the [codebase reading guide](../docs/codebase/README.md) and
[frontend file guide](../docs/codebase/frontend.md) to understand how pages,
API adapters, authentication, shared components, and styling fit together.

## Configure and run

First configure, migrate, and start the backend as described in the repository
README. Seeding is optional development data; normal signup uses verified
email accounts. Copy the frontend environment example:

```powershell
Copy-Item .env.example .env.local
```

Normal email/password authentication needs only the API base for local routing:

```dotenv
VITE_API_BASE_URL=/api
```

For the optional development identity adapter, additionally configure:

```dotenv
VITE_API_BASE_URL=/api
VITE_ENABLE_DEV_IDENTITY_SWITCHER=true
VITE_JONATHAN_USER_ID=<Jonathan UUID printed by backend seed>
VITE_KAREEM_USER_ID=<Kareem UUID printed by backend seed>
```

Vite forwards `/api` to the backend at `http://127.0.0.1:8000`. This keeps
browser requests and authentication cookies on the frontend origin. If you
explicitly configure a separate API origin, allow the Vite origin in the backend:

```dotenv
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

Install and start:

```powershell
npm ci
npm run dev
```

Open `http://localhost:5173`.

## Production releases

Every merge to `main` runs backend validation and production database migrations,
including frontend-only releases. Both the API (`thej-bs-wewillget`) and frontend
(`thej-bs-wewillget-lss1`) require the **Production database migrations** GitHub
check before Vercel promotes a production build. A failed or missing check holds
promotion while the previous release continues serving.

To restore this gate if a Vercel project is recreated, open **Settings → Build
and Deployment → Deployment Checks → Add Checks → GitHub → Select checks to add**.
Enable **Show All Checks**, select **Production database migrations** from a main
release, and add it for **Production**. Keep automatic production aliasing enabled.
The database migration secret belongs only in GitHub's **Production** environment.

See the [production database runbook](../README.md#production-database) and
[ADR 0010](../docs/adr/0010-automatic-production-migrations.md) for release recovery
and migration compatibility requirements.

API and frontend production deployment failures send the same GitHub/email alerts
as migration failures. See the [deployment alert runbook](../README.md#production-deployment-failure-alerts)
for project-specific delivery tests and recovery.

The [uptime monitor](../README.md#production-uptime-alerts) checks the website HTML
and main JavaScript asset, API/database readiness, and frontend API routing about
every five minutes. It sends an outage alert and a recovery notice through GitHub
and email; it does not execute the React app or authenticated user journeys.

## Integrated behavior

- The normal application flow uses cookie-based email/password authentication.
  JWTs remain in HTTP-only cookies and are never stored in browser storage.
- The developer identity switcher is disabled by default. It is available only
  in development when `VITE_ENABLE_DEV_IDENTITY_SWITCHER=true`; the backend
  remains the authority for user, workspace, and application ownership.
- The typed API client targets `/api/v1`, serializes JSON, handles 204
  responses, and converts backend error envelopes into `ApiError`.
- Browser routes cover the dashboard, applications list, create, detail, edit,
  current-user deleted records, workspace, profile, and not-found pages.
- Active applications are shared across workspace members. Editing requires
  application ownership. Authors and workspace owners/admins can soft-delete;
  the deleting user controls restoration and permanent deletion. Backend
  authorization is definitive.
- Backend validation details are mapped to form fields when possible. Network,
  access, and unexpected-response failures use page or toast error states.

## Validation commands

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

CI runs those commands on Node.js 22 after `npm ci`. React Router requires at
least Node.js 22.22.

`npm run typecheck` invokes TypeScript 7.0.2 through the `typescript-compiler`
npm alias. The `typescript` dependency supplies the TypeScript 6.0.3 API for
typescript-eslint, whose supported range is currently below 6.1. Use the npm
script so type checks consistently run the version 7 compiler.

## Implementation notes and limits

- `src/app/App.tsx` contains routing, workspace selection, page controllers,
  and the application form. Feature folders hold reusable views and rules.
- Workspace switching, administration, invitations, weekly goals, resume
  upload/tailoring, profile controls, and the deleted bin are implemented.
- The old `/deleted` URL redirects to the profile bin.
- The seeded identity adapter requires development mode and explicit opt-in.
- Hosting configuration is in `vercel.json`; client routes need the SPA
  fallback and API requests need a correctly configured backend destination.
- There is no browser end-to-end test suite. See the
  [integration guide](../docs/frontend-backend-integration.md) for manual smoke
  checks, cookie behavior, local routing, and backend authorization rules.

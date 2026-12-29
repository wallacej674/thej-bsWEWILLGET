# Read the ApplyHuddle codebase

ApplyHuddle lets people share postings before applying, request private reviews of
selected résumé text, publish weekly check-ins, and record actual job applications.
Home collects real next steps alongside application progress and personal goals.
This guide explains the implementation in this checkout, including work already
in progress when the documentation was written. Older milestone plans describe
the project's history; they do not always describe today's behavior.

Start here even if you have never worked with React, FastAPI, or SQLAlchemy.
The [file index](file-index.md) has an entry for every version-controlled project
file and meaningful new project file, with its purpose and nearby code to read.

## A useful reading order

1. Read the system picture and glossary below.
2. Follow one browser action through [the backend guide](backend.md#follow-one-request).
3. Read [the frontend guide](frontend.md) to see how pages obtain and display data.
4. Read [tests and migrations](tests-and-migrations.md) for concrete examples of
   permissions, error cases, and schema history.
5. Use [operations](operations.md) when running, configuring, or validating the app.
6. Find a specific file in [the complete file index](file-index.md). Source-file
   headers explain that file's job without requiring this entire guide first.

## The system picture

```mermaid
flowchart LR
  Person[Person using the browser] --> React[React pages and feature components]
  React --> Client[Typed API client]
  Client -->|cookies and CSRF headers| API[FastAPI routes and dependencies]
  API --> Services[Services: business rules and transactions]
  Services --> Repos[Repositories: SQL queries]
  Repos --> DB[(PostgreSQL)]
  Services --> Mail[SMTP email delivery]
  Services --> AI[Configured AI provider]
  Services --> Fetch[Restricted public posting fetcher]
```

The browser owns interaction state: an open drawer, unsaved fields, filters,
loading indicators, and errors. The backend owns persistent truth: identity,
membership, permissions, application records, goals, and private resume data.
PostgreSQL enforces constraints and selected row-security policies as another
layer. SMTP and AI are replaceable external adapters, so tests can use fakes.

The repository has two applications. `frontend/` is a React/TypeScript single-page
application bundled by Vite. `backend/` is a Python FastAPI service using
SQLAlchemy and Alembic with PostgreSQL. Root PowerShell scripts start local
development services; GitHub workflows run their checks independently.

## Vocabulary that helps when reading

| Term | Meaning here |
| --- | --- |
| Component | A React function that renders part of the interface and may manage interaction state. |
| Hook | A React function beginning with `use`; shares stateful behavior, effects, or subscriptions. |
| Pure model/helper | A function that computes a value from inputs, such as a label or filter query, without making a request. |
| Route | A browser URL/page or a backend HTTP handler. Check whether the file is TSX or Python. |
| Dependency | A FastAPI-provided value/check, such as a database session, authenticated user, or membership. |
| Schema | A Pydantic API contract: accepted fields, validation rules, and serialized response shape. |
| Database model | A SQLAlchemy class describing a table and its constraints. It is separate from an API schema. |
| Repository | Code that builds SQL queries and returns rows/aggregates. It does not replace service authorization. |
| Service | Code that applies product rules, coordinates repositories/adapters, and decides transaction boundaries. |
| Transaction | A group of database operations committed together or rolled back together. |
| Migration | A versioned schema change. `revision` and `down_revision` define its place in Alembic's graph. |
| Workspace membership | A user's access to one shared workspace, including their role and weekly goal. |
| Application owner/author | The user who recorded an application. This differs from the workspace owner role. |
| Soft deletion | Keep a row but set `deleted_at` and deletion attribution; normal active queries hide it. |
| CSRF | A check tying unsafe cookie-authenticated requests to a token that the frontend sends in a header. |
| JWT | A signed access/refresh token kept in HTTP-only cookies; a database session still controls revocation. |
| RLS | PostgreSQL row-level security. Policies use the authenticated actor bound to the current transaction. |
| Fixture | A reusable test setup value, such as a user, isolated session, or fake provider. |

## Follow the important product journeys

**Signing in.** The login form uses `authApi`, the shared browser client, the
backend auth route, and `AuthenticationService`. Password verification and source
throttling precede session creation. The route commits the result and sets
cookies. The browser then discovers `/users/me` and accessible workspaces.

**Creating an application.** `ApplicationFormPage` in `App.tsx` holds editable
fields. Autofill can propose values, but saving is a separate request.
`applicationsApi.create` reaches the applications route; membership is checked,
the service assigns ownership from the current user and validates duplicates,
and PostgreSQL persists the row. The response supplies the saved public record.

**Seeing the team.** The dashboard combines a bounded workspace summary, personal
weekly progress, and paginated accountability. The company wall uses server-side
filters and pagination. Display-only helpers turn returned values into labels,
colors, progress rings, and charts.

**Joining a workspace.** An owner records an email invitation. The recipient
sees it in an authenticated inbox and accepts or declines it explicitly.
Verification creates the requested fallback workspace and does not automatically
accept invitations. Acceptance checks current capacity while holding a
workspace lock.

**Deleting and restoring.** Authors can edit their own applications. Authors,
workspace owners, and admins can soft-delete. The user who performed deletion
can restore or permanently erase those deleted entries. This distinction is
why deletion attribution is stored separately from application ownership.

**Tailoring a resume.** A user uploads a PDF; the server stores bounded extracted
text and warnings. For a visible application with a job description, that user
can request personal analysis. Capacity is reserved before provider work; the
validated result is stored per application, requesting user, and prompt version.
Running this on someone else's visible posting does not change their application
or their own private analysis.

## Where to change something

For shared search, start with [ADR 0010](../adr/0010-shared-search-and-private-reviews.md)
and the [domain model](../domain-model.md). Browser flows live together in
`frontend/src/features/huddle/`; backend boundaries are posting shares and
collaboration services. Jobs owns Browse/Shared with me/Sent; `/huddle` owns reviews,
check-ins and chat; Home composes private actions and bounded next-action cards.

| You want to understand or change… | Start with… | Then read… |
| --- | --- | --- |
| A page, route, form, or workspace selection | `frontend/src/app/App.tsx` | Corresponding feature directory and `features/applications/api.ts` |
| Login/session behavior in the browser | `features/auth/AuthProvider.tsx` | `api/client.ts`, `authApi.ts`, backend auth route/service |
| An application permission or lifecycle rule | `backend/app/services/application_service.py` | Applications routes, repository, lifecycle tests |
| Member/invitation permissions | `backend/app/services/workspace_service.py` | Workspace repository, workspace/invitation routes, admission tests |
| A validation error or response field | Backend `schemas/` file | Matching frontend `types.ts` and API wrapper |
| A stored field, index, or database constraint | Backend `models/` file | Alembic versions and repository queries |
| Appearance or animations | Feature styles and model helpers | Shared theme store, styles, and UI primitives |
| Environment/startup configuration | Backend `core/settings.py`, frontend `vite-env.d.ts` | `.env.example` templates and local scripts |

Paths abbreviated in this table are expanded and linked in the file index.

## Scope and maintenance

The inventory covers first-party source, tests, migrations, configuration,
workflows, scripts, checked-in examples, design notes, and assets. Generated lock
files and binary assets are explained as artifacts rather than line-by-line
source. Installed dependencies, build output, caches, `.git` internals, and local
secret environment files are intentionally outside the codebase documentation.

Comments explain intent, contracts, and non-obvious decisions. Names and small
straight-line expressions remain readable as code. Tests are behavioral examples,
not proof that a live deployment has the same configuration. When changing a
feature, update its module header, affected guide sections, and file-index entry;
when changing storage, add a new migration rather than rewriting applied history.

Keep function and type documentation beside the code it explains. Describe
important inputs, returned values, permissions, side effects, and failure states.
Explain why asynchronous results can be ignored, why a query needs a particular
scope or lock, and why null differs from an omitted field. Update those comments
when behavior changes. Test helpers should identify their simulated boundary
and the scenario they make observable. For strict JSON, generated output, and
raw fixtures, use the adjacent guides instead of inserting unsupported syntax
or changing sample content.

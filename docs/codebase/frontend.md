# Understand the frontend

Shared-search components live in `src/features/huddle/`. `SharePostingDialog`
previews public posting details, reason and audience; `SharedPostings` is composed
into the existing Jobs page's received/sent views. `HelpRequests` sends an explicitly
selected text snapshot to a chosen teammate or the current workspace. `ReviewList`
shows authorship, audience, state and comment counts, and `ReviewDetail` shows the
selected review with its paginated discussion and requester close/delete controls. `WeeklyCheckins` previews publication text.
`PersonalActions` owns private optional-date actions, and `NextActionsHome` makes
bounded, server-filtered source requests for real outstanding work.

`HuddlePage` shows who has checked in this week above reviews, check-ins and chat, rather than a second posting inbox.
`useChat` polls the conversation every five seconds while the page is visible, and
`chatModel` merges each poll without hiding gaps.
`App.tsx` supplies existing session/workspace context and keys relevant route pages
by user/workspace; loaders ignore stale responses. The shared client supports PUT
for weekly publication with its normal cookie/CSRF handling. The server supplies
today/week/timezone, so browser locale never decides weekly ownership or overdue dates.

The frontend turns server records into pages and interactions. It is a React
single-page application written in TypeScript, bundled by Vite, styled with
Tailwind/CSS, and tested with Vitest and Testing Library. The
[file index](file-index.md#frontend-application) explains each component, hook,
test, stylesheet, and reusable UI primitive.

## Start at the entry point

`frontend/index.html` loads the small theme initialization script before React,
then `src/main.tsx` imports styles and mounts `App`. Most route/session/workspace
composition is in `src/app/App.tsx`. Feature directories contain focused screens,
hooks, presentation components, pure computation helpers, and neighboring tests.

`App.tsx` is large because it still includes application pages, forms, workspace
management, and several shared pieces. Search for its named functions instead
of reading all JSX sequentially. Useful landmarks include `ApplicationFormPage`,
`WorkspacePage`, `TeamAccountabilityCard`, and the session/workspace loaders.
Tests import some of these directly to exercise them with a supplied context.

```mermaid
flowchart TD
  Entry[main.tsx] --> App[App.tsx: router, auth and workspace composition]
  App --> Public[SignedOutRoutes: landing/login/signup/reset]
  App --> Shared[Authenticated layout and workspace context]
  Shared --> Dashboard[BentoDashboard]
  Shared --> Wall[CompanyWall and application pages]
  Shared --> Workspace[Workspace management and invitations]
  Shared --> Profile[ProfileHub and deleted bin]
  Shared --> Tailor[ResumeTailorWorkspace]
  Dashboard --> API[features/applications/api.ts]
  Wall --> API
  Workspace --> API
  Profile --> API
  Tailor --> API
  API --> Client[api/client.ts]
```

## Three kinds of state

| State | Examples | Where to look |
| --- | --- | --- |
| Persistent server data | Current user, accessible workspaces, applications, goals, saved analysis | Feature API functions and backend contracts |
| Browser/UI state | Unsaved form fields, open drawer/sheet, selected row IDs, loading/error state | Components and feature hooks |
| Derived display values | Salary labels, goal progress, colors, filter counts, coaching text | `*Model.ts`, query helpers, and avatar/color helpers |

This separation explains why a page may have both a `Component.tsx` and a
`model.ts` with tests. The model calculates display behavior from inputs; it is
not a database model. The backend remains authoritative even when the browser
validates a field or hides an unavailable action.

## Authentication and the API client

`features/auth/AuthProvider.tsx` owns restoring, authenticated, and signed-out
states. It delegates requests to `authApi.ts`; after login it discovers the user
and workspace choices through the application's API boundary. Sequence guards
prevent older restoration responses from replacing newer session state.

`api/client.ts` centralizes HTTP behavior:

- Normalize the configured base into `/api/v1` URLs. The special `/api` base
  keeps browser requests on the same origin; Vite proxies those locally.
- Include credentials on requests. JavaScript does not read the HTTP-only JWTs.
- Copy the access or refresh CSRF cookie into the corresponding header for
  unsafe methods. Logout can send both contexts.
- Preserve `FormData` so the browser can set the multipart upload boundary.
- Convert domain error envelopes into `ApiError(status, code, message, details)`.
- Share one in-flight refresh between simultaneous expired-access requests, then
  retry each original request once. Public credential flows disable inappropriate
  refresh/retry behavior.

`features/applications/api.ts` groups typed operations as `sessionApi`,
`workspaceApi`, `invitationApi`, `profileApi`, and `applicationsApi`.
`features/applications/types.ts` mirrors response/request contracts for the
browser. Those types help compilation; backend schemas and runtime checks still
decide what is accepted.

`features/session/identity.ts` is an explicitly enabled development alternative
using seeded UUIDs. Both frontend and backend gates must permit it; it is not the
normal production identity flow.

## Application form and autofill

The form holds input as editable browser state and converts it to an
`ApplicationPayload` on submit. Required fields and salary checks provide quick
feedback; the server performs final validation and duplicate detection.

Autofill is a proposal request. The form tracks whether fields were changed by
the user and whether an asynchronous response still belongs to the current URL
and current interaction. A delayed result must not replace newer user edits or
details from a different posting. Salary ranges may require an explicit choice
instead of combining unrelated bands. Review returned warnings before saving.

`formValidation.ts` bounds numeric salary input before serialization.
`query.ts` translates filter state into backend parameter names. Application
lists and the company wall use server pagination; filtering a single page of
browser records would not correctly filter the whole workspace.

## Application list and posting preview

`CompanyWall` connects the current server page to `ApplicationSplitView`.
`ApplicationRow` shows each record; `ApplicationPreview` shows the selected
posting beside the list on wide screens. `useMediaQuery` follows the CSS `lg`
breakpoint and cleans up its browser listener when the query changes.

A wide-screen click selects the preview, while a double-click or Open details
opens the shared drawer. Narrow screens open the drawer directly. Arrow keys
move row focus and the wide-screen preview. Filtering/paging falls back to the
first visible record if the selected ID is absent. Data loading, permission
checks, and saved-record changes remain in the parent/API layers.

## Not applied and Passed views

The Applications page's view switch (`WallFilterBar`) shows **All applications**,
**Not applied** (teammates' postings you have no record of and haven't passed
on, one row per posting) or **Passed**. The view lives in the URL (`?view=`), is
sent to the list endpoint, and combines with the other filters; the counts come
from the list response's `view_counts`. `/to-apply` redirects to the Not applied
view, and the dashboard's "From your team" tile links there.

In the All view, rows for teammates' postings you have no record of
(`viewer_applied === false`, not closed) carry a "Not applied" or "Passed" pill
(`wallModel.postingMarker`). The preview and drawer show `PostingActions`:
**I applied too**, plus **Not for me** or **Bring back**. `postingActions.ts`
runs those requests with their toasts (Undo after a pass) and is shared with the
full record page's **I applied too**. In the Not applied and Passed views, rows
and the preview say how many teammates applied (`applicant_count`). The
dashboard tile reads `to_apply_count` and `found_applied_count` from `my-week`,
and the preview and drawer show "found by" for records copied this way.

When a teammate's record has no job description, the résumé tailor offers
**Fetch from posting** (the autofill endpoint) or **Paste it**;
`useResumeTailor` sends that text with the analysis request.

## Feature directories

| Directory | Main responsibility | Read next |
| --- | --- | --- |
| `features/auth/` | Login/signup steps, verification, reset, auth context, public credential requests | `AuthProvider.tsx`, `authApi.ts`, `LoginPage.tsx`, `SignupPage.tsx` |
| `features/applications/` | Application contracts and API functions, numeric/query helpers, "I applied too" / "Not for me" actions | `api.ts`, `types.ts`, `query.ts`, `postingActions.ts`, `formValidation.ts` |
| `features/applications/wall/` | Application rows, posting preview, filters and view switch, posting actions, and detail drawer | `CompanyWall.tsx`, `ApplicationSplitView.tsx`, `PostingActions.tsx`, `wallModel.ts` |
| `features/dashboard/` | Personal/team progress, activity, charts, and presentation calculations | `BentoDashboard.tsx`, `dashboardModel.ts`, `DashboardCharts.tsx` |
| `features/invitations/` | Inbox and explicit accept/decline interaction | `InvitationInbox.tsx` |
| `features/profile/` | Profile summary, workspaces, appearance, password/session controls, export/deletion, deleted bin | `ProfileHub.tsx`, `DeletedBin.tsx`, `AccountData.tsx` |
| `features/resume/` | Resume upload/profile and personal tailoring workflow | `ResumeProfilePanel.tsx`, `useResumeTailor.ts`, `ResumeTailorWorkspace.tsx` |
| `features/landing/` | Public product explanation and illustrative animations/demo data | `LandingPage.tsx`, `LandingHero.tsx`, `landingData.ts`, `demos.tsx` |
| `features/members/` | Stable avatar colors and initials | `avatar.ts` |
| `features/privacy/` | User-facing privacy explanation | `PrivacyPage.tsx` |
| `features/session/` | Opt-in seeded development identity store | `identity.ts` |

Landing demo records and animations are illustrative data, not live workspace
events. The authenticated dashboard and wall use API data. Several public UI
components intentionally reuse display helpers from authenticated features.

## Async behavior and accessibility

Components use effects/callbacks to load data and guard state updates when a
request becomes stale. Test files with deferred promises are particularly useful
for seeing why a sequence counter, abort check, or cleanup exists.

Forms connect labels, hints, and error messages with accessible IDs. The custom
sheet manages Escape, backdrop close, and scroll locking; read the specific
component before assuming it implements focus trapping. Animation helpers
consult reduced-motion preferences where appropriate. Keep those concerns when
changing a visual transition; they affect interaction behavior.

`useUrlToken.ts` captures an emailed verification/reset token into component
state and removes the token from the visible browser URL. Treat it as a
credential-handling helper, not a general query-string convenience function.

## Theme and reusable UI

`public/theme-init.js` applies a saved dark preference before the first paint;
otherwise the default appearance is light.
`app/theme/themeStore.ts` stores/subscribes to theme changes, while
`ThemeToggle.tsx` and `AppearancePicker.tsx` expose controls. CSS custom properties
in `styles/theme.css` and related styles supply theme tokens.

`app/components/ui/` contains reusable styled primitives, many wrapping Radix
accessibility/interaction components. Their existence does not mean every one is
used by today's pages. These are presentation tools; application authorization
does not belong in them. `utils.ts:cn` merges conditional utility classes;
`use-mobile.ts` shares the primitive library's viewport query.

`styles/index.css` composes fonts, Tailwind input, and active theme styles;
`fonts.css` imports self-hosted font packages. `globals.css` is currently a
reserved file without style rules, and feature CSS handles local presentation. The default
shadcn theme is retained as a separate reference and should not be assumed to
override the active theme unless imported.

## Tests as reading examples

Tests beside components show how to provide fake clients/context and which
behaviors matter to users. Model tests explain calculation boundaries without a
DOM; component tests explain controls, errors, navigation, and async interaction.
`src/test/setup.ts` supplies the browser APIs jsdom does not implement completely.

Run `npm test` for Vitest plus the dependency-audit policy's Node tests.
`npm run lint`, `npm run typecheck`, and `npm run build` cover different failure
classes. See [operations](operations.md) for the configuration files and CI paths.

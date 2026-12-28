# Job Discovery for ApplyHuddle: plan

## Context

ApplyHuddle tracks applications people have already made and gives a huddle shared visibility and accountability. The last major feature is **Job Discovery**: the app finds postings that match each person, so the whole flow happens in one place (find, then decide, apply, track, and tailor the résumé). Version 1 covers software and tech only, but the data model leaves room for other job fields later.

Decisions already made:
- **Resume Skill Builder is rebuilt inside ApplyHuddle.** Its skill-demand reports (by location and by internship, entry or junior level) are computed from the postings this feature collects, so there is one database and one pipeline. The old code is only a reference. [resume-skill-builder-notes.md](resume-skill-builder-notes.md) records what to carry over, what to fix, and what's missing.
- **Each person has a private feed and can share postings with the huddle.** Matches come from that person's own career profile. They can recommend a posting to one teammate or to the whole workspace.
- **Free sources only.** Public company job boards (Greenhouse, Lever, Ashby and similar) plus free-key APIs. LinkedIn and Indeed stay limited to the existing paste-a-link autofill.
- **The work is driven by `/wayfinder` on GitHub Issues** (wallacej674/thej-bsWEWILLGET).

This plan is the starting position for the wayfinder map. Anything marked *proposed* below is a recommendation that a decision ticket confirms or changes.

## Destination and scope (agreed 15 December 2026)

**Destination:** a buildable spec for Job Discovery v1 (software and tech). The map is done when every decision ticket is closed, the terms are in `CONTEXT.md`, and the hard-to-reverse choices have ADRs, so `/to-spec` and `/to-tickets` can turn it into build tickets with nothing left to decide. The map decides; it doesn't build.

**In v1:**
- job boards on Greenhouse, Lever and Ashby, with the list growing from the huddle's saved applications and from "Follow a company";
- the career profile;
- the For you view with match reasons;
- Save, Not for me and I applied;
- sharing a posting with the huddle;
- skill demand and the "skills you're missing" view, which rebuild Resume Skill Builder.

**Out of scope for this map:** aggregator APIs (Adzuna, USAJobs, Remotive), reading employers' own careers pages (JSON-LD), job fields other than software and tech, AI-based matching (embeddings), and email or push alerts about new matches.

## Already built: the "Not applied" view (PR #94)

PR #94 (merged 13 December 2026, commit `ceb01a2`) shipped what began as the "To apply" queue. `/to-apply` now redirects to it. It adds:
- **The "Not applied" view** on the Applications page, next to All and Passed. It lists teammates' open postings that you have no record of and haven't passed on, one row per normalized posting URL. It is derived on every request, not stored (`ApplicationView` in `core/enums.py`).
- **"I applied too"** (`POST /applications/{id}/apply-too`): copies a teammate's posting into your own record, with today's date and status `applied`, and sets **`found_by_user_id`** to credit the teammate.
- **`PostingPass`** (`models/posting_pass.py`, table `posting_passes`): a private "Not for me" mark, unique per `(workspace_id, user_id, normalized_job_posting_url)`. Only its owner can read it under row security. "Bring back" deletes it, and account deletion removes it. Routes are `POST` and `DELETE /applications/{id}/pass`.
- **Supplied job descriptions on résumé analyses** (migration `0016`): when a teammate's record has no description, the tailor can fetch or accept pasted text and saves it on the member's own analysis.

Migrations `20261211_0015` and `20261211_0016` are the current head, so Job Discovery's first migration follows them.

**How Job Discovery should build on it, rather than add parallel ideas:**
- **Share to huddle.** The "Not applied" view only shows postings a teammate has *applied to*. A recommendation is a posting someone thinks a teammate should *look at*, which is different. The design review (§9) proposes showing them in the "Not applied" view, marked as shared rather than applied, and ticket 10 confirms. Either way, applying to a shared posting should set `found_by_user_id` to the person who shared it, so the existing credit carries over.
- **Dismiss versus pass.** A `PostingPass` belongs to one workspace, but ADR 0005 lets a user be in several workspaces. A dismiss in a personal feed is about the person, not a workspace. So the feed probably needs its own per-user state (`user_posting_states`), and ticket 4 decides whether dismissing a posting should also hide it from the "Not applied" view when the URLs match.
- **"I applied".** Applying to a posting from a job board should behave like "I applied too": it creates the member's own application from the posting's details. Such a posting has no teammate's application to copy from, so it needs its own service method that fills in the same fields from `job_postings` (design review §5).
- **Tailoring before applying.** A résumé analysis is tied to an `application_id` (`models/ai_analysis.py`). The design review (§6) proposes a free, rule-based skill comparison on postings you haven't applied to, and keeps the AI tailor for applications.
- **Matching.** Everything in PR #94 joins on `normalized_job_posting_url`, but one job can have several links. Matching should use a posting key read from the link, and fall back to `normalize_job_posting_url` only when there's no key (design review §1).

## How the installed skills drive the work

Several skills can only be started by you typing the command, because their files say `disable-model-invocation: true`: `/setup-matt-pocock-skills`, `/wayfinder`, `/to-spec`, `/to-tickets`, `/implement`, `/handoff`, `/grill-with-docs`. I can call `research`, `prototype`, `grilling`, `domain-modeling`, `codebase-design`, `tdd`, `mattpocock-code-review` and `diagnosing-bugs` myself while working on a ticket.

| Phase | You type | What happens | Skills used inside |
|---|---|---|---|
| 0. Setup | `/setup-matt-pocock-skills` | Choose GitHub Issues, the default triage labels, and a single root `CONTEXT.md` with `docs/adr/` (ADRs 0001 to 0006 already exist). Writes `docs/agents/*`. | none |
| 1. Map | `/wayfinder docs/job-discovery/plan.md` | Creates a `wayfinder:map` issue whose destination is "a buildable spec for Job Discovery v1 (tech)", with the decision tickets listed below as child issues. Then works through them one at a time. | `research` (AFK tickets), `prototype` (HITL, on `prototype/<name>` branches like earlier ones), `grilling` together with `domain-modeling` on every grilling ticket, which updates `CONTEXT.md` and adds ADRs 0007 and later |
| 2. Spec | `/to-spec`, then `/to-tickets` | Condenses the map's decisions into one spec, then into tracer-bullet tickets that each name the tickets blocking them. Keep this phase in one unbroken context. | `codebase-design` for the source-adapter seam |
| 3. Build | `/implement <ticket>`, then `/clear` between tickets | Builds each ticket test-first and reviews it before committing. | `tdd`, `mattpocock-code-review` |
| Any time | (I run these) | Fixes for flaky source adapters or slow feed queries | `diagnosing-bugs` |

## Proposed design (to be confirmed through the map)

### Domain terms (new `CONTEXT.md` entries)
- **Career profile** is private to each user, like the résumé. It holds: job field (`software` for now), target roles, seniority (internship, new grad, entry, junior, mid, senior), years of experience, locations and remote preference, employment types, salary floor, whether visa sponsorship is needed, skills (suggested from the résumé text and editable), and excluded companies.
The settled terms live in [`CONTEXT.md`](../../CONTEXT.md): **Posting**, **Posting key**, **Application** and **Job board**. The rest of this list is still proposed.

- **Job board** is one company's board on a hiring system (provider plus board name, for example `greenhouse:stripe`). Aggregator feeds are out of scope for v1.
- **Postings** that the sync finds on job boards are public data and aren't scoped to a workspace. Duplicates are merged by posting key, and by normalized URL when there's no key. Each record keeps `first_seen_at`, `last_seen_at` and `closed_at`.
- **Posting key** is a posting's identity on its job board, `(provider, board, job_id)`, read from any of its links. Postings, applications and passes are matched by key, and by normalized URL only when there's no key (design review §1).
- **Posting state per user** stores only what the person chose: `saved` or `dismissed`. "New" and "applied" are worked out, not stored (design review §4).
- **Recommendation** is a posting one member shares with another member or with the whole workspace. It is visible only inside that workspace.
- **A saved posting is not an application.** Applications stay "I applied" records: the `status` values and the required `application_date` do not change. **"I applied"** on a posting in the For you view creates the member's own application, the same way "I applied too" does on a teammate's posting (design review §5). A recommendation never creates an application for someone else, which keeps ADR 0003 intact.

### Backend (follows ADR 0001's layering: routes → services → repositories)
1. **Prefactor first.** Move the address checks and pinned-DNS transport out of `backend/app/services/job_posting_autofill_service.py` (2,180 lines; `SafeHttpJobPostingFetcher`, `PinnedJobPostingTransport`, `_require_global_address`, `_resolve_public_addresses`) into a new `app/services/safe_http.py`. Autofill and the source adapters then share one guarded client.
2. **`app/services/job_sources/`** is one deep module. Its small interface is `fetch_board(source, fetcher) -> BoardSnapshot | BoardFailure`: either every open posting in one common shape, or a named failure (design review §2). Inside are one adapter per provider and the `posting_key` parser (§1):
   - Phase 1: Greenhouse (`boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`), Lever (`api.lever.co/v0/postings/{slug}?mode=json`, retrying on the EU host when it returns 404), Ashby (`api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true`).
   - Later: Workable, SmartRecruiters, Recruitee, Workday (the CXS JSON endpoint autofill already uses in `_posting_fetch_target`), Adzuna, USAJobs, Remotive or The Muse, and schema.org `JobPosting` JSON-LD from employers' own career pages (`job_posting_document.py` already parses JSON-LD).
3. **Classifier.** A pure, versioned function, `classify(title, description, locations) -> PostingFacts`, that can be re-run over stored postings when its rules change (design review §3). Rules first, with no AI per posting:
   - title → role family and seniority (rebuilds Skill Builder's internship, entry and junior classifier, but reads level words from the title only: the old version checked the whole description and dropped any posting that mentioned "senior" or "manager");
   - location → work arrangement and region;
   - description → skills, using a curated tech-skill dictionary.

   The model is used only when a user opens or saves a posting. That reuses `job_posting_extraction_provider.py` and posting highlights, with spending limited by `ai_quota.reserve_ai_request`.
4. **Sync command** `python -m app.commands.sync_job_sources`, following the pattern of `app/commands/purge.py`:
   - inserts new postings and updates existing ones, so running it twice is safe;
   - limits request rates per host;
   - backs off from sources that keep failing, and retires a source after repeated "not found" results (`last_success_at`, `consecutive_failures`, `retired_at` on `job_sources`);
   - marks postings closed once they disappear from their board, but only after a successful, complete snapshot, never after a failed fetch.

   *Proposed* scheduling: a GitHub Actions cron workflow, `.github/workflows/job-sync.yml`, runs it every 6 hours using a restricted database URL stored as a repository secret. It is preferred over Vercel Cron because of Vercel's function time limits.
5. **The company list grows three ways:**
   - a seed file of tech company boards kept in the repo;
   - automatic detection from posting URLs already saved in applications (Greenhouse, Lever, Ashby and Workday hosts are already recognized in autofill);
   - a "Follow a company" action where a user pastes a careers URL.
6. **Matching v1** (*proposed*) filters in SQL first: role family, seniority, location or remote, employment type, recent postings only, and nothing the user dismissed. It then scores the remaining postings in Python and returns paginated reasons for each match as codes with values, which the frontend turns into text such as "4 of 6 required skills", "Remote US" or "Entry level" (design review §8). The score weighs skill overlap (required skills count more than preferred), title fit, seniority fit, salary floor and recency. Embeddings with pgvector on Neon are added only if the rules turn out not to be good enough.
7. **Skill demand (the rebuilt Skill Builder)** reports the percentage of recent postings that mention each skill, grouped by role family, seniority and region. It's worked out when someone asks, always shows "Based on N postings", and hides percentages below a minimum sample (design review §7). A **gap view** compares the career profile and résumé against that demand. Each posting also shows which of its required skills you have and which you're missing, from the rules alone (§6). The gap output feeds the existing résumé tailor once you've applied.
8. **Privacy and retention:**
   - Account deletion removes the career profile, posting states and recommendations; update `services/account_data.py` for both export and deletion.
   - The sync deletes postings 90 days after they closed ([ADR 0009](../adr/0009-posting-deadlines-and-retention.md)). When saving postings is built, keep saved ones. Applications copy what they need, so they don't depend on the posting staying.
   - Recommendations get a row-security policy modeled on the existing applications policy.

### New tables (one Alembic migration per slice)
`career_profiles`, `job_sources`, `job_postings`, `user_posting_states` and `posting_recommendations`, plus a nullable `posting_key` column on `job_applications` and `posting_passes`, backfilled once (design review §1). `skill_demand_snapshots` waits until trend lines are wanted (§7).

### Frontend (follows the `features/<name>/{api,types,query,*Model}.ts` pattern)
- **No new page** (design review §9). Add **For you** to the Applications page's All · Not applied · Passed switch, with Saved as a filter. Postings shared with you appear in "Not applied". A posting opens in the existing split view and reuses `PostingHighlightsView`, with **I applied** and **Not for me** buttons as on teammates' postings.
- Keep the new logic in a `features/jobs/` folder (`api`, `types`, `query`, `*Model`), and have `CompanyWall` and `WallFilterBar` call into it rather than growing further. `frontend/src/app/App.tsx` is already large, so it should need only small changes.
- Add a **Career profile** panel in `features/profile/ProfileHub.tsx` next to `ResumeProfilePanel`, and an empty state in the For you view that links to it.
- Put the skill-demand and skill-gap panel on the Profile page beside the résumé, and add a "For you" tile on `BentoDashboard` like "From your team". Charts follow the `dataviz` skill.

### Guardrails
- No bulk collection from LinkedIn or Indeed. LinkedIn's user agreement forbids scraping, and the 2022 hiQ ruling enforced that. LinkedIn stays limited to single links a user pastes for autofill.
- Follow each source's terms. Adzuna's terms allow personal job search, but commercial use needs checking before a public launch. Some feeds, such as Remotive, require attribution. A research ticket confirms each source.
- Send an honest User-Agent, limit request rates per host, and cache responses with ETags where the source supports them.

## Design review (15 December 2026)

I reviewed the design against the ApplyHuddle code, PR #94, and the mistakes in Resume Skill Builder. Each change puts more behavior behind a small interface, so callers and tests have one thing to learn and one place to fix. The proposed design above already includes these changes; this section explains why.

1. **Match postings by job-board identity, not just by URL.**
   - *Problem:* PR #94 matches on `normalize_job_posting_url`, which keeps query parameters it doesn't recognize. One Greenhouse job has several addresses: `job-boards.greenhouse.io/stripe/jobs/7216664`, the older `boards.greenhouse.io/…`, and the company's own page, `stripe.com/jobs/search?gh_jid=7216664`. Greenhouse's API returns the company-page form for 9 of the 14 seed boards. A teammate who saved a different form won't match, so the feed would offer a job they already applied to, and "Not for me" wouldn't hide it.
   - *Change:* one small module, `posting_key(url) -> PostingKey | None`, where a key is `(provider, board, job_id)`. It knows the link shapes for Greenhouse (including `gh_jid` on any host), Lever, Ashby and Workday. Store the key on `job_postings`, and add a nullable `posting_key` to `job_applications` and `posting_passes`, filled on every write and backfilled once. Match on the key when both sides have one, and fall back to the normalized URL otherwise.
   - *Why it's worth it:* three features need exactly this parsing: merging duplicates in the sync, matching postings from job boards to applications and passes, and growing the company list from saved applications (provider plus board is what that needs). Autofill's `_posting_fetch_target` can use it for Workday. It also fixes a gap in PR #94: today the "Not applied" view shows one job twice when teammates saved different links.
2. **A board fetch returns a complete snapshot or a named failure, never a silent empty list.**
   - *Problem:* Resume Skill Builder caught every error and returned an empty list (`fetch_one` in `careers.py`). If our sync did that, one Greenhouse outage would close every posting on that board.
   - *Change:* `fetch_board(source, fetcher) -> BoardSnapshot | BoardFailure`. A snapshot is every open posting, already in one common shape (key, title, company, locations, link, description HTML, dates, and pay when given). A failure names its kind: `not_found`, `rate_limited` or `temporary`. The sync closes postings only after a successful snapshot, and retires a source after repeated `not_found` results (as happened to Applied Intuition). Provider quirks such as Greenhouse offices, Lever's millisecond timestamps and EU host, and Ashby pay all stay inside the module.
   - *Testing:* the fetcher is passed in, as `JobPostingAutofillService` already does, so tests feed saved responses while production uses the safe HTTP client. That's two real adapters at this seam.
3. **One classifier for postings, résumés and the gap view, versioned so it can be re-run.**
   - *Change:* a pure function, `classify(title, description, locations) -> PostingFacts`. It returns role family, level, skills split into required and preferred, years of experience asked for, work arrangement and regions. A companion `find_skills(text)` works on résumés. Each posting stores its `classifier_version`, and a command re-classifies stored postings when the dictionary changes, without fetching anything again.
   - *Why:* Resume Skill Builder's rules needed many fixes, and ours will too. Because the description is stored and the version recorded, an improved dictionary updates every posting in one run. One dictionary drives the feed, skill demand, the gap view and résumé skill suggestions, so they can't disagree.
   - *Testing:* there's no I/O, so tests call it directly with table-driven cases, starting from Resume Skill Builder's tests and the false matches listed in the notes.
4. **Store only what a person chose, and work out the rest.**
   - *Change:* `user_posting_states` stores only `saved` and `dismissed`, plus `seen_at` if "new since your last visit" turns out to be wanted. "New" means there's no row. "Applied" is worked out from whether you have an application with the same posting key.
   - *Why:* a stored "tracked" state would go stale when someone deletes or restores the application. PR #94 works out "Not applied" the same way, without storing it.
5. **Track becomes "I applied", working like "I applied too".**
   - *Change:* instead of opening a pre-filled `/applications/new`, a service method beside `apply_too`, such as `ApplicationService.apply_from_posting(posting_id)`, creates your record with today's date and status `applied`. It copies the posting's details and highlights, keeps its posting key, and sets `found_by_user_id` when someone shared the posting with you. The button says "I applied", as it does on teammates' postings, and the record can be edited afterwards like any other.
   - *Why:* one action means the same thing everywhere in the app, the data stays on the server instead of passing through a form, and the link to the posting is kept. Ticket 4 confirms this.
6. **Compare skills before applying with rules, not AI.**
   - *Change:* each posting's detail panel shows a line such as "You have 4 of 6 required skills; missing: Go, Kubernetes", worked out from the classifier and your career profile. The AI résumé tailor stays on applications, as it is now.
   - *Why:* a résumé analysis needs an `application_id`, so running the AI tailor on postings you haven't applied to would need a schema change and would spend AI money on postings people only browse. The rule-based comparison is instant and free. Ticket 4 confirms this.
7. **Skill demand is worked out when someone asks, with an honest sample size.**
   - *Change:* drop `skill_demand_snapshots` from version 1, because a `GROUP BY` over a few thousand postings takes milliseconds. Always show "Based on N postings", as Resume Skill Builder did, and hide percentages below a minimum such as 20 postings. Weekly snapshots can come later if trend lines are wanted.
   - *Why:* Resume Skill Builder showed percentages based on just 27 postings.
8. **Match reasons are data, not sentences.**
   - *Change:* `rank(profile, candidates) -> list[Match]`, where each reason is a code with values, such as `skills: 4 of 6`, `level: entry` or `remote: US`. The frontend writes the sentence.
   - *Why:* tests check reasons without matching on wording, and the wording can change without touching the backend. Ranking stays a pure function; the SQL prefilter stays in the repository. At this data size, ranking on every request needs no cache.
9. **No new page: For you postings go in the Applications view switch.**
   - *Change:* instead of a `/jobs` page with three tabs, add **For you** to the existing All · Not applied · Passed switch. Saved becomes a filter. Postings shared with you join "Not applied", which already means "postings from your team that you haven't applied to". Dismissing uses the same "Not for me" words in both views. The career profile and the skill-demand panel go on the Profile page beside the résumé, and the dashboard gets a "For you" tile like "From your team".
   - *Why:* you folded the separate "To apply" page into this switch because separate pages felt repetitive, and a `/jobs` page would repeat that. Ticket 8's UI prototype should try this layout first.

## Seed decision tickets for the wayfinder map

| # | Ticket | Type | Blocked by |
|---|---|---|---|
| 1 | Which free sources can we use, and what do their terms and rate limits allow? Greenhouse, Lever and Ashby already worked keyless in Resume Skill Builder; TheirStack is paid and out. | research | none |
| 2 | ~~Which boards does the seed list start with?~~ **Decided 15 December: the 14 working boards recovered from Resume Skill Builder** (13 Greenhouse, 1 Lever; table in the notes). Still open: how the list grows and how failing boards get retired. | research | 1 |
| 3 | Which career-profile fields are needed, and how does a new user fill them in? | grilling | none |
| 4 | Saved posting versus application: confirm "I applied" works like "I applied too" (§5), whether "Not for me" in For you also hides the posting in "Not applied", and the rule-based skill comparison before applying (§6). (ADR) | grilling | 3 |
| 5 | Global postings versus the workspace boundary and row security (ADR) | grilling | none |
| 6 | Where does sync run: GitHub Actions or Vercel Cron, and with which database role? | research, then grilling | 1, 5 |
| 7 | Matching v1: rules and score on 200 real postings, compared against your own judgment | prototype (logic) | 1, 3, 9 |
| 8 | Feed, match card and posting detail UI. Try For you as a fourth view in the Applications switch first (§9), against a separate page only if that falls short. | prototype (UI) | 3 |
| 9 | Skill dictionary and seniority classifier (rebuilds Skill Builder's rules). Start from its 27-skill catalog and the inventory and noise list in its `sprint0.md`. Decide: overlapping buckets versus one skill per pattern, internship as its own level, level words from the title only, and which process words ("Agile", "Debugging") count. | research, then grilling | 1 |
| 10 | Share to huddle: confirm shared postings appear in "Not applied", marked as shared (§9). Who sees them, is there a notice, and does applying credit the sharer through `found_by_user_id`? | grilling | 5 |
| 11 | Retention, data size, and the AI cost ceiling | grilling | 6 |

## Likely build order (final slices come from `/to-tickets`)
1. Prefactor `safe_http.py`, add `CONTEXT.md` terms and the new ADRs.
2. **Tracer bullet:** the `posting_key` parser, the Greenhouse adapter, the `job_postings` table, the sync command run locally against the 14 seed boards, and a plain For you view. This shows the whole path working end to end.
3. Career profile, then the matching feed, then Save, Not for me and I applied.
4. Lever and Ashby adapters, company list growth from saved applications, and the scheduled sync.
5. Share to huddle.
6. Skill demand and gap view, feeding the résumé tailor.
7. ~~Aggregators, JSON-LD career pages, and a job-field setting for non-tech fields.~~ Out of scope for v1 (see "Destination and scope").

## Verification
- **Adapters:** tests run against saved responses in `backend/tests/fixtures/job_sources/`, mirroring the existing `tests/fixtures/job_postings/`. CI makes no live network calls. A manual script, `backend/scripts/check_job_sources_live.py`, checks the live sources and is modeled on `check_job_posting_sources_llm.py`.
- **Backend checks**, from `backend/` with `UV_PROJECT_ENVIRONMENT` set as in local dev: `python -m pytest`, `ruff check .`, `ruff format --check .`, `mypy app`. Row-security tests are extended for recommendations.
- **Frontend checks:** `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.
- **End to end:**
  1. Start the database with `docker compose up -d db`, run the sync command against the seed list, and start the `backend` and `frontend` preview servers.
  2. Sign in with the seeded test login and fill in a career profile.
  3. The For you view shows scored matches with reasons. Save one, click "I applied", and check that the application is created with the posting's details and highlights, and that the posting no longer appears in For you.
  4. Share a posting with Kareem, sign in as Kareem, and check it appears in his "Not applied" view, marked as shared.
  5. Save the same Greenhouse job under two different links (the `job-boards.greenhouse.io` one and the company-page `gh_jid` one), and check they're treated as one posting.
  5. The skill-gap panel lists the skills you are missing.
- Each ticket ends with `mattpocock-code-review`, run by `/implement`.

## Next steps
1. ~~Let the To apply queue session finish and merge.~~ Done: PR #94.
2. ~~Type `/setup-matt-pocock-skills` and choose GitHub Issues.~~ Done: `AGENTS.md` and `docs/agents/`.
3. Type `/wayfinder docs/job-discovery/plan.md`. Charting began 15 December; the map issue on GitHub becomes the source of truth from then on.

## Sources
- [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html)
- [Ashby public job posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [Lever Postings API overview](https://100hires.com/lever-api.html)
- [Adzuna API terms](https://developer.adzuna.com/docs/terms_of_service)
- [LinkedIn on the hiQ ruling](https://news.linkedin.com/2022/november/court-order-affirms-linkedin-s-legal-positions-against-hiq-in-da)

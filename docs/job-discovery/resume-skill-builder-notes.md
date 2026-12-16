# Resume Skill Builder: what Job Discovery can reuse

Notes from reading the Resume Skill Builder repository (internally "SkillPulse"; [KareemOmran123/Resume-Skill-Builder](https://github.com/KareemOmran123/Resume-Skill-Builder), last commit `b099944`) on 15 December 2026. Job Discovery rebuilds its skill-demand reports inside ApplyHuddle (see [plan.md](plan.md)). These notes say what to carry over, what to fix, and what is missing. They feed tickets 1, 2, 7 and 9.

## What it does

1. **Collects postings** from a hand-picked list of company job boards. The supported board types are Greenhouse, Lever, Ashby, and a basic reader for plain careers pages. The README says the list had more than 100 boards. TheirStack (a paid API) and Remotive adapters also exist but aren't the default.
2. **Keeps only matching postings** while collecting: software titles, one location, one role (backend, frontend, full stack or any) and one level (entry or "junior_mid"). Senior postings are dropped.
3. **Finds skills** in the title and description with regular expressions, from a fixed list of 27 skills (`skills_catalog.py`).
4. **Reports the top 5 skills**, each as the percentage of matching postings that mention it, for the chosen location, role, level and time window (default 30 days).
5. **The frontend** has three dropdowns (Role, Scope, which means location, and Level) and a results page that lists each skill as "Appears in N% of postings" with a bar.

It stores everything in SQLite (`postings` and `posting_skills` tables). It has no scheduler, and it **never compared skills against a résumé**, so the gap view in our plan is new work.

## What it confirms in our plan

- **The same three boards and endpoints.** Greenhouse `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`, Lever `api.lever.co/v0/postings/{slug}?mode=json`, Ashby `api.ashbyhq.com/posting-api/job-board/{org}`. All three worked without keys.
- **Rules, not AI, for each posting.** Regular expressions were fast and repeatable.
- **The same definition of demand.** A skill's share is *postings that mention it ÷ all postings in the group*, where the bottom number counts postings with no skills found too (`skill_aggregate.py`; `sprint0.md` §Sprint 3). Keep this exact definition.
- **Location choices come from the data.** The location dropdown listed places found in stored postings rather than a fixed list. That's a good pattern for our skill-demand filters.

## Worth carrying over

| What | Where in that repository | How to use it |
|---|---|---|
| How each board's fields map to a posting | `sources/careers.py`: `_greenhouse`, `_lever`, `_ashby` | Starting point for our adapters. **Greenhouse:** location from `offices[].name`, falling back to `location.name`; `absolute_url`; `updated_at`; `content` (HTML, escaped). **Lever:** `categories.location`; description built from `lists[].content` plus `descriptionPlain`; `hostedUrl`; `createdAt` in milliseconds. **Ashby:** `location`, `jobUrl`, `publishedAt`, `descriptionHtml`. |
| Skill name → list of patterns | `skills_catalog.py`, `skill_extract.py` | Keep the idea: one canonical skill, several patterns, matched case-insensitively. Rebuild the list itself (see below). |
| Hard-skill inventory and noise list | `sprint0.md` §5 and §6 | Real research from reading postings. Start ticket 9's dictionary from §5, and use §6 as the list of terms that are not hard skills (soft skills, vague ideas, HR and industry tags). |
| Entry-level words and years of experience | `role_match.py` (`ENTRY_TOKENS`, `YOE_PATTERNS_ENTRY`), `sprint0.md` §1 | "new grad", "early career", "university grad", "entry level", "junior", "associate", "intern", "engineer I", "level 1"; and "0–2", "1–3", "2–3 years". |
| Which titles count as software | `CareersAdapter._is_software_title` | Include "engineer", "developer", "software", "backend", "frontend", "full stack", "data scientist". Exclude "recruiter", "coordinator", "assistant", "counsel", "account executive", "data center", "facilities", "hardware technician". |
| Sprint 0 observations | `sprint0.md` §4 | Skills sit in "What you'll do", "Basic qualifications" and "Preferred qualifications". A "Junior" title can still ask for 2–3 years. Keep section headings when cleaning text, so required and preferred skills can be told apart later. |
| Tests | `backend/tests/test_role_match.py`, `test_skill_extract.py` | Their cases become the first tests for our classifier and skill finder. |

## Fix rather than copy

Problems found by reading the code. Most come from a project built for a demo.

1. **Senior words are checked in the whole description.** `classify_level` drops any posting whose description says "senior", "lead", "manager", "staff" or "principal" anywhere, for example "you'll be mentored by senior engineers" or "report to your engineering manager". That throws away many real entry-level postings, and probably explains why 100+ boards gave only 27 postings. **Fix:** use level words from the title only, and use the description only for years of experience.
2. **Filtering happens during collection.** Postings outside the requested location, role and level are thrown away before they're stored, so every new question needs a fresh fetch. **Our plan:** store every tech posting, label it, and filter when someone asks.
3. **Skill buckets overlap.** "Docker / Containers" also matches Kubernetes, which has its own bucket. "SQL / Databases" also matches PostgreSQL, MySQL and Redis, which have their own buckets too. JavaScript and TypeScript are one skill. **Decide in ticket 9:** one pattern belongs to one skill, with optional parent groups such as "Databases".
4. **Patterns that match the wrong thing:**
   - `spring` matches "Spring 2026", which appears in many internship titles (internships are exactly who this is for);
   - `rest` matches "the rest of the team";
   - `js`, `ts`, `container` and `oracle` are too loose;
   - "Debugging" and "Agile" are counted as skills, though the noise list in `sprint0.md` says process words like these shouldn't be.
5. **Common skills are missing:** HTML and CSS (listed in `sprint0.md` but never added), Rust, Kotlin, Swift, Ruby, PHP, Scala, GCP, Azure, Linux, Kafka, Spark, PyTorch, TensorFlow, Next.js, Vue and React Native.
6. **Greenhouse descriptions arrive with their HTML escaped.** `clean_text` removes tags *before* unescaping, so escaped tags such as `&lt;p&gt;` survive as literal text. ApplyHuddle's `job_posting_document.py` already cleans posting HTML; reuse it.
7. **Dates are rough.** The 30-day window uses the time a posting was fetched, and Greenhouse's `updated_at` stands in for the date posted. Nothing records when a posting disappears. **Our plan:** `first_seen_at`, `last_seen_at`, `closed_at`.
8. **Postings are never updated.** Each one is stored once by `sha256(source:url)` and later copies are skipped. Our sync updates existing rows and closes postings that are gone.
9. **Locations use short hand-written lists:** aliases for five metro areas, a list of US phrases, and a list of non-US words. That's fine for a demo, but ours needs real parsing of state codes, "Remote - US", and strings that name several places.
10. **Role labels lean toward backend.** Very common words such as "api", "web", "ui", "cloud", "platform" and "services" decide the role, and a tie goes to backend (18 of the 27 stored postings are "backend").
11. **No per-site rate limit.** Up to 8 threads fetch at once with no delay, and most of them hit the same Greenhouse host.
12. **The plain-careers-page reader** uses the link text as the whole description, so it never finds skills. Our plan's JSON-LD reader replaces it.

## Levels: theirs versus ours

Theirs: `entry` (interns included), `junior_mid`, `any`, and `senior_excluded`. Our plan proposes internship, new grad, entry, junior, mid and senior. Your portfolio describes the project as reporting skills by internship, entry and junior level separately, so **ticket 9 should keep internship as its own level** rather than folding it into entry as the code did.

## Saved data

`backend/data/skillpulse.db` holds 27 postings from 15 companies, all collected on 30 April 2026 and all labeled entry level. Skill shares in it: Python 63%, JavaScript/TypeScript 30%, AWS, React, SQL and Debugging 26% each, Java 22%, Go 19%. That's too few postings to trust, but it's a useful check that our version finds similar skills in the same postings.

## The starting list of company boards (decided 15 December 2026)

The full list of 100+ boards (`backend/data/career_sources.json`) was kept out of Git, so the download doesn't include it. **Decision: start from the 15 companies recovered from the saved postings, without waiting for the full list.** The list then grows from boards found in saved applications and from "Follow a company", as the plan describes.

Each board was checked against its public API on 15 December 2026. Fourteen work:

| Company | Provider | Board name | Open jobs (all departments) |
|---|---|---|---|
| Airbnb | Greenhouse | `airbnb` | 172 |
| Cloudflare | Greenhouse | `cloudflare` | 554 |
| CoreWeave | Greenhouse | `coreweave` | 332 |
| Databricks | Greenhouse | `databricks` | 784 |
| Datadog | Greenhouse | `datadog` | 403 |
| Instacart | Greenhouse | `instacart` | 107 |
| IXL Learning | Greenhouse | `ixllearning` | 110 |
| Mixpanel | Greenhouse | `mixpanel` | 38 |
| Nuro | Greenhouse | `nuro` | 90 |
| Roblox | Greenhouse | `roblox` | 258 |
| Stripe | Greenhouse | `stripe` | 734 |
| Twilio | Greenhouse | `twilio` | 102 |
| Twitch | Greenhouse | `twitch` | 43 |
| Conversica | Lever | `conversica` | 2 |

That's about 3,700 open jobs, before filtering to software roles.

**Dropped: Applied Intuition.** Its Greenhouse board (`appliedintuition`) now returns "Job board not found", and it isn't on Lever or Ashby under that name either. A board that disappears like this is normal, so the sync must mark a source as failing and stop retrying it, rather than erroring on every run.

**What this means for the build:**
- Greenhouse covers 13 of the 14 boards, so it's the right adapter for the tracer bullet.
- The only Lever board has 2 jobs, and there are no Ashby boards at all. Their adapters need test boards from elsewhere: saved applications, "Follow a company", or a few added by hand.
- Nearly all of these are large companies with few internship or new-grad openings. To be useful to an entry-level huddle, the list needs smaller companies too. That's a reason to build list growth from saved applications early.

## Sources it used that we won't

- **TheirStack** needs a paid API key. The free-sources-only decision rules it out.
- **Remotive** is free, but the plan's guardrails already note it requires attribution. Ticket 1 decides whether it's worth adding.

# Job board API terms, rate limits and caching (Greenhouse, Lever, Ashby)

Research for issue #98 on the Job Discovery map (#97). Written 15 December 2026.

The question: what do the public job board APIs of Greenhouse, Lever and Ashby allow for a service that downloads every open posting from about 15 to 100 company boards every few hours and shows them to signed-in members of a small web app?

This is a reading of what the providers publish. It is not legal advice.

## Short answer

Each point is backed by the cited sections below.

- **Terms.** None of the three publishes terms of use for these keyless endpoints. Each provider's customer agreement binds only its paying customers. Each provider describes the endpoint as a way for a company to build its own careers page. So our use is outside the stated purpose, but no published term forbids it.
- **Lever says outright that published postings may be scraped by third parties.** Ashby offers a formal, opt-in "partner job feed" for services that want to ingest postings. Greenhouse says nothing either way.
- **Rate limits.** No numeric limit is published for any of the three read endpoints. Greenhouse says requests may be rate limited. Lever's `api.lever.co/robots.txt` asks for a 1 second crawl delay. 100 boards every 6 hours averages one request every 3.6 minutes, so nothing published rules out the 6-hour schedule.
- **Attribution.** None of the three requires attribution or a link back. Linking to the provider's own posting page is still the right way to send people to apply.
- **Caching.** All three return an `ETag` and answer `If-None-Match` with `304 Not Modified`. None sends `Last-Modified`, so `If-Modified-Since` is not useful. No provider documents this; it is observed behavior.
- **Not found.** All three return HTTP 404 for an unknown board, each with a different body. A board that was removed looks the same as a typo. Lever needs a 404 from both its global and EU hosts before a board counts as not found.
- **Temporary failure.** No provider documents error responses for these endpoints. Treat anything that is not a 200 with the expected JSON shape, a 304, or the 404 described above as temporary.

## How this was researched

Sources are the providers' own documentation, terms pages and the API responses themselves. Each claim below cites its source.

Live requests were made on 16 December 2026 between 00:51 and 00:53 UTC (the evening of 15 December in US time), with the User-Agent `job-board-research/0.1`. There were five requests to Greenhouse, six to Lever (across both hosts) and four to Ashby, including one `robots.txt` per API host. No request tried to trigger a rate limit.

## Greenhouse

Endpoint: `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`.

### What the sources say

- **Who it is for.** The Job Board API gives a company JSON for its own offices, departments and published jobs so it can build its own careers pages. ([Greenhouse Job Board API docs](https://docs.greenhouse.io/job-board.html); the old address `developers.greenhouse.io/job-board.html` now redirects there.)
- **Authentication.** Only the application submission endpoint (a POST) needs Basic Auth. The GET endpoints need no key. ([Job Board API docs, Authentication](https://docs.greenhouse.io/job-board.html))
- **Terms of use.** The Job Board API page links to no terms. ([Job Board API docs](https://docs.greenhouse.io/job-board.html)) Greenhouse's legal page lists a privacy policy, cookie notice, master subscription agreement and related customer documents, but no website terms of use and no API or developer terms. ([greenhouse.com/legal](https://www.greenhouse.com/legal))
  - The master subscription agreement binds Greenhouse and the customer that signs an order form, and says it has no third-party beneficiaries. Its API rate limit clauses (section 4(d)) apply to the customer's use of the Greenhouse API. ([Greenhouse MSA, last updated 1 February 2026](https://www.greenhouse.com/master-subscription-agreement))
  - The My Greenhouse user agreement bans spiders, robots and crawlers (section 3(z)), but it covers only the My Greenhouse site, `my.greenhouse.io`. It does not mention job boards or the Job Board API. ([My Greenhouse User Agreement, effective 29 January 2025](https://my.greenhouse.io/users/agreement))
- **Rate limits.** The docs say only that requests may be rate limited for security and traffic reasons. They give no number, no status code and no retry advice. ([Job Board API docs, Authentication](https://docs.greenhouse.io/job-board.html))
- **Attribution.** The docs require no attribution or link back. ([Job Board API docs](https://docs.greenhouse.io/job-board.html))
- **Caching.** The docs do not mention `ETag`, `Last-Modified` or caching. ([Job Board API docs](https://docs.greenhouse.io/job-board.html))
- **Errors.** The docs describe no error responses for the GET endpoints. ([Job Board API docs](https://docs.greenhouse.io/job-board.html))

### What we observed

| Request | Status | What came back |
|---|---|---|
| `boards/stripe/jobs?content=true` | 200 | 735 jobs. 5.8 MB of JSON, 2.0 MB over the wire with gzip. Headers include `etag: W/"1cae5971…"` and `cache-control: max-age=0, private, must-revalidate`. No `Last-Modified`. Served through CloudFront (`X-Cache: Miss from cloudfront`). |
| Same URL with `If-None-Match: <that etag>` | 304 | Empty body, same `etag`. Took 0.27 s instead of 1.6 s. |
| `boards/applyhuddle-research-no-such-board/jobs?content=true` (made up) | 404 | `Content-Type: application/json`, `cache-control: no-cache`, body `{"status":404,"error":"Job not found"}`. |
| `boards/appliedintuition/jobs?content=true` (a real board that was removed) | 404 | Same body as the made-up board: `{"status":404,"error":"Job not found"}`. |
| `boards-api.greenhouse.io/robots.txt` | 200 | Allows all user agents except `/embed/`. No crawl delay. |

Two notes from these responses:
- The 404 body says "Job not found", not "Job board not found" as recorded in [resume-skill-builder-notes.md](../resume-skill-builder-notes.md). The adapter should go by the status code and the `"status":404` field, not the message text.
- The response also had fields that the docs don't list, such as `first_published`, `company_name` and `application_deadline`. That is relevant to the adapter, not to this ticket.

## Lever

Endpoint: `GET https://api.lever.co/v0/postings/{site}?mode=json`, and the same path on `https://api.eu.lever.co` for accounts on Lever's EU instance.

### What the sources say

- **Who it is for.** The Postings API is meant to help a company create its own job site. ([Lever Postings API README, Introduction](https://github.com/lever/postings-api/blob/master/README.md#introduction))
- **Third parties.** The README says all published postings are public, and that "These jobs may be scraped by third parties." ([README, Introduction](https://github.com/lever/postings-api/blob/master/README.md#introduction))
- **EU host.** The README gives every example for two instances, global (the default) and EU, and the EU base URL is `https://api.eu.lever.co/v0/postings/`. It doesn't say how to tell which instance a company uses. ([README, API methods and Sites](https://github.com/lever/postings-api/blob/master/README.md#sites))
- **Authentication.** An API key is needed only for the application POST. The README describes no key for GET requests. ([README, Apply to a job posting](https://github.com/lever/postings-api/blob/master/README.md#apply-to-a-job-posting))
- **Pagination.** The list endpoint takes optional `skip` and `limit` parameters. The README doesn't state a default page size. ([README, Get a list of job postings](https://github.com/lever/postings-api/blob/master/README.md#get-a-list-of-job-postings))
- **CORS.** Browser requests are allowed only from the company's own domains. This doesn't affect a server-side sync. ([README, Introduction](https://github.com/lever/postings-api/blob/master/README.md#introduction))
- **Terms of use.** The README states no terms and no license. ([README](https://github.com/lever/postings-api/blob/master/README.md)) Lever's Terms of Service govern a customer's use of Lever and define "Customer" as the entity named on an order form. The preamble also says a customer agrees to them by using the Lever website. The terms don't mention public job postings, `jobs.lever.co`, scraping or crawling. ([Lever Terms of Service, last updated 25 August 2023](https://www.lever.co/terms-of-service/))
- **Rate limits.**
  - The README's only limit is on application POSTs: 2 per second, answered with 429, and it may change without warning. It gives no limit for GET requests. ([README, POST Application Rate Limit](https://github.com/lever/postings-api/blob/master/README.md#post-application-rate-limit))
  - Lever's separate, keyed Data API limits each API key to 10 requests per second, with bursts to 20, and recommends exponential backoff. That limit is per key, so it doesn't clearly apply to the keyless postings endpoint. ([Lever API docs](https://hire.lever.co/developer/documentation), Rate Limits section)
- **Attribution.** None is required. The README suggests sending applicants to Lever's hosted application form, as a best practice for custom job sites. ([README, POST Application Rate Limit](https://github.com/lever/postings-api/blob/master/README.md#post-application-rate-limit))
- **Caching.** The README does not mention `ETag`, `Last-Modified` or caching. ([README](https://github.com/lever/postings-api/blob/master/README.md))
- **Errors.** The README documents error bodies only for the application POST: an HTTP error code with `{ok:false, error:<string>}`. ([README, Apply to a job posting](https://github.com/lever/postings-api/blob/master/README.md#apply-to-a-job-posting)) The Data API docs list 404 for a missing object, 429 for too many requests, 500 for a server error and 503 for maintenance, with backoff advised for 503. Those are documented for the Data API, not for the postings endpoint. ([Lever API docs](https://hire.lever.co/developer/documentation), Responses and Errors section)

### What we observed

| Request | Status | What came back |
|---|---|---|
| `api.lever.co/v0/postings/conversica?mode=json` | 200 | A JSON array of 2 postings, 18 KB (3.6 KB with Brotli). `ETag: W/"479e-NvRwCtkz…"`. No `Cache-Control` and no `Last-Modified`. |
| Same URL with `If-None-Match: <that etag>` | 304 | Empty body, same `ETag`. It took as long as the full response (0.68 s), so it saves bandwidth, not server time. |
| `api.lever.co/v0/postings/applyhuddle-research-no-such-site?mode=json` (made up) | 404 | `Content-Type: application/json`, body `{"ok":false,"error":"Document not found"}`. |
| `api.eu.lever.co/v0/postings/applyhuddle-research-no-such-site?mode=json` (made up) | 404 | The same body. |
| `api.eu.lever.co/v0/postings/conversica?mode=json` (a global board, asked on the EU host) | 404 | The same body. The two hosts don't share boards. |
| `api.lever.co/robots.txt` | 200 | Allows all paths for all user agents, with `Crawl-delay: 1`. |

## Ashby

Endpoint: `GET https://api.ashbyhq.com/posting-api/job-board/{JOB_BOARD_NAME}?includeCompensation=true`.

### What the sources say

- **Who it is for.** The Job Postings API returns all currently published postings for an organization, for companies that host their own careers page. `includeCompensation=true` adds pay data. ([Ashby Job Postings API, updated 23 October 2026](https://developers.ashbyhq.com/docs/public-job-posting-api))
- **Authentication.** The page mentions no key. ([Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api)) Ashby's main API uses Basic Auth with a long-lived key, but that is a different API. ([Ashby API Introduction](https://developers.ashbyhq.com/reference/introduction))
- **A formal route for services like ours.** Ashby can set up a dedicated feed for a partner that wants to ingest job postings. Ashby customers opt in by turning on that partner's integration. The feed is JSON or XML, updated hourly, and you apply through a partner form. ([Ashby Dedicated Partner Job Feeds, updated 11 December 2026](https://developers.ashbyhq.com/docs/dedicated-partner-job-feeds))
- **Terms of use.** The posting API page links to no terms. ([Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api)) Ashby's terms index lists customer terms, privacy, SLA, AI terms and others, but no website terms of use, no acceptable use policy and no API terms. ([Ashby Terms and Policies](https://www.ashbyhq.com/resources/terms-and-policies)) The Customer Terms of Service are between Ashby and its customer. They don't mention the public job board, scraping or crawling. ([Ashby Customer Terms of Service, last updated 29 September 2025](https://www.ashbyhq.com/resources/terms))
- **Rate limits.** None are published for the posting API. ([Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api))
- **Attribution.** None is required. Each job has `jobUrl`, Ashby's hosted page for the job, and `applyUrl`, Ashby's application page. ([Ashby Job Postings API, field table](https://developers.ashbyhq.com/docs/public-job-posting-api))
- **Unlisted jobs.** The `isListed` field says whether a job should appear in the list of postings. When it is false, the job should be reachable only by direct link. This is the closest thing to a display rule in any of the three APIs. ([Ashby Job Postings API, field table](https://developers.ashbyhq.com/docs/public-job-posting-api))
- **Caching.** The page does not mention `ETag`, `Last-Modified` or caching. ([Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api))
- **Errors.** The page describes only the success response. ([Ashby Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api)) Ashby's main API returns 200 with `success: false` for what would be 4xx errors. ([Ashby Responses & Errors](https://developers.ashbyhq.com/reference/responses)) The posting API does not do this; see below.

### What we observed

| Request | Status | What came back |
|---|---|---|
| `posting-api/job-board/Ashby?includeCompensation=true` (Ashby's own board, named in its docs) | 200 | 61 jobs. 2.8 MB of JSON, 0.73 MB with Brotli. `cache-control: public, max-age=60, stale-while-revalidate=60`. `etag: W/"job-board:ee065d68…"`. No `Last-Modified`. Served from Cloudflare's cache (`cf-cache-status: HIT`, `Age: 49`). |
| Same URL with `If-None-Match: <that etag>` | 304 | Empty body, same `etag`, still a Cloudflare cache hit. |
| `posting-api/job-board/applyhuddle-research-no-such-board?includeCompensation=true` (made up) | 404 | `Content-Type: text/plain`, body `Not Found` (9 bytes). It is a real 404, not a 200 with `success: false`. |
| `api.ashbyhq.com/robots.txt` | 401 | `Unauthorized`. The host has no robots file. |

Each job also had two fields the docs don't list: `id` (a UUID that also appears in `jobUrl`) and `shouldDisplayCompensationOnJobPostings` (true for all 61 jobs).

## Side by side

| | Greenhouse | Lever | Ashby |
|---|---|---|---|
| Terms for the public endpoint | None published | None published; the README says postings may be scraped by third parties | None published; an opt-in partner feed exists |
| Published rate limit for reads | No number; "may be rate limited" | None for reads; `robots.txt` asks for a 1 s crawl delay | None |
| Attribution or link back required | No | No | No (but respect `isListed: false`) |
| `ETag` / `If-None-Match` → 304 | Yes (observed) | Yes (observed) | Yes (observed) |
| `Last-Modified` / `If-Modified-Since` | No | No | No |
| Unknown board | 404, JSON `{"status":404,"error":"Job not found"}` | 404, JSON `{"ok":false,"error":"Document not found"}`, on both hosts | 404, text `Not Found` |
| Biggest board seen | Stripe: 5.8 MB raw, 2.0 MB gzip | Conversica: 18 KB | Ashby: 2.8 MB raw, 0.73 MB Brotli |

## What this means for the sync

### Request pacing
- No published limit rules out the proposed 6-hour schedule. 100 boards every 6 hours is about one request every 3.6 minutes on average.
- Fetch one board at a time per host, with at least 1 second between requests to the same host. That follows Lever's `Crawl-delay: 1` and is a safe default for the other two. At that pace, 100 boards take under two minutes plus download time.
- Different hosts can run in parallel. Greenhouse will hold most of the boards, so its host sets the run time.
- On a 429, 5xx, timeout or network error, back off exponentially and move on to the next board. If a `Retry-After` header appears, obey it. No provider documents one for these endpoints, so the code shouldn't depend on it.
- Send the same honest User-Agent on every request, as the plan's guardrails already say.

### Caching
- Store the `ETag` for each board's exact request URL, including the query string and, for Lever, the host. Send it back as `If-None-Match` on the next run.
- A 304 means the board is unchanged and the last snapshot is still complete. Count it as a successful fetch: update `last_success_at` and the postings' `last_seen_at`, and close nothing.
- Don't send `If-Modified-Since`. None of the three sends `Last-Modified`.
- The saving is mostly bandwidth. Greenhouse's Stripe board is 2 MB compressed. Lever took as long to answer with a 304 as with the full response.
- Ashby's CDN caches each board for 60 seconds, so its data can be a minute or two behind. That doesn't matter on a 6-hour schedule.
- Always request compression (`Accept-Encoding: gzip, br`).

### Attribution in the UI
- Nothing is required. Still, show the company name and a "View posting" or "Apply" link to the provider's own page (`absolute_url`, `hostedUrl` or `applyUrl`, `jobUrl` or `applyUrl`). Never build our own application form. All three providers require the company's own key to submit applications ([Greenhouse](https://docs.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api/blob/master/README.md#apply-to-a-job-posting), [Ashby](https://developers.ashbyhq.com/reference/applicationformsubmit)).
- A small "via Greenhouse / Lever / Ashby" label is a courtesy, not a requirement.
- Leave Ashby jobs with `isListed: false` out of the For you list. Ashby says they should be reachable only by direct link.
- Consider hiding Ashby pay when `shouldDisplayCompensationOnJobPostings` is false. That field isn't documented, so this is a judgment call for the adapter ticket.
- Keep the content behind sign-in, as planned. The job descriptions are the employers' text. Greenhouse's agreement, for example, counts job descriptions as customer data ([Greenhouse MSA](https://www.greenhouse.com/master-subscription-agreement)). A public launch or a much larger board list should revisit this, starting with Ashby's partner feed.

### Telling "not found" from a temporary failure
- **Not found:**
  - Greenhouse: HTTP 404 with a JSON body whose `status` is 404.
  - Lever: HTTP 404 with `{"ok":false,...}` from **both** `api.lever.co` and `api.eu.lever.co`. A 404 from the global host alone only means "try the EU host", as the plan already proposes. Remember which host worked, and ask that host first next time.
  - Ashby: HTTP 404 with a plain-text body.
- **Retiring a board:** a removed board (Greenhouse's `appliedintuition`) gives exactly the same 404 as a misspelled one. The plan's rule of retiring a board after repeated not-found results, not after one, is the right guard. Match on status and body shape, not message wording.
- **Temporary failure:** everything else. That covers 429, any 5xx, timeouts, connection errors, a 200 whose body isn't the expected JSON (for example a CDN error page), and a 404 without the provider's usual body. None of these should close postings.
- **Success:** a 200 with the expected shape, or a 304. Greenhouse returns an object with `jobs`, Lever a JSON array, and Ashby an object with `jobs` and `apiVersion`. An empty `jobs` list is a real "no open jobs" answer, not an error.

## Sources

Provider documentation and terms:
- Greenhouse Job Board API: https://docs.greenhouse.io/job-board.html
- Greenhouse legal index: https://www.greenhouse.com/legal
- Greenhouse Master Subscription Agreement: https://www.greenhouse.com/master-subscription-agreement
- My Greenhouse User Agreement: https://my.greenhouse.io/users/agreement
- Lever Postings API README: https://github.com/lever/postings-api/blob/master/README.md
- Lever API documentation (Data API): https://hire.lever.co/developer/documentation
- Lever Terms of Service: https://www.lever.co/terms-of-service/
- Ashby Job Postings API: https://developers.ashbyhq.com/docs/public-job-posting-api
- Ashby Dedicated Partner Job Feeds: https://developers.ashbyhq.com/docs/dedicated-partner-job-feeds
- Ashby API Introduction: https://developers.ashbyhq.com/reference/introduction
- Ashby Responses & Errors: https://developers.ashbyhq.com/reference/responses
- Ashby Terms and Policies: https://www.ashbyhq.com/resources/terms-and-policies
- Ashby Customer Terms of Service: https://www.ashbyhq.com/resources/terms

Responses observed on 16 December 2026 (UTC):
- https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true
- https://boards-api.greenhouse.io/v1/boards/appliedintuition/jobs?content=true
- https://boards-api.greenhouse.io/robots.txt
- https://api.lever.co/v0/postings/conversica?mode=json
- https://api.eu.lever.co/v0/postings/conversica?mode=json
- https://api.lever.co/robots.txt
- https://api.ashbyhq.com/posting-api/job-board/Ashby?includeCompensation=true
- https://api.ashbyhq.com/robots.txt
- Made-up board names on each provider, as listed in the tables above.

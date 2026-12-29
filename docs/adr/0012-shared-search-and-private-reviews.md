# ADR 0012: Shared search, private reviews and explicit next steps

## Status

Accepted. Implements the approved shared-search plan. Extends the separate membership
and authorship rules in ADR 0003–0006 and posting retention in ADR 0009.
The review audience/lifecycle decision is extended by [ADR 0013](0013-workspace-review-discussions.md):
new reviews can deliberately target the current workspace; existing private reviews
remain private, and closed discussions retain their chosen audience.

## Context

Applications describe completed submissions. Using an application as a way to recommend
a posting inflates counts and excludes useful help before someone applies. Private
résumé analysis also does not provide a deliberate way to request a teammate's feedback.
The home page's oldest application was not evidence of a real follow-up deadline.

## Decision

- Store durable workspace posting snapshots separately from applications and global
  board downloads. A global posting purge sets the reference to null. Resolve supported
  board URLs to posting keys and retain normalized URL fallback when identity is unknown.
- Store recommendations with a reason and a fixed current-member audience. Recipients'
  save/pass decisions are private. Only an explicit confirmation of submission creates
  an application, with server-owned finder credit.
- Share selected résumé text only after an exact preview with one chosen helper.
  Store an immutable snapshot independently of the private résumé upload and analysis.
  Only requester/helper may read it, with no administrator exception. Completed text
  and feedback remain until the requester deletes the review.
- Revoke recipient/helper grants persistently on member removal. Readmission does not
  restore old grants. Cancel outstanding reviews while retaining completed requester
  history. Guard narrow database lifecycle functions so owners can revoke access without
  obtaining private content. Runtime database roles must receive explicit function grants.
- Store authored private actions with optional dates; derive bounded home cards from
  source states. Keep the oldest application as a labeled historical metric.
- Publish weekly text deliberately, using the server's timezone and Monday week.
  Capture application count and goal at publication; do not silently republish private data.
- Use create UUIDs and immutable fingerprints for ambiguous retries, and deletion
  tombstones for private review/action content. Lock the workspace for admission-sensitive
  writes, then recheck active membership before changing state.
- Include authored personal data in account export and clear it during account deletion.
  Completed helper-authored feedback remains with the requester under an anonymized account.

## Consequences

The initial release uses existing authentication, membership and in-app navigation;
it adds no email/push delivery, chat, public matching or AI generation. Jobs owns the
shared posting inbox; Huddle owns human reviews and weekly check-ins; Home collects
actual next steps. PostgreSQL row security and service checks both enforce privacy.

Migrations `20261228_0020`–`0022` add identity indexes and the new tables/policies/functions.
The identity backfill is conservative and keeps historical duplicate records. Runtime
role provisioning supports both roles created before migration and roles created afterward.
Deployment requires an ordinary migration upgrade; no production migration is performed
as part of this implementation task.

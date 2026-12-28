# ADR 0009: Posting deadlines, "may be closed", and deleting closed postings

## Status

Accepted. Extends the sync login's privileges from
[ADR 0007](0007-production-job-board-sync.md) with DELETE on `job_postings`.
Settles the retention part of issue #112 (Jira KAN-4).

## Context

A posting closes when a complete download of its board no longer lists it. Closed
postings were hidden but kept forever, and nothing told members that a job still on
its board might be past its deadline.

We measured the 14 boards on 2026-12-22. Greenhouse has an `application_deadline`
field, but 1 of 3,650 jobs used it. Lever has no such field. Some companies write a
deadline in the description instead: 29 of 1,023 stored postings, all Cloudflare or
Twilio. After a sync that day, 14 of 969 open postings were past their stated
deadline and still listed, and 474 had no deadline and were over 90 days old. So
neither a passed deadline nor age proves that a job is closed.

## Decision

- **Only the board closes a posting.** A passed deadline or old age never does.
- **Store the stated deadline**, from the board's field first, then from the
  description with rules (`job_boards/deadline.py`), without AI. Ambiguous dates are
  ignored. `deadline_may_change` records wording such as "may change based on
  business needs".
- **Work out availability when a posting is read**, so it can't go stale:
  `deadline_passed` when the stated day is over, `may_be_closed` when there is no
  stated deadline and the posting is over 90 days old, otherwise `open`. The Jobs
  page shows these as hints and keeps listing the job.
- **Members can hide `may_be_closed` postings** with a Jobs filter, off by default because
  many of them are still open. Postings past a stated deadline stay in the list.
- **Applications follow the same rules**, worked out when an application is shown
  (`application_deadline.py`) and never stored. When the application's link is a posting
  the sync downloaded, that posting's deadline and age count, and an application whose
  posting closed says so. Otherwise the saved description is read with the same rules,
  and age counts from the application date. Autofill keeps the page's own deadline
  sentence in the description, because the model may leave it out. A page's structured
  `validThrough` date isn't used: it says when the ad expires, which isn't always the
  last day to apply.
- **Delete postings 90 days after they closed**, at the end of each full sync. Until
  then a relisted job reopens with its AI reading. Deleting a posting also deletes its
  AI reading and members' résumé matches for it, which can't be opened once a posting
  closes. Applications keep their own copy of the job and aren't affected.

## Consequences

The sync login needs `backend/scripts/grant_job_sync_delete.sql` before the release
that deletes postings. Without it, boards still refresh and commit, but the run then
fails with "permission denied for table job_postings".

The classifier version changed, so the first sync after the release downloads every
board in full and fills in deadlines. Most postings state none, so most deadlines stay
unknown. Once a closed posting is deleted, applications for it fall back to their saved
description. A company that words its deadline in a new way needs a new rule and test.

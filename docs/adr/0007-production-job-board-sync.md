# ADR 0007: Production job board sync every six hours

## Status

Superseded in scheduler choice by [ADR 0008](0008-repository-independent-job-board-schedule.md).
The restricted login and table privileges remain in effect;
[ADR 0009](0009-posting-deadlines-and-retention.md) adds DELETE on `job_postings`. Originally resolved
the hosting and credential decision in issue #104.

## Context

The Jobs page reads downloaded postings from Neon. A one-off sync populated the
first postings; continued freshness needs a scheduler that outlives a developer's
computer. The existing command updates each board in its own transaction, uses
ETags, and spaces requests to each host one second apart.

## Decision

GitHub Actions runs `.github/workflows/job-sync.yml` on `main` at 00:17, 06:17,
12:17, and 18:17 UTC. It also supports manual dispatch. One concurrency group
prevents overlapping workflow runs, and each run has a ten-minute timeout.

Use the dedicated PostgreSQL login `applytogether_job_sync`, created through SQL.
It has CONNECT on `neondb`, USAGE on `public`, SELECT/INSERT/UPDATE on
`job_boards` and `job_postings`, and EXECUTE on
`public.applytogether_workspace_actor()`, which the posting read policy calls.
It has no role memberships, DDL, DELETE, superuser, BYPASSRLS, or access to private
application tables. The command enables the existing transaction-local
`app.job_sync` policy branch. No broader application or maintenance login is
stored in GitHub.

Keep its direct Neon connection URL in the GitHub `Production` environment's
`JOB_SYNC_DATABASE_URL` secret. Use `sslmode=verify-full`, a trusted root bundle,
and a connection timeout. The direct endpoint supports the API engine's startup
`options`; the pooled endpoint does not. Workflow credentials are only available
to the sync step. Actions are pinned to commit hashes and checkout does not
persist a Git credential.

The scheduled command uses `--fail-on-error`: any failed board makes the run
fail after other boards finish, preserving successful updates. The board report
in Actions identifies failures. A failed download never closes postings. The
sync does not invoke AI or change applications.

## Consequences

GitHub hosts the scheduler, so the maintenance computer can be off. The public
repository's run logs contain board names and counts, never connection secrets.
The schedule is approximate: GitHub may delay or drop busy runs, and disables
scheduled workflows after 60 days without repository activity. Check Actions
after inactivity and re-enable the workflow when needed.

Rotate the sync login password and replace the environment secret together.
Disable the workflow to pause automatic refreshes; this does not remove postings.
The role must receive an explicit grant if future sync code needs another table.

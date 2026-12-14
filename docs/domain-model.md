# ApplyHuddle domain model

## Core entities

All core entities use UUID primary keys. System timestamps are timezone-aware
and stored in UTC. Application dates are PostgreSQL calendar dates rather than
timestamps.

### User

A user represents a person who can own applications and belong to workspaces.
It has a unique, lowercased email; a required display name; optional Google
subject and avatar URL; activation state; optional last-login timestamp; and
creation and update timestamps. Google subjects are stored for a later
authentication integration, but are not used to authenticate a Milestone 1
request.

An inactive user cannot act as the current user. Applications the inactive user
already owns remain visible to active members of their workspace.

### Workspace

A workspace is the visibility boundary for a group of users and their
applications. It has a required name, creation and update timestamps, and a
nullable `deleted_at` timestamp. The initial seeded workspace is named
`ApplyHuddle`.

### Workspace membership

A workspace membership joins one user to one workspace and records a
workspace-level role, `owner`, `admin`, or `member`. It has a nullable `removed_at`
timestamp, an optional personal `weekly_goal`, and creation and update timestamps.
An unset goal is distinct from a target of zero; goal updates accept 1–100.

There is at most one membership record for a `(user_id, workspace_id)` pair.
Only a record with `removed_at IS NULL` is active and grants access. Removal is
historical: it does not delete applications or transfer ownership. A later
owner invitation may reactivate the membership as a general member.

### Workspace invitation

A workspace invitation targets one normalized email and belongs to one
workspace. It records the inviting user, creation time, and optional acceptance
time and decline time. Invitations grant the `member` role only after the
recipient explicitly accepts. Existing accounts see matching pending invitations
in their inbox; unknown emails can register and verify first, then answer the
invitation. Signup verification creates the requested fallback owner workspace
without automatically accepting invitations.

### Job application

A job application belongs permanently to one workspace and one user. Its owner
and workspace are derived from request context at creation and are immutable.
It contains required company name, job title, submitted job-posting URL,
normalized job-posting URL, location, work arrangement, employment type,
application date, status, creation timestamp, update timestamp, nullable
`deleted_at` timestamp, and nullable `deleted_by_user_id`.

Optional information is salary minimum, maximum, currency, period, job
description, notes, and `found_by_user_id`: credit for the teammate whose
posting this record was copied from with "I applied too". Users are anonymized
rather than deleted, so the credit outlives the original record. Salary amounts are precise decimals stored as
`NUMERIC(12, 2)`, never floats. A salary range must be non-negative and ordered;
a period is required whenever either salary value is present. Currency defaults
to `USD` and is a three-character uppercase code.

### Posting pass

A posting pass records that one member does not want to apply to one posting in
one workspace ("Not for me"). It is keyed by the normalized posting URL, so it
covers every teammate's record of that posting, and it is unique per
`(workspace_id, user_id, normalized_job_posting_url)`. Row security makes a pass
readable only by its own user. Removing it ("Bring back") returns the posting to
that member's "Not applied" view. Account deletion removes the member's passes.

### "Not applied" and "Passed" views

The Applications list shows everyone's records by default. Its "Not applied"
view is derived, not stored: for each normalized posting URL in a workspace, it
shows one active record owned by an active teammate when the requester has no
record of that posting (active or soft-deleted, the same rule as duplicate
prevention), no active record of it is `closed` (closing says the posting is
gone), and the requester has not passed on it. The "Passed" view is the same
with the requester's pass required instead of excluded. Both views combine with
the list's other filters; the row shown for a posting is the earliest record
that matches them.

"I applied too" creates the requester's own record from a posting's details with
today's date and status `applied`; the teammate's notes, date, and status are
not copied, and the teammate's record is not changed. It is offered on the
Applications list and the full record page for any teammate posting the
requester has no record of; application responses carry `viewer_applied` and
`viewer_passed` so the list can mark those postings.

### Personal résumé analysis

A résumé analysis is private to one member, one application, and one prompt
version. When a teammate's record has no job description, the member may fetch
it from the posting or paste it; that text is saved on the member's analysis
(`job_description`), never on the teammate's record. When the member then
clicks "I applied", their new record takes that description and their analysis
is copied to it.

## Relationships and access

```text
User 1 --- * WorkspaceMembership * --- 1 Workspace
User 1 --- * WorkspaceInvitation * --- 1 Workspace
User 1 --- * JobApplication * --- 1 Workspace
```

An active membership permits a user to read active applications in its
workspace. It does not confer authorship. Only the `owner_id` of an application
may edit it. The application author may delete their own record, while a
workspace owner may also delete another member's record as a moderation action.
All application lookups are scoped to their requested workspace, so knowing an
application UUID cannot cross the workspace boundary. Workspace owners and
admins may moderation-delete another user's application, but only owners may
manage membership, invitations, roles, or workspace deletion.

## Uniqueness and historical rules

- User email is unique after lowercase normalization.
- A non-null Google subject is unique.
- `(user_id, workspace_id)` is unique for memberships, including removed
  memberships.
- `(workspace_id, email)` is unique for invitations.
- `(workspace_id, owner_id, normalized_job_posting_url)` is unique for
  applications, including soft-deleted applications.

The last rule allows Jonathan and Kareem to record the same posting separately,
but prevents either person from creating a second record in the same workspace.
When a matching record is deleted, it must be restored instead of creating a
replacement. Restoration belongs to the user who performed deletion, which may
be a moderator rather than the original application author.

## Soft removal and retention

Applications use `deleted_at` for soft deletion and `deleted_by_user_id` to
attribute the action. Normal application lists and single-application retrieval
exclude deleted records for every workspace member. The Deleted tab is scoped
strictly to `deleted_by_user_id`, so only the user who performed a deletion may
see or restore that record.

Membership removal uses `removed_at`. Removed users lose workspace access, but
their application history remains in place and visible to active members.
Foreign keys are restrictive; no destructive cascade may erase historical
applications.

Workspace deletion uses `deleted_at`. A deleted workspace is omitted from
workspace discovery and no longer grants access through its memberships, while
its memberships and applications remain stored.

The Deleted tab also supports explicit permanent deletion. A user may
permanently delete only applications whose `deleted_by_user_id` matches their
identity, including applications they removed through owner moderation.
Permanent deletion removes the database row and cannot be restored.
The current bulk `delete_all` path narrows this further to records both authored
and deleted by the requester; explicitly selected IDs can include that user's
moderation deletions.

## Controlled values

The application uses Python `StrEnum` values, string database columns, and
database `CHECK` constraints rather than PostgreSQL-native enum types.

| Domain field | Values |
| --- | --- |
| Membership role | `owner`, `admin`, `member` |
| Application status | `applied`, `rejected`, `withdrawn`, `closed` |
| Work arrangement | `remote`, `hybrid`, `onsite`, `unknown` |
| Employment type | `full_time`, `part_time`, `contract`, `internship`, `temporary`, `unknown` |
| Salary period | `hourly`, `monthly`, `yearly` |

Status changes have no transition graph or status-history table in Milestone 1.

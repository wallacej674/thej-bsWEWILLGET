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
normalized job-posting URL, optional posting key, location, work arrangement, employment type,
application date, status, creation timestamp, update timestamp, nullable
`deleted_at` timestamp, and nullable `deleted_by_user_id`.

Optional information is salary minimum, maximum, currency, period, job
description, notes, and `found_by_user_id`: credit for the teammate whose
posting this record was copied from with "I applied too" or a shared recommendation. Users are anonymized
rather than deleted, so the credit outlives the original record. Salary amounts are precise decimals stored as
`NUMERIC(12, 2)`, never floats. A salary range must be non-negative and ordered;
a period is required whenever either salary value is present. Currency defaults
to `USD` and is a three-character uppercase code.

### Posting pass

A posting pass records that one member does not want to apply to one posting in
one workspace ("Not for me"). It uses a posting key when known, falling back to the normalized posting URL, so it
covers every teammate's record of that posting, and it is unique per
`(workspace_id, user_id, normalized_job_posting_url)`. Row security makes a pass
readable only by its own user. Removing it ("Bring back") returns the posting to
that member's "Not applied" view. Account deletion removes the member's passes.

### "Not applied" and "Passed" views

The Applications list shows everyone's records by default. Its "Not applied"
view is derived, not stored: for each posting key (or normalized URL fallback) in a workspace, it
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

### Shared posting and recommendation

`SharedPosting` is a durable snapshot of public posting fields, unique by workspace
and posting identity. A nullable global posting reference uses `ON DELETE SET NULL`:
board cleanup does not remove the huddle's copy. Recognizable Greenhouse, Lever and
Ashby links resolve to the provider/board/external identifier; downloaded board data
can also supply a trusted key for an employer-hosted URL. Unknown links keep their
normalized URL, including unknown query parameters.

`PostingShare` records one sender's reason and retry UUID. `PostingShareRecipient`
records the fixed audience at send time. New members do not inherit old inbox tasks.
Only the sender and active, unrevoked recipients can read recommendation reasons.
The public posting facts do not contain application notes, résumé profiles or AI results.

`SharedPostingDecision` is one recipient's private saved/passed choice per posting.
No choice creates an application. Explicitly confirming an actual submission creates
the recipient's owned application and credits the first visible recommending teammate.
Safe retries return the existing application. Sender revocation removes the inbox item
but leaves applications already recorded from it.

### Résumé review

`HelpRequest` stores a fixed excerpt of selected résumé text, a question, an explicit
`teammate` or `workspace` audience, optional public posting context and feedback. The
requester previews the text and audience before sending. Private résumé uploads and
later profile changes never alter this snapshot; audience is immutable after publication.

Teammate reviews have one helper and preserve pending → accepted → completed, pending
decline, outstanding cancellation and requester acknowledgement. Workspace reviews
have no helper, start `open`, and use `ReviewRecipient` grants for active members at
publication. Future members do not automatically receive old reviews. The Huddle feed
contains only reviews the caller can read, with audience, author, state and comment count.

`ReviewComment` records an authenticated author's plain-text response, timestamp and
client retry UUID. Comments are loaded in bounded pages. Visible participants can reply
to open workspace reviews and outstanding direct reviews. Comment authors and the
requester can remove comments. Requester close changes an outstanding review to
`closed`, preserving readable text/feedback/comments while stopping new responses.
Requester deletion scrubs the review and all its comments; retry tombstones prevent
delayed requests from recreating deleted content.

Workspace owners/admins have no additional access to direct review content. Membership
removal persistently revokes recipient/helper grants even after readmission. Removing
the requester revokes all old recipient grants and cancels outstanding group posts,
while retained history remains for the requester. Closed/completed content is retained
until requester deletion. Account export includes authored comments and comments on
owned reviews without exposing another requester's résumé text to a helper; account
deletion scrubs authored comments and owned review discussions.

### Personal action and weekly check-in

`PersonalAction` is visible only to its author, with optional public posting context,
optional calendar due date, completion timestamp and retry identity. Completion does
not change application counts. No-date actions are never shown as overdue.

`WeeklyCheckin` is unique by workspace/member/server-defined Monday week. Its author
previews progress, optional blocker and next commitment before publishing to the huddle.
Application count and weekly goal are snapshots refreshed only on explicit publication;
live personal metrics remain separate. Only the author can edit the current week's
check-in or delete one. The server returns today, week bounds and `APP_TIMEZONE`.

### Chat message

`ChatMessage` belongs to the workspace, not to a captured audience: every current member
reads the whole history, including people who join later, and removal ends access. Pages
follow a message ID rather than a page number, so arrivals do not shift them. Messages
cannot be edited. Their author or a workspace owner can delete one, which blanks the text
and keeps a retry marker. Unread state is a per-device browser hint, not a stored record.

### Next actions

Home derives bounded next-action cards from unresolved/saved shares, open workspace
review invitations, helper work and
completed unacknowledged feedback, plus private actions. Closing, passing, cancellation,
revocation, completion and acknowledgement affect their source states; home does not
store duplicate tasks or infer follow-up deadlines from old application dates. A
teammate's open workspace review leaves Home once the member comments on it. Cards are
taken in turn from direct reviews, shares and workspace reviews so no source hides
another. Shared postings are ordered by the latest recommendation the viewer can see.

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

New writes also reject alternate links with the same posting key. Workspace and
membership locks serialize duplicate checks with admission/removal. The identity
migration retains historical duplicate rows rather than deleting or merging records;
key indexes are therefore nonunique. Queue applicant counts count distinct members.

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

Review helper grants and posting recipient grants are revoked permanently during
member removal, without giving the owner access to private material. Account export
includes authored recommendations/choices/reviews/actions/check-ins/chat messages and the helper's
own feedback, never another requester's résumé excerpt. Account deletion clears the
departing requester's review content, chat messages and personal actions/check-ins, revokes grants,
and removes authored recommendation reasons. Completed feedback authored by a departing
helper remains with its requester under the anonymized helper identity.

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

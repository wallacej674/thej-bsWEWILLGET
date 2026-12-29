# ADR 0013: Deliberately shared workspace review discussions

## Status

Accepted. Extends ADR 0012's one-helper review interface following the user's request
for a workspace post-and-comment feed. Existing private audiences are preserved.

## Context

A member may want several peers to discuss selected résumé text. Assigning every
review to one helper prevents that collaboration. Broader visibility must remain an
explicit publication choice; a private résumé upload or an old direct request is not
an invitation to the workspace.

## Decision

- A new review chooses `teammate` (the compatible default) or `workspace` audience.
  The selected résumé text and question are previewed before publication. Audience
  and text remain fixed; sharing a different version creates another post.
- Teammate reviews preserve the existing pending/accepted/completed/declined/cancelled
  lifecycle. Workspace reviews start open and have no assigned helper. Current active
  workspace members receive fixed recipient grants at publication; future members do
  not automatically receive access to old reviews.
- The Huddle feed shows the author, question, chosen audience, state and comment count.
  A discussion contains plain-text comments with authorship and timestamps, loaded in
  bounded pages. A question serves as the post heading. Votes and nested replies are
  outside this change.
- The requester can close a review. Closing preserves its text, feedback and comments
  for the existing audience while stopping new replies and other completion transitions.
  A requester can delete the review and scrub all shared content. Comment authors and
  the requester can remove comments. Scrubbed retry markers prevent a delayed retry
  from recreating deleted content.
- Active membership is necessary for every read and mutation. Workspace owners/admins
  receive no exception for direct reviews. Removing a recipient revokes their old grant
  permanently; readmission does not revive it. Removing the requester revokes all old
  recipient grants and cancels outstanding group posts, retaining the requester's history.
- Mutations use the existing actor/workspace lock order, recheck admission and visibility,
  and serialize comments/close/delete so a concurrent reply cannot survive deletion.
- Account export includes authored comments and feedback retained with owned reviews,
  without exposing another requester's résumé text to a helper. Account deletion scrubs
  authored comments and owned reviews; existing completed direct feedback retention
  remains as documented in ADR 0012.

## Consequences

Migration `20261228_0023` adds explicit audience/closed state, recipient grants and
comment storage/policies. Existing rows become teammate reviews with their original
helper and content. New discussion behavior stays behind the existing review routes,
authentication, workspace access, account controls and in-app navigation.

The local app requires migration 0023 and an API restart. Useful discussion still
depends on members contributing useful replies; this implementation does not establish
market demand or guarantee a response.

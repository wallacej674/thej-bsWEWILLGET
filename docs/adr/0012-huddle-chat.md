# ADR 0012: One general chat per workspace

## Status

Accepted.

## Context

Reviews, check-ins and shared jobs each hold a focused exchange. Members had nowhere for
ordinary conversation, so a huddle needed another app to talk.

## Decision

- Each workspace has one conversation. Channels, direct messages, threads, reactions and
  attachments are outside this change.
- Every current member reads the whole history, including people who join later. This
  differs from reviews, whose audience is fixed at publication, so the chat says so.
- Messages cannot be edited. The author or a workspace owner can delete one for everyone.
  Owners get this power because an open conversation needs someone who can moderate it.
- The browser polls every five seconds while the page is visible. This needs no new
  infrastructure and suits small huddles. Revisit it if huddles grow or need typing or
  presence indicators.
- The unread dot is remembered per device. There are no email or push notifications.

## Consequences

Migration `20261228_0024` adds `chat_messages`. Account export includes a member's own
messages, and account deletion blanks them. Messages stay when a member is removed.

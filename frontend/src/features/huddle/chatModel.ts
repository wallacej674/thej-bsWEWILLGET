/** Combine polled chat pages and remember, on this device, how far a member has read. */
import type { ChatMessage, ChatPage } from "./types";

export interface Conversation { messages: ChatMessage[]; hasMore: boolean }

/** Pages arrive newest first; the conversation reads oldest to newest. */
export function fromPage(page: ChatPage): Conversation {
  return { messages: page.items.slice().reverse(), hasMore: page.has_more };
}

/**
 * Replace the newest stretch with a fresh page, so arrivals and deletions both show,
 * and keep older messages already loaded. If the page no longer meets what is on
 * screen, start again from it instead of hiding a gap.
 */
export function withLatest(current: Conversation | null, page: ChatPage): Conversation {
  const latest = fromPage(page);
  if (!current || !page.has_more) return latest;
  const joint = current.messages.findIndex(item => item.id === latest.messages[0]?.id);
  if (joint < 0) return latest;
  return { messages: [...current.messages.slice(0, joint), ...latest.messages], hasMore: current.hasMore };
}

export function withOlder(current: Conversation, page: ChatPage): Conversation {
  const older = fromPage(page);
  return { messages: [...older.messages, ...current.messages], hasMore: older.hasMore };
}

const GROUP_GAP = 5 * 60_000;
const sameDay = (a: ChatMessage, b: ChatMessage) =>
  new Date(a.created_at).toDateString() === new Date(b.created_at).toDateString();

/** Decide where a new day begins and which messages continue the one above. */
export function layoutMessages(messages: ChatMessage[]) {
  return messages.map((message, index) => {
    const previous = messages[index - 1];
    const startsDay = !previous || !sameDay(previous, message);
    const continues = !startsDay && previous.user_id === message.user_id
      && Date.parse(message.created_at) - Date.parse(previous.created_at) < GROUP_GAP;
    return { message, startsDay, continues };
  });
}

export function dayLabel(value: string, now = new Date()): string {
  const date = new Date(value);
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (date.toDateString() === now.toDateString()) return "Today";
  if (date.toDateString() === yesterday.toDateString()) return "Yesterday";
  return new Intl.DateTimeFormat("en-US", { weekday: "short", month: "short", day: "numeric" }).format(date);
}

export const clockTime = (value: string) =>
  new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" }).format(new Date(value));

const seenKey = (workspaceId: string, userId: string) => `applyhuddle-chat-seen:${workspaceId}:${userId}`;

/** Storage can be blocked; the unread dot is a hint, so chat works without it. */
export function markSeen(workspaceId: string, userId: string, message: ChatMessage) {
  try { localStorage.setItem(seenKey(workspaceId, userId), message.created_at); } catch { /* See above. */ }
}

export function isUnread(workspaceId: string, userId: string, latest: ChatMessage | undefined): boolean {
  if (!latest || latest.user_id === userId) return false;
  try {
    const seen = localStorage.getItem(seenKey(workspaceId, userId));
    return !seen || Date.parse(latest.created_at) > Date.parse(seen);
  } catch { return false; }
}

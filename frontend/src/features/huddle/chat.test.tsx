/** Exercise the shared chat: sending, retries, polling, history, deletion and unread state. */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MotionGlobalConfig } from "motion/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { dayLabel, layoutMessages, withLatest } from "./chatModel";
import { HuddleChat } from "./HuddleChat";
import { HuddlePage } from "./HuddlePage";
import type { ChatMessage, ChatPage } from "./types";

// Entrances jump to their end state, so visibility checks do not race a fade.
MotionGlobalConfig.skipAnimations = true;

const scope = { workspaceId: "workspace-1", userId: "me", workspaceName: "Search friends" };
const path = "/workspaces/workspace-1/chat-messages";
const message = (id: string, minute: number, overrides: Partial<ChatMessage> = {}): ChatMessage => ({
  id, request_id: `request-${id}`, workspace_id: scope.workspaceId, user_id: "kareem", author_name: "Kareem",
  text: `Text ${id}`, created_at: new Date(2026, 11, 28, 12, minute).toISOString(), can_delete: false, ...overrides,
});
const page = (items: ChatMessage[], has_more = false): ChatPage => ({ items, has_more });
const mine = (id: string, minute: number, text: string) => message(id, minute, { user_id: "me", author_name: "Me", text, can_delete: true });
const composer = () => screen.getByLabelText("Message Search friends");
const poll = () => act(async () => { document.dispatchEvent(new Event("visibilitychange")); });

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("conversation model", () => {
  it("keeps older messages, applies deletions, and restarts instead of hiding a gap", () => {
    const [a, b, c, d, e] = ["a", "b", "c", "d", "e"].map((id, index) => message(id, index));
    const current = { messages: [a, b, c], hasMore: false };
    expect(withLatest(current, page([d, b], true)).messages).toEqual([a, b, d]);
    expect(withLatest(current, page([e, d], true))).toEqual({ messages: [d, e], hasMore: true });
    expect(withLatest(current, page([c]))).toEqual({ messages: [c], hasMore: false });
  });
  it("groups quick messages by one person and starts each day separately", () => {
    const layout = layoutMessages([
      message("a", 0), message("b", 2), message("c", 9), mine("d", 10, "Reply"),
      message("e", 0, { user_id: "me", created_at: new Date(2026, 11, 29, 9).toISOString() }),
    ]);
    expect(layout.map(row => row.continues)).toEqual([false, true, false, false, false]);
    expect(layout.map(row => row.startsDay)).toEqual([true, false, false, false, true]);
    expect(dayLabel(new Date(2026, 11, 31, 23).toISOString(), new Date(2027, 0, 1, 1))).toBe("Yesterday");
  });
});

describe("chat", () => {
  it("sends with Enter, keeps Shift+Enter for new lines, and retries with the same ID", async () => {
    let items = [message("a", 0)];
    const client = {
      get: vi.fn(() => Promise.resolve(page(items))),
      post: vi.fn((_path: string, input: { text: string }) => {
        const sent = mine("b", 1, input.text);
        items = [sent, ...items];
        return Promise.resolve(sent);
      }).mockRejectedValueOnce(new Error("Connection lost")),
    };
    render(<HuddleChat {...scope} client={client as never} />);
    expect(await screen.findByText("Text a")).toBeInTheDocument();
    fireEvent.change(composer(), { target: { value: "  Got the interview!  " } });
    fireEvent.keyDown(composer(), { key: "Enter", shiftKey: true });
    expect(client.post).not.toHaveBeenCalled();
    fireEvent.keyDown(composer(), { key: "Enter" });
    expect(await screen.findByRole("alert")).toHaveTextContent("Connection lost");
    expect(composer()).toHaveValue("  Got the interview!  ");
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText("Got the interview!", { selector: "p" })).toBeInTheDocument();
    await waitFor(() => expect(composer()).toHaveValue(""));
    expect(client.post).toHaveBeenLastCalledWith(path, { text: "Got the interview!", request_id: expect.any(String) });
    expect(client.post.mock.calls[1]).toEqual(client.post.mock.calls[0]);
    expect(screen.getAllByText("Got the interview!")).toHaveLength(1);
  });

  it("shows arrivals and deletions, and keeps the conversation when a poll fails", async () => {
    const get = vi.fn().mockResolvedValueOnce(page([message("b", 1), message("a", 0)]));
    render(<HuddleChat {...scope} client={{ get } as never} />);
    await screen.findByText("Text b");
    get.mockResolvedValueOnce(page([message("c", 2), message("a", 0)]));
    await poll();
    expect(await screen.findByText("Text c")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText("Text b")).not.toBeInTheDocument());
    get.mockRejectedValueOnce(new Error("Offline"));
    await poll();
    expect(await screen.findByRole("status")).toHaveTextContent("Still trying");
    expect(screen.getByText("Text c")).toBeInTheDocument();
  });

  it("loads earlier messages before the oldest one on screen", async () => {
    const get = vi.fn((_path: string, query: { before?: string }) =>
      Promise.resolve(query.before ? page([message("a", 0)]) : page([message("c", 2), message("b", 1)], true)));
    render(<HuddleChat {...scope} client={{ get } as never} />);
    fireEvent.click(await screen.findByRole("button", { name: "Show earlier messages" }));
    expect(await screen.findByText("Text a")).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith(path, { limit: 50, before: "b" });
    expect(within(screen.getByRole("log")).getAllByText(/^Text /).map(node => node.textContent)).toEqual(["Text a", "Text b", "Text c"]);
    expect(screen.queryByRole("button", { name: "Show earlier messages" })).not.toBeInTheDocument();
  });

  it("offers deletion only where the server allows it and asks first", async () => {
    let items = [mine("b", 1, "Oops"), message("a", 0)];
    const client = {
      get: vi.fn(() => Promise.resolve(page(items))),
      delete: vi.fn(() => { items = items.slice(1); return Promise.resolve(); }),
    };
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValue(true);
    render(<HuddleChat {...scope} client={client as never} />);
    const button = await screen.findByRole("button", { name: "Delete your message" });
    expect(screen.queryByRole("button", { name: /Delete message by/ })).not.toBeInTheDocument();
    fireEvent.click(button);
    expect(client.delete).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() => expect(screen.queryByText("Oops")).not.toBeInTheDocument());
    expect(client.delete).toHaveBeenCalledWith(`${path}/b`);
    expect(confirm).toHaveBeenCalledTimes(2);
  });

  it("links only web addresses and shows other markup as text", async () => {
    const text = "See https://jobs.example.test/1. <b>javascript:alert(1)</b>";
    render(<HuddleChat {...scope} client={{ get: vi.fn().mockResolvedValue(page([message("a", 0, { text })])) } as never} />);
    const link = await screen.findByRole("link");
    expect(link).toHaveAttribute("href", "https://jobs.example.test/1");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link.parentElement).toHaveTextContent(text);
  });
});

it("marks the Chat tab unread until the member opens it", async () => {
  const empty = { items: [], pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 0 } };
  const client = { get: vi.fn((url: string) => Promise.resolve(
    url.endsWith("/chat-messages") ? page([message("a", 0)])
      : url.endsWith("/current") ? { today: "2026-12-28", week_start: "2026-12-28", week_end: "2027-01-03", timezone: "UTC", checkin: null }
        : empty,
  )) };
  render(<MemoryRouter initialEntries={["/huddle"]}><HuddlePage {...scope} client={client as never} /></MemoryRouter>);
  fireEvent.click(await screen.findByRole("button", { name: /Chat.*New messages/ }));
  expect(await screen.findByText("Text a")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Weekly check-ins" }));
  await poll();
  expect(screen.getByRole("button", { name: "Chat" })).toBeInTheDocument();
});

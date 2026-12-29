/** Exercise fixed review audiences, the post feed, comments, retention and safe retries. */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RequestHelpDialog, HelpRequests } from "./HelpRequests";
import { NextActionsHome } from "./NextActionsHome";
import { ReviewComments } from "./ReviewComments";
import type { HelpRequest, Page, ReviewComment } from "./types";
import { MotionGlobalConfig } from "motion/react";

// Entrances jump to their end state, so visibility checks do not race a fade.
MotionGlobalConfig.skipAnimations = true;

const scope = { workspaceId: "workspace-1", userId: "member-1", workspaceName: "Search friends" };
const pagination = { page: 1, page_size: 20, total_items: 0, total_pages: 1 };
const pageOf = <T,>(items: T[]): Page<T> => ({ items, pagination: { ...pagination, total_items: items.length } });
const members = {
  items: [
    { user: { id: "member-1", display_name: "Jonathan" } },
    { user: { id: "member-2", display_name: "Kareem" } },
    { user: { id: "member-3", display_name: "Mina" } },
  ],
  pagination: { ...pagination, total_items: 3 },
};
const review: HelpRequest = {
  id: "review-1",
  workspace_id: scope.workspaceId,
  requester_id: "requester",
  requester_name: "Jonathan",
  audience: "workspace",
  helper_id: null,
  helper_name: null,
  status: "open",
  question: "Does this summary make my experience clear?",
  resume_text: "Selected text that I deliberately shared.\nA second line.",
  feedback: null,
  context: null,
  comment_count: 2,
  created_at: "2026-12-28T12:00:00Z",
  updated_at: "2026-12-28T12:00:00Z",
  accepted_at: null,
  completed_at: null,
  closed_at: null,
  acknowledged_at: null,
  helper_access_revoked_at: null,
};
const comment = (id: string, user: string, name: string, text: string): ReviewComment => ({
  id,
  request_id: `retry-${id}`,
  review_id: review.id,
  workspace_id: scope.workspaceId,
  user_id: user,
  author_name: name,
  text,
  created_at: "2026-12-28T13:00:00Z",
  deleted_at: null,
});
const originalComments = [
  comment("comment-1", "member-1", "Kareem", "Lead with your Python work."),
  comment("comment-2", "member-2", "Mina", "The second line has a useful result."),
];
const routed = (node: React.ReactNode) => render(<MemoryRouter>{node}</MemoryRouter>);
afterEach(() => vi.restoreAllMocks());

describe("review audience preview", () => {
  it("defaults to a direct review and previews the named current workspace before publishing", async () => {
    const client = { get: vi.fn().mockResolvedValue(members), post: vi.fn().mockResolvedValue(review) };
    const close = vi.fn();
    render(<RequestHelpDialog {...scope} client={client as never} onClose={close} />);
    expect(screen.getByRole("radio", { name: /One teammate/ })).toBeChecked();
    await screen.findByRole("option", { name: "Kareem" });
    fireEvent.click(screen.getByRole("radio", { name: /Current workspace members/ }));
    expect(screen.queryByLabelText("Teammate")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("What would you like them to review?"), { target: { value: review.question } });
    const exact = "  Only this selected text\nPlease preserve these spaces.  ";
    fireEvent.change(screen.getByLabelText("Résumé text to share"), { target: { value: exact } });
    fireEvent.click(screen.getByRole("button", { name: "Preview request" }));
    expect(screen.getByRole("dialog", { name: "Preview résumé review" })).toBeVisible();
    expect(screen.getByText("Shared with Search friends · 3 current members, including you")).toBeVisible();
    expect(screen.getByText("You, Kareem, Mina")).toBeVisible();
    expect(screen.getByText(/Only this selected text\s+Please preserve these spaces/)).toBeVisible();
    expect(client.post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Publish workspace review" }));
    await waitFor(() => expect(close).toHaveBeenCalledOnce());
    expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests", {
      request_id: expect.any(String), audience: "workspace", question: review.question, resume_text: exact,
    });
    expect(client.get.mock.calls.every(([path]) => path.endsWith("/members"))).toBe(true);
  });

  it("blocks a workspace post when no other members can review it", async () => {
    const client = { get: vi.fn().mockResolvedValue({ ...members, items: [members.items[0]] }), post: vi.fn() };
    render(<RequestHelpDialog {...scope} client={client as never} onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole("radio", { name: /Current workspace members/ }));
    fireEvent.change(screen.getByLabelText("What would you like them to review?"), { target: { value: review.question } });
    fireEvent.change(screen.getByLabelText("Résumé text to share"), { target: { value: review.resume_text } });
    await waitFor(() => expect(screen.getByText("Invite a teammate from Workspace to request feedback.")).toBeVisible());
    expect(screen.getByRole("button", { name: "Preview request" })).toBeDisabled();
    expect(client.post).not.toHaveBeenCalled();
  });
});

describe("review feed and discussion", () => {
  it("loads comments only when selected, shows multiple authors and adds a group comment", async () => {
    let comments = [...originalComments];
    const client = {
      get: vi.fn((path: string) => Promise.resolve(path.endsWith("/comments") ? pageOf(comments) : pageOf([{ ...review, comment_count: comments.length }]))),
      post: vi.fn((_path: string, input: { text: string; request_id: string }) => {
        const added = { ...comment("comment-3", "member-1", "Kareem", input.text), request_id: input.request_id };
        comments = [added, ...comments];
        return Promise.resolve(added);
      }),
    };
    routed(<HelpRequests {...scope} client={client as never} />);
    await waitFor(() => expect(screen.getByRole("button", { name: new RegExp(review.question.replace("?", "\\?")) })).toBeVisible());
    expect(client.get.mock.calls.some(([path]) => path.endsWith("/comments"))).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: /Does this summary/ }));
    const discussion = await screen.findByRole("region", { name: "Review discussion" });
    await waitFor(() => expect(within(discussion).getByText("Lead with your Python work.")).toBeVisible());
    await waitFor(() => expect(within(discussion).getByText("Mina")).toBeVisible());
    expect(within(discussion).getByRole("button", { name: "Delete comment by Kareem" })).toBeVisible();
    expect(within(discussion).queryByRole("button", { name: "Delete comment by Mina" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Close review" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Accept review" })).not.toBeInTheDocument();
    fireEvent.change(within(discussion).getByLabelText("Add a comment"), { target: { value: "I would shorten the opening." } });
    fireEvent.click(within(discussion).getByRole("button", { name: "Post comment" }));
    await waitFor(() => expect(screen.getByText("I would shorten the opening.")).toBeVisible());
    fireEvent.click(screen.getByRole("button", { name: "All reviews" }));
    await waitFor(() => expect(screen.getByRole("button", { name: /3\s*comments/ })).toBeVisible());
    expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/review-1/comments", {
      request_id: expect.any(String), text: "I would shorten the opening.",
    });
  });

  it("lets the requester delete another member's comment, close read-only, then delete the retained review", async () => {
    let current = { ...review };
    let exists = true;
    let comments = [...originalComments];
    const client = {
      get: vi.fn((path: string) => Promise.resolve(path.endsWith("/comments") ? pageOf(comments) : pageOf(exists ? [current] : []))),
      post: vi.fn(() => { current = { ...current, status: "closed", closed_at: "2026-12-28T15:00:00Z", comment_count: comments.length }; return Promise.resolve(current); }),
      delete: vi.fn((path: string) => {
        if (path.includes("/comments/")) comments = comments.filter(item => !path.endsWith(item.id));
        else exists = false;
        return Promise.resolve();
      }),
    };
    vi.spyOn(window, "confirm").mockReturnValue(true);
    routed(<HelpRequests {...scope} userId="requester" client={client as never} />);
    fireEvent.click(await screen.findByRole("button", { name: /Does this summary/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Delete comment by Mina" }));
    await waitFor(() => expect(screen.queryByText("The second line has a useful result.")).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Close review" }));
    await waitFor(() => expect(screen.getByText(/This review is read-only/)).toBeVisible());
    expect(screen.getByText("Lead with your Python work.")).toBeVisible();
    expect(screen.getByText(/Selected text that I deliberately shared\.\s+A second line\./, { selector: "pre" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Post comment" })).not.toBeInTheDocument();
    expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/review-1/close");
    fireEvent.click(screen.getByRole("button", { name: "Delete review" }));
    await waitFor(() => expect(screen.getByText(/No reviews to show/)).toBeVisible());
    expect(screen.queryByText(/Selected text that I deliberately shared\.\s+A second line\./)).not.toBeInTheDocument();
    expect(client.delete).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/review-1");
  });

  it("filters the server feed by explicit audience without changing older direct reviews", async () => {
    const direct: HelpRequest = { ...review, id: "direct-review", audience: "teammate", status: "pending", helper_id: "member-1", helper_name: "Kareem", question: "A private direct question" };
    const client = { get: vi.fn((_path: string, query: { audience?: string }) => Promise.resolve(pageOf(query.audience === "workspace" ? [review] : [review, direct]))) };
    routed(<HelpRequests {...scope} client={client as never} />);
    await waitFor(() => expect(screen.getByText("A private direct question")).toBeVisible());
    fireEvent.click(screen.getByRole("button", { name: "Workspace" }));
    await waitFor(() => expect(screen.queryByText("A private direct question")).not.toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(review.question)).toBeVisible());
    expect(client.get).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests", { view: "all", page: 1, page_size: 20, audience: "workspace" });
  });

  it("ignores old discussion responses after a different post is selected", async () => {
    let finish!: (result: unknown) => void;
    const second = { ...review, id: "review-2", question: "A second discussion", comment_count: 1 };
    const client = { get: vi.fn((path: string) => {
      if (path.includes("review-1/comments")) return new Promise(resolve => { finish = resolve; });
      if (path.includes("review-2/comments")) return Promise.resolve(pageOf([comment("new", "member-2", "Mina", "Only the selected discussion")]));
      return Promise.resolve(pageOf([review, second]));
    }) };
    routed(<HelpRequests {...scope} client={client as never} />);
    fireEvent.click(await screen.findByRole("button", { name: /Does this summary/ }));
    fireEvent.click(await screen.findByRole("button", { name: "All reviews" }));
    fireEvent.click(await screen.findByRole("button", { name: /A second discussion/ }));
    await waitFor(() => expect(screen.getByText("Only the selected discussion")).toBeVisible());
    await act(async () => finish(pageOf([comment("old", "member-2", "Mina", "Late text from another post")])));
    expect(screen.queryByText("Late text from another post")).not.toBeInTheDocument();
  });
});

describe("comment submission boundaries", () => {
  it("reuses an ambiguous failed request ID but renews it after confirmed success, even for identical text", async () => {
    const comments: ReviewComment[] = [];
    const client = {
      get: vi.fn().mockImplementation(() => Promise.resolve(pageOf(comments))),
      post: vi.fn().mockRejectedValueOnce(new Error("Connection interrupted")).mockImplementation((_path: string, input: { request_id: string; text: string }) => {
        const added = { ...comment(`new-${comments.length}`, "member-1", "Kareem", input.text), request_id: input.request_id };
        comments.push(added);
        return Promise.resolve(added);
      }),
    };
    render(<ReviewComments {...scope} client={client as never} request={review} onChanged={vi.fn()} onConflict={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Add a comment"), { target: { value: "Thanks!" } });
    fireEvent.click(screen.getByRole("button", { name: "Post comment" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Connection interrupted");
    fireEvent.click(screen.getByRole("button", { name: "Post comment" }));
    await waitFor(() => expect(screen.getByLabelText("Add a comment")).toHaveValue(""));
    fireEvent.change(screen.getByLabelText("Add a comment"), { target: { value: "Thanks!" } });
    fireEvent.click(screen.getByRole("button", { name: "Post comment" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledTimes(3));
    expect(client.post.mock.calls[0][1].request_id).toBe(client.post.mock.calls[1][1].request_id);
    expect(client.post.mock.calls[1][1].request_id).not.toBe(client.post.mock.calls[2][1].request_id);
  });

  it("paginates comments and names anonymized authors explicitly", async () => {
    const latest = comment("latest", "deleted-user", "", "An anonymized comment");
    const older = comment("older", "member-2", "Mina", "An earlier comment");
    const client = { get: vi.fn((_path: string, query: { page: number }) => Promise.resolve({ items: query.page === 1 ? [latest] : [older], pagination: { page: query.page, page_size: 20, total_items: 21, total_pages: 2 } })) };
    render(<ReviewComments {...scope} client={client as never} request={review} onChanged={vi.fn()} onConflict={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("Deleted account")).toBeVisible());
    fireEvent.click(screen.getByRole("button", { name: "Older" }));
    await waitFor(() => expect(screen.getByText("An earlier comment")).toBeVisible());
    expect(client.get).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/review-1/comments", { page: 2, page_size: 20 });
    expect(screen.queryByText("An anonymized comment")).not.toBeInTheDocument();
  });
});

it("shows open workspace reviews on home without treating them as unread or assigning a helper", async () => {
  const client = { get: vi.fn((path: string) => Promise.resolve(
    path.includes("help-requests") ? pageOf([review, { ...review, id: "closed", status: "closed" }])
      : path.includes("weekly-checkins") ? { today: "2026-12-28", week_start: "2026-12-28", week_end: "2027-01-03", timezone: "UTC", checkin: null }
        : pageOf([]),
  )) };
  routed(<NextActionsHome {...scope} client={client as never} />);
  expect(await screen.findByRole("link", { name: /Join a workspace review/ })).toHaveAttribute("href", "/huddle?tab=help&help=review-1");
  expect(screen.getAllByRole("link", { name: /workspace review/ })).toHaveLength(1);
  expect(screen.queryByText(/null|unread/)).not.toBeInTheDocument();
});

it("opens the review that is waiting for the viewer beside the list on wide screens", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  const direct: HelpRequest = { ...review, id: "direct", audience: "teammate", status: "pending", helper_id: "member-1", helper_name: "Kareem", question: "A direct question" };
  const client = { get: vi.fn((path: string) => Promise.resolve(pageOf(path.endsWith("/comments") ? [] : [review, direct]))) };
  routed(<HelpRequests {...scope} client={client as never} />);
  await waitFor(() => expect(screen.getByRole("article", { name: "A direct question" })).toBeVisible());
  expect(within(screen.getByRole("region", { name: "Waiting for you" })).getAllByRole("button")).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: /Does this summary/ }));
  await waitFor(() => expect(screen.getByRole("article", { name: review.question })).toBeVisible());
  expect(screen.queryByRole("button", { name: "All reviews" })).not.toBeInTheDocument();
  vi.unstubAllGlobals();
});

it("keeps shared postings on home when many workspace reviews are open", async () => {
  const reviews = Array.from({ length: 8 }, (_, index) => ({ ...review, id: `review-${index}` }));
  const share = { posting: { id: "share-1", company_name: "Example", job_title: "Developer" }, recommendations: [], viewer_decision: "unresolved", viewer_applied: false, application_id: null };
  const client = { get: vi.fn((path: string) => Promise.resolve(
    path.includes("help-requests") ? pageOf(reviews)
      : path.includes("posting-shares") ? pageOf([share])
        : path.includes("weekly-checkins") ? { today: "2026-12-28", week_start: "2026-12-28", week_end: "2027-01-03", timezone: "UTC", checkin: null }
          : pageOf([]),
  )) };
  routed(<NextActionsHome {...scope} client={client as never} />);
  await waitFor(() => expect(screen.getByRole("link", { name: /Review a shared posting/ })).toBeVisible());
  expect(screen.getAllByRole("link", { name: /Join a workspace review/ })).toHaveLength(5);
  expect(screen.getByText(/3 more in/)).toBeVisible();
});

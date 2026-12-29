/** Exercise explicit previews, lifecycle actions, private commitments and stale requests. */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createApiClient } from "../../api/client";
import { SharePostingDialog } from "./SharePostingDialog";
import { RequestHelpDialog, HelpRequests } from "./HelpRequests";
import { SharedPostings } from "./SharedPostings";
import { WeeklyCheckins } from "./WeeklyCheckins";
import { NextActionsHome } from "./NextActionsHome";
import { PersonalActions } from "./PersonalActions";
import { checkinsApi, sharesApi } from "./api";
import type { HelpRequest, Page, PersonalAction, SharedPosting, WeeklyCheckin } from "./types";
import { MotionGlobalConfig } from "motion/react";

// Entrances jump to their end state, so visibility checks do not race a fade.
MotionGlobalConfig.skipAnimations = true;

const scope = { workspaceId: "workspace-1", userId: "me", workspaceName: "Search friends" };
const paging = { page: 1, page_size: 20, total_items: 1, total_pages: 1 };
const page = <T,>(items: T[]): Page<T> => ({ items, pagination: { ...paging, total_items: items.length } });
const members = { items: [{ user: { id: "me", display_name: "Me" } }, { user: { id: "teammate", display_name: "Kareem" } }], pagination: paging };
const posting = { company_name: "Example", job_title: "Developer", job_posting_url: "https://jobs.example.test/123", location: "Remote", work_arrangement: "remote" as const, employment_type: "full_time" as const };
const shared: SharedPosting = { posting: { ...posting, id: "share-1", workspace_id: scope.workspaceId, created_at: "2026-12-28T00:00:00Z" }, recommendations: [{ id: "recommendation-1", sender: { id: "teammate", display_name: "Kareem", avatar_url: null }, reason: "This uses your Python experience", created_at: "2026-12-28T00:00:00Z", revoked_at: null, recipient_count: 1 }], viewer_decision: "unresolved", viewer_applied: false, application_id: null };
const request: HelpRequest = { id: "help-1", workspace_id: scope.workspaceId, requester_id: "me", helper_id: "teammate", requester_name: "Jonathan", helper_name: "Kareem", audience: "teammate", status: "pending", question: "Is this summary clear?", resume_text: "Text shared deliberately", feedback: null, context: null, comment_count: 0, created_at: "2026-12-28T00:00:00Z", updated_at: "2026-12-28T00:00:00Z", accepted_at: null, completed_at: null, closed_at: null, acknowledged_at: null, helper_access_revoked_at: null };
const week = { today: "2027-01-01", week_start: "2026-12-28", week_end: "2027-01-03", timezone: "UTC", checkin: null };
const checkin: WeeklyCheckin = { id: "week-1", workspace_id: scope.workspaceId, user_id: "me", author_name: "Jonathan", week_start: week.week_start, progress: "Made progress", blocker: "Need practice", next_commitment: "Practice one interview", application_count_snapshot: 3, weekly_goal_snapshot: 5, published_at: "2027-01-01T00:00:00Z", updated_at: "2027-01-01T00:00:00Z" };
const action: PersonalAction = { id: "action-1", workspace_id: scope.workspaceId, user_id: "me", text: "Follow up with recruiter", type: null, due_date: null, context: null, completed_at: null, created_at: "2026-12-28T00:00:00Z", updated_at: "2026-12-28T00:00:00Z" };
afterEach(() => vi.restoreAllMocks());
const routed = (node: React.ReactNode) => render(<MemoryRouter>{node}</MemoryRouter>);

describe("explicit sharing and review", () => {
  it("previews a chosen audience and sends only the posting source and reason, with a stable retry ID", async () => {
    const client = { get: vi.fn().mockResolvedValue(members), post: vi.fn().mockRejectedValueOnce(new Error("Temporarily unavailable")).mockResolvedValue(shared) };
    const close = vi.fn();
    render(<SharePostingDialog {...scope} client={client as never} source={{ application_id: "application-1" }} initialPosting={{ ...posting, job_description: "Public description" }} onClose={close} />);
    fireEvent.change(await screen.findByLabelText("Share with"), { target: { value: "teammate" } });
    fireEvent.change(screen.getByLabelText("Why is this useful for them?"), { target: { value: "Looks like a fit" } });
    fireEvent.click(screen.getByRole("button", { name: "Preview sharing" }));
    expect(screen.getByText("Kareem")).toBeVisible(); expect(client.post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Share posting" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Temporarily unavailable");
    fireEvent.click(screen.getByRole("button", { name: "Share posting" }));
    await waitFor(() => expect(close).toHaveBeenCalledOnce());
    const input = client.post.mock.calls[0][1];
    expect(input).toEqual({ application_id: "application-1", reason: "Looks like a fit", audience: "members", recipient_ids: ["teammate"], request_id: expect.any(String) });
    expect(client.post.mock.calls[1][1]).toEqual(input);
    expect(client.get.mock.calls.every(([path]) => !path.includes("resume"))).toBe(true);
  });
  it("ignores extraction for an edited link and permits a reviewed pasted posting without an application", async () => {
    let finish!: (value: unknown) => void;
    const client = { get: vi.fn().mockResolvedValue(members), post: vi.fn((path: string) => path.endsWith("autofill") ? new Promise(resolve => { finish = resolve; }) : Promise.resolve(shared)) };
    render(<SharePostingDialog {...scope} client={client as never} onClose={vi.fn()} />);
    expect(screen.getByLabelText("Posting description")).toHaveAttribute("maxlength", "20000");
    fireEvent.change(screen.getByLabelText("Posting link"), { target: { value: posting.job_posting_url } });
    fireEvent.click(screen.getByRole("button", { name: "Read posting details" }));
    fireEvent.change(screen.getByLabelText("Posting link"), { target: { value: "https://jobs.example.test/456" } });
    fireEvent.change(screen.getByLabelText("Company"), { target: { value: "New company" } });
    await act(async () => finish({ fields: { company_name: "Old company" }, warnings: [] }));
    expect(screen.getByLabelText("Company")).toHaveValue("New company");
    fireEvent.change(screen.getByLabelText("Role"), { target: { value: "New role" } });
    fireEvent.change(screen.getByLabelText("Share with"), { target: { value: "teammate" } });
    fireEvent.change(screen.getByLabelText("Why is this useful for them?"), { target: { value: "Useful role" } });
    fireEvent.click(screen.getByRole("button", { name: "Preview sharing" }));
    fireEvent.click(screen.getByRole("button", { name: "Share posting" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledWith(expect.stringContaining("posting-shares"), expect.objectContaining({ posting: expect.objectContaining({ company_name: "New company", job_posting_url: "https://jobs.example.test/456" }) })));
    expect(client.post.mock.calls.some(([path]) => path.endsWith("/applications"))).toBe(false);
  });
  it("shares only the exact text the requester previewed with their chosen teammate", async () => {
    const client = { get: vi.fn().mockResolvedValue(members), post: vi.fn().mockResolvedValue(request) };
    render(<RequestHelpDialog {...scope} client={client as never} onClose={vi.fn()} />);
    fireEvent.change(await screen.findByLabelText("Teammate"), { target: { value: "teammate" } });
    fireEvent.change(screen.getByLabelText("What would you like them to review?"), { target: { value: request.question } });
    const exactText = "  My chosen text\nSecond line  ";
    fireEvent.change(screen.getByLabelText("Résumé text to share"), { target: { value: exactText } });
    fireEvent.click(screen.getByRole("button", { name: "Preview request" }));
    expect(client.post).not.toHaveBeenCalled();
    expect(screen.getByText(/My chosen text\s+Second line/)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Send review request" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledWith(expect.stringContaining("help-requests"), { request_id: expect.any(String), audience: "teammate", helper_id: "teammate", question: request.question, resume_text: exactText }));
  });
});

describe("shared posting decisions", () => {
  it("saves privately and creates an application only after explicit submission confirmation", async () => {
    let item = structuredClone(shared);
    const client = { get: vi.fn().mockImplementation(() => Promise.resolve(page([item]))), patch: vi.fn().mockImplementation((_path: string, body: { decision: SharedPosting["viewer_decision"] }) => { item = { ...item, viewer_decision: body.decision }; return Promise.resolve(item); }), post: vi.fn().mockImplementation(() => { item = { ...item, viewer_applied: true, application_id: "application-1" }; return Promise.resolve({ id: "application-1" }); }) };
    routed(<SharedPostings {...scope} client={client as never} view="received" />);
    await waitFor(() => expect(screen.getByText("Posting availability is not verified. Check the original posting.")).toBeVisible());
    fireEvent.click(await screen.findByRole("button", { name: "Save for later" }));
    await waitFor(() => expect(screen.getByText("Saved privately")).toBeVisible()); expect(client.post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "I applied" }));
    expect(client.post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, I submitted it" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/posting-shares/share-1/apply"));
    expect(await screen.findByRole("link", { name: "View my application" })).toHaveAttribute("href", "/applications/application-1");
  });
  it("keeps sent revocation separate and shows no recipient save/pass controls", async () => {
    const item = { ...shared, recommendations: [{ ...shared.recommendations[0], sender: { id: "me", display_name: "Jonathan", avatar_url: null } }] };
    const client = { get: vi.fn().mockResolvedValue(page([item])), delete: vi.fn().mockResolvedValue(undefined) };
    routed(<SharedPostings {...scope} client={client as never} view="sent" />);
    fireEvent.click(await screen.findByRole("button", { name: "Revoke my share" }));
    await waitFor(() => expect(client.delete).toHaveBeenCalledWith("/workspaces/workspace-1/posting-shares/recommendations/recommendation-1"));
    expect(screen.queryByRole("button", { name: "I applied" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Not for me" })).not.toBeInTheDocument();
  });
  it("warns when a source is known closed and disables application logging while retaining context actions", async () => {
    const item = { ...shared, posting: { ...shared.posting, deadline: { availability: "closed", application_deadline: null, deadline_may_change: false } } };
    const client = { get: vi.fn().mockResolvedValue(page([item])), post: vi.fn() };
    routed(<SharedPostings {...scope} client={client as never} view="received" />);
    await waitFor(() => expect(screen.getByText("Posting closed.")).toBeVisible());
    expect(screen.getByRole("button", { name: "I applied" })).toBeDisabled();
    expect(screen.getByRole("link", { name: "Open original posting" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Ask for résumé feedback" })).toBeEnabled();
    expect(client.post).not.toHaveBeenCalled();
  });
  it("keeps a passed deadline distinct from closure and allows explicit confirmation with its warning", async () => {
    const item = { ...shared, posting: { ...shared.posting, deadline: { availability: "deadline_passed", application_deadline: "2026-01-01", deadline_may_change: false } } };
    const client = { get: vi.fn().mockResolvedValue(page([item])), post: vi.fn().mockResolvedValue({ id: "application-1" }) };
    routed(<SharedPostings {...scope} client={client as never} view="received" />);
    fireEvent.click(await screen.findByRole("button", { name: "I applied" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByText("Deadline passed.")).toBeVisible();
    expect(dialog.getByRole("button", { name: "Yes, I submitted it" })).toBeEnabled();
    expect(screen.queryByText("Posting closed.")).not.toBeInTheDocument();
    fireEvent.click(dialog.getByRole("button", { name: "Yes, I submitted it" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/posting-shares/share-1/apply"));
  });
  it("ignores a late response after switching workspaces", async () => {
    let finish!: (value: unknown) => void;
    const client = { get: vi.fn((path: string) => path.includes("workspace-1") ? new Promise(resolve => { finish = resolve; }) : Promise.resolve(page([{ ...shared, posting: { ...shared.posting, company_name: "New huddle company" } }]))) };
    const view = routed(<SharedPostings {...scope} client={client as never} view="received" />);
    view.rerender(<MemoryRouter><SharedPostings {...scope} workspaceId="workspace-2" client={client as never} view="received" /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/New huddle company/)).toBeVisible());
    await act(async () => finish(page([shared])));
    expect(screen.getByText(/New huddle company/)).toBeVisible(); expect(screen.queryByText("Example · Remote")).not.toBeInTheDocument();
  });
});

describe("help, weekly check-ins, and personal commitments", () => {
  it("lets the chosen helper accept, then send feedback that completes the review", async () => {
    let item = { ...request };
    const client = { get: vi.fn().mockImplementation((path: string) => Promise.resolve(page(path.endsWith("/comments") ? [] : [item]))), post: vi.fn().mockImplementation((path: string, body?: { feedback: string }) => { item = { ...item, status: path.endsWith("accept") ? "accepted" : "completed", feedback: body?.feedback ?? null }; return Promise.resolve(item); }) };
    routed(<HelpRequests {...scope} userId="teammate" client={client as never} />);
    fireEvent.click(await screen.findByRole("button", { name: /Is this summary clear/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Accept review" }));
    fireEvent.change(await screen.findByLabelText("Your feedback"), { target: { value: "Lead with your results" } });
    fireEvent.click(screen.getByRole("button", { name: "Send feedback and complete review" }));
    await waitFor(() => expect(screen.getByText("Lead with your results", { selector: "p" })).toBeVisible());
    expect(screen.getByText(request.resume_text, { selector: "pre" })).toBeInTheDocument();
    expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/help-1/feedback", { feedback: "Lead with your results" });
    expect(screen.queryByRole("button", { name: "Delete review" })).not.toBeInTheDocument();
  });
  it("retains completed text and feedback until requester deletion and supports acknowledgement", async () => {
    const item = { ...request, status: "completed", feedback: "Specific feedback" };
    const client = { get: vi.fn((path: string) => Promise.resolve(page(path.endsWith("/comments") ? [] : [item]))), post: vi.fn().mockResolvedValue(item), delete: vi.fn().mockResolvedValue(undefined) };
    vi.spyOn(window, "confirm").mockReturnValue(true);
    routed(<HelpRequests {...scope} client={client as never} />);
    fireEvent.click(await screen.findByRole("button", { name: /Is this summary clear/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Acknowledge feedback" }));
    await waitFor(() => expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/help-1/acknowledge"));
    await waitFor(() => expect(screen.getByText("Specific feedback")).toBeVisible());
    fireEvent.click(screen.getByRole("button", { name: "Delete review" }));
    await waitFor(() => expect(client.delete).toHaveBeenCalledWith("/workspaces/workspace-1/help-requests/help-1"));
  });
  it("previews check-in publication and displays the server's current week", async () => {
    let published = false;
    const client = { get: vi.fn((path: string) => Promise.resolve(path.endsWith("current") ? { ...week, checkin: published ? checkin : null } : page(published ? [checkin] : []))), put: vi.fn().mockImplementation(() => { published = true; return Promise.resolve(checkin); }) };
    routed(<WeeklyCheckins {...scope} client={client as never} />);
    fireEvent.click(await screen.findByRole("button", { name: "Write this week’s check-in" }));
    fireEvent.change(screen.getByLabelText("Progress this week"), { target: { value: checkin.progress } });
    fireEvent.change(screen.getByLabelText("Your next commitment"), { target: { value: checkin.next_commitment } });
    fireEvent.click(screen.getByRole("button", { name: "Preview check-in" }));
    expect(client.put).not.toHaveBeenCalled();
    expect(within(screen.getByRole("dialog")).getByText("Search friends")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Publish to huddle" }));
    await waitFor(() => expect(client.put).toHaveBeenCalledWith("/workspaces/workspace-1/weekly-checkins/current", { progress: checkin.progress, blocker: null, next_commitment: checkin.next_commitment }));
    await waitFor(() => expect(screen.getByText((_, node) => node?.tagName === "SPAN" && node.textContent === "3/5")).toBeVisible());
    expect(screen.getByText(/Today is Fri, Jan 1 \(UTC\)/)).toBeVisible();
  });
  it("creates, edits and completes a private action without inventing a due date", async () => {
    let item: PersonalAction | null = null;
    const client = { get: vi.fn().mockImplementation(() => Promise.resolve(page(item ? [item] : []))), post: vi.fn().mockImplementation((_path: string, body: { text: string; due_date: string | null }) => { item = { ...action, ...body }; return Promise.resolve(item); }), patch: vi.fn().mockImplementation((_path: string, body: { text?: string; completed?: boolean }) => { item = { ...item!, ...body, completed_at: body.completed ? "2027-01-01T00:00:00Z" : null }; return Promise.resolve(item); }) };
    render(<PersonalActions client={client as never} workspaceId={scope.workspaceId} today={week.today} />);
    fireEvent.click(screen.getByRole("button", { name: "Add action" }));
    fireEvent.change(screen.getByLabelText("Next action"), { target: { value: action.text } });
    fireEvent.click(screen.getByRole("button", { name: "Save action" }));
    await waitFor(() => expect(screen.getByText("No due date")).toBeVisible());
    expect(client.post).toHaveBeenCalledWith("/workspaces/workspace-1/personal-actions", { text: action.text, due_date: null, request_id: expect.any(String) });
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Next action"), { target: { value: "New next step" } });
    fireEvent.click(screen.getByRole("button", { name: "Save action" }));
    await waitFor(() => expect(screen.getByText("New next step", { selector: "p" })).toBeVisible());
    fireEvent.click(screen.getByRole("button", { name: "Complete" }));
    await waitFor(() => expect(client.patch).toHaveBeenCalledWith("/workspaces/workspace-1/personal-actions/action-1", { completed: true }));
  });
  it("derives home cards from pending sources and dates from the server", async () => {
    const client = { get: vi.fn((path: string) => Promise.resolve(path.includes("posting-shares") ? page([{ ...shared, posting: { ...shared.posting, deadline: { availability: "closed", application_deadline: null, deadline_may_change: false } } }, { ...shared, posting: { ...shared.posting, id: "passed" }, viewer_decision: "passed" }]) : path.includes("help-requests") ? page([{ ...request, status: "completed", feedback: "Ready" }, { ...request, id: "declined", status: "declined" }]) : path.includes("personal-actions") ? page([action, { ...action, id: "overdue", text: "Real dated action", due_date: "2026-12-31" }]) : week)) };
    routed(<NextActionsHome {...scope} client={client as never} />);
    expect(await screen.findByRole("link", { name: /Read your teammate’s feedback/ })).toHaveAttribute("href", "/huddle?tab=help&help=help-1");
    expect(screen.getAllByRole("link", { name: /Review a shared posting/ })).toHaveLength(1);
    expect(screen.getByText("Posting closed")).toBeVisible();
    await waitFor(() => expect(screen.getByText("No due date")).toBeVisible());
    expect(screen.getByText("Overdue · 2026-12-31")).toBeVisible();
  });
});

it("uses the real HTTP adapter for weekly PUT and scoped private decisions", async () => {
  const fetcher = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify(checkin), { status: 200, headers: { "content-type": "application/json" } })));
  const client = createApiClient({ baseUrl: "/api", fetcher });
  await checkinsApi.publish(client, scope.workspaceId, { progress: "Progress", blocker: null, next_commitment: "Next" });
  expect(fetcher.mock.calls[0][0]).toContain("/api/v1/workspaces/workspace-1/weekly-checkins/current");
  expect(fetcher.mock.calls[0][1]).toMatchObject({ method: "PUT", credentials: "include", body: JSON.stringify({ progress: "Progress", blocker: null, next_commitment: "Next" }) });
  await sharesApi.decide(client, scope.workspaceId, "share-1", "passed");
  expect(fetcher.mock.calls[1][1]).toMatchObject({ method: "PATCH", body: JSON.stringify({ decision: "passed" }) });
  await sharesApi.list(client, scope.workspaceId, "received", 1, true);
  expect(fetcher.mock.calls[2][0]).toContain("needs_attention=true");
});

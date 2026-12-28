/**
 * Check the application list, the wide-screen posting preview, filters (including the
 * All / Not applied / Passed view switch), drawer interactions, author/moderator action
 * controls, and "I applied too" / "Not for me" / "Bring back" on teammates' postings you
 * haven't recorded, using supplied application data and callbacks. jsdom has no matchMedia, so tests run in the narrow (no preview) layout unless
 * they opt into a wide screen.
 */

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ApplicationFilters, JobApplication } from "../types";
import { CompanyWall } from "./CompanyWall";

const jonathan = { id: "jonathan-id", display_name: "Jonathan Wallace", avatar_url: null };
const kareem = { id: "kareem-id", display_name: "Kareem Ali", avatar_url: null };

/**
 * Create a complete wall record with configurable ownership so presentation and
 * permission feedback can be tested independently.
 */
function application(id: string, company: string, owner = jonathan): JobApplication {
  return {
    id,
    workspace_id: "workspace",
    company_name: company,
    job_title: "Product Analyst",
    job_posting_url: "https://example.com/job",
    location: "Remote",
    work_arrangement: "remote",
    employment_type: "full_time",
    application_date: "2026-11-09",
    status: "applied",
    salary_min: "90000",
    salary_max: "110000",
    salary_currency: "USD",
    salary_period: "yearly",
    job_description: "Analyse the product funnel.",
    notes: "Recruiter screen booked.",
    created_at: "2026-11-09T12:00:00Z",
    updated_at: "2026-11-10T12:00:00Z",
    owner,
  };
}

const filters: ApplicationFilters = {
  view: "all",
  search: "",
  ownerId: "",
  status: "",
  workArrangement: "",
  employmentType: "",
  sortBy: "application_date",
  sortOrder: "desc",
  page: 1,
  pageSize: 10,
};

/**
 * Render the real wall with default data/actions and allow focused prop overrides for
 * loading, filters, and permissions.
 */
function renderWall(
  overrides: Partial<Parameters<typeof CompanyWall>[0]> = {},
) {
  const props: Parameters<typeof CompanyWall>[0] = {
    applications: [
      application("app-1", "Lakefront Health"),
      application("app-2", "Harbor & Pine", kareem),
    ],
    pagination: { page: 1, page_size: 10, total_items: 2, total_pages: 1 },
    loading: false,
    error: null,
    filters,
    facets: {
      statusCounts: { applied: 2, rejected: 0, withdrawn: 0, closed: 0 },
      owners: [jonathan, kareem],
      total: 2,
    },
    userId: jonathan.id,
    canModerate: false,
    onFiltersChange: vi.fn(),
    onClearFilters: vi.fn(),
    onDelete: vi.fn(() => Promise.resolve(true)),
    ...overrides,
  };
  render(
    <MemoryRouter>
      <CompanyWall {...props} />
    </MemoryRouter>,
  );
  return props;
}

/** Report every media query as matching, as on a screen wide enough for the preview. */
function stubWideScreen() {
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: (query: string) => ({
      matches: true,
      media: query,
      onchange: null,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    }),
  });
}

afterEach(() => {
  Reflect.deleteProperty(window, "matchMedia");
});

describe("CompanyWall", () => {
  it("shows a row per application", () => {
    renderWall();

    expect(screen.getByRole("heading", { name: /Applications/ })).toBeInTheDocument();
    // Rows fade in, so assert presence rather than visibility.
    expect(
      screen.getByRole("button", { name: /^Lakefront Health, Product Analyst/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /^Harbor & Pine, Product Analyst/ }),
    ).toBeInTheDocument();
    // Narrow screens have no preview; rows open the drawer instead.
    expect(screen.queryByRole("region", { name: /preview$/ })).toBeNull();
  });

  it("previews the first posting on a wide screen and follows the selection", async () => {
    stubWideScreen();
    renderWall();

    const first = screen.getByRole("region", { name: "Lakefront Health preview" });
    expect(first).toHaveTextContent("Analyse the product funnel.");
    expect(first).toHaveTextContent("Recruiter screen booked.");
    expect(first).toHaveTextContent("$90K–$110K/yr");
    expect(within(first).getByRole("link", { name: /Job posting/ })).toHaveAttribute(
      "href",
      "https://example.com/job",
    );
    expect(within(first).getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/applications/app-1/edit",
    );

    fireEvent.click(screen.getByRole("button", { name: /^Harbor & Pine/ }));

    // Previewing never opens the drawer.
    const second = await screen.findByRole("region", { name: "Harbor & Pine preview" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: /^Harbor & Pine/ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    // Only the author is offered Edit.
    expect(within(second).queryByRole("link", { name: "Edit" })).toBeNull();
  });

  it("leads the preview with what the posting asks for, capped until expanded", async () => {
    stubWideScreen();
    renderWall({
      applications: [
        {
          ...application("app-1", "Quora"),
          posting_highlights: {
            skills: [
              { name: "React", requirement: "preferred" },
              { name: "Python", requirement: "required" },
            ],
            qualifications: [
              { text: "A 2025 or 2026 graduate", requirement: "required", category: "education" },
              { text: "Foundational understanding of algorithms", requirement: "required", category: "skill" },
              { text: "Experience with Python", requirement: "required", category: "skill" },
              { text: "Availability during coordination hours", requirement: "required", category: "other" },
              { text: "Previous internship experience", requirement: "preferred", category: "experience" },
            ],
            responsibilities: ["Develop full stack applications with Python and React"],
          },
        },
      ],
    });

    const preview = screen.getByRole("region", { name: "Quora preview" });
    const skills = within(preview).getByRole("region", { name: "Skills asked for" });
    // Required skills lead, and each chip says how strongly it is asked for.
    expect(within(skills).getAllByRole("listitem").map((chip) => chip.textContent)).toEqual([
      "Python, required",
      "React, nice to have",
    ]);

    const mustHave = within(preview).getByRole("region", { name: "Must have 4" });
    expect(within(mustHave).getAllByRole("listitem")).toHaveLength(3);
    fireEvent.click(within(mustHave).getByRole("button", { name: "1 more" }));
    expect(within(mustHave).getAllByRole("listitem")).toHaveLength(4);
    expect(within(mustHave).getByRole("button", { name: "Show less" })).toHaveAttribute("aria-expanded", "true");
    expect(within(preview).getByRole("region", { name: "Helps you stand out 1" })).toBeInTheDocument();
    expect(within(preview).getByRole("region", { name: "Day to day 1" })).toBeInTheDocument();

    // The saved posting text is folded away until asked for.
    expect(within(preview).queryByText("Analyse the product funnel.")).toBeNull();
    fireEvent.click(within(preview).getByRole("button", { name: "Read the full posting" }));
    expect(await within(preview).findByText("Analyse the product funnel.")).toBeInTheDocument();

    fireEvent.click(within(preview).getByRole("button", { name: "Open details" }));
    const dialog = await screen.findByRole("dialog", { name: "Quora" });
    expect(within(dialog).getByRole("heading", { name: "What they’re looking for" })).toBeInTheDocument();
    // The drawer shows every item, uncapped.
    expect(
      within(within(dialog).getByRole("region", { name: "Must have 4" })).getAllByRole("listitem"),
    ).toHaveLength(4);
  });

  it("shows the first ten skills in the preview, required ones first", () => {
    stubWideScreen();
    const skills = Array.from({ length: 13 }, (_, n) => ({
      name: `Tool ${n + 1}`,
      requirement: n === 12 ? ("required" as const) : ("preferred" as const),
    }));
    renderWall({
      applications: [
        {
          ...application("app-1", "Fiserv"),
          posting_highlights: { skills, qualifications: [], responsibilities: [] },
        },
      ],
    });

    const chips = within(screen.getByRole("region", { name: "Skills asked for" }));
    const names = () =>
      chips.queryAllByRole("listitem").map((chip) => chip.textContent).filter((text) => text?.startsWith("Tool"));
    expect(names()).toHaveLength(10);
    expect(names()[0]).toBe("Tool 13, required");
    fireEvent.click(chips.getByRole("button", { name: "+3 more" }));
    expect(names()).toHaveLength(13);
    expect(chips.getByRole("button", { name: "Show fewer" })).toHaveAttribute("aria-expanded", "true");
  });

  it("moves the preview with the arrow keys", async () => {
    stubWideScreen();
    renderWall();

    const firstRow = screen.getByRole("button", { name: /^Lakefront Health/ });
    firstRow.focus();
    fireEvent.keyDown(firstRow, { key: "ArrowDown" });

    expect(screen.getByRole("button", { name: /^Harbor & Pine/ })).toHaveFocus();
    expect(await screen.findByRole("region", { name: "Harbor & Pine preview" })).toBeInTheDocument();
  });

  it("opens details from the preview and returns focus to it", async () => {
    stubWideScreen();
    renderWall();

    const openDetails = screen.getByRole("button", { name: "Open details" });
    fireEvent.click(openDetails);

    await screen.findByRole("dialog", { name: "Lakefront Health" });
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("button", { name: "Open details" })).toHaveFocus();
  });

  it("opens an application's details and closes them again", async () => {
    renderWall();

    fireEvent.click(screen.getByRole("button", { name: /^Lakefront Health/ }));

    const dialog = await screen.findByRole("dialog", { name: "Lakefront Health" });
    expect(dialog).toHaveTextContent("Recruiter screen booked.");
    expect(dialog).toHaveTextContent("$90K–$110K/yr");
    expect(screen.getByRole("link", { name: "Open full record" })).toHaveAttribute(
      "href",
      "/applications/app-1",
    );

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("button", { name: /^Lakefront Health/ })).toHaveFocus();
  });

  it("shows a posting's deadline on the row, in the preview and in the drawer", async () => {
    stubWideScreen();
    const deadline = {
      application_deadline: "2026-11-01",
      deadline_may_change: false,
      availability: "deadline_passed" as const,
    };
    renderWall({
      applications: [
        { ...application("app-2", "Harbor & Pine", kareem), viewer_applied: false, deadline },
        { ...application("app-1", "Lakefront Health"), deadline: { ...deadline, application_deadline: null, availability: "open" } },
      ],
    });

    expect(screen.getByRole("button", { name: /^Harbor & Pine.*Deadline passed/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Lakefront Health/ })).not.toHaveAccessibleName(/deadline|closed/i);
    const preview = screen.getByRole("region", { name: "Harbor & Pine preview" });
    expect(within(preview).getByText(/The deadline was Nov 1, 2026/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open details" }));
    const drawer = await screen.findByRole("dialog", { name: "Harbor & Pine" });
    expect(within(drawer).getByText(/The deadline was Nov 1, 2026/)).toBeInTheDocument();
  });

  it("marks teammates' postings I haven't applied to and offers I applied too", async () => {
    stubWideScreen();
    const onPostingAction = vi.fn(() => Promise.resolve(true));
    renderWall({
      applications: [
        { ...application("app-2", "Harbor & Pine", kareem), viewer_applied: false, viewer_passed: false },
        { ...application("app-5", "Passed Co", kareem), viewer_applied: false, viewer_passed: true },
        { ...application("app-3", "Northwind", kareem), viewer_applied: true, viewer_passed: false },
        {
          ...application("app-4", "Closed Co", kareem),
          viewer_applied: false,
          viewer_passed: false,
          status: "closed",
        },
        { ...application("app-1", "Lakefront Health"), viewer_applied: true },
      ],
      onPostingAction,
    });

    expect(screen.getByRole("button", { name: /^Harbor & Pine.*You haven't applied/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Passed Co.*You passed on it/ })).toBeInTheDocument();
    for (const name of [/^Northwind/, /^Closed Co/, /^Lakefront Health/]) {
      expect(screen.getByRole("button", { name })).not.toHaveAccessibleName(/You haven't applied|You passed/);
    }

    // The preview shows the first row, Harbor & Pine.
    fireEvent.click(screen.getByRole("button", { name: "I applied too" }));
    await waitFor(() =>
      expect(onPostingAction).toHaveBeenCalledWith(expect.objectContaining({ id: "app-2" }), "apply"),
    );
    fireEvent.click(screen.getByRole("button", { name: /Not for me/ }));
    await waitFor(() =>
      expect(onPostingAction).toHaveBeenCalledWith(expect.objectContaining({ id: "app-2" }), "pass"),
    );

    // Also offered in the drawer, but not for a closed posting or one I already have.
    fireEvent.click(screen.getByRole("button", { name: "Open details" }));
    const drawer = await screen.findByRole("dialog", { name: "Harbor & Pine" });
    expect(within(drawer).getByRole("button", { name: /I applied too/ })).toBeInTheDocument();
    fireEvent.click(within(drawer).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    // A passed posting offers Bring back instead of Not for me.
    fireEvent.click(screen.getByRole("button", { name: /^Passed Co/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Bring back/ }));
    await waitFor(() =>
      expect(onPostingAction).toHaveBeenCalledWith(expect.objectContaining({ id: "app-5" }), "bring_back"),
    );

    // The preview cross-fades to the new selection.
    fireEvent.click(screen.getByRole("button", { name: /^Closed Co/ }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "I applied too" })).toBeNull());
  });

  it("switches views with counts and shows a caught-up state", () => {
    const props = renderWall({
      applications: [],
      filters: { ...filters, view: "not_applied" },
      viewCounts: { not_applied: 0, passed: 3 },
    });

    const views = screen.getByRole("group", { name: "Show" });
    expect(within(views).getByRole("button", { name: /Not applied/ })).toHaveAttribute("aria-pressed", "true");
    expect(within(views).getByRole("button", { name: /Passed/ })).toHaveTextContent("3");
    expect(screen.getByText("You're caught up")).toBeInTheDocument();

    fireEvent.click(within(views).getByRole("button", { name: /Passed/ }));
    expect(props.onFiltersChange).toHaveBeenCalledWith({ view: "passed" });
    fireEvent.click(screen.getByRole("button", { name: "Show all applications" }));
    expect(props.onFiltersChange).toHaveBeenCalledWith({ view: "all" });
  });

  it("offers edit to the author and delete to the author or a moderator", async () => {
    renderWall();

    fireEvent.click(screen.getByRole("button", { name: /^Harbor & Pine/ }));
    await screen.findByRole("dialog", { name: "Harbor & Pine" });
    expect(screen.queryByRole("link", { name: "Edit" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: /^Lakefront Health/ }));
    await screen.findByRole("dialog", { name: "Lakefront Health" });
    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/applications/app-1/edit",
    );
    expect(screen.getByRole("button", { name: "Delete" })).toBeVisible();
  });

  it("lets a moderator delete someone else's application", async () => {
    const props = renderWall({ canModerate: true });

    fireEvent.click(screen.getByRole("button", { name: /^Harbor & Pine/ }));
    await screen.findByRole("dialog", { name: "Harbor & Pine" });
    expect(screen.queryByRole("link", { name: "Edit" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    expect(props.onDelete).toHaveBeenCalledWith(
      expect.objectContaining({ id: "app-2", company_name: "Harbor & Pine" }),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("filters by status from the pills", () => {
    const props = renderWall();

    fireEvent.click(screen.getByRole("button", { name: /^Rejected/ }));

    expect(props.onFiltersChange).toHaveBeenCalledWith({ status: "rejected" });
  });

  it("offers to clear filters when nothing matches", () => {
    const props = renderWall({
      applications: [],
      pagination: { page: 1, page_size: 10, total_items: 0, total_pages: 0 },
      filters: { ...filters, status: "closed" },
    });

    expect(screen.getByText("No applications match these filters")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(props.onClearFilters).toHaveBeenCalled();
  });

  it("shows placeholders before the first page loads", () => {
    renderWall({ applications: null, pagination: null, loading: true });

    expect(screen.getByLabelText("Loading applications")).toBeInTheDocument();
  });

  it("shows the side panel beside the details, with the member's edit rights", async () => {
    const renderSidePanel = vi.fn((application: JobApplication) => (
      <p>Tailor for {application.company_name}</p>
    ));
    renderWall({ renderSidePanel });

    fireEvent.click(screen.getByRole("button", { name: /^Harbor & Pine/ }));

    const dialog = await screen.findByRole("dialog", { name: "Harbor & Pine" });
    expect(within(dialog).getByText("Tailor for Harbor & Pine")).toBeInTheDocument();
    expect(renderSidePanel).toHaveBeenLastCalledWith(
      expect.objectContaining({ id: "app-2" }),
      false,
    );
  });
});

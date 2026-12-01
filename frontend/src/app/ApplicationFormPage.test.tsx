/**
 * Check application dates, reviewable autofill results, salary-band selection, and
 * protection of manual edits. Delayed responses must not replace fields for a newer
 * URL or overwrite newer user input.
 */

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/client";
import { applicationsApi, type ApiClient } from "../features/applications/api";
import type {
  JobApplication,
  JobPostingAutofillFields,
  JobPostingAutofillResponse,
  JobPostingDetails,
} from "../features/applications/types";
import { ApplicationFormPage } from "./App";

const context = {
  client: {} as ApiClient,
  session: {
    user: {
      id: "user-1",
      display_name: "Jonathan",
      avatar_url: null,
    },
    workspace: {
      id: "workspace-1",
      name: "ApplyHuddle",
      role: "owner" as const,
    },
  },
  workspaces: [
    {
      id: "workspace-1",
      name: "ApplyHuddle",
      role: "owner" as const,
    },
  ],
  switchWorkspace: vi.fn(),
  refreshWorkspaces: vi.fn().mockResolvedValue([]),
  logout: vi.fn().mockResolvedValue(undefined),
  changePassword: vi.fn().mockResolvedValue(undefined),
};

/**
 * Supply the route/params expected by the real form while injecting a test context; no
 * production authentication bootstrap runs in this harness.
 */
function createForm(formContext = context) {
  return (
    <MemoryRouter initialEntries={["/applications/new"]}>
      <Routes>
        <Route
          path="/applications/new"
          element={
            <ApplicationFormPage
              context={formContext}
              mode="create"
            />
          }
        />
      </Routes>
    </MemoryRouter>
  );
}

/**
 * Mount the create route with either the standard test workspace or a caller-provided
 * context for identity/workspace changes.
 */
function renderCreateForm(formContext = context) {
  return render(createForm(formContext));
}

/**
 * Build a minimal valid autofill envelope so individual tests can focus on supplied
 * fields and warnings.
 */
function result(
  fields: JobPostingAutofillFields,
  warnings: string[] = [],
): JobPostingAutofillResponse {
  return { fields, warnings, source: "json_ld", field_sources: {} };
}

/**
 * Drive the visible posting-URL input instead of changing internal state directly.
 */
function fillUrl(value = "https://jobs.example.test/backend") {
  fireEvent.change(screen.getByLabelText(/job-posting url/i), { target: { value } });
}

/**
 * Provide distinct location/compensation evidence for review tests; keep these bands
 * separate to detect accidental merging.
 */
function llmDetails(): JobPostingDetails {
  return {
    extraction_method: "llm",
    locations: ["New York, NY", "San Francisco, CA", "Seattle, WA"],
    remote_eligibility: [],
    compensation_ranges: [{label: "San Francisco and New York", salary_min: "252000", salary_max: "315000", salary_currency: "USD", salary_period: null, compensation_type: "base", locations: ["San Francisco", "New York"], evidence: ["$252,000 - $315,000 USD"]}],
    qualifications: [{text: "Experience with Kubernetes", requirement: "preferred", category: "skill", evidence: ["Ideally you'd have experience with Kubernetes"]}],
    responsibilities: ["Lead architecture decisions"], review_items: [],
  };
}

/**
 * Trigger the visible action and wait for the in-flight state to finish before asserting
 * applied suggestions.
 */
async function autofill() {
  fireEvent.click(screen.getByRole("button", { name: /^autofill$/i }));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /^autofill$/i })).toBeEnabled(),
  );
}

describe("application form autofill", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it.each([
    [
      "duplicate_application",
      "You have already recorded an application for this posting.",
      /already recorded/i,
    ],
    [
      "deleted_application_exists",
      "You have a deleted application for this posting. Restore it instead.",
      /Profile → Recently deleted/i,
    ],
  ])("shows the save validation for %s without changing manual entries", async (code, message, expected) => {
    const request = vi.spyOn(applicationsApi, "autofill")
      .mockRejectedValueOnce(new ApiError(409, code, message))
      .mockResolvedValueOnce(result({ company_name: "New company" }));
    renderCreateForm();
    fillUrl();
    fireEvent.change(screen.getByLabelText(/job title/i), { target: { value: "My title" } });
    await autofill();
    expect(screen.getByRole("alert")).toHaveTextContent(expected);
    expect(screen.getByLabelText(/job-posting url/i)).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("My title");
    expect(screen.queryByText(/Autofill updated/i)).not.toBeInTheDocument();

    fillUrl("https://jobs.example.test/another-posting");
    await autofill();
    expect(request).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByLabelText(/company name/i)).toHaveValue("New company");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("My title");
  });
  it("keeps LLM salary amounts without inventing a period and displays locations and preferred qualifications", async () => {
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({
      ...result({company_name: "Scale AI", job_title: "Engineer", location: "New York, NY; San Francisco, CA; Seattle, WA", salary_min: "252000", salary_max: "315000", salary_currency: "USD"}, ["Confirm a salary period before saving."]),
      posting_details: llmDetails(),
    });
    renderCreateForm();
    fillUrl();
    await autofill();
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(252000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(315000);
    expect(screen.getByRole("combobox", {name: "Period: Not specified"})).toBeVisible();
    expect(screen.getByLabelText(/^location/i)).toHaveValue("New York, NY; San Francisco, CA; Seattle, WA");
    expect(screen.getByRole("heading", {name: /^Helps you stand out/})).toBeVisible();
    expect(screen.getByText("Experience with Kubernetes")).toBeVisible();
    expect(screen.getByText("Applies to: San Francisco; New York")).toBeVisible();
    fillUrl("https://example.test/other");
    expect(screen.queryByRole("region", {name: "Posting details"})).not.toBeInTheDocument();
    expect(screen.queryByRole("group", {name: "Posted compensation ranges"})).not.toBeInTheDocument();
  });

  it("saves the reviewed highlights without their evidence, minus anything removed", async () => {
    const details = llmDetails();
    details.skills = [
      {name: "Python", requirement: "required", evidence: ["Experience with Python"]},
      {name: "Kubernetes", requirement: "preferred", evidence: ["Ideally you'd have experience with Kubernetes"]},
    ];
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({
      ...result({company_name: "Scale AI", job_title: "Engineer", location: "New York, NY"}),
      posting_details: details,
    });
    const create = vi.spyOn(applicationsApi, "create").mockResolvedValue({id: "app-1"} as JobApplication);
    renderCreateForm();
    fillUrl();
    await autofill();

    // Chips and rows animate in, so assert presence rather than visibility.
    const review = screen.getByRole("region", {name: "Posting details"});
    expect(within(review).getByRole("heading", {name: /^Skills asked for/})).toBeInTheDocument();
    expect(within(review).getByText("Python")).toBeInTheDocument();
    expect(within(review).getByRole("heading", {name: /^Day to day/})).toBeInTheDocument();
    fireEvent.click(within(review).getByRole("button", {name: "Remove Kubernetes"}));
    fireEvent.click(within(review).getByRole("button", {name: "Remove “Lead architecture decisions”"}));
    fireEvent.click(screen.getByRole("button", {name: "Save application"}));

    await waitFor(() => expect(create).toHaveBeenCalled());
    expect(create.mock.calls[0][2].posting_highlights).toEqual({
      skills: [{name: "Python", requirement: "required"}],
      qualifications: [{text: "Experience with Kubernetes", requirement: "preferred", category: "skill"}],
      responsibilities: [],
    });
  });

  it("saves no highlights when the posting had none", async () => {
    const details = llmDetails();
    details.qualifications = [];
    details.responsibilities = [];
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({
      ...result({company_name: "Scale AI", job_title: "Engineer", location: "New York, NY"}),
      posting_details: details,
    });
    const create = vi.spyOn(applicationsApi, "create").mockResolvedValue({id: "app-1"} as JobApplication);
    renderCreateForm();
    fillUrl();
    await autofill();
    expect(screen.getByText("No skills or qualifications will be saved with this application.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Save application"}));
    await waitFor(() => expect(create).toHaveBeenCalled());
    expect(create.mock.calls[0][2].posting_highlights).toBeNull();
  });

  it("uses a selected LLM regional range and preserves a manually edited salary on repeat autofill", async () => {
    const details = llmDetails();
    details.compensation_ranges = [
      {...details.compensation_ranges[0], label: "CA, WA, NY, NJ, CT", salary_min: "130000", salary_max: "180000", salary_period: "yearly"},
      {...details.compensation_ranges[0], label: "All other US states", salary_min: "115000", salary_max: "165000", salary_period: "yearly"},
    ];
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({...result({company_name:"Affirm"}), posting_details: details});
    renderCreateForm();
    fillUrl();
    await autofill();
    fireEvent.click(screen.getAllByRole("button", {name: "Use this salary range"})[1]);
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(115000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(165000);
    expect(screen.getByRole("combobox", {name: "Period: Yearly"})).toBeVisible();
    fireEvent.change(screen.getByLabelText(/^minimum/i), {target:{value:"120000"}});
    await autofill();
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(120000);
  });

  it("clears the default USD when the LLM finds salary amounts with an unknown currency", async () => {
    const details = llmDetails();
    details.compensation_ranges[0].salary_currency = null;
    vi.spyOn(applicationsApi,"autofill").mockResolvedValue({...result({salary_min:"252000",salary_max:"315000"}),posting_details:details});
    renderCreateForm();
    fillUrl();
    await autofill();
    expect(screen.getByLabelText(/^currency/i)).toHaveValue("");
  });

  it("renders one-sided salary ranges when null fields are omitted by the API", async () => {
    const details = llmDetails();
    delete details.compensation_ranges[0].salary_min;
    delete details.compensation_ranges[0].salary_period;
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({...result({salary_max:"315000",salary_currency:"USD"}),posting_details:details});
    renderCreateForm();
    fillUrl();
    await autofill();
    expect(screen.getByText(/USD Up to 315,000 \/ Period not stated/)).toBeVisible();
    expect(screen.queryByText(/NaN/)).not.toBeInTheDocument();
  });

  it("defaults to the current local calendar date rather than tomorrow in UTC", () => {
    vi.stubEnv("TZ", "America/Chicago");
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T01:30:00Z"));
    renderCreateForm();
    expect(screen.getByLabelText(/application date/i)).toHaveValue("2026-11-28");
  });

  it("calculates a fresh default date when a new form is opened", () => {
    vi.stubEnv("TZ", "America/Chicago");
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T01:30:00Z"));
    const view = renderCreateForm();
    expect(screen.getByLabelText(/application date/i)).toHaveValue("2026-11-28");
    view.unmount();
    vi.setSystemTime(new Date("2026-11-29T07:30:00Z"));
    renderCreateForm();
    expect(screen.getByLabelText(/application date/i)).toHaveValue("2026-11-29");
  });

  it("offers both regional salary ranges and fills the selected band without changing a manual date", async () => {
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({
      ...result({ company_name: "Affirm", job_title: "Software Engineer" }),
      salary_options: [
        { label: "USA base pay range (CA, WA, NY, NJ, CT) per year", salary_min: "130000", salary_max: "180000", salary_currency: "USD", salary_period: "yearly" },
        { label: "USA base pay range (all other U.S. states) per year", salary_min: "115000", salary_max: "165000", salary_currency: "USD", salary_period: "yearly" },
      ],
    });
    renderCreateForm();
    fillUrl();
    fireEvent.change(screen.getByLabelText(/application date/i), {
      target: { value: "2026-11-15" },
    });
    await autofill();
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(null);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(null);
    expect(screen.getByRole("group", { name: "Posted salary ranges" })).toBeVisible();
    const otherStates = screen.getByRole("button", { name: /all other U.S. states/i });
    fireEvent.click(otherStates);
    expect(otherStates).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(115000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(165000);
    expect(screen.getByLabelText(/^currency/i)).toHaveValue("USD");
    expect(screen.getByRole("combobox", { name: "Period: Yearly" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /CA, WA, NY, NJ, CT/i }));
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(130000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(180000);
    expect(screen.getByLabelText(/application date/i)).toHaveValue("2026-11-15");
    fillUrl("https://jobs.example.test/other");
    expect(screen.queryByRole("group", { name: "Posted salary ranges" })).not.toBeInTheDocument();
  });

  it("refreshes an untouched default date at autofill after local midnight", async () => {
    vi.stubEnv("TZ", "America/Chicago");
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T01:30:00Z"));
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue(result({ job_title: "Engineer" }));
    renderCreateForm();
    fillUrl();
    vi.setSystemTime(new Date("2026-11-29T07:30:00Z"));
    await autofill();
    expect(screen.getByLabelText(/application date/i)).toHaveValue("2026-11-29");
  });

  it("places the job posting URL first and fills empty fields without overwriting typed values", async () => {
    vi.spyOn(applicationsApi, "autofill").mockResolvedValue({
      source: "json_ld",
      fields: {
        company_name: "Autofilled Co",
        job_title: "Backend Engineer",
        location: "Remote",
        job_description: "Build APIs with Python and PostgreSQL.",
      },
      warnings: [],
      field_sources: {},
    });

    renderCreateForm();

    const url = screen.getByLabelText(/job-posting url/i);
    const company = screen.getByLabelText(/company name/i);
    const title = screen.getByLabelText(/job title/i);
    const location = screen.getByLabelText(/location/i);
    const description = screen.getByLabelText(/job description/i);

    expect(url.compareDocumentPosition(company)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );

    fireEvent.change(url, {
      target: { value: "https://jobs.example.test/backend" },
    });
    fireEvent.change(company, { target: { value: "Manual Company" } });
    fireEvent.click(screen.getByRole("button", { name: /autofill/i }));

    await waitFor(() => {
      expect(title).toHaveValue("Backend Engineer");
    });

    expect(company).toHaveValue("Manual Company");
    expect(location).toHaveValue("Remote");
    expect(description).toHaveValue("Build APIs with Python and PostgreSQL.");
    expect(screen.getByText(/Autofill updated 3 fields/i)).toBeVisible();
  });

  it("shows a field error and skips the API when the URL is invalid", () => {
    const autofill = vi.spyOn(applicationsApi, "autofill");

    renderCreateForm();

    fireEvent.change(screen.getByLabelText(/job-posting url/i), {
      target: { value: "not a url" },
    });
    fireEvent.click(screen.getByRole("button", { name: /autofill/i }));

    expect(autofill).not.toHaveBeenCalled();
    expect(screen.getByText("Enter a valid job posting URL.")).toBeVisible();
  });

  it("refreshes prior suggestions while preserving edits and deliberate clearing", async () => {
    vi.spyOn(applicationsApi, "autofill")
      .mockResolvedValueOnce(result({ company_name: "Acme", job_title: "Engineer", location: "Austin", job_description: "Old description" }))
      .mockResolvedValueOnce(result({ company_name: "New Acme", job_title: "Senior Engineer", location: "London", job_description: "New description" }));
    renderCreateForm();
    fillUrl();
    await autofill();
    fireEvent.change(screen.getByLabelText(/company name/i), { target: { value: "My company" } });
    fireEvent.change(screen.getByLabelText(/location/i), { target: { value: "" } });
    await autofill();
    expect(screen.getByLabelText(/company name/i)).toHaveValue("My company");
    expect(screen.getByLabelText(/location/i)).toHaveValue("");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("Senior Engineer");
    expect(screen.getByLabelText(/job description/i)).toHaveValue("New description");
    expect(screen.getByText(/Autofill updated 2 fields/i)).toBeVisible();
  });

  it("clears untouched suggestions when the URL changes and does not refill cleared manual fields", async () => {
    vi.spyOn(applicationsApi, "autofill")
      .mockResolvedValueOnce(result({ company_name: "Acme", job_title: "Engineer", salary_min: "100000", salary_max: "120000", salary_currency: "EUR", salary_period: "yearly" }))
      .mockResolvedValueOnce(result({ company_name: "Other", job_title: "Designer" }));
    renderCreateForm();
    fillUrl();
    await autofill();
    fireEvent.change(screen.getByLabelText(/company name/i), { target: { value: "" } });
    fillUrl("https://jobs.example.test/other");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("");
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(null);
    await autofill();
    expect(screen.getByLabelText(/company name/i)).toHaveValue("");
    expect(screen.getByLabelText(/job title/i)).toHaveValue("Designer");
  });

  it("ignores a stale response and preserves edits made during the current request", async () => {
    let resolveOld!: (response: JobPostingAutofillResponse) => void;
    let resolveNew!: (response: JobPostingAutofillResponse) => void;
    vi.spyOn(applicationsApi, "autofill")
      .mockReturnValueOnce(new Promise((resolve) => { resolveOld = resolve; }))
      .mockReturnValueOnce(new Promise((resolve) => { resolveNew = resolve; }));
    renderCreateForm();
    fillUrl();
    fireEvent.click(screen.getByRole("button", { name: /^autofill$/i }));
    fillUrl("https://jobs.example.test/new");
    fireEvent.click(screen.getByRole("button", { name: /^autofill$/i }));
    await act(async () => resolveOld(result({ job_title: "Stale title" })));
    expect(screen.getByLabelText(/job title/i)).toHaveValue("");
    expect(screen.getByRole("button", { name: /^autofill$/i })).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/company name/i), { target: { value: "Typed during request" } });
    await act(async () => resolveNew(result({ job_title: "Current title", company_name: "Autofilled" })));
    expect(screen.getByLabelText(/job title/i)).toHaveValue("Current title");
    expect(screen.getByLabelText(/company name/i)).toHaveValue("Typed during request");
    expect(screen.getByText(/Autofill updated 1 field\./i)).toBeVisible();
  });

  it("ignores responses from a previous workspace", async () => {
    let resolve!: (response: JobPostingAutofillResponse) => void;
    vi.spyOn(applicationsApi, "autofill").mockReturnValue(new Promise((done) => { resolve = done; }));
    const view = renderCreateForm();
    fillUrl();
    fireEvent.click(screen.getByRole("button", { name: /^autofill$/i }));
    const other = { ...context, session: { ...context.session, workspace: { ...context.session.workspace, id: "other-workspace" } } };
    view.rerender(createForm(other));
    await act(async () => resolve(result({ job_title: "Old workspace title" })));
    expect(screen.getByLabelText(/job title/i)).toHaveValue("");
    expect(screen.queryByText(/Autofill updated/i)).not.toBeInTheDocument();
  });

  it("shows partial results, no-change notices, and empty results accurately", async () => {
    vi.spyOn(applicationsApi, "autofill")
      .mockResolvedValueOnce(result({ job_title: "Engineer" }, ["Location unavailable."]))
      .mockResolvedValueOnce(result({ job_title: "Engineer" }))
      .mockResolvedValueOnce(result({}));
    renderCreateForm();
    fillUrl();
    await autofill();
    expect(screen.getByText("Location unavailable.")).toBeVisible();
    await autofill();
    expect(screen.getByText("No fields changed. Your entries were kept.")).toBeVisible();
    await autofill();
    expect(screen.getByText(/We could not find job details/i)).toBeVisible();
    expect(screen.getByLabelText(/job title/i)).toHaveValue("");
  });

  it("preserves the form when the upstream job site blocks access", async () => {
    vi.spyOn(applicationsApi, "autofill").mockRejectedValue(new ApiError(502, "job_posting_fetch_failed", "This site blocked access to the posting. Use the direct employer URL or fill the form manually."));
    renderCreateForm();
    fillUrl();
    fireEvent.change(screen.getByLabelText(/job title/i), { target: { value: "My title" } });
    await autofill();
    expect(screen.getByRole("alert")).toHaveTextContent(/blocked access/i);
    expect(screen.getByLabelText(/job title/i)).toHaveValue("My title");
  });

  it("keeps manual classifications and compensation together on repeat autofill", async () => {
    vi.spyOn(applicationsApi, "autofill")
      .mockResolvedValueOnce(result({
        work_arrangement: "remote", salary_min: "100000", salary_max: "120000",
        salary_currency: "EUR", salary_period: "yearly",
      }))
      .mockResolvedValueOnce(result({
        work_arrangement: "hybrid", salary_min: "30", salary_max: "40",
        salary_currency: "USD", salary_period: "hourly",
      }));
    renderCreateForm();
    fillUrl();
    await autofill();
    fireEvent.keyDown(screen.getByRole("combobox", { name: /work arrangement/i }), {
      key: "ArrowDown",
    });
    fireEvent.keyDown(screen.getByRole("option", { name: "Unknown" }), { key: "Enter" });
    fireEvent.change(screen.getByLabelText(/^minimum/i), {
      target: { value: "105000" },
    });
    await autofill();
    expect(screen.getByRole("combobox", { name: "Work arrangement: Unknown" })).toBeVisible();
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(105000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(120000);
    expect(screen.getByLabelText(/^currency/i)).toHaveValue("EUR");
    expect(screen.getByRole("combobox", { name: "Period: Yearly" })).toBeVisible();
    fillUrl("https://jobs.example.test/other");
    expect(screen.getByLabelText(/^minimum/i)).toHaveValue(105000);
    expect(screen.getByLabelText(/^maximum/i)).toHaveValue(null);
  });

  it("does not show an error for a request invalidated by a URL change", async () => {
    let reject!: (error: Error) => void;
    vi.spyOn(applicationsApi, "autofill").mockReturnValue(
      new Promise((_, fail) => { reject = fail; }),
    );
    renderCreateForm();
    fillUrl();
    fireEvent.click(screen.getByRole("button", { name: /^autofill$/i }));
    fillUrl("https://jobs.example.test/new");
    await act(async () => reject(new Error("Old posting failed")));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^autofill$/i })).toBeEnabled();
  });
});

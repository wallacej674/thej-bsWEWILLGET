import { describe, expect, it } from "vitest";

import { ApiError } from "../../api/client";
import {
  activePostingFilterCount,
  addApplicationLink,
  defaultPostingFilters,
  paramsFromPostingFilters,
  postedAgo,
  postedOn,
  postingFiltersFromParams,
  postingSalary,
  readingProblem,
} from "./jobsModel";

describe("Jobs page filters in the URL", () => {
  it("round-trips every filter", () => {
    const filters = {
      search: "payments",
      level: "entry" as const,
      workArrangement: "remote" as const,
      company: "Stripe",
      hideMayBeClosed: true,
      page: 3,
      pageSize: 50,
    };
    const params = paramsFromPostingFilters(filters);

    expect(postingFiltersFromParams(params)).toEqual(filters);
  });

  it("leaves defaults out of the URL", () => {
    expect(paramsFromPostingFilters(defaultPostingFilters).toString()).toBe("");
  });

  it("ignores values the view doesn't offer", () => {
    const filters = postingFiltersFromParams(
      new URLSearchParams("level=wizard&work_arrangement=onsite&hide_may_be_closed=maybe&page=-2&page_size=7"),
    );

    expect(filters).toEqual(defaultPostingFilters);
  });

  it("counts narrowing filters but not paging", () => {
    expect(activePostingFilterCount({ ...defaultPostingFilters, page: 4, pageSize: 50 })).toBe(0);
    expect(activePostingFilterCount({ ...defaultPostingFilters, level: "internship", company: "Roblox" })).toBe(2);
    expect(activePostingFilterCount({ ...defaultPostingFilters, hideMayBeClosed: true })).toBe(1);
  });
});

describe("postings", () => {
  const now = new Date("2026-12-16T12:00:00Z");

  it("says how long ago a posting went up, falling back to when it was first seen", () => {
    expect(postedAgo({ posted_at: "2026-12-16T08:00:00Z", first_seen_at: "" }, now)).toBe("today");
    expect(postedAgo({ posted_at: "2026-12-15T08:00:00Z", first_seen_at: "" }, now)).toBe("yesterday");
    expect(postedAgo({ posted_at: "2026-12-06T12:00:00Z", first_seen_at: "" }, now)).toBe("10 days ago");
    expect(postedAgo({ posted_at: "2026-08-16T12:00:00Z", first_seen_at: "" }, now)).toBe("4 months ago");
    expect(postedAgo({ posted_at: null, first_seen_at: "2026-12-14T12:00:00Z" }, now)).toBe("2 days ago");
  });

  it("gives the date it went up, or was first seen", () => {
    expect(postedOn({ posted_at: "2026-11-09T15:00:00Z", first_seen_at: "2026-12-15T15:00:00Z" })).toBe("Nov 9, 2026");
    expect(postedOn({ posted_at: null, first_seen_at: "2026-12-15T15:00:00Z" })).toBe("Dec 15, 2026");
  });

  it("links to the add form filled in from the posting", () => {
    expect(addApplicationLink({ id: "abc-123" })).toBe("/applications/new?posting=abc-123");
  });
});

describe("What AI read in a posting", () => {
  const read = {
    highlights: null,
    salary_min: "140000.00",
    salary_max: "165000.00",
    salary_currency: "USD",
    salary_period: "yearly" as const,
  };

  it("shows a stated salary the way Applications does", () => {
    expect(postingSalary(read)).toBe("$140K–$165K/yr");
    expect(postingSalary({ ...read, salary_min: null, salary_max: null })).toBeNull();
    expect(postingSalary(null)).toBeNull();
    expect(postingSalary(undefined)).toBeNull();
  });

  it("says why a posting couldn't be read, and whether trying again helps", () => {
    const failure = (code: string, message = "") => new ApiError(503, code, message);

    expect(readingProblem(failure("job_posting_ai_unconfigured"))).toBeNull();
    expect(readingProblem(failure("job_posting_ai_busy"))).toEqual({
      message: "AI is reading other postings right now.",
      retry: true,
    });
    expect(readingProblem(failure("job_posting_ai_input_too_large"))?.retry).toBe(false);
    expect(readingProblem(new ApiError(429, "ai_quota_exceeded", "Quota reached."))).toEqual({
      message: "Quota reached.",
      retry: false,
    });
    expect(readingProblem(new Error("network"))?.retry).toBe(true);
  });
});

/**
 * Check the translation from browser filter names to API query parameters, including
 * omission of empty values.
 */

import { describe, expect, it } from "vitest";

import { buildApplicationQuery } from "./query";

describe("application list query", () => {
  it("maps visible filters to the backend contract and omits empty values", () => {
    expect(
      buildApplicationQuery({
        view: "all",
        search: "finance",
        ownerId: "owner-1",
        status: "applied",
        workArrangement: "",
        employmentType: "full_time",
        sortBy: "company_name",
        sortOrder: "asc",
        page: 2,
        pageSize: 10,
      }),
    ).toEqual({
      search: "finance",
      owner_id: "owner-1",
      status: "applied",
      employment_type: "full_time",
      sort_by: "company_name",
      sort_order: "asc",
      page: 2,
      page_size: 10,
    });
  });

  it("sends the view only when it narrows the list", () => {
    const base = {
      search: "",
      ownerId: "",
      status: "",
      workArrangement: "",
      employmentType: "",
      sortBy: "application_date",
      sortOrder: "desc",
      page: 1,
      pageSize: 10,
    } as const;
    expect(buildApplicationQuery({ ...base, view: "not_applied" })).toMatchObject({ view: "not_applied" });
    expect(buildApplicationQuery({ ...base, view: "all" })).not.toHaveProperty("view");
  });
});

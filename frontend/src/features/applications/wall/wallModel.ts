/**
 * Pure wall display and permission helpers: compact salary formatting, relative dates,
 * filter counts, and newest-tile rules. UI edit/delete checks mirror expected permissions;
 * backend authorization is authoritative.
 */

import { daysSince } from "../../dashboard/dashboardModel";
import type { ApplicationFilters, EmploymentType, JobApplication, SortField } from "../types";

export const EMPLOYMENT_LABELS: Record<EmploymentType, string> = {
  full_time: "Full-time",
  part_time: "Part-time",
  contract: "Contract",
  internship: "Internship",
  temporary: "Temporary",
  unknown: "Unknown",
};

export const SORT_OPTIONS: { value: SortField; label: string }[] = [
  { value: "application_date", label: "Date applied" },
  { value: "updated_at", label: "Last updated" },
  { value: "company_name", label: "Company" },
  { value: "job_title", label: "Job title" },
];

const PERIOD_SUFFIX = { hourly: "/hr", monthly: "/mo", yearly: "/yr" } as const;

/** Short salary range such as "$140K–$165K/yr", or null when none is saved. */
export function compactSalary(
  application: Pick<
    JobApplication,
    "salary_min" | "salary_max" | "salary_currency" | "salary_period"
  >,
): string | null {
  const values = [application.salary_min, application.salary_max].filter(
    (value): value is string => Boolean(value),
  );
  if (values.length === 0) return null;
  let format: (value: number) => string;
  try {
    const formatter = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: application.salary_currency ?? "USD",
      notation: "compact",
      // Set both bounds: older Intl versions (Node 22) otherwise keep one
      // currency decimal and print "$140.0K" instead of "$140K".
      minimumFractionDigits: 0,
      maximumFractionDigits: 1,
    });
    format = (value) => formatter.format(value);
  } catch {
    format = (value) => String(value);
  }
  // A one-figure range ("$72—$72") reads as the single figure.
  const shown = values.length === 2 && Number(values[0]) === Number(values[1]) ? [values[0]] : values;
  const range = shown.map((value) => format(Number(value))).join("–");
  return application.salary_period ? `${range}${PERIOD_SUFFIX[application.salary_period]}` : range;
}

/** "today", "yesterday" or "N days ago" for an application date. */
export function sentAgo(applicationDate: string, now: Date = new Date()): string {
  const days = daysSince(applicationDate, now);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  return `${days} days ago`;
}

const APPLIED_ON = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
});

/**
 * "Nov 9, 2026" for a date-only application date. Parsed at local noon so a UTC
 * conversion cannot show the previous day.
 */
export function appliedOn(applicationDate: string): string {
  return APPLIED_ON.format(new Date(`${applicationDate}T12:00:00`));
}

/** Only the member who logged an application can edit it. */
export function canEditApplication(application: JobApplication, userId: string): boolean {
  return application.owner.id === userId;
}

/**
 * "I applied too" fits a teammate's posting you have no record of. A closed posting is
 * gone, and an unknown flag (null) means the server didn't say, so neither qualifies.
 */
export function canApplyToo(application: JobApplication, userId: string): boolean {
  return application.owner.id !== userId && application.viewer_applied === false && application.status !== "closed";
}

/** "Not for me" fits a posting you could apply to and haven't passed on yet. */
export function canPass(application: JobApplication, userId: string): boolean {
  return canApplyToo(application, userId) && application.viewer_passed === false;
}

/** "Bring back" undoes an earlier "Not for me". */
export function canBringBack(application: JobApplication, userId: string): boolean {
  return canApplyToo(application, userId) && application.viewer_passed === true;
}

/** How a row marks a teammate's posting you have no record of, if at all. */
export type PostingMarker = "not_applied" | "passed" | null;

export function postingMarker(application: JobApplication, userId: string): PostingMarker {
  if (!canApplyToo(application, userId)) return null;
  return application.viewer_passed === true ? "passed" : "not_applied";
}

/** The author, or a workspace owner/admin moderating, can delete it. */
export function canDeleteApplication(
  application: JobApplication,
  userId: string,
  canModerate: boolean,
): boolean {
  return canModerate || application.owner.id === userId;
}

/** The newest application gets the large tile only in the default ordering. */
export function featuresNewest(
  filters: Pick<ApplicationFilters, "page" | "sortBy" | "sortOrder">,
): boolean {
  return filters.page === 1 && filters.sortBy === "application_date" && filters.sortOrder === "desc";
}

/**
 * Count only filters that narrow the result set; sorting and pagination are navigation
 * choices rather than active-filter badges.
 */
export function activeFilterCount(filters: ApplicationFilters): number {
  return [
    filters.search,
    filters.ownerId,
    filters.status,
    filters.workArrangement,
    filters.employmentType,
  ].filter(Boolean).length;
}

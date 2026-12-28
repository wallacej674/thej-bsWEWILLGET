/**
 * The Jobs page's pure helpers: filters to and from the URL, level labels and colours, when
 * a posting went up, its stated salary, what to say when AI couldn't read it, and the link
 * that starts an application from a posting.
 */

import { ApiError } from "../../api/client";
import { compactSalary } from "../applications/wall/wallModel";
import type { PostingFilters, PostingInsight, PostingLevel, PostingSummary } from "./types";

export const PAGE_SIZES = [10, 20, 50];

/**
 * Each level's label and colour. The colour plays the part status plays on Applications:
 * the row's edge, the preview's accent bar and the level badge.
 */
export const LEVEL_META: Record<PostingLevel, { label: string; color: string }> = {
  internship: { label: "Internship", color: "#ec4899" },
  new_grad: { label: "New grad", color: "#f59e0b" },
  entry: { label: "Entry level", color: "#22c55e" },
  mid: { label: "Mid level", color: "#3b82f6" },
  senior: { label: "Senior", color: "#8b5cf6" },
  unspecified: { label: "Level not stated", color: "#94a3b8" },
};

const LEVELS = Object.keys(LEVEL_META) as PostingLevel[];

export const defaultPostingFilters: PostingFilters = {
  search: "",
  level: "",
  workArrangement: "",
  company: "",
  hideMayBeClosed: false,
  page: 1,
  pageSize: 20,
};

/** Read the Jobs page's filters from the URL, ignoring values it doesn't offer. */
export function postingFiltersFromParams(params: URLSearchParams): PostingFilters {
  const level = params.get("level") as PostingLevel | null;
  const arrangement = params.get("work_arrangement");
  const page = Number(params.get("page") ?? "1");
  const pageSize = Number(params.get("page_size") ?? String(defaultPostingFilters.pageSize));
  return {
    search: params.get("search") ?? "",
    level: level && LEVELS.includes(level) ? level : "",
    workArrangement: arrangement === "remote" || arrangement === "hybrid" ? arrangement : "",
    company: params.get("company") ?? "",
    hideMayBeClosed: params.get("hide_may_be_closed") === "true",
    page: Number.isInteger(page) && page > 0 ? page : 1,
    pageSize: PAGE_SIZES.includes(pageSize) ? pageSize : defaultPostingFilters.pageSize,
  };
}

/** Write the Jobs page's filters to the URL, leaving defaults out. */
export function paramsFromPostingFilters(filters: PostingFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.level) params.set("level", filters.level);
  if (filters.workArrangement) params.set("work_arrangement", filters.workArrangement);
  if (filters.company) params.set("company", filters.company);
  if (filters.hideMayBeClosed) params.set("hide_may_be_closed", "true");
  if (filters.page !== 1) params.set("page", String(filters.page));
  if (filters.pageSize !== defaultPostingFilters.pageSize) {
    params.set("page_size", String(filters.pageSize));
  }
  return params;
}

/** How many filters narrow the list; the page and page size don't count. */
export function activePostingFilterCount(filters: PostingFilters): number {
  return [
    filters.search,
    filters.level,
    filters.workArrangement,
    filters.company,
    filters.hideMayBeClosed,
  ].filter(Boolean).length;
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** "today", "yesterday", "5 days ago" or "3 months ago" for when a posting went up. */
export function postedAgo(posting: Pick<PostingSummary, "posted_at" | "first_seen_at">, now = new Date()): string {
  const when = new Date(posting.posted_at ?? posting.first_seen_at);
  const days = Math.floor((now.getTime() - when.getTime()) / DAY_MS);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 60) return `${days} days ago`;
  return `${Math.floor(days / 30)} months ago`;
}

const POSTED_ON = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });

/** "Dec 15, 2026" for when a posting went up, or was first seen when the board doesn't say. */
export function postedOn(posting: Pick<PostingSummary, "posted_at" | "first_seen_at">): string {
  return POSTED_ON.format(new Date(posting.posted_at ?? posting.first_seen_at));
}

/** The add-application form, filled in from this posting. */
export function addApplicationLink(posting: Pick<PostingSummary, "id">): string {
  return `/applications/new?${new URLSearchParams({ posting: posting.id })}`;
}

/** The salary the posting states, short ("$140K–$165K/yr"), or null when none was read. */
export function postingSalary(insight: PostingInsight | null | undefined): string | null {
  return insight ? compactSalary(insight) : null;
}

/**
 * What to say when AI couldn't read a posting, and whether trying again could help. Null
 * when AI isn't set up here: the description is shown without a note.
 */
export function readingProblem(error: unknown): { message: string; retry: boolean } | null {
  if (!(error instanceof ApiError)) return { message: "Couldn't read this posting with AI.", retry: true };
  switch (error.code) {
    case "job_posting_ai_unconfigured":
      return null;
    case "job_posting_ai_busy":
      return { message: "AI is reading other postings right now.", retry: true };
    case "job_posting_ai_input_too_large":
      return { message: "This posting is too long to read with AI.", retry: false };
    case "ai_quota_exceeded":
      return { message: error.message, retry: false };
    default:
      return { message: "Couldn't read this posting with AI.", retry: true };
  }
}

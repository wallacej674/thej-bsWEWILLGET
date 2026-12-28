/**
 * Postings downloaded from company job boards, as the Jobs page receives them. They
 * are public job ads shared by every workspace, not applications.
 */

import type {
  EmploymentType,
  Pagination,
  PostingDeadline,
  PostingHighlights,
  ResumeTailorResult,
  SalaryPeriod,
  WorkArrangement,
} from "../applications/types";

/** The career level a posting's title states; "unspecified" when it states none. */
export type PostingLevel = "internship" | "new_grad" | "entry" | "mid" | "senior" | "unspecified";

export interface PostingSummary extends PostingDeadline {
  id: string;
  company_name: string;
  title: string;
  location: string;
  department: string | null;
  /** The posting on the company's own site, where people apply. */
  url: string;
  level: PostingLevel;
  work_arrangement: WorkArrangement;
  employment_type: EmploymentType;
  posted_at: string | null;
  first_seen_at: string;
}

/**
 * What AI read in a posting: the same highlights Applications shows, and any salary the
 * posting states. One reading is shared by every member.
 */
export interface PostingInsight {
  /** Null when the posting named nothing to highlight. */
  highlights: PostingHighlights | null;
  salary_min: string | null;
  salary_max: string | null;
  salary_currency: string | null;
  salary_period: SalaryPeriod | null;
}

export interface PostingDetail extends PostingSummary {
  /** Plain text with line breaks; never HTML. */
  description: string;
  /** Null until the posting has been read with AI, or after its description changed. */
  insight: PostingInsight | null;
}

/** Your private résumé match for a posting, as Applications shows it. */
export interface PostingMatch {
  id: string;
  posting_id: string;
  prompt_version: string;
  provider_name: string;
  model_name: string;
  result: ResumeTailorResult;
  created_at: string;
  updated_at: string;
}

export interface PostingList {
  items: PostingSummary[];
  pagination: Pagination;
  /** Every company with open postings, for the company filter. */
  companies: { name: string; open_postings: number }[];
}

/** The Jobs page's filters, kept in the URL. */
export interface PostingFilters {
  search: string;
  level: PostingLevel | "";
  workArrangement: "remote" | "hybrid" | "";
  company: string;
  /** Leave out postings tagged "May be closed": over 90 days old with no stated deadline. */
  hideMayBeClosed: boolean;
  page: number;
  pageSize: number;
}

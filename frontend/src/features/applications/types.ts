/**
 * Frontend contracts for backend JSON: users, workspace roles, applications, pagination,
 * dashboard aggregates, list views, autofill suggestions, and resume analyses. Date and decimal salary
 * fields retain the API string representation; changing these types alone does not
 * validate server responses.
 */

export type ApplicationStatus = "applied" | "rejected" | "withdrawn" | "closed";
export type WorkArrangement = "remote" | "hybrid" | "onsite" | "unknown";
export type EmploymentType =
  | "full_time"
  | "part_time"
  | "contract"
  | "internship"
  | "temporary"
  | "unknown";
export type SalaryPeriod = "hourly" | "monthly" | "yearly";
export type SortField =
  | "application_date"
  | "created_at"
  | "updated_at"
  | "company_name"
  | "job_title";

/**
 * Public identity returned by /users/me; account credentials and private fields are
 * intentionally absent.
 */
export interface CurrentUser {
  id: string;
  display_name: string;
  avatar_url: string | null;
}

/**
 * Public author profile embedded in shared application and activity responses.
 */
export interface OwnerSummary {
  id: string;
  display_name: string;
  avatar_url: string | null;
}

/**
 * Accessible workspace plus the current user role in that workspace; it is not the
 * application-author identity.
 */
export interface Workspace {
  id: string;
  name: string;
  role: "owner" | "admin" | "member";
}

/**
 * Membership row for administration. Other-member email visibility is decided by the
 * backend and may be null.
 */
export interface WorkspaceMember {
  // The API only shares other members' emails with owners and admins.
  user: CurrentUser & { email: string | null };
  role: "owner" | "admin" | "member";
  joined_at: string;
}

/**
 * Pending invitation in a workspace-owner view; creating it does not grant membership.
 */
export interface WorkspaceInvitation {
  id: string;
  email: string;
  role: "member";
  status: "pending";
  invited_at: string;
}

/**
 * Incoming invitation addressed to the signed-in account, with workspace and inviter
 * context for accepting or declining.
 */
export interface InvitationInboxItem {
  id: string;
  workspace: {
    id: string;
    name: string;
  };
  invited_by: {
    display_name: string;
  };
  invited_at: string;
}

/**
 * Whether a posting is likely to be taking applications: its stated deadline has passed,
 * it states none and is over 90 days old, or its job board stopped listing it ("closed",
 * the only certain one). The Jobs page hides closed postings, so only applications say so.
 */
export type PostingAvailability = "open" | "deadline_passed" | "may_be_closed" | "closed";

/** What a posting says about when to apply. */
export interface PostingDeadline {
  /** The last day to apply ("2027-01-15"), when the posting states one. */
  application_deadline: string | null;
  /** True when the posting says its deadline may change. */
  deadline_may_change: boolean;
  availability: PostingAvailability;
}

/**
 * Saved active application representation. Calendar dates and timestamps are ISO strings;
 * decimal salary amounts remain strings until presentation.
 */
export interface JobApplication {
  id: string;
  workspace_id: string;
  company_name: string;
  job_title: string;
  job_posting_url: string;
  location: string;
  work_arrangement: WorkArrangement;
  employment_type: EmploymentType;
  application_date: string;
  status: ApplicationStatus;
  salary_min: string | null;
  salary_max: string | null;
  salary_currency: string | null;
  salary_period: SalaryPeriod | null;
  job_description: string | null;
  /** Reviewed skills, qualifications and responsibilities; null when entered by hand. */
  posting_highlights?: PostingHighlights | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  owner: OwnerSummary;
  /** The teammate whose posting this was copied from with "I applied too"; null otherwise. */
  found_by?: OwnerSummary | null;
  /**
   * Whether you have your own record of this posting (active or deleted). Set on list
   * and detail responses; null or absent where the server didn't work it out.
   */
  viewer_applied?: boolean | null;
  /** Whether you marked this posting "Not for me". Set on list responses. */
  viewer_passed?: boolean | null;
  /** How many teammates recorded this posting; set in the "not_applied" and "passed" views. */
  applicant_count?: number | null;
  /** The posting's deadline; null or absent on deleted records. */
  deadline?: PostingDeadline | null;
}

/**
 * Which applications the list shows: everyone's records, teammates' postings you haven't
 * applied to or passed on (one row per posting), or the ones you passed on.
 */
export type ApplicationView = "all" | "not_applied" | "passed";

/** Posting counts for the view switch; they ignore the list's other filters. */
export interface ApplicationViewCounts {
  not_applied: number;
  passed: number;
}

/** How strongly a posting asks for a skill or qualification. */
export type Requirement = "required" | "preferred" | "unspecified";

export type QualificationCategory = "skill" | "experience" | "education" | "certification" | "other";

/**
 * What a posting asks for, saved with the application. Autofill proposes these lists and
 * the author can remove items before saving. On the form, items may also carry the
 * posting's wording as evidence; that is review-only and never sent.
 */
export interface PostingHighlights {
  skills: { name: string; requirement: Requirement; evidence?: string[] }[];
  qualifications: {
    text: string;
    requirement: Requirement;
    category: QualificationCategory;
    evidence?: string[];
  }[];
  responsibilities: string[];
}

/**
 * Safe upload/parser metadata and a short extracted-text preview. The browser does not
 * receive the original stored PDF through this contract.
 */
export interface ResumeProfile {
  id: string;
  original_filename: string;
  parser_status: "ready" | "warning" | "unreadable";
  parser_warnings: string[];
  extracted_text_preview: string;
  extracted_text_length: number;
  created_at: string;
  updated_at: string;
}

/**
 * Validated analysis output for one user resume and application description; suggestions
 * remain text for review and do not edit the application.
 */
export interface ResumeTailorResult {
  match_score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  suggested_summary: string;
  suggested_bullets: string[];
  interview_talking_points: string[];
  caution_notes: string[];
  ats_warnings: string[];
}

/**
 * Persisted personal analysis with provider/model and prompt-version provenance for the
 * returned result.
 */
export interface ResumeTailorAnalysis {
  id: string;
  application_id: string;
  prompt_version: string;
  provider_name: string;
  model_name: string;
  result: ResumeTailorResult;
  /** The job description you supplied because the application had none saved. */
  job_description?: string | null;
  created_at: string;
  updated_at: string;
}

/**
 * Application with separate deletion attribution. The deleting user may differ from the
 * author when workspace moderation was used.
 */
export interface DeletedApplication extends JobApplication {
  deleted_at: string;
  deleted_by: OwnerSummary;
  moderated: boolean;
}

/**
 * Server pagination metadata. Pages are one-based; total_pages may be zero for an empty
 * result.
 */
export interface Pagination {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

/**
 * Shared paginated envelope, parameterized so the deleted bin can retain deletion
 * metadata.
 */
export interface PaginatedApplications<T = JobApplication> {
  items: T[];
  pagination: Pagination;
  /** Sent with the applications list only. */
  view_counts?: ApplicationViewCounts;
}

/**
 * Editable application fields sent to create/update. Workspace and owner IDs come from
 * the URL/session, not client-supplied ownership fields.
 */
export interface ApplicationPayload {
  company_name: string;
  job_title: string;
  job_posting_url: string;
  location: string;
  work_arrangement: WorkArrangement;
  employment_type: EmploymentType;
  application_date?: string;
  status: ApplicationStatus;
  salary_min?: string | null;
  salary_max?: string | null;
  salary_currency?: string | null;
  salary_period?: SalaryPeriod | null;
  job_description?: string | null;
  posting_highlights?: PostingHighlights | null;
  notes?: string | null;
}

/**
 * PATCH contract: omitted fields remain unchanged; an explicit null clears supported
 * optional fields.
 */
export type ApplicationUpdate = Partial<ApplicationPayload>;

/**
 * Only fields that posting extraction may propose. User application date, status, and
 * personal notes are outside that suggestion surface.
 */
export type JobPostingAutofillFields = Partial<
  Pick<
    ApplicationPayload,
    | "company_name"
    | "job_title"
    | "location"
    | "work_arrangement"
    | "employment_type"
    | "salary_min"
    | "salary_max"
    | "salary_currency"
    | "salary_period"
    | "job_description"
  >
>;

/**
 * Reviewable extraction result. Warnings and provenance accompany partial fields; no
 * application is saved by receiving this response.
 */
export interface JobPostingAutofillResponse {
  fields: JobPostingAutofillFields;
  source: "greenhouse" | "lever" | "ashby" | "workday" | "linkedin" | "indeed" | "json_ld" | "html" | "none";
  warnings: string[];
  field_sources: Record<string, string>;
  salary_options?: JobPostingSalaryOption[];
  posting_details?: JobPostingDetails | null;
}

/**
 * One coherent compensation band and its location/evidence context. Missing bounds or
 * periods stay missing instead of being inferred by the UI.
 */
export interface PostingCompensationRange {
  label: string;
  salary_min?: string | null;
  salary_max?: string | null;
  salary_currency?: string | null;
  salary_period?: SalaryPeriod | null;
  compensation_type: string;
  locations: string[];
  evidence: string[];
}

/**
 * Structured LLM review facts retained for the current autofill interaction; only the
 * submitted application payload is persisted by the form.
 */
export interface JobPostingDetails {
  extraction_method: "llm";
  department?: string | null;
  locations: string[];
  remote_eligibility: string[];
  compensation_ranges: PostingCompensationRange[];
  qualifications: {
    text: string;
    requirement: Requirement;
    category: QualificationCategory;
    evidence: string[];
  }[];
  /** Short skill names verified against the posting; absent from older responses. */
  skills?: { name: string; requirement: Requirement; evidence: string[] }[];
  responsibilities: string[];
  review_items: string[];
}

/**
 * Legacy complete salary-band choice. Keep the bounds, currency, and period together when
 * applying one option.
 */
export interface JobPostingSalaryOption {
  label: string;
  salary_min: string;
  salary_max: string;
  salary_currency: string;
  salary_period: SalaryPeriod;
}

/**
 * One bounded-summary leaderboard entry with its public author profile.
 */
export interface OwnerApplicationCount {
  owner: OwnerSummary;
  count: number;
}

/**
 * Application count for a Monday-based week, keyed by the server week-start date.
 */
export interface ApplicationsOverTimePoint {
  week_start: string;
  total: number;
}

/**
 * Bounded workspace dashboard snapshot, not a complete activity log or an unpaginated
 * member list.
 */
export interface ApplicationSummary {
  total_active: number;
  current_week: number;
  recently_updated: number;
  deleted: number;
  status_counts: Record<ApplicationStatus, number>;
  work_arrangement_counts: Record<WorkArrangement, number>;
  applications_over_time: ApplicationsOverTimePoint[];
  top_applicants: OwnerApplicationCount[];
  recent_activity: {
    application_id: string;
    company_name: string;
    job_title: string;
    owner: OwnerSummary;
    action: "added" | "updated";
    occurred_at: string;
    status: ApplicationStatus;
  }[];
}

/**
 * Backend-supported member-rollup sort keys; these differ from application-list sort
 * keys.
 */
export type TeamAccountabilitySort =
  | "active"
  | "this_week"
  | "rejected"
  | "last_applied"
  | "name";

/**
 * Per-member activity rollup. A null goal means no target is configured; null
 * last_applied means no qualifying date was found.
 */
export interface TeamAccountabilityRow {
  owner: OwnerSummary;
  active: number;
  this_week: number;
  rejected: number;
  last_applied: string | null;
  weekly_goal: number | null;
}

/**
 * Paginated member rollup so large workspaces do not require loading every member into
 * the browser.
 */
export interface TeamAccountabilityResponse {
  items: TeamAccountabilityRow[];
  pagination: Pagination;
}

/**
 * Personal weekly-history point with the server assessment of whether the goal was met.
 */
export interface MyWeekPoint {
  week_start: string;
  total: number;
  met_goal: boolean;
}

/**
 * Small reference to the oldest open application, used as a follow-up prompt.
 */
export interface MyWeekOldestOpen {
  application_id: string;
  company_name: string;
  job_title: string;
  application_date: string;
}

/**
 * Personal progress computed by the server, including streaks from more history than the
 * bounded recent_weeks chart.
 */
export interface MyWeek {
  weekly_goal: number | null;
  applied_this_week: number;
  streak_weeks: number;
  day_streak: number;
  recent_weeks: MyWeekPoint[];
  oldest_open: MyWeekOldestOpen | null;
  total_active: number;
  recently_updated: number;
  total_applied_all_time: number;
  /** Teammates' postings in this workspace the member hasn't recorded or passed on. */
  to_apply_count: number;
  /** Applications teammates recorded from this member's postings with "I applied too". */
  found_applied_count: number;
}

/**
 * Member page plus the workspace member count, which may exceed the
 * visible/search-matched page.
 */
export interface WorkspaceMemberListResponse {
  items: WorkspaceMember[];
  pagination: Pagination;
  member_count: number;
}

/**
 * Server-paginated pending invitations for workspace administration.
 */
export interface WorkspaceInvitationListResponse {
  items: WorkspaceInvitation[];
  pagination: Pagination;
}

/**
 * Browser filter state. Empty strings represent no optional filter; query.ts translates
 * camelCase names to the HTTP parameter contract.
 */
export interface ApplicationFilters {
  view: ApplicationView;
  search: string;
  ownerId: string;
  status: ApplicationStatus | "";
  workArrangement: WorkArrangement | "";
  employmentType: EmploymentType | "";
  sortBy: SortField;
  sortOrder: "asc" | "desc";
  page: number;
  pageSize: number;
}

/** Explicitly shared posting snapshots, private actions, and opt-in huddle support. */
import type { EmploymentType, OwnerSummary, Pagination, PostingAvailability, PostingDeadline, PostingHighlights, SalaryPeriod, WorkArrangement } from "../applications/types";

export interface Page<T> { items: T[]; pagination: Pagination }
export interface PostingSnapshot {
  company_name: string; job_title: string; job_posting_url: string; location: string;
  work_arrangement: WorkArrangement; employment_type: EmploymentType;
  job_description?: string | null; posting_highlights?: PostingHighlights | null;
  salary_min?: string | null; salary_max?: string | null; salary_currency?: string | null; salary_period?: SalaryPeriod | null;
}
export type ShareSource = { posting_id: string } | { application_id: string } | { posting: PostingSnapshot };
export interface Recommendation { id: string; sender: OwnerSummary; reason: string; created_at: string; revoked_at: string | null; recipient_count: number }
export interface SharedPosting {
  posting: PostingSnapshot & { id: string; workspace_id: string; created_at: string; deadline?: PostingDeadline | null };
  recommendations: Recommendation[]; viewer_decision: "unresolved" | "saved" | "passed";
  viewer_applied: boolean; application_id: string | null;
}
export interface ContextSummary { company_name: string; job_title: string; job_posting_url: string; availability: PostingAvailability | null; application_deadline: string | null }
export interface SupportContext { shared_posting_id?: string | null; application_id?: string | null }
export type ReviewAudience = "teammate" | "workspace";
export interface HelpRequest extends SupportContext {
  id: string;
  workspace_id: string;
  requester_id: string;
  helper_id: string | null;
  requester_name: string;
  helper_name: string | null;
  audience: ReviewAudience;
  status: "open" | "closed" | "pending" | "accepted" | "completed" | "declined" | "cancelled";
  question: string;
  resume_text: string;
  feedback: string | null;
  context: ContextSummary | null;
  comment_count: number;
  created_at: string;
  updated_at: string;
  accepted_at: string | null;
  completed_at: string | null;
  closed_at: string | null;
  acknowledged_at: string | null;
  helper_access_revoked_at: string | null;
}
export interface ReviewComment {
  id: string;
  request_id: string;
  review_id: string;
  workspace_id: string;
  user_id: string;
  author_name: string;
  text: string;
  created_at: string;
  deleted_at: string | null;
}
export interface ChatMessage {
  id: string;
  request_id: string;
  workspace_id: string;
  user_id: string;
  author_name: string;
  text: string;
  created_at: string;
  can_delete: boolean;
}
/** Newest first, continued by asking for messages before the last one. */
export interface ChatPage { items: ChatMessage[]; has_more: boolean }
export interface PersonalAction extends SupportContext {
  id: string; workspace_id: string; user_id: string; text: string; type: string | null; due_date: string | null;
  context: ContextSummary | null; completed_at: string | null; created_at: string; updated_at: string;
}
export interface WeeklyCheckin {
  id: string; workspace_id: string; user_id: string; author_name: string; week_start: string;
  progress: string; blocker: string | null; next_commitment: string;
  application_count_snapshot: number; weekly_goal_snapshot: number | null; published_at: string; updated_at: string;
}
export interface CurrentWeek { today: string; week_start: string; week_end: string; timezone: string; checkin: WeeklyCheckin | null }

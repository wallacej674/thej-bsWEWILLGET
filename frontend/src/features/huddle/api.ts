/** Workspace-scoped adapters; private data is never inferred into sharing payloads. */
import type { ApiClient } from "../applications/api";
import type { JobApplication } from "../applications/types";
import type { ChatMessage, ChatPage, CurrentWeek, HelpRequest, Page, PersonalAction, ReviewAudience, ReviewComment, ShareSource, SharedPosting, SupportContext, WeeklyCheckin } from "./types";

const base = (workspace: string) => `/workspaces/${workspace}`;
export const sharesApi = {
  list: (client: ApiClient, workspace: string, view: "received" | "sent", page = 1, needsAttention = false) => client.get<Page<SharedPosting>>(`${base(workspace)}/posting-shares`, { view, page, page_size: 20, ...(needsAttention ? { needs_attention: "true" } : {}) }),
  get: (client: ApiClient, workspace: string, id: string) => client.get<SharedPosting>(`${base(workspace)}/posting-shares/${id}`),
  create: (client: ApiClient, workspace: string, input: ShareSource & { request_id: string; reason: string; audience: "members" | "huddle"; recipient_ids?: string[] }) => client.post<SharedPosting>(`${base(workspace)}/posting-shares`, input),
  decide: (client: ApiClient, workspace: string, id: string, decision: SharedPosting["viewer_decision"]) => client.patch<SharedPosting>(`${base(workspace)}/posting-shares/${id}/decision`, { decision }),
  apply: (client: ApiClient, workspace: string, id: string) => client.post<JobApplication>(`${base(workspace)}/posting-shares/${id}/apply`),
  revoke: (client: ApiClient, workspace: string, id: string) => client.delete(`${base(workspace)}/posting-shares/recommendations/${id}`),
};
export const helpApi = {
  list: (client: ApiClient, workspace: string, view = "all", page = 1, needsAttention = false, audience?: ReviewAudience) => client.get<Page<HelpRequest>>(`${base(workspace)}/help-requests`, { view, page, page_size: 20, ...(needsAttention ? { needs_attention: "true" } : {}), ...(audience ? { audience } : {}) }),
  get: (client: ApiClient, workspace: string, id: string) => client.get<HelpRequest>(`${base(workspace)}/help-requests/${id}`),
  create: (client: ApiClient, workspace: string, input: SupportContext & { request_id: string; audience?: ReviewAudience; helper_id?: string | null; question: string; resume_text: string }) => client.post<HelpRequest>(`${base(workspace)}/help-requests`, input),
  transition: (client: ApiClient, workspace: string, id: string, action: "accept" | "decline" | "cancel" | "acknowledge" | "close") => client.post<HelpRequest>(`${base(workspace)}/help-requests/${id}/${action}`),
  feedback: (client: ApiClient, workspace: string, id: string, feedback: string) => client.post<HelpRequest>(`${base(workspace)}/help-requests/${id}/feedback`, { feedback }),
  remove: (client: ApiClient, workspace: string, id: string) => client.delete(`${base(workspace)}/help-requests/${id}`),
  comments: (client: ApiClient, workspace: string, id: string, page = 1) =>
    client.get<Page<ReviewComment>>(`${base(workspace)}/help-requests/${id}/comments`, { page, page_size: 20 }),
  addComment: (client: ApiClient, workspace: string, id: string, input: { request_id: string; text: string }) =>
    client.post<ReviewComment>(`${base(workspace)}/help-requests/${id}/comments`, input),
  removeComment: (client: ApiClient, workspace: string, reviewId: string, commentId: string) =>
    client.delete(`${base(workspace)}/help-requests/${reviewId}/comments/${commentId}`),
};
export const chatApi = {
  list: (client: ApiClient, workspace: string, before?: string, limit = 50) =>
    client.get<ChatPage>(`${base(workspace)}/chat-messages`, { limit, ...(before ? { before } : {}) }),
  send: (client: ApiClient, workspace: string, input: { request_id: string; text: string }) =>
    client.post<ChatMessage>(`${base(workspace)}/chat-messages`, input),
  remove: (client: ApiClient, workspace: string, id: string) => client.delete(`${base(workspace)}/chat-messages/${id}`),
};
export const actionsApi = {
  list: (client: ApiClient, workspace: string, includeCompleted = false, page = 1) => client.get<Page<PersonalAction>>(`${base(workspace)}/personal-actions`, { include_completed: String(includeCompleted), page, page_size: 20 }),
  create: (client: ApiClient, workspace: string, input: SupportContext & { request_id: string; text: string; due_date?: string | null; type?: string | null }) => client.post<PersonalAction>(`${base(workspace)}/personal-actions`, input),
  update: (client: ApiClient, workspace: string, id: string, input: { text?: string; due_date?: string | null; completed?: boolean }) => client.patch<PersonalAction>(`${base(workspace)}/personal-actions/${id}`, input),
  remove: (client: ApiClient, workspace: string, id: string) => client.delete(`${base(workspace)}/personal-actions/${id}`),
};
export const checkinsApi = {
  current: (client: ApiClient, workspace: string) => client.get<CurrentWeek>(`${base(workspace)}/weekly-checkins/current`),
  list: (client: ApiClient, workspace: string, page = 1) => client.get<Page<WeeklyCheckin>>(`${base(workspace)}/weekly-checkins`, { page, page_size: 20 }),
  publish: (client: ApiClient, workspace: string, input: { progress: string; blocker: string | null; next_commitment: string }) => client.put<WeeklyCheckin>(`${base(workspace)}/weekly-checkins/current`, input),
  remove: (client: ApiClient, workspace: string, id: string) => client.delete(`${base(workspace)}/weekly-checkins/${id}`),
};

/**
 * Typed feature adapters over api/client.ts. Groups session discovery, workspace
 * administration, invitations, resume uploads, application lifecycle, dashboard
 * statistics, "I applied too" and "Not for me", autofill, and resume-tailoring endpoints. Backend services remain
 * responsible for authorization and persistence.
 */

import type { createApiClient } from "../../api/client";
import { buildApplicationQuery } from "./query";
import type {
  ApplicationFilters,
  ApplicationPayload,
  ApplicationSummary,
  ApplicationUpdate,
  CurrentUser,
  DeletedApplication,
  JobApplication,
  JobPostingAutofillResponse,
  InvitationInboxItem,
  MyWeek,
  PaginatedApplications,
  ResumeProfile,
  ResumeTailorAnalysis,
  TeamAccountabilityResponse,
  TeamAccountabilitySort,
  Workspace,
  WorkspaceInvitation,
  WorkspaceInvitationListResponse,
  WorkspaceMember,
  WorkspaceMemberListResponse,
} from "./types";

export type ApiClient = ReturnType<typeof createApiClient>;

/** Public session discovery; cookie restoration is handled by the shared client. */
export const sessionApi = {
  currentUser: (client: ApiClient) => client.get<CurrentUser>("/users/me"),
  workspaces: (client: ApiClient) =>
    client.get<{ items: Workspace[] }>("/workspaces"),
};

/** Workspace and membership administration. Roles are enforced by the server. */
export const workspaceApi = {
  create: (client: ApiClient, name: string) =>
    client.post<Workspace>("/workspaces", { name }),
  members: (
    client: ApiClient,
    workspaceId: string,
    params: { search?: string; page?: number; pageSize?: number } = {},
  ) =>
    client.get<WorkspaceMemberListResponse>(
      `/workspaces/${workspaceId}/members`,
      {
        ...(params.search ? { search: params.search } : {}),
        page: params.page ?? 1,
        page_size: params.pageSize ?? 20,
      },
    ),
  removeMember: (client: ApiClient, workspaceId: string, userId: string) =>
    client.delete(`/workspaces/${workspaceId}/members/${userId}`),
  updateMemberRole: (
    client: ApiClient,
    workspaceId: string,
    userId: string,
    role: "admin" | "member",
  ) =>
    client.patch<WorkspaceMember>(
      `/workspaces/${workspaceId}/members/${userId}/role`,
      { role },
    ),
  delete: (client: ApiClient, workspaceId: string) =>
    client.delete(`/workspaces/${workspaceId}`),
  invitations: (
    client: ApiClient,
    workspaceId: string,
    params: { search?: string; page?: number; pageSize?: number } = {},
  ) =>
    client.get<WorkspaceInvitationListResponse>(
      `/workspaces/${workspaceId}/invitations`,
      {
        ...(params.search ? { search: params.search } : {}),
        page: params.page ?? 1,
        page_size: params.pageSize ?? 100,
      },
    ),
  invite: (client: ApiClient, workspaceId: string, email: string) =>
    client.post<WorkspaceInvitation>(
      `/workspaces/${workspaceId}/invitations`,
      { email },
    ),
  revokeInvitation: (
    client: ApiClient,
    workspaceId: string,
    invitationId: string,
  ) =>
    client.delete(
      `/workspaces/${workspaceId}/invitations/${invitationId}`,
    ),
};

/** Recipient inbox actions; accepting may add a new accessible workspace. */
export const invitationApi = {
  list: (client: ApiClient) =>
    client.get<{ items: InvitationInboxItem[] }>("/invitations"),
  accept: (client: ApiClient, invitationId: string) =>
    client.post<Workspace>(`/invitations/${invitationId}/accept`),
  decline: (client: ApiClient, invitationId: string) =>
    client.post<void>(`/invitations/${invitationId}/decline`),
};

/** Private resume profile operations for the authenticated user. */
export const profileApi = {
  resume: (client: ApiClient) => client.get<ResumeProfile | null>("/profile/resume"),
  uploadResume: (client: ApiClient, file: File) => {
    // Leave the multipart Content-Type boundary to fetch/the browser.
    const formData = new FormData();
    formData.append("file", file);
    return client.post<ResumeProfile>("/profile/resume", formData);
  },
  deleteResume: (client: ApiClient) => client.delete("/profile/resume"),
};

/** Workspace-scoped records, statistics, review suggestions, and personal analysis. */
export const applicationsApi = {
  list: (client: ApiClient, workspaceId: string, filters: ApplicationFilters) =>
    client.get<PaginatedApplications>(
      `/workspaces/${workspaceId}/applications`,
      buildApplicationQuery(filters),
    ),
  summary: (client: ApiClient, workspaceId: string) =>
    client.get<ApplicationSummary>(
      `/workspaces/${workspaceId}/applications/summary`,
    ),
  myWeek: (client: ApiClient, workspaceId: string) =>
    client.get<MyWeek>(`/workspaces/${workspaceId}/applications/my-week`),
  setWeeklyGoal: (client: ApiClient, workspaceId: string, weeklyGoal: number) =>
    client.patch<MyWeek>(
      `/workspaces/${workspaceId}/applications/weekly-goal`,
      { weekly_goal: weeklyGoal },
    ),
  teamAccountability: (
    client: ApiClient,
    workspaceId: string,
    params: {
      sort?: TeamAccountabilitySort;
      order?: "asc" | "desc";
      page?: number;
      pageSize?: number;
      search?: string;
    } = {},
  ) =>
    client.get<TeamAccountabilityResponse>(
      `/workspaces/${workspaceId}/applications/team-accountability`,
      {
        sort: params.sort ?? "active",
        order: params.order ?? "desc",
        page: params.page ?? 1,
        page_size: params.pageSize ?? 10,
        ...(params.search ? { search: params.search } : {}),
      },
    ),
  get: (client: ApiClient, workspaceId: string, applicationId: string) =>
    client.get<JobApplication>(
      `/workspaces/${workspaceId}/applications/${applicationId}`,
    ),
  create: (
    client: ApiClient,
    workspaceId: string,
    payload: ApplicationPayload,
  ) =>
    client.post<JobApplication>(
      `/workspaces/${workspaceId}/applications`,
      payload,
    ),
  // Suggest values for review; this endpoint never saves a new application.
  autofill: (
    client: ApiClient,
    workspaceId: string,
    jobPostingUrl: string,
  ) =>
    client.post<JobPostingAutofillResponse>(
      `/workspaces/${workspaceId}/applications/autofill`,
      { job_posting_url: jobPostingUrl },
    ),
  update: (
    client: ApiClient,
    workspaceId: string,
    applicationId: string,
    payload: ApplicationUpdate,
  ) =>
    client.patch<JobApplication>(
      `/workspaces/${workspaceId}/applications/${applicationId}`,
      payload,
    ),
  delete: (client: ApiClient, workspaceId: string, applicationId: string) =>
    client.delete(
      `/workspaces/${workspaceId}/applications/${applicationId}`,
    ),
  deleted: (
    client: ApiClient,
    workspaceId: string,
    page: number,
    pageSize: number,
  ) =>
    client.get<PaginatedApplications<DeletedApplication>>(
      `/workspaces/${workspaceId}/applications/deleted`,
      { page, page_size: pageSize },
    ),
  restore: (client: ApiClient, workspaceId: string, applicationId: string) =>
    client.post<JobApplication>(
      `/workspaces/${workspaceId}/applications/${applicationId}/restore`,
    ),
  // delete_all delegates eligibility to the server; an ID list requests only
  // those explicit records. Neither mode relies on the current visible page.
  permanentlyDelete: (
    client: ApiClient,
    workspaceId: string,
    applicationIds: string[],
    deleteAll: boolean,
  ) =>
    client.post<{ deleted_count: number }>(
      `/workspaces/${workspaceId}/applications/deleted/permanent-delete`,
      {
        application_ids: applicationIds,
        delete_all: deleteAll,
      },
    ),
  // Records the member's own application from a teammate's posting.
  applyToo: (client: ApiClient, workspaceId: string, applicationId: string) =>
    client.post<JobApplication>(
      `/workspaces/${workspaceId}/applications/${applicationId}/apply-too`,
    ),
  passPosting: (client: ApiClient, workspaceId: string, applicationId: string) =>
    client.post<void>(
      `/workspaces/${workspaceId}/applications/${applicationId}/pass`,
    ),
  unpassPosting: (
    client: ApiClient,
    workspaceId: string,
    applicationId: string,
  ) =>
    client.delete(
      `/workspaces/${workspaceId}/applications/${applicationId}/pass`,
    ),
  resumeTailorAnalysis: (
    client: ApiClient,
    workspaceId: string,
    applicationId: string,
  ) =>
    client.get<ResumeTailorAnalysis>(
      `/workspaces/${workspaceId}/applications/${applicationId}/ai/resume-tailor`,
    ),
  /**
   * `jobDescription` is used only when the application has none saved; the server keeps
   * it with your analysis and never writes it to the application.
   */
  generateResumeTailorAnalysis: (
    client: ApiClient,
    workspaceId: string,
    applicationId: string,
    jobDescription?: string,
  ) =>
    client.post<ResumeTailorAnalysis>(
      `/workspaces/${workspaceId}/applications/${applicationId}/ai/resume-tailor`,
      jobDescription ? { job_description: jobDescription } : undefined,
    ),
};

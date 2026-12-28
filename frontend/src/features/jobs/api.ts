/**
 * Read open postings for the Jobs page, read a posting with AI, and run your résumé match
 * against one. The server requires a signed-in member; the AI routes are under your
 * workspace because the AI quota counts against it.
 */

import type { ApiClient } from "../applications/api";
import type { PostingDetail, PostingFilters, PostingInsight, PostingList, PostingMatch } from "./types";

const aiPath = (workspaceId: string, postingId: string) =>
  `/workspaces/${encodeURIComponent(workspaceId)}/postings/${encodeURIComponent(postingId)}`;

export const postingsApi = {
  list: (client: ApiClient, filters: PostingFilters) =>
    client.get<PostingList>("/postings", {
      ...(filters.search ? { search: filters.search } : {}),
      ...(filters.level ? { level: filters.level } : {}),
      ...(filters.workArrangement ? { work_arrangement: filters.workArrangement } : {}),
      ...(filters.company ? { company: filters.company } : {}),
      ...(filters.hideMayBeClosed ? { hide_may_be_closed: "true" } : {}),
      page: filters.page,
      page_size: filters.pageSize,
    }),
  get: (client: ApiClient, postingId: string) =>
    client.get<PostingDetail>(`/postings/${encodeURIComponent(postingId)}`),
  /** What the posting asks for; the server reads it with AI if no one has yet. */
  readInsight: (client: ApiClient, workspaceId: string, postingId: string) =>
    client.post<PostingInsight>(`${aiPath(workspaceId, postingId)}/insight`),
  /** Your saved match; 404 when you haven't run one. */
  match: (client: ApiClient, workspaceId: string, postingId: string) =>
    client.get<PostingMatch>(`${aiPath(workspaceId, postingId)}/ai/resume-tailor`),
  runMatch: (client: ApiClient, workspaceId: string, postingId: string) =>
    client.post<PostingMatch>(`${aiPath(workspaceId, postingId)}/ai/resume-tailor`),
};

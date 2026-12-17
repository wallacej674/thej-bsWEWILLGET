/**
 * Your résumé match for a Jobs posting, in the same shape the Applications tailor uses,
 * so the same panel shows it. A missing match (404) is the empty state. Postings always
 * carry their description, so only the résumé can be missing.
 */

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { ApiError } from "../../api/client";
import { type ApiClient, profileApi } from "../applications/api";
import type { TailorState } from "../resume/useResumeTailor";
import { postingsApi } from "./api";
import type { PostingMatch } from "./types";

const noop = () => undefined;
const noopAsync = async () => undefined;

export function usePostingMatch(client: ApiClient, workspaceId: string, postingId: string): TailorState {
  const [analysis, setAnalysis] = useState<PostingMatch | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string>();
  const [resumeUploaded, setResumeUploaded] = useState<boolean | null>(null);

  useEffect(() => {
    // Late results from the previous posting must not land on the next one.
    let cancelled = false;
    setAnalysis(null);
    setError(undefined);
    setLoading(true);
    postingsApi
      .match(client, workspaceId, postingId)
      .then((result) => {
        if (!cancelled) setAnalysis(result);
      })
      .catch((caught: unknown) => {
        if (cancelled || (caught instanceof ApiError && caught.status === 404)) return;
        setError(caught instanceof Error ? caught.message : "Your résumé match could not be loaded.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    profileApi
      .resume(client)
      .then((resume) => {
        if (!cancelled) setResumeUploaded(Boolean(resume));
      })
      .catch(() => {
        if (!cancelled) setResumeUploaded(null);
      });
    return () => {
      cancelled = true;
    };
  }, [client, workspaceId, postingId]);

  const generate = useCallback(async () => {
    if (generating) return;
    setGenerating(true);
    setError(undefined);
    try {
      setAnalysis(await postingsApi.runMatch(client, workspaceId, postingId));
      toast.success("Résumé match ready.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Your résumé match could not be run.");
    } finally {
      setGenerating(false);
    }
  }, [client, workspaceId, postingId, generating]);

  return {
    analysis,
    loading,
    generating,
    error,
    generate,
    resumeUploaded,
    jobDescriptionReady: true,
    savedDescription: true,
    suppliedDescription: "",
    setSuppliedDescription: noop,
    fetchDescription: noopAsync,
    fetchingDescription: false,
    fetchError: undefined,
    ready: resumeUploaded !== false,
  };
}

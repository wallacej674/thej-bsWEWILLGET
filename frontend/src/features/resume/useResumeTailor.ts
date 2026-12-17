/**
 * Loads saved application-specific analysis and resume availability, then exposes
 * generation state/actions to ResumeTailorWorkspace. A missing analysis (404) is an empty
 * state, while an unknown resume check leaves final validation to the server.
 *
 * When the application has no saved job description (a teammate's record you can't
 * edit), you can fetch one from the posting with autofill or paste it. That text is sent
 * with your analysis request and kept with your analysis only; the application is not
 * changed.
 */

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { ApiError } from "../../api/client";
import { type ApiClient, applicationsApi, profileApi } from "../applications/api";
import type { JobApplication, ResumeTailorAnalysis, ResumeTailorResult } from "../applications/types";
import { hasJobDescription } from "./tailorModel";

/** What the tailor shows of a saved analysis, for an application or a Jobs posting. */
export interface TailorAnalysisView {
  provider_name: string;
  model_name: string;
  result: ResumeTailorResult;
  updated_at: string;
  /** The description you supplied, when the application had none saved. */
  job_description?: string | null;
}

/** Everything the tailor panel needs: saved analysis, readiness, and actions. */
export interface TailorState {
  analysis: TailorAnalysisView | null;
  loading: boolean;
  generating: boolean;
  error: string | undefined;
  generate(): Promise<void>;
  /** null = unknown (the check failed); only a confirmed "no résumé" blocks generating. */
  resumeUploaded: boolean | null;
  jobDescriptionReady: boolean;
  savedDescription: boolean;
  suppliedDescription: string;
  setSuppliedDescription(value: string): void;
  fetchDescription(): Promise<void>;
  fetchingDescription: boolean;
  fetchError: string | undefined;
  ready: boolean;
}

/**
 * Loads the saved résumé analysis for an application (404 means none yet),
 * checks whether a résumé is uploaded, and generates a new analysis.
 */
export function useResumeTailor(client: ApiClient, workspaceId: string, application: JobApplication): TailorState {
  const [analysis, setAnalysis] = useState<ResumeTailorAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string>();
  // null = unknown (the check failed); only a confirmed "no résumé" blocks generating.
  const [resumeUploaded, setResumeUploaded] = useState<boolean | null>(null);
  // A description you fetched or pasted because the application has none saved.
  const [suppliedDescription, setSuppliedDescription] = useState("");
  const [fetchingDescription, setFetchingDescription] = useState(false);
  const [fetchError, setFetchError] = useState<string>();
  const applicationId = application.id;
  const postingUrl = application.job_posting_url;

  useEffect(() => {
    // Ignore results from the previous application/workspace after cleanup.
    // Requests still run; their late results must not update the next detail view.
    let cancelled = false;
    setAnalysis(null);
    setError(undefined);
    setSuppliedDescription("");
    setFetchError(undefined);
    setLoading(true);
    applicationsApi
      .resumeTailorAnalysis(client, workspaceId, applicationId)
      .then((result) => {
        if (!cancelled) setAnalysis(result);
      })
      .catch((caught: unknown) => {
        // A 404 means no saved analysis yet, not that generation itself failed.
        if (cancelled || (caught instanceof ApiError && caught.status === 404)) return;
        setError(caught instanceof Error ? caught.message : "The résumé analysis could not be loaded.");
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
  }, [client, workspaceId, applicationId]);

  const savedDescription = hasJobDescription(application);
  const supplied = suppliedDescription.trim();

  const generate = useCallback(async () => {
    if (generating) return;
    setGenerating(true);
    setError(undefined);
    try {
      setAnalysis(
        await applicationsApi.generateResumeTailorAnalysis(
          client,
          workspaceId,
          applicationId,
          // The server ignores it when the application has its own description.
          savedDescription ? undefined : supplied || undefined,
        ),
      );
      setSuppliedDescription("");
      toast.success("Résumé analysis ready.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The résumé analysis could not be generated.");
    } finally {
      setGenerating(false);
    }
  }, [client, workspaceId, applicationId, generating, savedDescription, supplied]);

  /** Read the description from the posting with autofill; nothing is saved. */
  const fetchDescription = useCallback(async () => {
    if (fetchingDescription) return;
    setFetchingDescription(true);
    setFetchError(undefined);
    try {
      const result = await applicationsApi.autofill(client, workspaceId, postingUrl);
      const text = result.fields.job_description?.trim();
      if (text) setSuppliedDescription(text);
      else setFetchError("The posting didn't include a description we could read. Paste it instead.");
    } catch (caught) {
      setFetchError(
        caught instanceof ApiError && caught.status !== 429
          ? "Couldn't read that posting. Paste the description instead."
          : caught instanceof Error
            ? caught.message
            : "Couldn't read that posting. Paste the description instead.",
      );
    } finally {
      setFetchingDescription(false);
    }
  }, [client, workspaceId, postingUrl, fetchingDescription]);

  // Ready once there is a description: saved, supplied now, or kept from an earlier run.
  const jobDescriptionReady = savedDescription || supplied.length > 0 || Boolean(analysis?.job_description);
  return {
    analysis,
    loading,
    generating,
    error,
    generate,
    resumeUploaded,
    jobDescriptionReady,
    savedDescription,
    suppliedDescription,
    setSuppliedDescription,
    fetchDescription,
    fetchingDescription,
    fetchError,
    ready: resumeUploaded !== false && jobDescriptionReady,
  };
}

export type ResumeTailor = TailorState;

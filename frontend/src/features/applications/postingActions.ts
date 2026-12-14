/**
 * Act on a teammate's posting from the Applications page and its full record, with the
 * matching toasts: "I applied too" records your own application, "Not for me" hides it
 * from your "Not applied" view (with Undo), and "Bring back" returns it.
 */

import { toast } from "sonner";

import { ApiError } from "../../api/client";
import { type ApiClient, applicationsApi } from "./api";
import type { JobApplication } from "./types";

/** Long enough to reach Undo; Sonner's 4s default closes too soon. */
export const UNDO_TOAST_MS = 8000;

/**
 * "applied": saved now. "gone": you already have a record of it (active or deleted) or
 * the posting is no longer visible, so the list is stale. "failed": anything else; try
 * again.
 */
export type ApplyTooOutcome = "applied" | "gone" | "failed";

export async function applyTooWithToast(
  client: ApiClient,
  workspaceId: string,
  posting: JobApplication,
  navigate: (path: string) => void,
): Promise<ApplyTooOutcome> {
  try {
    const created = await applicationsApi.applyToo(client, workspaceId, posting.id);
    toast.success(`${posting.company_name} added to your applications.`, {
      description: "It counts toward your week.",
      action: { label: "View", onClick: () => navigate(`/applications/${created.id}`) },
    });
    return "applied";
  } catch (caught) {
    if (caught instanceof ApiError && (caught.status === 409 || caught.status === 404)) {
      toast.info(caught.message);
      return "gone";
    }
    toast.error(caught instanceof Error ? caught.message : "Couldn't save your application.");
    return "failed";
  }
}

/**
 * Pass on a posting and offer Undo. `onChange` runs after the pass and again after an
 * Undo, so the caller can reload the list both times. Resolves true once passed.
 */
export async function passWithUndo(
  client: ApiClient,
  workspaceId: string,
  posting: JobApplication,
  onChange: () => void,
): Promise<boolean> {
  try {
    await applicationsApi.passPosting(client, workspaceId, posting.id);
  } catch (caught) {
    if (caught instanceof ApiError && caught.status === 404) {
      // No longer visible: the list is stale.
      toast.info(caught.message);
      onChange();
    } else {
      toast.error(caught instanceof Error ? caught.message : "Couldn't pass on this posting.");
    }
    return false;
  }
  onChange();
  toast(`Passed on ${posting.company_name}.`, {
    description: "It's under Passed if you change your mind.",
    duration: UNDO_TOAST_MS,
    action: {
      label: "Undo",
      onClick: () => {
        applicationsApi.unpassPosting(client, workspaceId, posting.id).then(onChange, (caught: unknown) => {
          toast.error(caught instanceof Error ? caught.message : "Couldn't undo that.");
        });
      },
    },
  });
  return true;
}

/** Return a passed posting to your "Not applied" view. Resolves true once done. */
export async function bringBackWithToast(
  client: ApiClient,
  workspaceId: string,
  posting: JobApplication,
): Promise<boolean> {
  try {
    await applicationsApi.unpassPosting(client, workspaceId, posting.id);
    toast.success(`${posting.company_name} is back under Not applied.`);
    return true;
  } catch (caught) {
    toast.error(caught instanceof Error ? caught.message : "Couldn't bring it back.");
    return false;
  }
}

/**
 * Actions on a teammate's posting you have no record of, shared by the Applications
 * preview and details drawer: "Not for me" (or "Bring back" after passing) and "I applied
 * too". Renders nothing for your own records, postings you have, and closed ones. The
 * wall runs the requests; this reports which action was chosen.
 */

import { Check, RotateCcw, ThumbsDown } from "lucide-react";

import { PRIMARY_BUTTON } from "../../dashboard/dashboardStyles";
import type { JobApplication } from "../types";
import { canApplyToo, canBringBack, canPass } from "./wallModel";

export type PostingAction = "apply" | "pass" | "bring_back";

const SECONDARY =
  "inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-subtle transition-colors hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:cursor-not-allowed disabled:opacity-50";

const BUSY_LABEL: Record<PostingAction, string> = {
  apply: "Saving…",
  pass: "Passing…",
  bring_back: "Bringing back…",
};

export function PostingActions({
  application,
  userId,
  busy,
  locked,
  prominent = false,
  onAction,
}: {
  application: JobApplication;
  userId: string;
  /** The action running for this application, for its button label. */
  busy: PostingAction | null;
  /** True while any posting action runs, so a second one can't start. */
  locked: boolean;
  /** Make "I applied too" the primary button (in the drawer). */
  prominent?: boolean;
  onAction(action: PostingAction): void;
}) {
  if (!canApplyToo(application, userId)) return null;
  const label = (action: PostingAction, idle: string) => (busy === action ? BUSY_LABEL[action] : idle);
  return (
    <>
      {canPass(application, userId) ? (
        <button type="button" onClick={() => onAction("pass")} disabled={locked} className={SECONDARY}>
          <ThumbsDown size={12} aria-hidden="true" /> {label("pass", "Not for me")}
        </button>
      ) : null}
      {canBringBack(application, userId) ? (
        <button type="button" onClick={() => onAction("bring_back")} disabled={locked} className={SECONDARY}>
          <RotateCcw size={12} aria-hidden="true" /> {label("bring_back", "Bring back")}
        </button>
      ) : null}
      <button
        type="button"
        onClick={() => onAction("apply")}
        disabled={locked}
        className={prominent ? `${PRIMARY_BUTTON} disabled:opacity-50` : SECONDARY}
      >
        <Check size={prominent ? 15 : 12} aria-hidden="true" /> {label("apply", "I applied too")}
      </button>
    </>
  );
}

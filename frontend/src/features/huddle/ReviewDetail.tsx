/** One review: the shared excerpt laid out like a page, beside its feedback and discussion. */
import { useId, useState } from "react";
import { motion } from "motion/react";
import { ArrowLeft, Lock, Users } from "lucide-react";
import type { ApiClient } from "../applications/api";
import { EASE_OUT, EYEBROW, PANEL } from "../dashboard/dashboardStyles";
import { helpApi } from "./api";
import { BUTTON, FIELD, PRIMARY } from "./common";
import { message, useAlive } from "./hooks";
import { Avatar } from "./huddleParts";
import { ReviewComments } from "./ReviewComments";
import { reviewAuthor, reviewIsOpen, reviewStatus, reviewTime } from "./reviewModel";
import type { HelpRequest } from "./types";

const QUIET = "rounded-md px-2 py-1 text-xs text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:opacity-50";

interface ReviewDetailProps {
  request: HelpRequest;
  userId: string;
  client: ApiClient;
  workspaceId: string;
  workspaceName?: string;
  /** Present only where the list and the review can't be shown together. */
  onBack?(): void;
  onDeleted(): void;
  reload(): void;
}

export function ReviewDetail({
  request,
  userId,
  client,
  workspaceId,
  workspaceName = "this workspace",
  onBack,
  onDeleted,
  reload,
}: ReviewDetailProps) {
  const mine = request.requester_id === userId;
  const group = request.audience === "workspace";
  const canClose = mine && reviewIsOpen(request);
  const helping = !group && !mine && request.helper_id === userId;
  const status = reviewStatus(request);
  const author = reviewAuthor(request.requester_name);
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useAlive();
  const titleId = useId();
  const feedbackId = useId();

  const run = async (operation: () => Promise<unknown>, onSuccess = reload) => {
    setBusy(true);
    setError(null);
    try {
      await operation();
      if (alive.current) onSuccess();
    } catch (caught) {
      if (alive.current) setError(message(caught));
    } finally {
      if (alive.current) setBusy(false);
    }
  };
  const transition = (action: "accept" | "decline" | "cancel" | "acknowledge" | "close") =>
    run(() => helpApi.transition(client, workspaceId, request.id, action));

  const close = () => {
    if (window.confirm("Close this review? New comments will stop. Its selected text, feedback and comments remain available to the same audience until you delete it.")) {
      void transition("close");
    }
  };
  const cancel = () => {
    if (window.confirm("Cancel this direct request and remove your teammate’s access to its selected text and comments?")) {
      void transition("cancel");
    }
  };
  const remove = () => {
    if (window.confirm("Delete this review, its selected résumé text, feedback and every comment for its entire audience? This cannot be undone.")) {
      void run(() => helpApi.remove(client, workspaceId, request.id), onDeleted);
    }
  };

  return (
    <motion.article
      className={`${PANEL} @container min-w-0`}
      aria-labelledby={titleId}
      initial={{ opacity: 0, y: 12, filter: "blur(8px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      transition={{ duration: 0.3, ease: EASE_OUT }}
    >
      <header className="border-b border-border p-5 sm:p-6">
        {onBack && (
          <button type="button" className={`${BUTTON} mb-4`} onClick={onBack}>
            <ArrowLeft size={14} aria-hidden="true" />All reviews
          </button>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Avatar id={request.requester_id} name={author} size={40} />
          <div className="min-w-0 flex-1 text-xs text-muted-foreground">
            <p>
              <span className="text-sm font-semibold text-foreground">{author}</span>{mine ? " · you" : ""}
            </p>
            <p className="mt-0.5"><time dateTime={request.created_at}>{reviewTime(request.created_at)}</time></p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1 text-xs text-foreground">
            <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />{status.label}
          </span>
        </div>
        <h2 id={titleId} className="font-display mt-4 whitespace-pre-wrap break-words text-xl font-semibold leading-snug text-foreground">
          {request.question}
        </h2>
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted-foreground">
          <p
            className="flex items-center gap-1.5"
            title={group
              ? "Only members included when this review was published can read it. Later members do not get access."
              : "Only the requester and chosen teammate can read this direct review."}
          >
            {group ? <Users size={13} aria-hidden="true" /> : <Lock size={13} aria-hidden="true" />}
            {group
              ? `${workspaceName} members at the time of posting`
              : `Only ${author} and ${reviewAuthor(request.helper_name)}`}
          </p>
          {request.context && (
            <p>
              For {request.context.job_title} at {request.context.company_name}
              {request.context.availability === "closed" ? " · Posting closed" : ""}
            </p>
          )}
          {mine && (
            <div className="-mx-2 flex flex-wrap items-center gap-1 sm:ml-auto sm:mr-0">
              {canClose && <button type="button" className={QUIET} disabled={busy} onClick={close}>Close review</button>}
              {!group && canClose && <button type="button" className={QUIET} disabled={busy} onClick={cancel}>Cancel request</button>}
              <button type="button" className={`${QUIET} hover:text-destructive`} disabled={busy} onClick={remove}>Delete review</button>
            </div>
          )}
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      </header>

      {helping && request.status === "pending" && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-accent px-5 py-3 sm:px-6">
          <p className="text-sm text-foreground">{author} asked you to review this.</p>
          <div className="flex gap-2">
            <button type="button" className={PRIMARY} disabled={busy} onClick={() => void transition("accept")}>Accept review</button>
            <button type="button" className={BUTTON} disabled={busy} onClick={() => void transition("decline")}>Decline</button>
          </div>
        </div>
      )}

      <div className="grid @3xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="min-w-0 rounded-bl-xl bg-secondary/50 p-5 sm:p-6">
          <motion.section
            aria-label="Selected résumé text"
            // The page lands on the desk a moment after the review opens, then lifts on hover.
            initial={{ opacity: 0, y: 26, rotate: -1.6 }}
            animate={{ opacity: 1, y: 0, rotate: 0 }}
            whileHover={{ y: -4 }}
            transition={{ type: "spring", stiffness: 190, damping: 19 }}
            className="rounded-sm border border-border bg-card px-6 py-7 shadow-[var(--shadow-raised)] sm:px-8">
            <h3 className={EYEBROW}>Selected résumé text</h3>
            <pre tabIndex={0} className="mt-4 max-h-[32rem] overflow-y-auto whitespace-pre-wrap break-words font-sans text-[15px] leading-7 text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50">
              {request.resume_text}
            </pre>
          </motion.section>
        </div>
        <div className="min-w-0 border-t border-border p-5 sm:p-6 @3xl:border-l @3xl:border-t-0">
          {request.feedback && (
            <motion.section aria-label="Review feedback" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ type: "spring", stiffness: 260, damping: 22, delay: 0.1 }} className="mb-6 rounded-xl border border-success/30 bg-success/5 p-4">
              <h3 className="text-xs font-semibold text-success">Feedback from {reviewAuthor(request.helper_name)}</h3>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm">{request.feedback}</p>
              {mine && !request.acknowledged_at
                ? <button type="button" className={`${PRIMARY} mt-3`} disabled={busy} onClick={() => void transition("acknowledge")}>Acknowledge feedback</button>
                : <p className="mt-2 text-xs text-muted-foreground">{request.acknowledged_at ? "Requester acknowledged this feedback." : "Waiting for requester acknowledgement."}</p>}
            </motion.section>
          )}
          {helping && request.status === "accepted" && (
            <form
              className="mb-6 space-y-2 rounded-xl border border-primary/30 bg-accent p-4"
              onSubmit={event => {
                event.preventDefault();
                void run(() => helpApi.feedback(client, workspaceId, request.id, feedback.trim()));
              }}
            >
              <label htmlFor={feedbackId} className="block text-sm font-medium">Your feedback</label>
              <textarea
                id={feedbackId}
                className={FIELD}
                required
                rows={4}
                maxLength={2000}
                value={feedback}
                onChange={event => setFeedback(event.target.value)}
              />
              <button className={PRIMARY} disabled={busy || !feedback.trim()}>
                {busy ? "Saving…" : "Send feedback and complete review"}
              </button>
            </form>
          )}
          <ReviewComments
            client={client}
            workspaceId={workspaceId}
            userId={userId}
            request={request}
            onChanged={reload}
            onConflict={reload}
          />
        </div>
      </div>
    </motion.article>
  );
}

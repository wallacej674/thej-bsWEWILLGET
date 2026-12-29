/** A flat, paginated discussion for a review's fixed audience, with guarded mutations. */
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { motion } from "motion/react";
import { ApiError } from "../../api/client";
import type { ApiClient } from "../applications/api";
import { helpApi } from "./api";
import { EASE_OUT } from "../dashboard/dashboardStyles";
import { FIELD, LoadNotice, PRIMARY, Pager } from "./common";
import { message, useAlive, useLoad, useRequestId } from "./hooks";
import { Avatar } from "./huddleParts";
import { reviewAuthor, reviewIsOpen, reviewTime } from "./reviewModel";
import type { HelpRequest } from "./types";

interface ReviewCommentsProps {
  client: ApiClient;
  workspaceId: string;
  userId: string;
  request: HelpRequest;
  onChanged(): void;
  onConflict(): void;
}

export function ReviewComments({
  client,
  workspaceId,
  userId,
  request,
  onChanged,
  onConflict,
}: ReviewCommentsProps) {
  const [page, setPage] = useState(1);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useAlive();
  const requestId = useRequestId();
  const successfulPosts = useRef(0);
  const textId = useId();
  const canComment = reviewIsOpen(request);
  const comments = useLoad(
    useCallback(
      () => helpApi.comments(client, workspaceId, request.id, page),
      [client, workspaceId, request.id, page],
    ),
  );

  useEffect(() => {
    if (comments.data && page > Math.max(1, comments.data.pagination.total_pages)) {
      setPage(Math.max(1, comments.data.pagination.total_pages));
    }
  }, [comments.data, page]);

  const handleError = (caught: unknown) => {
    if (!alive.current) return;
    setError(message(caught));
    if (caught instanceof ApiError && [403, 404, 409].includes(caught.status)) {
      onConflict();
    }
  };

  const post = async () => {
    if (!canComment || busy || !text.trim()) return;
    const input = { text: text.trim() };
    setBusy(true);
    setError(null);
    try {
      await helpApi.addComment(client, workspaceId, request.id, {
        ...input,
        request_id: requestId({ ...input, sequence: successfulPosts.current }),
      });
      if (alive.current) {
        successfulPosts.current += 1;
        setText("");
        onChanged();
        if (page === 1) comments.reload();
        else setPage(1);
      }
    } catch (caught) {
      handleError(caught);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const remove = async (commentId: string) => {
    if (busy || !window.confirm("Delete this comment? This cannot be undone.")) return;
    setBusy(true);
    setError(null);
    try {
      await helpApi.removeComment(client, workspaceId, request.id, commentId);
      if (alive.current) {
        onChanged();
        comments.reload();
      }
    } catch (caught) {
      handleError(caught);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  return (
    <section aria-label="Review discussion" className="flex min-w-0 flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Discussion</h3>
        <button type="button" className="rounded text-xs text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 disabled:opacity-50" onClick={comments.reload} disabled={busy}>
          Refresh comments
        </button>
      </div>
      <LoadNotice loading={comments.loading && !comments.data} error={comments.error} retry={comments.reload} />
      {comments.data?.items.length === 0 && (
        <p className="my-4 text-sm text-muted-foreground">
          {canComment ? "No comments yet. Share a useful suggestion or ask a question." : "No comments were added to this review."}
        </p>
      )}
      {comments.data && <Pager pagination={comments.data.pagination} onPage={setPage} previous="Newer" next="Older" />}
      {/* The server pages newest first; each page reads oldest to newest, like a conversation. */}
      <ol className="mt-4 space-y-4" aria-label="Comments">
        {comments.data?.items.slice().reverse().map((comment, index) => (
          <motion.li
            key={comment.id}
            layout="position"
            className="flex gap-3"
            initial={{ opacity: 0, x: comment.user_id === userId ? 14 : -14 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.35, ease: EASE_OUT, delay: Math.min(index, 8) * 0.04 }}
          >
            <Avatar id={comment.user_id} name={reviewAuthor(comment.author_name)} size={28} />
            <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="text-xs text-muted-foreground">
                <span className="font-semibold text-foreground">
                  {reviewAuthor(comment.author_name)}
                </span>
                {comment.user_id === userId ? " · you" : ""}
                {" · "}
                <time dateTime={comment.created_at}>{reviewTime(comment.created_at)}</time>
              </p>
              {(comment.user_id === userId || request.requester_id === userId) && (
                <button
                  type="button"
                  className="text-xs text-muted-foreground hover:text-destructive disabled:opacity-50"
                  aria-label={`Delete comment by ${reviewAuthor(comment.author_name)}`}
                  disabled={busy}
                  onClick={() => void remove(comment.id)}
                >
                  Delete
                </button>
              )}
            </div>
            <p className={`mt-1.5 whitespace-pre-wrap break-words rounded-xl rounded-tl-sm px-3 py-2 text-sm ${comment.user_id === userId ? "bg-accent" : "bg-secondary"}`}>{comment.text}</p>
            </div>
          </motion.li>
        ))}
      </ol>
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      {canComment ? (
        <form className="mt-5 space-y-2 border-t border-border pt-4" onSubmit={event => { event.preventDefault(); void post(); }}>
          <label htmlFor={textId} className="block text-sm font-medium">Add a comment</label>
          <textarea
            id={textId}
            className={FIELD}
            rows={3}
            required
            maxLength={2000}
            disabled={busy}
            value={text}
            onChange={event => setText(event.target.value)}
          />
          <p className="text-xs text-muted-foreground">
            {request.audience === "workspace"
              ? "Visible to this review’s original workspace audience."
              : "Visible only to you and the other person in this direct review."}
          </p>
          <button className={PRIMARY} disabled={busy || !text.trim()}>
            {busy ? "Posting…" : "Post comment"}
          </button>
        </form>
      ) : (
        <p className="mt-5 rounded-lg bg-secondary p-3 text-sm text-muted-foreground">
          This review is read-only. Its selected text, feedback and comments remain until the requester deletes it.
        </p>
      )}
    </section>
  );
}

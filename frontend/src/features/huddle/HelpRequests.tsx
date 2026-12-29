/** Compose explicit direct/workspace review previews and the audience-filtered review list. */
import { useCallback, useState } from "react";
import { useSearchParams } from "react-router";
import { Plus, RefreshCw } from "lucide-react";
import { useMediaQuery } from "../applications/wall/useMediaQuery";
import { PRIMARY_BUTTON } from "../dashboard/dashboardStyles";
import { helpApi } from "./api";
import { BUTTON, FIELD, LoadNotice, Modal, PRIMARY, Pager } from "./common";
import { message, useAlive, useLoad, useRequestId, useTeammates } from "./hooks";
import { Segmented } from "./huddleParts";
import { ReviewDetail } from "./ReviewDetail";
import { ReviewList } from "./ReviewList";
import { groupReviews } from "./reviewModel";
import type { ShareProps } from "./SharePostingDialog";
import type { HelpRequest, ReviewAudience, SupportContext } from "./types";

export function RequestHelpButton(props: ShareProps & { context?: SupportContext }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className={BUTTON} onClick={() => setOpen(true)}>
        Ask for résumé feedback
      </button>
      {open && <RequestHelpDialog key={props.workspaceId} {...props} onClose={() => setOpen(false)} />}
    </>
  );
}

interface RequestHelpDialogProps extends ShareProps {
  context?: SupportContext;
  onClose(): void;
  onCreated?(request: HelpRequest): void;
}

export function RequestHelpDialog({
  client,
  workspaceId,
  userId,
  workspaceName = "this workspace",
  context,
  onClose,
  onCreated,
}: RequestHelpDialogProps) {
  const members = useTeammates(client, workspaceId, userId);
  const [audience, setAudience] = useState<ReviewAudience>("teammate");
  const [helper, setHelper] = useState("");
  const [question, setQuestion] = useState("");
  const [text, setText] = useState("");
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestId = useRequestId();
  const alive = useAlive();
  const group = audience === "workspace";
  const eligible = (members.data?.length ?? 0) > 0;

  const send = async () => {
    const input = {
      ...context,
      audience,
      ...(group ? {} : { helper_id: helper }),
      question: question.trim(),
      resume_text: text,
    };
    setBusy(true);
    setError(null);
    try {
      const created = await helpApi.create(client, workspaceId, { ...input, request_id: requestId(input) });
      if (alive.current) {
        onCreated?.(created);
        onClose();
      }
    } catch (caught) {
      if (alive.current) setError(message(caught));
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  return (
    <Modal title={preview ? "Preview résumé review" : "Ask for résumé feedback"} onClose={onClose}>
      <p className="mb-4 text-sm text-muted-foreground">
        Paste the text you want to share and choose who can see it. Your stored résumé, PDF and AI analyses are not included.
      </p>
      {preview ? (
        <div className="space-y-4">
          {group ? (
            <div className="rounded-xl border border-primary/30 bg-accent/40 p-4">
              <p className="text-sm font-semibold">
                Shared with {workspaceName} · {(members.data?.length ?? 0) + 1} current members, including you
              </p>
              <p className="mt-2 text-sm">You{members.data?.map(member => `, ${member.display_name}`).join("")}</p>
              <p className="mt-2 text-xs text-muted-foreground">
                Everyone included when you publish can read the selected text and comment. Members who join later will not see this review.
              </p>
            </div>
          ) : (
            <p className="text-sm"><strong>Only shared with:</strong> {members.data?.find(member => member.id === helper)?.display_name}</p>
          )}
          <p className="whitespace-pre-wrap text-sm"><strong>Your question:</strong> {question}</p>
          <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap break-words rounded-lg bg-secondary p-4 font-sans text-sm">
            {text}
          </pre>
          {context && <p className="text-xs text-muted-foreground">The associated posting’s public details are included for context.</p>}
          <p className="text-xs text-muted-foreground">
            {group
              ? "You can close comments later. Closing keeps the selected text and discussion readable; deleting the review removes them for everyone."
              : "Your teammate can accept, decline or comment. Closing keeps the review readable; cancelling removes their access. Text, feedback and comments remain until you delete the review."}
          </p>
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="button" className={BUTTON} disabled={busy} onClick={() => setPreview(false)}>Back to edit</button>
            <button type="button" className={PRIMARY} disabled={busy} onClick={() => void send()}>
              {busy ? "Sending…" : group ? "Publish workspace review" : "Send review request"}
            </button>
          </div>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={event => { event.preventDefault(); setPreview(true); }}>
          <LoadNotice loading={members.loading} error={members.error} retry={members.reload} />
          <fieldset className="space-y-2 rounded-xl border border-border p-4">
            <legend className="px-1 text-sm font-medium">Who can see this review?</legend>
            <label className="flex items-start gap-2 text-sm">
              <input type="radio" name="review-audience" value="teammate" checked={!group} onChange={() => setAudience("teammate")} className="mt-1" />
              <span>One teammate<span className="mt-0.5 block text-xs text-muted-foreground">A direct review visible only to the two of you.</span></span>
            </label>
            <label className="flex items-start gap-2 text-sm">
              <input type="radio" name="review-audience" value="workspace" checked={group} onChange={() => setAudience("workspace")} className="mt-1" />
              <span>Current workspace members<span className="mt-0.5 block text-xs text-muted-foreground">A post in {workspaceName} where its current members can comment.</span></span>
            </label>
          </fieldset>
          {!group && (
            <label className="block text-sm">
              Teammate
              <select className={FIELD} required value={helper} onChange={event => setHelper(event.target.value)}>
                <option value="">Choose a teammate</option>
                {members.data?.map(member => <option key={member.id} value={member.id}>{member.display_name}</option>)}
              </select>
            </label>
          )}
          {members.data && !eligible && <p className="text-sm text-muted-foreground">Invite a teammate from Workspace to request feedback.</p>}
          <label className="block text-sm">
            What would you like them to review?
            <textarea className={FIELD} rows={2} required maxLength={2000} value={question} onChange={event => setQuestion(event.target.value)} />
          </label>
          <label className="block text-sm">
            Résumé text to share
            <textarea className={FIELD} rows={9} required maxLength={20000} value={text} onChange={event => setText(event.target.value)} />
          </label>
          <button className={PRIMARY} disabled={!eligible || (!group && !helper) || !question.trim() || !text.trim() || members.loading || !!members.error}>
            Preview request
          </button>
        </form>
      )}
    </Modal>
  );
}

const WIDE = "(min-width: 1024px)";
const AUDIENCES = [["all", "All"], ["workspace", "Workspace"], ["teammate", "Direct"]] as const;

/** Wide screens show the list beside the review; narrow ones show one at a time. */
export function HelpRequests(props: ShareProps) {
  const { client, workspaceId, userId } = props;
  const wide = useMediaQuery(WIDE);
  const [params, setParams] = useSearchParams();
  const focusId = params.get("help");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const [audience, setAudience] = useState<ReviewAudience | "all">("all");
  const [pickedId, setPickedId] = useState<string | null>(null);
  const [deletedId, setDeletedId] = useState<string | null>(null);
  const list = useLoad(
    useCallback(
      () => helpApi.list(client, workspaceId, "all", page, false, audience === "all" ? undefined : audience),
      [client, workspaceId, page, audience],
    ),
  );
  const focused = useLoad(
    useCallback(
      () => focusId ? helpApi.get(client, workspaceId, focusId) : Promise.resolve(null),
      [client, workspaceId, focusId],
    ),
  );
  const reload = () => { list.reload(); focused.reload(); };
  const items = (focused.data && (audience === "all" || focused.data.audience === audience)
    ? [focused.data, ...(list.data?.items.filter(item => item.id !== focused.data?.id) ?? [])]
    : list.data?.items ?? []
  ).filter(item => item.id !== deletedId);
  // Open the first review in the order the grouped list shows them.
  const first = groupReviews(items, userId)[0]?.items[0] ?? null;
  const selected = items.find(item => item.id === (pickedId ?? focusId)) ?? (wide ? first : null);

  /** Leave a linked review so it doesn't reopen or stay pinned to the list. */
  const clearLink = () => {
    if (!focusId) return;
    const next = new URLSearchParams(params);
    next.delete("help");
    setParams(next);
  };
  const filter = (value: ReviewAudience | "all") => {
    setAudience(value);
    setPage(1);
    setPickedId(null);
    clearLink();
  };
  const back = () => { setPickedId(null); clearLink(); };

  const detail = selected && (
    <ReviewDetail
      key={`${workspaceId}-${selected.id}`}
      {...props}
      request={selected}
      onBack={wide ? undefined : back}
      onDeleted={() => { setDeletedId(selected.id); back(); list.reload(); }}
      reload={reload}
    />
  );

  return (
    <section aria-label="Résumé reviews">
      {(wide || !selected) && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Segmented label="Show reviews" value={audience} options={AUDIENCES} onChange={filter} />
            <button type="button" className={BUTTON} aria-label="Refresh reviews" title="Refresh reviews" onClick={reload}>
              <RefreshCw size={14} aria-hidden="true" />
            </button>
          </div>
          <button type="button" className={PRIMARY_BUTTON} onClick={() => setOpen(true)}>
            <Plus size={15} aria-hidden="true" />Ask for feedback
          </button>
        </div>
      )}
      <LoadNotice loading={list.loading && !list.data} error={list.error ?? focused.error} retry={reload} />
      {!list.loading && !list.error && items.length === 0 && (
        <div className="rounded-xl border border-dashed border-border px-6 py-14 text-center">
          <h2 className="font-display text-lg font-semibold">No reviews to show</h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-muted-foreground">
            Paste a few lines of your résumé and ask one clear question. You choose who can read it.
          </p>
        </div>
      )}
      {items.length > 0 && (
        <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
          {(wide || !selected) && (
            <div>
              <ReviewList items={items} userId={userId} selectedId={selected?.id ?? null} onSelect={setPickedId} />
              {list.data && <Pager pagination={list.data.pagination} onPage={next => { setPage(next); back(); }} />}
            </div>
          )}
          {detail}
        </div>
      )}
      {open && (
        <RequestHelpDialog
          {...props}
          onClose={() => setOpen(false)}
          onCreated={created => { filter("all"); setPickedId(created.id); reload(); }}
        />
      )}
    </section>
  );
}

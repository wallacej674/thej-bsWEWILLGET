/** Jobs inbox and sent views keep recipient decisions separate from sender revocation. */
import { useCallback, useState } from "react";
import { Link, useSearchParams } from "react-router";
import type { ApiClient } from "../applications/api";
import { PostingHighlightsView } from "../applications/PostingHighlightsView";
import { hasHighlights } from "../applications/postingHighlightsModel";
import { DeadlineBanner } from "../applications/DeadlineNote";
import { deadlineNote } from "../applications/deadlineModel";
import { sharesApi } from "./api";
import { BUTTON, CARD, LoadNotice, Modal, PRIMARY, Pager } from "./common";
import { message, useAlive, useLoad } from "./hooks";
import { RequestHelpButton } from "./HelpRequests";
import { SharePostingDialog, type ShareProps } from "./SharePostingDialog";
import type { SharedPosting } from "./types";

function SharedCard({ item, sent, client, workspaceId, userId, workspaceName, reload }: { item: SharedPosting; sent: boolean; client: ApiClient; workspaceId: string; userId: string; workspaceName?: string; reload(): void }) {
  const [confirm, setConfirm] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState<string | null>(null);
  const alive = useAlive();
  const closed = item.posting.deadline?.availability === "closed";
  const deadline = item.posting.deadline ? deadlineNote(item.posting.deadline, item.viewer_applied ? "applied" : "not_applied") : null;
  const run = async (operation: () => Promise<unknown>) => {
    setBusy(true); setError(null);
    try { await operation(); if (alive.current) { setConfirm(false); reload(); } }
    catch (caught) { if (alive.current) setError(message(caught)); }
    finally { if (alive.current) setBusy(false); }
  };
  return <article className={CARD} id={`share-${item.posting.id}`}>
    <header className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="font-display text-lg font-semibold">{item.posting.job_title}</h2><p className="mt-1 text-sm text-muted-foreground">{item.posting.company_name} · {item.posting.location}</p></div>{!sent && <span className="rounded-full bg-secondary px-2 py-1 text-xs">{item.viewer_applied ? "Applied" : item.viewer_decision === "unresolved" ? "To review" : item.viewer_decision === "saved" ? "Saved privately" : "Passed privately"}</span>}</header>
    {deadline && <div className="mt-4"><DeadlineBanner note={deadline} /></div>}
    {!item.posting.deadline && <p className="mt-3 text-xs text-muted-foreground">Posting availability is not verified. Check the original posting.</p>}
    <div className="mt-4 space-y-3">{item.recommendations.map(recommendation => <div key={recommendation.id} className="rounded-lg bg-secondary/60 p-3"><p className="text-xs text-muted-foreground">{recommendation.sender.display_name} shared this{recommendation.revoked_at ? " · Revoked" : ""}</p><p className="mt-1 whitespace-pre-wrap text-sm">{recommendation.reason}</p>{sent && recommendation.sender.id === userId && !recommendation.revoked_at && <button className={`${BUTTON} mt-2`} disabled={busy} onClick={() => void run(() => sharesApi.revoke(client, workspaceId, recommendation.id))}>Revoke my share</button>}</div>)}</div>
    <details className="mt-4"><summary className="cursor-pointer text-xs text-primary">Posting details</summary><div className="mt-3 space-y-3 text-sm">{hasHighlights(item.posting.posting_highlights) && <PostingHighlightsView highlights={item.posting.posting_highlights} />}<p className="max-h-72 overflow-y-auto whitespace-pre-wrap">{item.posting.job_description || "Open the original posting to read the full description."}</p></div></details>
    {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    <div className="mt-4 flex flex-wrap gap-2"><a className={BUTTON} href={item.posting.job_posting_url} rel="noreferrer" target="_blank">Open original posting</a>
      {!sent && !item.viewer_applied && <>
        <button className={BUTTON} disabled={busy} onClick={() => void run(() => sharesApi.decide(client, workspaceId, item.posting.id, item.viewer_decision === "saved" ? "unresolved" : "saved"))}>{item.viewer_decision === "saved" ? "Unsave" : "Save for later"}</button>
        <button className={BUTTON} disabled={busy} onClick={() => void run(() => sharesApi.decide(client, workspaceId, item.posting.id, item.viewer_decision === "passed" ? "unresolved" : "passed"))}>{item.viewer_decision === "passed" ? "Bring back" : "Not for me"}</button>
        <button className={PRIMARY} disabled={busy || closed} onClick={() => setConfirm(true)}>I applied</button>
      </>}
      {!sent && item.application_id && <Link className={PRIMARY} to={`/applications/${item.application_id}`}>View my application</Link>}
      {!sent && <RequestHelpButton client={client} workspaceId={workspaceId} userId={userId} workspaceName={workspaceName} context={{ shared_posting_id: item.posting.id }} />}
    </div>
    {!sent && <p className="mt-3 text-xs text-muted-foreground">Your save/pass choice is private. Opening or sharing a posting never marks it applied.</p>}
    {confirm && <Modal title="Confirm you applied" onClose={() => setConfirm(false)}>{deadline && <div className="mb-4"><DeadlineBanner note={deadline} /></div>}<p className="text-sm">Have you submitted your application for <strong>{item.posting.job_title}</strong> at {item.posting.company_name} on the employer’s site?</p><p className="mt-3 text-xs text-muted-foreground">This creates your application with today’s date and credits the teammate who shared it. It does not submit anything to the employer.</p>{error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}<div className="mt-4 flex gap-2"><button className={BUTTON} disabled={busy} onClick={() => setConfirm(false)}>Keep reviewing</button><button className={PRIMARY} disabled={busy || closed} onClick={() => void run(() => sharesApi.apply(client, workspaceId, item.posting.id))}>{busy ? "Saving…" : "Yes, I submitted it"}</button></div></Modal>}
  </article>;
}
export function SharedPostings({ client, workspaceId, userId, workspaceName, view }: ShareProps & { view: "received" | "sent" }) {
  const [page, setPage] = useState(1); const [open, setOpen] = useState(false); const [params] = useSearchParams(); const focusId = params.get("share");
  const list = useLoad(useCallback(() => sharesApi.list(client, workspaceId, view, page), [client, workspaceId, view, page]));
  const focused = useLoad(useCallback(() => focusId && view === "received" ? sharesApi.get(client, workspaceId, focusId) : Promise.resolve(null), [client, workspaceId, focusId, view]));
  const reload = () => { list.reload(); focused.reload(); };
  const items = focused.data ? [focused.data, ...(list.data?.items.filter(item => item.posting.id !== focusId) ?? [])] : list.data?.items ?? [];
  return <section className="space-y-4"><div className="flex flex-wrap items-start justify-between gap-3"><div><h1 className="font-display text-xl font-semibold">{view === "sent" ? "Postings you shared" : "Shared with me"}</h1><p className="mt-1 text-sm text-muted-foreground">{view === "sent" ? "Your reasons and shares. Revoke your own share without changing anyone’s application." : "Useful postings from your huddle, including ones nobody has applied to yet."}</p></div><button className={PRIMARY} onClick={() => setOpen(true)}>Share a posting link</button></div>
    <LoadNotice loading={list.loading} error={list.error ?? focused.error} retry={reload} />
    {!list.loading && !list.error && items.length === 0 && <p className={CARD}>{view === "sent" ? "You haven’t shared a posting yet. Share from Browse, an application, or paste a link here." : "Nothing shared with you yet. Teammates can send a posting with a reason before applying."}</p>}
    {items.map(item => <SharedCard key={item.posting.id} item={item} sent={view === "sent"} client={client} workspaceId={workspaceId} userId={userId} workspaceName={workspaceName} reload={reload} />)}
    {list.data && <Pager pagination={list.data.pagination} onPage={setPage} />}
    {open && <SharePostingDialog client={client} workspaceId={workspaceId} userId={userId} workspaceName={workspaceName} onClose={() => setOpen(false)} onShared={reload} />}
  </section>;
}

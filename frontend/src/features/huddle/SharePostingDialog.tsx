/** Review exactly what will be shared. No application, résumé, or analysis is created. */
import { useRef, useState } from "react";
import { Send } from "lucide-react";
import { applicationsApi, type ApiClient } from "../applications/api";
import { JobPostingCompensation, JobPostingReview } from "../applications/JobPostingReview";
import { PostingHighlightsView } from "../applications/PostingHighlightsView";
import { hasHighlights } from "../applications/postingHighlightsModel";
import { highlightsForSaving, highlightsFromDetails } from "../applications/postingHighlightsModel";
import type { JobPostingDetails } from "../applications/types";
import { sharesApi } from "./api";
import { BUTTON, FIELD, LoadNotice, Modal, PRIMARY } from "./common";
import { message, useAlive, useRequestId, useTeammates } from "./hooks";
import type { PostingSnapshot, ShareSource } from "./types";

export interface ShareProps { client: ApiClient; workspaceId: string; userId: string; workspaceName?: string }
const blank: PostingSnapshot = { company_name: "", job_title: "", job_posting_url: "", location: "Unknown", work_arrangement: "unknown", employment_type: "unknown" };

export function SharePostingButton({ client, workspaceId, userId, workspaceName, source, posting, label = "Share posting" }: ShareProps & { source: ShareSource; posting: PostingSnapshot; label?: string }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className={BUTTON} onClick={() => setOpen(true)}><Send size={13} aria-hidden="true" />{label}</button>
    {open && <SharePostingDialog key={`${workspaceId}-${posting.job_posting_url}`} client={client} workspaceId={workspaceId} userId={userId} workspaceName={workspaceName} source={source} initialPosting={posting} onClose={() => setOpen(false)} />}</>;
}

export function SharePostingDialog({ client, workspaceId, userId, workspaceName = "this huddle", source, initialPosting, onClose, onShared }: ShareProps & {
  source?: ShareSource; initialPosting?: PostingSnapshot; onClose(): void; onShared?(): void;
}) {
  const members = useTeammates(client, workspaceId, userId);
  const [posting, setPosting] = useState<PostingSnapshot>(initialPosting ?? blank);
  const [reason, setReason] = useState("");
  const [audience, setAudience] = useState<"members" | "huddle">("members");
  const [recipient, setRecipient] = useState("");
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [details, setDetails] = useState<JobPostingDetails | null>(null);
  const extraction = useRef(0);
  const alive = useAlive();
  const requestId = useRequestId();
  const edit = (patch: Partial<PostingSnapshot>) => {
    extraction.current += 1;
    if (patch.job_posting_url !== undefined) { setPosting({ ...blank, ...patch }); setDetails(null); setWarnings([]); }
    else setPosting(current => ({ ...current, ...patch }));
  };
  const extract = async () => {
    const sequence = ++extraction.current;
    setExtracting(true); setError(null);
    try {
      const result = await applicationsApi.autofill(client, workspaceId, posting.job_posting_url);
      if (!alive.current || sequence !== extraction.current) return;
      setPosting(current => ({ ...current, ...Object.fromEntries(Object.entries(result.fields).filter(([, value]) => value != null)), job_posting_url: current.job_posting_url, posting_highlights: result.posting_details ? highlightsForSaving(highlightsFromDetails(result.posting_details)) : null }));
      setDetails(result.posting_details ?? null); setWarnings(result.warnings);
    } catch (caught) { if (alive.current && sequence === extraction.current) setError(message(caught)); }
    finally { if (alive.current) setExtracting(false); }
  };
  const send = async () => {
    setBusy(true); setError(null);
    const input = { ...(source ?? { posting }), reason: reason.trim(), audience, ...(audience === "members" ? { recipient_ids: [recipient] } : {}) };
    try {
      await sharesApi.create(client, workspaceId, { ...input, request_id: requestId(input) });
      if (alive.current) { onShared?.(); onClose(); }
    } catch (caught) { if (alive.current) setError(message(caught)); }
    finally { if (alive.current) setBusy(false); }
  };
  const recipientName = audience === "huddle" ? `Current members of ${workspaceName}: ${members.data?.map(member => member.display_name).join(", ")}` : members.data?.find(member => member.id === recipient)?.display_name ?? "Choose a teammate";
  return <Modal title={preview ? "Preview shared posting" : "Share a posting"} onClose={onClose}>
    <p className="mb-4 text-sm text-muted-foreground">Send a useful posting before anyone applies. Sharing does not create an application.</p>
    {preview ? <div className="space-y-3">
      <p><strong>To:</strong> {recipientName}</p><p><strong>{posting.company_name}</strong> · {posting.job_title}</p>
      <p className="break-all text-sm">{posting.job_posting_url}</p>
      <p className="text-sm">{posting.location} · {posting.work_arrangement.replaceAll("_", " ")} · {posting.employment_type.replaceAll("_", " ")}</p>
      {(posting.salary_min || posting.salary_max) && <p className="text-sm">Salary: {posting.salary_min ?? "—"}–{posting.salary_max ?? "—"} {posting.salary_currency} / {posting.salary_period ?? "not stated"}</p>}
      {posting.job_description && <details><summary className="cursor-pointer text-sm">Posting description included</summary><p className="mt-2 max-h-48 overflow-y-auto whitespace-pre-wrap text-sm">{posting.job_description}</p></details>}
      {hasHighlights(posting.posting_highlights) && <details><summary className="cursor-pointer text-sm">Skills and qualifications included</summary><div className="mt-2"><PostingHighlightsView highlights={posting.posting_highlights} /></div></details>}
      <blockquote className="whitespace-pre-wrap rounded-lg bg-secondary p-3 text-sm">{reason}</blockquote>
      <p className="text-xs text-muted-foreground">Only posting details and your reason are shared. Your application notes, résumé profile and AI analyses stay private.</p>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <div className="flex gap-2"><button className={BUTTON} disabled={busy} onClick={() => setPreview(false)}>Back to edit</button><button className={PRIMARY} disabled={busy} onClick={() => void send()}>{busy ? "Sharing…" : "Share posting"}</button></div>
    </div> : <form onSubmit={event => { event.preventDefault(); setPreview(true); setError(null); }} className="space-y-4">
      {!source ? <>
        <label className="block text-sm">Posting link<input className={FIELD} type="url" required value={posting.job_posting_url} maxLength={2048} onChange={event => edit({ job_posting_url: event.target.value })} /></label>
        <button type="button" className={BUTTON} disabled={extracting || !posting.job_posting_url} onClick={() => void extract()}>{extracting ? "Reading posting…" : "Read posting details"}</button>
        {warnings.length > 0 && <ul className="list-inside list-disc text-xs text-muted-foreground">{warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
        <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm">Company<input className={FIELD} required maxLength={200} value={posting.company_name} onChange={event => edit({ company_name: event.target.value })} /></label>
          <label className="text-sm">Role<input className={FIELD} required maxLength={200} value={posting.job_title} onChange={event => edit({ job_title: event.target.value })} /></label></div>
        <label className="block text-sm">Location<input className={FIELD} required maxLength={200} value={posting.location} onChange={event => edit({ location: event.target.value })} /></label>
        {details && <JobPostingCompensation details={details} onSelect={range => edit({ salary_min: range.salary_min ?? null, salary_max: range.salary_max ?? null, salary_currency: range.salary_currency ?? null, salary_period: range.salary_period ?? null })} />}
        <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm">Work arrangement<select className={FIELD} value={posting.work_arrangement} onChange={event => edit({ work_arrangement: event.target.value as PostingSnapshot["work_arrangement"] })}>{["unknown", "remote", "hybrid", "onsite"].map(value => <option key={value} value={value}>{value}</option>)}</select></label><label className="text-sm">Employment type<select className={FIELD} value={posting.employment_type} onChange={event => edit({ employment_type: event.target.value as PostingSnapshot["employment_type"] })}>{["unknown", "full_time", "part_time", "contract", "internship", "temporary"].map(value => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></label></div>
        {(posting.salary_min || posting.salary_max) && <div className="grid gap-3 sm:grid-cols-3"><label className="text-sm">Salary minimum<input type="number" min="0" step="0.01" className={FIELD} value={posting.salary_min ?? ""} onChange={event => edit({ salary_min: event.target.value || null })} /></label><label className="text-sm">Salary maximum<input type="number" min="0" step="0.01" className={FIELD} value={posting.salary_max ?? ""} onChange={event => edit({ salary_max: event.target.value || null })} /></label><label className="text-sm">Salary period<select className={FIELD} value={posting.salary_period ?? ""} required onChange={event => edit({ salary_period: event.target.value as PostingSnapshot["salary_period"] })}><option value="">Choose period</option>{["hourly", "monthly", "yearly"].map(value => <option key={value} value={value}>{value}</option>)}</select></label></div>}
        <label className="block text-sm">Posting description<textarea className={FIELD} rows={4} maxLength={20000} value={posting.job_description ?? ""} onChange={event => edit({ job_description: event.target.value || null })} /></label>
        {details && <JobPostingReview details={details} highlights={posting.posting_highlights ?? null} onChange={next => setPosting(current => ({ ...current, posting_highlights: highlightsForSaving(next) }))} />}
      </> : <p className="rounded-lg bg-secondary p-3 text-sm"><strong>{posting.company_name}</strong> · {posting.job_title}</p>}
      <LoadNotice loading={members.loading} error={members.error} retry={members.reload} />
      <label className="block text-sm">Share with<select className={FIELD} value={audience === "huddle" ? "huddle" : recipient} required onChange={event => { setAudience(event.target.value === "huddle" ? "huddle" : "members"); setRecipient(event.target.value === "huddle" ? "" : event.target.value); }}>
        <option value="">Choose a teammate</option>{members.data?.map(member => <option key={member.id} value={member.id}>{member.display_name}</option>)}
        {(members.data?.length ?? 0) > 0 && <option value="huddle">Current huddle members</option>}
      </select></label>
      {members.data?.length === 0 && <p className="text-sm text-muted-foreground">Invite a teammate from Workspace before sharing.</p>}
      <label className="block text-sm">Why is this useful for them?<textarea className={FIELD} rows={3} required maxLength={1000} value={reason} onChange={event => setReason(event.target.value)} /></label>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <button className={PRIMARY} disabled={members.loading || !!members.error || !reason.trim() || (!recipient && audience === "members") || extracting}>Preview sharing</button>
    </form>}
  </Modal>;
}

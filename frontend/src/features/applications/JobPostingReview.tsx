/**
 * Review views for structured posting suggestions returned by autofill. Keep
 * compensation bands and their source wording separate; only base-salary bands
 * offer a selection callback. Skills, qualifications, and responsibilities are
 * shown as they will be saved, and the author can remove items before saving.
 */
import { PostingHighlightsView } from "./PostingHighlightsView";
import { hasHighlights } from "./postingHighlightsModel";
import type { JobPostingDetails, PostingCompensationRange, PostingHighlights } from "./types";

/**
 * Format independently optional salary bounds without turning null into zero or inventing
 * a missing bound.
 */
function postedAmount(range: PostingCompensationRange) {
  const minimum = range.salary_min == null ? null : Number(range.salary_min).toLocaleString();
  const maximum = range.salary_max == null ? null : Number(range.salary_max).toLocaleString();
  if (minimum === null) return maximum === null ? "Amount not stated" : `Up to ${maximum}`;
  return maximum === null ? `From ${minimum}` : `${minimum} – ${maximum}`;
}

/**
 * Keep each posted compensation band, location scope, and evidence quote together.
 * Selection is available for base compensation and delegates the form update to onSelect.
 */
export function JobPostingCompensation({ details, onSelect }: {
  details: JobPostingDetails;
  onSelect: (range: PostingCompensationRange) => void;
}) {
  if (!details.compensation_ranges.length) return null;
  return <div role="group" aria-label="Posted compensation ranges" className="mb-4 space-y-3">
    {details.compensation_ranges.map((range, index) => <div key={index} className="rounded-lg border border-border p-3 text-sm">
      <p className="font-medium">{range.label}</p>
      <p>{range.salary_currency ?? "Currency not stated"} {postedAmount(range)} / {range.salary_period ?? "Period not stated"}</p>
      {range.locations.length > 0 && <p>Applies to: {range.locations.join("; ")}</p>}
      <p className="capitalize">{range.compensation_type} compensation</p>
      {range.compensation_type === "base" && <button type="button" onClick={() => onSelect(range)} className="mt-2 rounded border border-border px-3 py-1 hover:border-primary">Use this salary range</button>}
      {range.evidence.length > 0 && <details className="mt-2"><summary className="cursor-pointer">Source wording</summary>
        {range.evidence.map((quote, i) => <blockquote key={i} className="mt-2 border-l-2 border-border pl-3">{quote}</blockquote>)}
      </details>}
    </div>)}
    {details.compensation_ranges.some(range => range.compensation_type === "base" && !range.salary_period) &&
      <p className="text-sm text-muted-foreground">The posting does not explicitly state the salary period. Confirm a period before saving.</p>}
  </div>;
}

/**
 * Show what the posting asks for exactly as it will be saved, with remove buttons and,
 * after autofill, the posting's own wording for each qualification. Department and
 * location facts come from the current autofill only and are not saved.
 */
export function JobPostingReview({ details, highlights, onChange }: {
  details: JobPostingDetails | null;
  highlights: PostingHighlights | null;
  onChange: (next: PostingHighlights | null) => void;
}) {
  return <section aria-label="Posting details" className="space-y-4 rounded-xl border border-border p-4 text-sm">
    <h3 className="font-semibold">What they&rsquo;re looking for</h3>
    {details?.department && <p><strong>Department: </strong>{details.department}</p>}
    {details && details.locations.length > 0 && <p><strong>Job locations: </strong>{details.locations.join("; ")}</p>}
    {details && details.remote_eligibility.length > 0 && <p><strong>Remote eligibility: </strong>{details.remote_eligibility.join("; ")}</p>}
    {hasHighlights(highlights)
      ? <PostingHighlightsView highlights={highlights} onChange={(next) => onChange(hasHighlights(next) ? next : null)} />
      : <p className="text-muted-foreground">No skills or qualifications will be saved with this application.</p>}
    <p className="text-xs text-muted-foreground">These are saved with the application and shown in its preview. Remove anything that doesn&rsquo;t fit before saving.</p>
  </section>;
}

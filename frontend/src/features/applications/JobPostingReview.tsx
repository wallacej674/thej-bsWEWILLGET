/**
 * Review views for structured posting suggestions returned by autofill. Keep
 * compensation bands and their source wording separate; only base-salary bands
 * offer a selection callback. Locations, qualifications, and responsibilities
 * remain reviewable evidence, with persistence handled by the application form.
 */
import type { JobPostingDetails, PostingCompensationRange } from "./types";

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
 * Render extracted posting facts with required/preferred qualifiers and original
 * evidence. Structured review data is transient; the form controls what is saved.
 */
export function JobPostingReview({ details }: { details: JobPostingDetails }) {
  return <section aria-label="Posting details" className="space-y-4 rounded-lg border border-border p-4 text-sm">
    <h3 className="font-semibold">Details from the posting</h3>
    {details.department && <p><strong>Department: </strong>{details.department}</p>}
    {details.locations.length > 0 && <p><strong>Job locations: </strong>{details.locations.join("; ")}</p>}
    {details.remote_eligibility.length > 0 && <p><strong>Remote eligibility: </strong>{details.remote_eligibility.join("; ")}</p>}
    {(["required", "preferred", "unspecified"] as const).map(requirement => {
      const items = details.qualifications.filter(item => item.requirement === requirement);
      return items.length > 0 && <div key={requirement}>
        <h4 className="font-medium">{requirement === "unspecified" ? "Other qualifications" : `${requirement === "required" ? "Required" : "Preferred"} qualifications`}</h4>
        <ul className="list-disc space-y-2 pl-5">{items.map((item, index) => <li key={index}>{item.text}
          {item.evidence.length > 0 && <details><summary className="cursor-pointer text-muted-foreground">Source wording</summary>{item.evidence.map((quote, i) => <blockquote key={i}>{quote}</blockquote>)}</details>}
        </li>)}</ul>
      </div>;
    })}
    {details.responsibilities.length > 0 && <div><h4 className="font-medium">Responsibilities</h4>
      <ul className="list-disc pl-5">{details.responsibilities.map((text, index) => <li key={index}>{text}</li>)}</ul>
    </div>}
    <p className="text-muted-foreground">Review these suggestions before saving. Qualifications are kept in the job description; the structured review is available for this autofill session.</p>
  </section>;
}

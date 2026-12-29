/**
 * The selected posting, in the same frame as an application's preview: a tilting hero with
 * the company's initials, its level badge and when it went up; location, salary, work and
 * team; its deadline, or that it may be closed; what the posting asks for (read by AI, as autofill does for applications) above
 * the full description; and links to the posting, to "Add to my applications" and to the
 * details drawer with the résumé match. Content cross-fades with a blur when the selection
 * changes.
 */

import { useRef } from "react";
import { Link } from "react-router";
import { ExternalLink, MapPin, Plus } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

import { DeadlineBanner } from "../applications/DeadlineNote";
import { FullPosting, PostingHighlightsView } from "../applications/PostingHighlightsView";
import { deadlineNote } from "../applications/deadlineModel";
import { hasHighlights } from "../applications/postingHighlightsModel";
import { PreviewFact, PreviewHero, SECONDARY_ACTION } from "../applications/wall/previewParts";
import { EMPLOYMENT_LABELS } from "../applications/wall/wallModel";
import { ArrangementChip, Tag } from "../applications/wall/wallParts";
import { EASE_OUT, EYEBROW, PRIMARY_BUTTON } from "../dashboard/dashboardStyles";
import { LevelBadge, type PostingReading, ReadingNote } from "./jobsParts";
import { LEVEL_META, addApplicationLink, postedAgo, postedOn, postingSalary } from "./jobsModel";
import type { PostingDetail, PostingSummary } from "./types";

export function PostingPreview({
  posting,
  detail,
  error,
  reading,
  onOpen,
  onShare,
}: {
  posting: PostingSummary;
  /** Undefined while the description loads. */
  detail: PostingDetail | undefined;
  error: string | undefined;
  reading: PostingReading;
  /** Receives the "Open details" button so focus can return to it when details close. */
  onOpen(posting: PostingSummary, opener: HTMLElement | null): void;
  onShare?(posting: PostingSummary): void;
}) {
  const openButton = useRef<HTMLButtonElement>(null);
  const workKnown = posting.work_arrangement !== "unknown" || posting.employment_type !== "unknown";
  const salary = postingSalary(reading.insight);
  const highlights = reading.insight?.highlights;
  const deadline = deadlineNote(posting);

  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-card shadow-[var(--shadow-panel)]">
      <AnimatePresence mode="wait" initial={false}>
        <motion.section
          key={posting.id}
          aria-label={`${posting.title} at ${posting.company_name}`}
          initial={{ opacity: 0, y: 12, filter: "blur(8px)" }}
          animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
          exit={{ opacity: 0, y: -8, filter: "blur(6px)" }}
          transition={{ duration: 0.3, ease: EASE_OUT }}
        >
          <PreviewHero
            company={posting.company_name}
            role={posting.title}
            accent={LEVEL_META[posting.level].color}
            aside={
              <>
                <LevelBadge level={posting.level} />
                <span className="text-[11px] text-muted-foreground">
                  Posted {postedAgo(posting)} · {postedOn(posting)}
                </span>
              </>
            }
          />

          <dl className="grid grid-cols-2 gap-px border-b border-border bg-border/70">
            <PreviewFact label="Location" order={0}>
              <MapPin size={13} aria-hidden="true" className="flex-none text-muted-foreground" />
              <span className="truncate">{posting.location}</span>
            </PreviewFact>
            <PreviewFact label="Salary" order={1}>
              {salary ? (
                <span className="font-numeric">{salary}</span>
              ) : reading.reading ? (
                <span aria-label="Reading salary" className="h-3 w-20 animate-pulse rounded bg-secondary" />
              ) : (
                <span className="text-muted-foreground">Not listed</span>
              )}
            </PreviewFact>
            <PreviewFact label="Work" order={2}>
              <ArrangementChip arrangement={posting.work_arrangement} />
              {posting.employment_type !== "unknown" ? <Tag>{EMPLOYMENT_LABELS[posting.employment_type]}</Tag> : null}
              {workKnown ? null : <span className="text-muted-foreground">Not stated</span>}
            </PreviewFact>
            <PreviewFact label="Team" order={3}>
              <span className={`truncate ${posting.department ? "" : "text-muted-foreground"}`}>
                {posting.department ?? "Not stated"}
              </span>
            </PreviewFact>
          </dl>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.35, delay: 0.2 }}
            className="px-5 py-4"
          >
            {deadline ? (
              <div className="mb-4">
                <DeadlineBanner note={deadline} />
              </div>
            ) : null}
            <h3 className={EYEBROW}>About the role</h3>
            {error ? (
              <p className="mt-2 text-xs text-muted-foreground">{error}</p>
            ) : !detail ? (
              <div className="mt-3 space-y-2" aria-busy="true" aria-label="Loading description">
                {[92, 100, 85, 96, 60].map((width) => (
                  <div key={width} className="h-2.5 animate-pulse rounded bg-secondary" style={{ width: `${width}%` }} />
                ))}
              </div>
            ) : hasHighlights(highlights) ? (
              <div className="scrollbar-slim mt-3 max-h-[clamp(9rem,calc(100vh-44rem),26rem)] space-y-4 overflow-y-auto pr-2">
                <PostingHighlightsView highlights={highlights} limit={3} />
                {detail.description ? <FullPosting text={detail.description} /> : null}
              </div>
            ) : (
              <>
                <ReadingNote reading={reading} />
                <p className="scrollbar-slim mt-2 max-h-[clamp(7rem,calc(100vh-44rem),22rem)] overflow-y-auto whitespace-pre-line pr-2 text-[13px] leading-relaxed text-subtle">
                  {detail.description || "The board gave no description. Open the posting to read it."}
                </p>
              </>
            )}
          </motion.div>

          <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-border px-5 py-3">
            {onShare && <button type="button" className={SECONDARY_ACTION} onClick={() => onShare(posting)}>Share posting</button>}
            <a href={posting.url} target="_blank" rel="noreferrer" className={SECONDARY_ACTION}>
              Job posting <ExternalLink size={12} aria-hidden="true" />
            </a>
            <Link to={addApplicationLink(posting)} className={SECONDARY_ACTION}>
              <Plus size={12} aria-hidden="true" /> Add to my applications
            </Link>
            <button
              ref={openButton}
              type="button"
              aria-haspopup="dialog"
              onClick={() => onOpen(posting, openButton.current)}
              className={PRIMARY_BUTTON}
            >
              Open details
            </button>
          </footer>
        </motion.section>
      </AnimatePresence>
    </div>
  );
}

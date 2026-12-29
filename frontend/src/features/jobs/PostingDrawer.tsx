/**
 * A posting's details, opened from the Jobs preview, in the same slide-out frame as an
 * application's: any deadline, the facts, everything the posting asks for (read by AI), the full
 * description, and beside them the résumé tailor, which matches your résumé against this
 * posting. Closes on Escape or a click outside; the caller returns focus to what opened it.
 */

import { type ReactNode, useEffect } from "react";
import { Link } from "react-router";
import { ExternalLink, Plus, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

import type { ApiClient } from "../applications/api";
import { DeadlineBanner } from "../applications/DeadlineNote";
import { FullPosting, PostingHighlightsView } from "../applications/PostingHighlightsView";
import { deadlineNote } from "../applications/deadlineModel";
import { hasHighlights } from "../applications/postingHighlightsModel";
import { EMPLOYMENT_LABELS } from "../applications/wall/wallModel";
import { Monogram, Tag } from "../applications/wall/wallParts";
import { ARRANGEMENT_META } from "../dashboard/dashboardModel";
import { EYEBROW, PRIMARY_BUTTON } from "../dashboard/dashboardStyles";
import { avatarColor } from "../members/avatar";
import { Readiness, TailorPanel } from "../resume/ResumeTailorWorkspace";
import { LevelBadge, type PostingReading, ReadingNote } from "./jobsParts";
import { LEVEL_META, addApplicationLink, postedAgo, postedOn, postingSalary } from "./jobsModel";
import type { PostingDetail, PostingSummary } from "./types";
import { usePostingMatch } from "./usePostingMatch";

const SECONDARY_LINK =
  "inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50";

/** Your résumé match for this posting, in the Applications tailor's panel. */
function PostingTailor({
  client,
  workspaceId,
  postingId,
}: {
  client: ApiClient;
  workspaceId: string;
  postingId: string;
}) {
  const tailor = usePostingMatch(client, workspaceId, postingId);
  return <TailorPanel tailor={tailor} readiness={<Readiness tailor={tailor} />} />;
}

export function PostingDrawer({
  client,
  workspaceId,
  posting,
  detail,
  reading,
  onClose,
  onShare,
}: {
  client: ApiClient;
  workspaceId: string;
  /** The open posting, or null when closed. */
  posting: PostingSummary | null;
  detail: PostingDetail | undefined;
  reading: PostingReading;
  onClose(): void;
  onShare?(posting: PostingSummary): void;
}) {
  const open = posting !== null;

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [open, onClose]);

  const salary = postingSalary(reading.insight);
  const deadline = posting ? deadlineNote(posting) : null;
  const highlights = reading.insight?.highlights;

  return (
    <AnimatePresence>
      {posting ? (
        <motion.div key="posting-drawer" className="fixed inset-0 z-[90]" initial="closed" animate="open" exit="closed">
          <motion.button
            type="button"
            tabIndex={-1}
            aria-label="Close details"
            onClick={onClose}
            className="absolute inset-0 cursor-default bg-black/35 backdrop-blur-[2px] dark:bg-black/60"
            variants={{ open: { opacity: 1 }, closed: { opacity: 0 } }}
            transition={{ duration: 0.25 }}
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="posting-drawer-title"
            variants={{ open: { x: 0 }, closed: { x: "100%" } }}
            transition={{ type: "spring", stiffness: 320, damping: 34 }}
            className="absolute inset-y-0 right-0 flex w-full max-w-[1120px] flex-col border-l border-border bg-card text-foreground shadow-[var(--shadow-raised)]"
          >
            <header className="relative overflow-hidden border-b border-border p-6">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0"
                style={{
                  background: `radial-gradient(70% 120% at 0% 0%, ${avatarColor(posting.company_name)}2e, transparent 70%)`,
                }}
              />
              <div className="relative flex items-start gap-4">
                <Monogram name={posting.company_name} size={56} />
                <div className="min-w-0 flex-1">
                  <h2
                    id="posting-drawer-title"
                    className="font-display text-xl font-semibold leading-tight text-foreground"
                  >
                    {posting.company_name}
                  </h2>
                  <p className="mt-0.5 text-sm text-subtle">{posting.title}</p>
                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                    <LevelBadge level={posting.level} />
                    {posting.work_arrangement !== "unknown" ? (
                      <Tag>{ARRANGEMENT_META[posting.work_arrangement].label}</Tag>
                    ) : null}
                    {posting.employment_type !== "unknown" ? (
                      <Tag>{EMPLOYMENT_LABELS[posting.employment_type]}</Tag>
                    ) : null}
                  </div>
                </div>
                <button
                  type="button"
                  autoFocus
                  onClick={onClose}
                  aria-label="Close"
                  className="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                >
                  <X size={16} />
                </button>
              </div>
            </header>

            <div className="grid min-h-0 flex-1 overflow-y-auto lg:grid-cols-[400px_minmax(0,1fr)] lg:overflow-hidden">
              <div className="border-border p-6 lg:overflow-y-auto lg:border-r">
                {deadline ? (
                  <div className="mb-5">
                    <DeadlineBanner note={deadline} />
                  </div>
                ) : null}
                <dl className="grid grid-cols-2 gap-x-6 gap-y-4 text-sm">
                  {(
                    [
                      ["Location", posting.location || "Not stated"],
                      ["Salary", salary ?? (reading.reading ? "Reading…" : "Not listed")],
                      ["Level", LEVEL_META[posting.level].label],
                      ["Team", posting.department ?? "Not stated"],
                      ["Posted", `${postedOn(posting)} · ${postedAgo(posting)}`],
                    ] as [string, ReactNode][]
                  ).map(([label, value], index) => (
                    <motion.div
                      key={label}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.3, delay: 0.12 + index * 0.04 }}
                    >
                      <dt className={EYEBROW}>{label}</dt>
                      <dd className="mt-1 text-foreground">{value}</dd>
                    </motion.div>
                  ))}
                </dl>
                <motion.section
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3, delay: 0.36 }}
                  className="mt-7"
                >
                  <h3 className={`${EYEBROW} mb-3`}>What they&rsquo;re looking for</h3>
                  {hasHighlights(highlights) ? (
                    <PostingHighlightsView highlights={highlights} />
                  ) : reading.reading || reading.problem ? (
                    <ReadingNote reading={reading} />
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      {reading.insight === undefined
                        ? "Not read yet."
                        : "The posting doesn't list specific skills or qualifications."}
                    </p>
                  )}
                </motion.section>
                <motion.section
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3, delay: 0.44 }}
                  className="mt-6"
                >
                  <h3 className={`${EYEBROW} mb-2`}>Job description</h3>
                  {!detail ? (
                    <div className="space-y-2" aria-busy="true" aria-label="Loading description">
                      {[92, 100, 85, 96, 60].map((width) => (
                        <div
                          key={width}
                          className="h-2.5 animate-pulse rounded bg-secondary"
                          style={{ width: `${width}%` }}
                        />
                      ))}
                    </div>
                  ) : hasHighlights(highlights) && detail.description ? (
                    <FullPosting text={detail.description} />
                  ) : (
                    <p className="whitespace-pre-line text-sm leading-relaxed text-subtle">
                      {detail.description || "The board gave no description. Open the posting to read it."}
                    </p>
                  )}
                </motion.section>
              </div>
              <div className="flex min-h-0 flex-col border-t border-border bg-background/50 lg:border-t-0">
                <PostingTailor client={client} workspaceId={workspaceId} postingId={posting.id} />
              </div>
            </div>

            <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-border p-4">
              {onShare && <button type="button" className={SECONDARY_LINK} onClick={() => onShare(posting)}>Share posting</button>}
              <a href={posting.url} target="_blank" rel="noreferrer" className={SECONDARY_LINK}>
                Job posting <ExternalLink size={12} />
              </a>
              <Link to={addApplicationLink(posting)} className={PRIMARY_BUTTON}>
                <Plus size={13} aria-hidden="true" /> Add to my applications
              </Link>
            </footer>
          </motion.aside>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

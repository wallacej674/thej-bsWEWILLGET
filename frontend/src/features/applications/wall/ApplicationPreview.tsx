/**
 * The selected application's posting, shown beside the list on wide screens: a tilting
 * hero with the company's initials in its colour, key facts (including who found it when
 * it came from a teammate, and how many teammates applied), what the posting asks for
 * (skill chips and the top few qualifications, with the full text folded away) or else
 * the saved description, notes, and links to the posting, the edit form (author only),
 * the caller's actions ("I applied too", "Not for me") and the details drawer.
 * Content cross-fades with a blur when the selection changes.
 */

import { type MouseEvent, type ReactNode, useRef } from "react";
import { Link } from "react-router";
import { ExternalLink, MapPin, Pencil } from "lucide-react";
import { AnimatePresence, motion, useMotionValue, useReducedMotion, useSpring } from "motion/react";

import { STATUS_META } from "../../dashboard/dashboardModel";
import { EASE_OUT, EYEBROW, PRIMARY_BUTTON } from "../../dashboard/dashboardStyles";
import { avatarColor, initials } from "../../members/avatar";
import { FullPosting, PostingHighlightsView } from "../PostingHighlightsView";
import { hasHighlights } from "../postingHighlightsModel";
import type { JobApplication } from "../types";
import { EMPLOYMENT_LABELS, appliedOn, compactSalary, sentAgo } from "./wallModel";
import { ArrangementChip, OwnerAvatar, StatusBadge, Tag } from "./wallParts";

const MAX_TILT_DEGREES = 5;

const SECONDARY_ACTION =
  "inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-subtle transition-colors hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:cursor-not-allowed disabled:opacity-50";

/** One labelled fact; facts settle in one after another when the preview changes. */
function Fact({ label, order, children }: { label: string; order: number; children: ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: EASE_OUT, delay: 0.08 + order * 0.04 }}
      className="bg-card px-5 py-3"
    >
      <dt className={EYEBROW}>{label}</dt>
      <dd className="mt-1 flex min-w-0 items-center gap-2 text-sm text-foreground">{children}</dd>
    </motion.div>
  );
}

export function ApplicationPreview({
  application,
  canEdit,
  onOpen,
  actions,
}: {
  application: JobApplication;
  canEdit: boolean;
  /** Receives the "Open details" button so focus can return to it when details close. */
  onOpen(application: JobApplication, opener: HTMLElement | null): void;
  /** Extra footer actions, placed before "Open details". */
  actions?: ReactNode;
}) {
  const openButton = useRef<HTMLButtonElement>(null);
  const reduce = useReducedMotion();
  const tiltX = useMotionValue(0);
  const tiltY = useMotionValue(0);
  const rotateX = useSpring(tiltX, { stiffness: 200, damping: 18 });
  const rotateY = useSpring(tiltY, { stiffness: 200, damping: 18 });
  const color = avatarColor(application.company_name);
  const status = STATUS_META[application.status];
  const salary = compactSalary(application);
  const workKnown = application.work_arrangement !== "unknown" || application.employment_type !== "unknown";

  const tilt = (event: MouseEvent<HTMLDivElement>) => {
    if (reduce) return;
    const rect = event.currentTarget.getBoundingClientRect();
    tiltY.set(((event.clientX - rect.left) / rect.width - 0.5) * MAX_TILT_DEGREES);
    tiltX.set(-((event.clientY - rect.top) / rect.height - 0.5) * MAX_TILT_DEGREES);
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-card shadow-[var(--shadow-panel)]">
      <AnimatePresence mode="wait" initial={false}>
        <motion.section
          key={application.id}
          aria-label={`${application.company_name} preview`}
          initial={{ opacity: 0, y: 12, filter: "blur(8px)" }}
          animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
          exit={{ opacity: 0, y: -8, filter: "blur(6px)" }}
          transition={{ duration: 0.3, ease: EASE_OUT }}
        >
          <div style={{ perspective: 900 }}>
            <motion.div
              onMouseMove={tilt}
              onMouseLeave={() => {
                tiltX.set(0);
                tiltY.set(0);
              }}
              style={{ rotateX, rotateY }}
              className="relative overflow-hidden border-b border-border px-5 pb-5 pt-6"
            >
              <span
                aria-hidden="true"
                className="absolute inset-0"
                style={{
                  background: `radial-gradient(120% 130% at 12% 0%, ${color}38, transparent 62%), var(--card)`,
                }}
              />
              <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1" style={{ background: status.color }} />
              <div className="relative flex items-start justify-between gap-4">
                <motion.span
                  aria-hidden="true"
                  initial={{ scale: 0.6, rotate: -10, opacity: 0 }}
                  animate={{ scale: 1, rotate: 0, opacity: 1 }}
                  transition={{ type: "spring", stiffness: 260, damping: 17, delay: 0.05 }}
                  className="font-display text-[4.25rem] font-bold leading-none tracking-[-0.04em]"
                  style={{ color }}
                >
                  {initials(application.company_name)}
                </motion.span>
                <div className="flex flex-col items-end gap-2 text-right">
                  <StatusBadge status={application.status} />
                  <span className="text-[11px] text-muted-foreground">
                    Applied {sentAgo(application.application_date)} · {appliedOn(application.application_date)}
                  </span>
                </div>
              </div>
              <h2 className="font-display relative mt-3 text-xl font-semibold tracking-tight text-foreground">
                {application.company_name}
              </h2>
              <p className="relative mt-0.5 text-sm text-subtle">{application.job_title}</p>
            </motion.div>
          </div>

          <dl className="grid grid-cols-2 gap-px border-b border-border bg-border/70">
            <Fact label="Location" order={0}>
              <MapPin size={13} aria-hidden="true" className="flex-none text-muted-foreground" />
              <span className="truncate">{application.location || "Not set"}</span>
            </Fact>
            <Fact label="Salary" order={1}>
              <span className="font-numeric">{salary ?? "Not listed"}</span>
            </Fact>
            <Fact label="Work" order={2}>
              <ArrangementChip arrangement={application.work_arrangement} />
              {application.employment_type !== "unknown" ? (
                <Tag>{EMPLOYMENT_LABELS[application.employment_type]}</Tag>
              ) : null}
              {workKnown ? null : <span className="text-muted-foreground">Not set</span>}
            </Fact>
            <Fact label="Logged by" order={3}>
              <OwnerAvatar owner={application.owner} size={20} />
              <span className="truncate">{application.owner.display_name}</span>
              {application.found_by ? (
                <span className="truncate text-xs text-muted-foreground">
                  · found by {application.found_by.display_name}
                </span>
              ) : null}
              {(application.applicant_count ?? 0) > 1 ? (
                <span className="truncate text-xs text-muted-foreground">
                  · {application.applicant_count} teammates applied
                </span>
              ) : null}
            </Fact>
          </dl>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.35, delay: 0.2 }}
            className="px-5 py-4"
          >
            <h3 className={EYEBROW}>About the role</h3>
            {hasHighlights(application.posting_highlights) ? (
              <div className="scrollbar-slim mt-3 max-h-[clamp(9rem,calc(100vh-44rem),26rem)] space-y-4 overflow-y-auto pr-2">
                <PostingHighlightsView highlights={application.posting_highlights} limit={3} />
                {application.job_description ? <FullPosting text={application.job_description} /> : null}
              </div>
            ) : application.job_description ? (
              <p className="scrollbar-slim mt-2 max-h-[clamp(7rem,calc(100vh-44rem),22rem)] overflow-y-auto whitespace-pre-line pr-2 text-[13px] leading-relaxed text-subtle">
                {application.job_description}
              </p>
            ) : (
              <p className="mt-2 text-xs text-muted-foreground">No description saved for this posting yet.</p>
            )}
            {application.notes ? (
              <>
                <h3 className={`${EYEBROW} mt-4`}>Notes</h3>
                <p className="mt-2 whitespace-pre-line text-[13px] leading-relaxed text-subtle">{application.notes}</p>
              </>
            ) : null}
          </motion.div>

          <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-border px-5 py-3">
            {application.job_posting_url ? (
              <a href={application.job_posting_url} target="_blank" rel="noreferrer" className={SECONDARY_ACTION}>
                Job posting <ExternalLink size={12} aria-hidden="true" />
              </a>
            ) : null}
            {canEdit ? (
              <Link to={`/applications/${application.id}/edit`} className={SECONDARY_ACTION}>
                <Pencil size={12} aria-hidden="true" /> Edit
              </Link>
            ) : null}
            {actions}
            <button
              ref={openButton}
              type="button"
              aria-haspopup="dialog"
              onClick={() => onOpen(application, openButton.current)}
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

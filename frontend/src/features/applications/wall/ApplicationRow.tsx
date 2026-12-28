/**
 * One application in the Applications list: company monogram, role, when it was sent and
 * salary, with a status-coloured edge, a "Not applied" or "Passed" pill on teammates'
 * postings you haven't recorded, any deadline, and how many teammates applied when the list
 * knows. Where the preview is shown (wide screens) a click previews the posting
 * and a double-click opens the details drawer; otherwise a click opens the drawer directly
 * and the row also spells out the status.
 */

import { forwardRef, useRef } from "react";
import { ChevronRight } from "lucide-react";
import { motion } from "motion/react";

import { STATUS_META } from "../../dashboard/dashboardModel";
import { EASE_OUT } from "../../dashboard/dashboardStyles";
import { DeadlineTag } from "../DeadlineNote";
import type { DeadlineNote } from "../deadlineModel";
import type { JobApplication } from "../types";
import { type PostingMarker, compactSalary, sentAgo } from "./wallModel";
import { Monogram, NewPill, PostingMarkerPill } from "./wallParts";

interface ApplicationRowProps {
  application: JobApplication;
  /** Position on the page, used to stagger the entrance. */
  index: number;
  newest: boolean;
  /** Marks a teammate's posting you have no record of; null for none. */
  marker: PostingMarker;
  /** What to say about the posting's deadline; null for nothing. */
  deadline: DeadlineNote | null;
  /** True when a click previews the row beside the list instead of opening the drawer. */
  previews: boolean;
  selected: boolean;
  onActivate(application: JobApplication, row: HTMLElement | null): void;
  /** Receives the row too, so focus can return to it when details close. */
  onOpen(application: JobApplication, opener: HTMLElement | null): void;
}

/**
 * Forwards its ref to the list item so AnimatePresence's "popLayout" mode can measure rows
 * as they leave.
 */
export const ApplicationRow = forwardRef<HTMLLIElement, ApplicationRowProps>(function ApplicationRow(
  { application, index, newest, marker, deadline, previews, selected, onActivate, onOpen },
  itemRef,
) {
  const button = useRef<HTMLButtonElement>(null);
  const status = STATUS_META[application.status];
  const salary = compactSalary(application);
  const ago = sentAgo(application.application_date);
  const highlighted = previews && selected;
  const applicants = application.applicant_count ?? 0;
  const applicantsLabel = applicants > 1 ? `${applicants} teammates applied` : "";

  return (
    <motion.li
      ref={itemRef}
      layout
      initial={{ opacity: 0, y: 10, filter: "blur(5px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      exit={{ opacity: 0, scale: 0.96, filter: "blur(4px)" }}
      transition={{ duration: 0.4, ease: EASE_OUT, delay: Math.min(index, 20) * 0.03 }}
      className="relative"
    >
      {highlighted ? (
        <motion.span
          layoutId="application-row-selection"
          aria-hidden="true"
          className="absolute inset-0 rounded-xl border border-primary/35 bg-accent shadow-[var(--shadow-raised)]"
          transition={{ type: "spring", stiffness: 420, damping: 34 }}
        />
      ) : null}
      <button
        ref={button}
        type="button"
        data-row-id={application.id}
        aria-current={highlighted ? "true" : undefined}
        aria-haspopup={previews ? undefined : "dialog"}
        aria-label={`${application.company_name}, ${application.job_title}. ${status.label}, sent ${ago}.${
          marker === "not_applied" ? " You haven't applied." : marker === "passed" ? " You passed on it." : ""
        }${deadline ? ` ${deadline.label}.` : ""}${applicantsLabel ? ` ${applicantsLabel}.` : ""} ${previews ? "Show preview" : "Open details"}`}
        onClick={() => onActivate(application, button.current)}
        onDoubleClick={previews ? () => onOpen(application, button.current) : undefined}
        className={`group relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 ${
          highlighted ? "" : "hover:bg-secondary/70"
        }`}
      >
        <span
          aria-hidden="true"
          className="absolute inset-y-2.5 left-0 w-[3px] rounded-r-full transition-transform duration-300 ease-out"
          style={{ background: status.color, transform: `scaleY(${highlighted ? 1 : 0.4})` }}
        />
        <span
          aria-hidden="true"
          className="transition-transform duration-300 ease-out group-hover:-rotate-6 group-hover:scale-110"
        >
          <Monogram name={application.company_name} size={36} />
        </span>
        <span aria-hidden="true" className="min-w-0 flex-1">
          {/* On a narrow row the tag wraps below the company instead of squeezing it out. */}
          <span className={`flex items-center gap-x-2 gap-y-1 ${deadline ? "flex-wrap" : ""}`}>
            <span className="max-w-full truncate text-sm font-semibold text-foreground">{application.company_name}</span>
            {newest ? <NewPill /> : null}
            {marker ? <PostingMarkerPill marker={marker} /> : null}
            {deadline ? <DeadlineTag note={deadline} /> : null}
          </span>
          <span className="block truncate text-xs text-subtle">
            {application.job_title}
            {applicantsLabel ? <span className="text-muted-foreground"> · {applicantsLabel}</span> : null}
          </span>
        </span>
        <span aria-hidden="true" className="flex flex-none flex-col items-end gap-1">
          <span className="text-[10px] text-muted-foreground">{ago}</span>
          {previews ? null : (
            <span className="inline-flex items-center gap-1 text-[10px] font-medium" style={{ color: status.color }}>
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: status.color }} />
              {status.label}
            </span>
          )}
          {salary ? <span className="font-numeric text-[11px] text-foreground">{salary}</span> : null}
        </span>
        {previews ? (
          <ChevronRight
            size={14}
            aria-hidden="true"
            className={`flex-none transition-all duration-300 ${
              highlighted
                ? "translate-x-0 text-primary opacity-100"
                : "-translate-x-1 text-muted-foreground opacity-0 group-hover:translate-x-0 group-hover:opacity-100"
            }`}
          />
        ) : null}
      </button>
    </motion.li>
  );
});

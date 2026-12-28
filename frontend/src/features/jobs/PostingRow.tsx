/**
 * One posting in the Jobs list, built like an application row: company monogram, company
 * and role (with where it is), any deadline, when it went up, and its level, with a
 * level-coloured edge.
 * Where the preview is shown (wide screens) a click previews the posting; otherwise a
 * click opens its details in place of the list.
 */

import { forwardRef } from "react";
import { ChevronRight } from "lucide-react";
import { motion } from "motion/react";

import { DeadlineTag } from "../applications/DeadlineNote";
import { deadlineNote } from "../applications/deadlineModel";
import { Monogram } from "../applications/wall/wallParts";
import { EASE_OUT } from "../dashboard/dashboardStyles";
import { LEVEL_META, postedAgo } from "./jobsModel";
import type { PostingSummary } from "./types";

interface PostingRowProps {
  posting: PostingSummary;
  /** Position on the page, used to stagger the entrance. */
  index: number;
  /** True when a click previews the row beside the list instead of opening it. */
  previews: boolean;
  selected: boolean;
  onActivate(posting: PostingSummary): void;
}

/**
 * Forwards its ref to the list item so AnimatePresence's "popLayout" mode can measure rows
 * as they leave.
 */
export const PostingRow = forwardRef<HTMLLIElement, PostingRowProps>(function PostingRow(
  { posting, index, previews, selected, onActivate },
  itemRef,
) {
  const level = LEVEL_META[posting.level];
  const ago = postedAgo(posting);
  const deadline = deadlineNote(posting);
  const highlighted = previews && selected;
  const levelKnown = posting.level !== "unspecified";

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
          layoutId="posting-row-selection"
          aria-hidden="true"
          className="absolute inset-0 rounded-xl border border-primary/35 bg-accent shadow-[var(--shadow-raised)]"
          transition={{ type: "spring", stiffness: 420, damping: 34 }}
        />
      ) : null}
      <button
        type="button"
        data-row-id={posting.id}
        aria-current={highlighted ? "true" : undefined}
        aria-label={`${posting.company_name}, ${posting.title}, ${posting.location}. ${level.label}, posted ${ago}. ${deadline ? `${deadline.label}. ` : ""}${
          previews ? "Show preview" : "Open details"
        }`}
        onClick={() => onActivate(posting)}
        className={`group relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 ${
          highlighted ? "" : "hover:bg-secondary/70"
        }`}
      >
        <span
          aria-hidden="true"
          className="absolute inset-y-2.5 left-0 w-[3px] rounded-r-full transition-transform duration-300 ease-out"
          style={{ background: level.color, transform: `scaleY(${highlighted ? 1 : 0.4})` }}
        />
        <span
          aria-hidden="true"
          className="transition-transform duration-300 ease-out group-hover:-rotate-6 group-hover:scale-110"
        >
          <Monogram name={posting.company_name} size={36} />
        </span>
        <span aria-hidden="true" className="min-w-0 flex-1">
          {/* On a narrow row the tag wraps below the company instead of squeezing it out. */}
          <span className={`flex items-center gap-x-2 gap-y-1 ${deadline ? "flex-wrap" : ""}`}>
            <span className="max-w-full truncate text-sm font-semibold text-foreground">{posting.company_name}</span>
            {deadline ? <DeadlineTag note={deadline} /> : null}
          </span>
          <span className="block truncate text-xs text-subtle">
            {posting.title}
            <span className="text-muted-foreground"> · {posting.location}</span>
          </span>
        </span>
        <span aria-hidden="true" className="flex flex-none flex-col items-end gap-1">
          <span className="text-[10px] text-muted-foreground">{ago}</span>
          {levelKnown ? (
            <span className="inline-flex items-center gap-1 text-[10px] font-medium" style={{ color: level.color }}>
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: level.color }} />
              {level.label}
            </span>
          ) : null}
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

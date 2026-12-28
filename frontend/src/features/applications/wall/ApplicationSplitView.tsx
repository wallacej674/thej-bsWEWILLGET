/**
 * The Applications list beside a sticky preview of the selected posting. On wide screens a
 * click or ↑/↓ moves the preview and "Open details" (or a double-click) opens the drawer;
 * below the lg breakpoint there is no preview, so a row opens the drawer directly.
 * Teammates' postings you haven't recorded are marked, and their preview offers "I applied
 * too" when the caller supports it.
 */

import { type KeyboardEvent, type ReactNode, useRef, useState } from "react";
import { AnimatePresence } from "motion/react";

import type { DeadlineNote } from "../deadlineModel";
import type { JobApplication } from "../types";
import { ApplicationPreview } from "./ApplicationPreview";
import { ApplicationRow } from "./ApplicationRow";
import type { PostingMarker } from "./wallModel";
import { useMediaQuery } from "./useMediaQuery";

/**
 * Shared with the loading skeleton so placeholders sit where content will land. The
 * minmax(0, …) tracks let truncated titles shrink instead of widening the page.
 */
export const SPLIT_LAYOUT =
  "grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:items-start";

// Tailwind's lg breakpoint, where the preview column appears.
const WIDE = "(min-width: 64rem)";

export function ApplicationSplitView({
  applications,
  newestFirst,
  canEdit,
  marker,
  deadline,
  renderActions,
  onOpen,
}: {
  applications: JobApplication[];
  /** True when the first item is the newest application (default ordering, page 1). */
  newestFirst: boolean;
  canEdit(application: JobApplication): boolean;
  /** The row pill for a teammate's posting you have no record of. */
  marker(application: JobApplication): PostingMarker;
  /** What to say about the posting's deadline, on the row and in the preview. */
  deadline(application: JobApplication): DeadlineNote | null;
  /** Extra preview actions ("I applied too", "Not for me") for one application. */
  renderActions?(application: JobApplication): ReactNode;
  onOpen(application: JobApplication, opener: HTMLElement | null): void;
}) {
  const previews = useMediaQuery(WIDE);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const list = useRef<HTMLUListElement>(null);
  // Filtering or paging can remove the selection; fall back to the first row on the page.
  const selected = applications.find((item) => item.id === selectedId) ?? applications[0];

  const activate = (application: JobApplication, row: HTMLElement | null) => {
    if (previews) setSelectedId(application.id);
    else onOpen(application, row);
  };

  // ↑/↓ move focus between rows, and the preview follows it.
  const walk = (event: KeyboardEvent<HTMLUListElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const rows = Array.from(list.current?.querySelectorAll<HTMLButtonElement>("button[data-row-id]") ?? []);
    const at = rows.findIndex((row) => row === document.activeElement);
    const next = rows[Math.min(rows.length - 1, Math.max(0, at + (event.key === "ArrowDown" ? 1 : -1)))];
    if (!next) return;
    event.preventDefault();
    next.focus();
    if (previews) setSelectedId(next.dataset.rowId ?? null);
  };

  return (
    <div className={SPLIT_LAYOUT}>
      <ul ref={list} aria-label="Applications" onKeyDown={walk} className="flex flex-col gap-1">
        <AnimatePresence mode="popLayout">
          {applications.map((application, index) => (
            <ApplicationRow
              key={application.id}
              application={application}
              index={index}
              newest={newestFirst && index === 0}
              marker={marker(application)}
              deadline={deadline(application)}
              previews={previews}
              selected={application.id === selected?.id}
              onActivate={activate}
              onOpen={onOpen}
            />
          ))}
        </AnimatePresence>
      </ul>
      {previews && selected ? (
        <div className="sticky top-6">
          <ApplicationPreview
            application={selected}
            canEdit={canEdit(selected)}
            deadline={deadline(selected)}
            onOpen={onOpen}
            actions={renderActions?.(selected)}
          />
        </div>
      ) : null}
    </div>
  );
}

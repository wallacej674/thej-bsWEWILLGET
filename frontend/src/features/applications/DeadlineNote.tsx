/**
 * A posting's deadline as Jobs and Applications show it: a small tag beside a company's
 * name in the lists, and a sentence in the previews and details.
 */

import { CalendarClock } from "lucide-react";

import type { DeadlineNote } from "./deadlineModel";

/** "Apply by Jan 15", "Deadline passed", "May be closed"…, beside a company's name. */
export function DeadlineTag({ note }: { note: DeadlineNote }) {
  return (
    <span
      className={`inline-flex flex-none items-center gap-1 whitespace-nowrap rounded border px-1.5 py-px text-[10px] font-medium ${
        note.tone === "warn"
          ? "border-warning/35 bg-warning/10 text-warning"
          : "border-border bg-secondary/60 text-subtle"
      }`}
    >
      <CalendarClock size={10} aria-hidden="true" />
      {note.label}
    </span>
  );
}

/** The same, with what to know about it, in previews and details. */
export function DeadlineBanner({ note }: { note: DeadlineNote }) {
  return (
    <p
      className={`flex items-start gap-2 rounded-xl border px-3 py-2 text-xs leading-relaxed ${
        note.tone === "warn" ? "border-warning/35 bg-warning/10 text-foreground" : "border-border bg-secondary/50 text-subtle"
      }`}
    >
      <CalendarClock
        size={13}
        aria-hidden="true"
        className={`mt-0.5 flex-none ${note.tone === "warn" ? "text-warning" : "text-muted-foreground"}`}
      />
      <span>
        <strong className="font-semibold text-foreground">{note.label}.</strong> {note.detail}
      </span>
    </p>
  );
}

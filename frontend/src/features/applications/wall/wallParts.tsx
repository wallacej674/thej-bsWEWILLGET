/**
 * Small shared wall visuals: company monograms, owner avatars, status badges, and tags.
 * Uses common avatar and dashboard metadata so names and colors stay consistent.
 */

import type { ReactNode } from "react";

import { ARRANGEMENT_META, STATUS_META } from "../../dashboard/dashboardModel";
import { avatarColor, initials } from "../../members/avatar";
import type { ApplicationStatus, OwnerSummary, WorkArrangement } from "../types";

/** Company initials on a tile tinted with the company's colour. */
export function Monogram({ name, size = 40 }: { name: string; size?: number }) {
  const color = avatarColor(name);
  return (
    <span
      aria-hidden="true"
      className="font-display inline-flex flex-none items-center justify-center rounded-lg border font-semibold"
      style={{
        width: size,
        height: size,
        fontSize: Math.round(size * 0.36),
        color,
        background: `${color}1f`,
        borderColor: `${color}55`,
      }}
    >
      {initials(name)}
    </span>
  );
}

/**
 * Use the owner ID for stable color and the display name for initials and accessible
 * context.
 */
export function OwnerAvatar({ owner, size = 22 }: { owner: OwnerSummary; size?: number }) {
  return (
    <span
      aria-hidden="true"
      className="inline-flex flex-none items-center justify-center rounded-full font-semibold text-white"
      style={{
        width: size,
        height: size,
        fontSize: Math.round(size * 0.38),
        background: avatarColor(owner.id),
      }}
    >
      {initials(owner.display_name)}
    </span>
  );
}

/**
 * Render a status with the same labels/colors as the dashboard to avoid contradictory
 * presentation.
 */
export function StatusBadge({ status }: { status: ApplicationStatus }) {
  const { label, color } = STATUS_META[status];
  return (
    <span
      className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-medium"
      style={{ color, borderColor: `${color}55`, background: `${color}14` }}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

/**
 * Work arrangement as a dotted chip; renders nothing for "unknown" so an unset value is
 * not presented as a fact.
 */
export function ArrangementChip({ arrangement }: { arrangement: WorkArrangement }) {
  if (arrangement === "unknown") return null;
  const { label, color } = ARRANGEMENT_META[arrangement];
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-border bg-secondary/60 px-2 py-0.5 text-[11px] text-subtle">
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

/** Pulsing marker for the newest application; the pulse stops for reduced motion. */
/** Marks a teammate's posting you haven't applied to yet, or passed on. */
export function PostingMarkerPill({ marker }: { marker: "not_applied" | "passed" }) {
  return (
    <span className="inline-flex flex-none items-center rounded-full border border-border px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
      {marker === "passed" ? "Passed" : "Not applied"}
    </span>
  );
}

export function NewPill() {
  return (
    <span className="inline-flex flex-none items-center gap-1 rounded-full bg-primary/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.14em] text-primary">
      <span aria-hidden="true" className="relative flex h-1.5 w-1.5">
        <span className="absolute inset-0 animate-ping rounded-full bg-primary opacity-60 motion-reduce:hidden" />
        <span className="relative h-1.5 w-1.5 rounded-full bg-primary" />
      </span>
      New
    </span>
  );
}

/**
 * Apply shared compact tag styling to caller-provided content.
 */
export function Tag({ children }: { children: ReactNode }) {
  return (
    <span className="whitespace-nowrap rounded border border-border bg-secondary/60 px-1.5 py-0.5 text-[11px] text-subtle">
      {children}
    </span>
  );
}

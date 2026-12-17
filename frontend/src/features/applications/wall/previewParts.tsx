/**
 * The frame shared by the wide-screen previews on Applications and Jobs: a hero that tilts
 * toward the pointer, with the company's initials in its colour, an accent bar, the
 * company and role, plus labelled facts that settle in one after another. Keeping one
 * frame keeps the two pages looking the same.
 */

import { type MouseEvent, type ReactNode } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring } from "motion/react";

import { EASE_OUT, EYEBROW } from "../../dashboard/dashboardStyles";
import { avatarColor, initials } from "../../members/avatar";

const MAX_TILT_DEGREES = 5;

export const SECONDARY_ACTION =
  "inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-subtle transition-colors hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:cursor-not-allowed disabled:opacity-50";

/** One labelled fact; facts settle in one after another when the preview changes. */
export function PreviewFact({ label, order, children }: { label: string; order: number; children: ReactNode }) {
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

/**
 * The top of a preview: initials and a soft glow in the company's colour, an accent bar
 * (status on Applications, level on Jobs), what goes top right, then company and role.
 */
export function PreviewHero({
  company,
  role,
  accent,
  aside,
}: {
  company: string;
  role: string;
  /** Colour of the bar along the top edge. */
  accent: string;
  /** Badge and date, top right. */
  aside: ReactNode;
}) {
  const reduce = useReducedMotion();
  const tiltX = useMotionValue(0);
  const tiltY = useMotionValue(0);
  const rotateX = useSpring(tiltX, { stiffness: 200, damping: 18 });
  const rotateY = useSpring(tiltY, { stiffness: 200, damping: 18 });
  const color = avatarColor(company);

  const tilt = (event: MouseEvent<HTMLDivElement>) => {
    if (reduce) return;
    const rect = event.currentTarget.getBoundingClientRect();
    tiltY.set(((event.clientX - rect.left) / rect.width - 0.5) * MAX_TILT_DEGREES);
    tiltX.set(-((event.clientY - rect.top) / rect.height - 0.5) * MAX_TILT_DEGREES);
  };

  return (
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
        <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1" style={{ background: accent }} />
        <div className="relative flex items-start justify-between gap-4">
          <motion.span
            aria-hidden="true"
            initial={{ scale: 0.6, rotate: -10, opacity: 0 }}
            animate={{ scale: 1, rotate: 0, opacity: 1 }}
            transition={{ type: "spring", stiffness: 260, damping: 17, delay: 0.05 }}
            className="font-display text-[4.25rem] font-bold leading-none tracking-[-0.04em]"
            style={{ color }}
          >
            {initials(company)}
          </motion.span>
          <div className="flex flex-col items-end gap-2 text-right">{aside}</div>
        </div>
        <h2 className="font-display relative mt-3 text-xl font-semibold tracking-tight text-foreground">{company}</h2>
        <p className="relative mt-0.5 text-sm text-subtle">{role}</p>
      </motion.div>
    </div>
  );
}

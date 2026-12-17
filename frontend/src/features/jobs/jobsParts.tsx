/**
 * Small pieces the Jobs preview and details drawer share: the level badge, and the note
 * shown while AI reads a posting (or when it couldn't).
 */

import { RefreshCw, Sparkles } from "lucide-react";
import { motion } from "motion/react";

import { LEVEL_META } from "./jobsModel";
import type { PostingInsight, PostingLevel } from "./types";

/** Where AI's reading of a posting stands, as the Jobs page tracks it. */
export interface PostingReading {
  /** Undefined until known; null when the posting hasn't been read. */
  insight: PostingInsight | null | undefined;
  /** True while AI is reading the posting. */
  reading: boolean;
  problem: { message: string; retry: boolean } | null;
  retry(): void;
}

/** A level in the colours an application's status badge uses for its status. */
export function LevelBadge({ level }: { level: PostingLevel }) {
  const { label, color } = LEVEL_META[level];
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

/** "Reading the posting with AI…" with placeholder chips, or why it couldn't. */
export function ReadingNote({ reading }: { reading: PostingReading }) {
  if (reading.reading) {
    return (
      <div role="status" className="mt-3 rounded-xl border border-primary/25 bg-primary/[0.04] p-3">
        <p className="flex items-center gap-2 text-xs text-foreground">
          <motion.span animate={{ rotate: 360 }} transition={{ duration: 2.4, repeat: Infinity, ease: "linear" }}>
            <Sparkles size={13} aria-hidden="true" className="text-primary" />
          </motion.span>
          Reading the posting for skills and qualifications…
        </p>
        <div aria-hidden="true" className="mt-2.5 flex flex-wrap gap-1.5">
          {[64, 48, 80, 56, 72].map((width, index) => (
            <motion.span
              key={width}
              className="h-5 rounded-full bg-primary/15"
              style={{ width }}
              animate={{ opacity: [0.4, 1, 0.4] }}
              transition={{ duration: 1.4, repeat: Infinity, delay: index * 0.15 }}
            />
          ))}
        </div>
      </div>
    );
  }
  if (!reading.problem) return null;
  return (
    <p className="mt-2 flex flex-wrap items-center gap-x-2 text-[11px] text-muted-foreground">
      {reading.problem.message}
      {reading.problem.retry ? (
        <button
          type="button"
          onClick={reading.retry}
          className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
        >
          <RefreshCw size={11} aria-hidden="true" /> Try again
        </button>
      ) : null}
    </p>
  );
}

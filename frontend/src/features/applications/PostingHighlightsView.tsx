/**
 * What a posting asks for: skill chips (filled when required), then must-haves,
 * stand-out qualifications, other mentions and the day-to-day work. Compact views cap
 * each section and expand in place; the application form passes onChange so the author
 * can remove items before saving.
 */

import { useId, useState } from "react";
import {
  BadgeCheck,
  Briefcase,
  Check,
  ChevronDown,
  ChevronRight,
  Code,
  GraduationCap,
  type LucideIcon,
  Sparkles,
  X,
} from "lucide-react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";

import { EASE_OUT, EYEBROW } from "../dashboard/dashboardStyles";
import {
  type HighlightSection,
  highlightSections,
  orderedSkills,
  withoutHighlight,
} from "./postingHighlightsModel";
import type { PostingHighlights, QualificationCategory } from "./types";

const CATEGORY_ICON: Record<QualificationCategory, LucideIcon> = {
  skill: Code,
  experience: Briefcase,
  education: GraduationCap,
  certification: BadgeCheck,
  other: Sparkles,
};

// Compact views show this many chips (required first) before a "+N more" toggle.
const COMPACT_SKILLS = 10;

const REQUIRED_CHIP =
  "inline-flex items-center gap-1 rounded-full bg-primary/12 px-2.5 py-1 text-xs font-medium text-primary";
const OPTIONAL_CHIP =
  "inline-flex items-center gap-1 rounded-full border border-border px-2.5 py-1 text-xs text-subtle";
const REMOVE_BUTTON =
  "flex-none rounded-full p-0.5 text-muted-foreground transition-colors hover:bg-foreground/10 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60";

/** Stable keys for list items that could, rarely, repeat the same text. */
function keyed<T>(items: T[], text: (item: T) => string) {
  const seen = new Map<string, number>();
  return items.map((item) => {
    const base = text(item);
    const count = seen.get(base) ?? 0;
    seen.set(base, count + 1);
    return { item, key: count ? `${base}#${count}` : base };
  });
}

function SkillChips({
  highlights,
  limit,
  onChange,
}: {
  highlights: PostingHighlights;
  limit?: number;
  onChange?(next: PostingHighlights): void;
}) {
  const headingId = useId();
  const [expanded, setExpanded] = useState(false);
  const skills = orderedSkills(highlights.skills);
  const chips = keyed(skills, (skill) => skill.name);
  const capped = limit !== undefined && chips.length > limit;
  const shown = capped && !expanded ? chips.slice(0, limit) : chips;
  const mixed =
    skills.some((skill) => skill.requirement === "required") &&
    skills.some((skill) => skill.requirement !== "required");

  return (
    <section aria-labelledby={headingId}>
      <h4 id={headingId} className={EYEBROW}>
        Skills asked for
      </h4>
      <ul className="mt-2 flex flex-wrap gap-1.5">
        <AnimatePresence>
          {shown.map(({ item: skill, key }, index) => {
            const required = skill.requirement === "required";
            return (
              <motion.li
                key={key}
                layout
                initial={{ opacity: 0, scale: 0.85, y: 4 }}
                animate={{
                  opacity: 1,
                  scale: 1,
                  y: 0,
                  transition: { type: "spring", stiffness: 420, damping: 24, delay: Math.min(index, 12) * 0.03 },
                }}
                exit={{ opacity: 0, scale: 0.85, transition: { duration: 0.15 } }}
                whileHover={{ y: -1 }}
                className={required ? REQUIRED_CHIP : OPTIONAL_CHIP}
              >
                {required ? <Check size={11} strokeWidth={3} aria-hidden="true" /> : null}
                {skill.name}
                <span className="sr-only">
                  {required ? ", required" : skill.requirement === "preferred" ? ", nice to have" : ""}
                </span>
                {onChange ? (
                  <button
                    type="button"
                    aria-label={`Remove ${skill.name}`}
                    onClick={() => onChange(withoutHighlight(highlights, { skill }))}
                    className={`-mr-1 ${REMOVE_BUTTON}`}
                  >
                    <X size={11} aria-hidden="true" />
                  </button>
                ) : null}
              </motion.li>
            );
          })}
        </AnimatePresence>
        {capped ? (
          <li className="flex">
            <button
              type="button"
              aria-expanded={expanded}
              onClick={() => setExpanded((open) => !open)}
              className="rounded-full border border-dashed border-border px-2.5 py-1 text-xs font-medium text-primary transition-colors hover:border-primary/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
            >
              {expanded ? "Show fewer" : `+${chips.length - shown.length} more`}
            </button>
          </li>
        ) : null}
      </ul>
      {mixed ? (
        <p className="mt-1.5 text-[11px] text-muted-foreground">
          Filled chips are required. Outlined ones are nice to have.
        </p>
      ) : null}
    </section>
  );
}

function HighlightList({
  section,
  highlights,
  limit,
  onChange,
}: {
  section: HighlightSection;
  highlights: PostingHighlights;
  limit?: number;
  onChange?(next: PostingHighlights): void;
}) {
  const headingId = useId();
  const [expanded, setExpanded] = useState(false);
  const rows = section.qualifications
    ? keyed(section.qualifications, (item) => item.text).map(({ item, key }) => ({
        key,
        text: item.text,
        Icon: CATEGORY_ICON[item.category] ?? Sparkles,
        evidence: item.evidence ?? [],
        remove: () => withoutHighlight(highlights, { qualification: item }),
      }))
    : keyed(section.responsibilities ?? [], (item) => item).map(({ item, key }) => ({
        key,
        text: item,
        Icon: ChevronRight,
        evidence: [] as string[],
        remove: () => withoutHighlight(highlights, { responsibility: item }),
      }));
  const capped = limit !== undefined && rows.length > limit;
  const shown = capped && !expanded ? rows.slice(0, limit) : rows;

  return (
    <section aria-labelledby={headingId}>
      <h4 id={headingId} className={EYEBROW}>
        {section.title}{" "}
        <span className="font-numeric ml-1 text-muted-foreground/80">{rows.length}</span>
      </h4>
      <ul className="mt-1">
        <AnimatePresence initial={false}>
          {shown.map(({ key, text, Icon, evidence, remove }, index) => (
            <motion.li
              key={key}
              layout="position"
              initial={{ opacity: 0, x: -6 }}
              animate={{
                opacity: 1,
                x: 0,
                transition: { duration: 0.3, ease: EASE_OUT, delay: Math.min(index, 8) * 0.03 },
              }}
              exit={{ opacity: 0, x: 6, transition: { duration: 0.15 } }}
              className="flex gap-2.5 border-t border-border/60 py-1.5 text-[13px] leading-relaxed text-subtle first:border-t-0"
            >
              <Icon size={14} aria-hidden="true" className="mt-[3px] flex-none text-muted-foreground" />
              <div className="min-w-0 flex-1">
                <span>{text}</span>
                {evidence.length > 0 ? (
                  <details className="mt-0.5 text-xs">
                    <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
                      Source wording
                    </summary>
                    {evidence.map((quote) => (
                      <blockquote key={quote} className="mt-1 border-l-2 border-border pl-2 text-muted-foreground">
                        {quote}
                      </blockquote>
                    ))}
                  </details>
                ) : null}
              </div>
              {onChange ? (
                <button
                  type="button"
                  aria-label={`Remove “${text}”`}
                  onClick={() => onChange(remove())}
                  className={`self-start ${REMOVE_BUTTON}`}
                >
                  <X size={12} aria-hidden="true" />
                </button>
              ) : null}
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
      {capped ? (
        <button
          type="button"
          aria-expanded={expanded}
          onClick={() => setExpanded((open) => !open)}
          className="mt-0.5 rounded text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
        >
          {expanded ? "Show less" : `${rows.length - shown.length} more`}
        </button>
      ) : null}
    </section>
  );
}

/**
 * Skill chips and grouped qualifications for one posting. Pass limit to show only the
 * first few items of each section, and the first ten chips, until expanded.
 */
export function PostingHighlightsView({
  highlights,
  limit,
  onChange,
}: {
  highlights: PostingHighlights;
  limit?: number;
  onChange?(next: PostingHighlights): void;
}) {
  return (
    <MotionConfig reducedMotion="user">
      <div className="space-y-4">
        {highlights.skills.length > 0 ? (
          <SkillChips
            highlights={highlights}
            limit={limit === undefined ? undefined : COMPACT_SKILLS}
            onChange={onChange}
          />
        ) : null}
        {highlightSections(highlights).map((section) => (
          <HighlightList
            key={section.key}
            section={section}
            highlights={highlights}
            limit={limit}
            onChange={onChange}
          />
        ))}
      </div>
    </MotionConfig>
  );
}

/** The saved posting text, folded away under the highlights until asked for. */
export function FullPosting({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1 rounded text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
      >
        <motion.span animate={{ rotate: open ? 180 : 0 }} transition={{ duration: 0.2 }} className="flex">
          <ChevronDown size={13} aria-hidden="true" />
        </motion.span>
        {open ? "Hide the full posting" : "Read the full posting"}
      </button>
      <AnimatePresence initial={false}>
        {open ? (
          <motion.div
            key="posting"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: EASE_OUT }}
            className="overflow-hidden"
          >
            <p className="mt-2 whitespace-pre-line text-[13px] leading-relaxed text-subtle">{text}</p>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

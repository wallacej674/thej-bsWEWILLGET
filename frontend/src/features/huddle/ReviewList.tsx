/** Compact review rows, grouped by whether the viewer, anyone, or no one needs to act. */
import { LayoutGroup, motion } from "motion/react";
import { Lock, MessageSquare } from "lucide-react";
import { timeAgo } from "../dashboard/dashboardModel";
import { EASE_OUT, EYEBROW } from "../dashboard/dashboardStyles";
import { Avatar, StatusDot } from "./huddleParts";
import { groupReviews, reviewAuthor, reviewStatus } from "./reviewModel";
import type { HelpRequest } from "./types";

export function ReviewList({ items, userId, selectedId, onSelect }: {
  items: HelpRequest[];
  userId: string;
  selectedId: string | null;
  onSelect(id: string): void;
}) {
  const groups = groupReviews(items, userId);
  return (
    <LayoutGroup id="huddle-reviews">
    <div className="space-y-5" aria-label="Review feed" role="region">
      {groups.map((group, groupIndex) => (
        <section key={group.label} aria-label={group.label}>
          <h2 className={`${EYEBROW} mb-2 px-1`}>{group.label}</h2>
          <ul className="space-y-1.5">
            {group.items.map((item, index) => {
              const status = reviewStatus(item);
              const selected = item.id === selectedId;
              const before = groups.slice(0, groupIndex).reduce((total, earlier) => total + earlier.items.length, 0);
              return (
                <motion.li
                  key={item.id}
                  className="relative"
                  initial={{ opacity: 0, y: 10, filter: "blur(5px)" }}
                  animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  transition={{ duration: 0.4, ease: EASE_OUT, delay: (before + index) * 0.03 }}
                >
                  {selected && (
                    <motion.span
                      layoutId="selection"
                      aria-hidden="true"
                      className="absolute inset-0 rounded-xl border border-primary/40 bg-accent shadow-[var(--shadow-panel)]"
                      transition={{ type: "spring", stiffness: 420, damping: 34 }}
                    />
                  )}
                  <button
                    type="button"
                    aria-current={selected ? "true" : undefined}
                    onClick={() => onSelect(item.id)}
                    className={`group relative flex w-full gap-3 rounded-xl border border-transparent p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                      selected ? "" : "hover:border-border hover:bg-card"
                    }`}
                  >
                    <span className="flex-none transition-transform duration-300 group-hover:scale-110">
                      <Avatar id={item.requester_id} name={reviewAuthor(item.requester_name)} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-xs text-muted-foreground">
                          {reviewAuthor(item.requester_name)}{item.requester_id === userId ? " · you" : ""}
                        </span>
                        <span className="flex-none text-[11px] text-muted-foreground">{timeAgo(item.created_at)}</span>
                      </span>
                      <span className="mt-0.5 line-clamp-2 break-words text-sm font-medium leading-snug text-foreground">{item.question}</span>
                      <span className="mt-2 flex items-center gap-3 text-[11px] text-muted-foreground">
                        <span className="flex items-center gap-1.5">
                          <StatusDot className={status.dot} live={group.label === "Waiting for you"} />{status.label}
                        </span>
                        <span className="flex items-center gap-1">
                          <MessageSquare size={12} aria-hidden="true" />
                          <span className="font-numeric">{item.comment_count}</span>
                          <span className="sr-only">{item.comment_count === 1 ? "comment" : "comments"}</span>
                        </span>
                        {item.audience === "teammate" && <span className="flex items-center gap-1"><Lock size={11} aria-hidden="true" />Direct</span>}
                      </span>
                    </span>
                  </button>
                </motion.li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
    </LayoutGroup>
  );
}

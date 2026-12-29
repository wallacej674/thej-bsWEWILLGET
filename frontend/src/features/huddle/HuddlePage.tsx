/** Huddle route: who has checked in this week, then résumé reviews, weekly check-ins or chat. */
import { useCallback } from "react";
import { useSearchParams } from "react-router";
import { LayoutGroup, MotionConfig, motion } from "motion/react";
import { EASE_OUT } from "../dashboard/dashboardStyles";
import { CountUp } from "../dashboard/motion";
import { checkinsApi } from "./api";
import { HuddleChat } from "./HuddleChat";
import { HelpRequests } from "./HelpRequests";
import { useLoad, useTeammates } from "./hooks";
import { Avatar } from "./huddleParts";
import type { ShareProps } from "./SharePostingDialog";
import type { WeeklyCheckin } from "./types";
import { useUnreadChat } from "./useChat";
import { WeeklyCheckins } from "./WeeklyCheckins";

const TABS = [["help", "Résumé reviews"], ["week", "Weekly check-ins"], ["chat", "Chat"]] as const;
const MAX_AVATARS = 7;

/** The huddle at a glance. It stays hidden on failure because the page works without it. */
function HuddleRoster({ members, checkedIn, userId }: {
  members: { id: string; display_name: string }[];
  checkedIn: Set<string>;
  userId: string;
}) {
  const ordered = [...members].sort((a, b) => Number(checkedIn.has(b.id)) - Number(checkedIn.has(a.id)));
  const count = members.filter(member => checkedIn.has(member.id)).length;
  const extra = ordered.length - MAX_AVATARS;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      <ul className="flex flex-wrap items-center gap-2" aria-label="Huddle members">
        {ordered.slice(0, MAX_AVATARS).map((member, index) => {
          const label = `${member.display_name}${member.id === userId ? " (you)" : ""}, ${checkedIn.has(member.id) ? "checked in" : "not checked in yet"}`;
          return (
            <motion.li
              key={member.id}
              layout
              title={label}
              className="flex rounded-full"
              initial={{ opacity: 0, scale: 0.5 }}
              animate={{ opacity: 1, scale: 1 }}
              whileHover={{ y: -4, scale: 1.08 }}
              transition={{ type: "spring", stiffness: 320, damping: 20, delay: index * 0.04 }}
            >
              <Avatar id={member.id} name={member.display_name} size={32} ring={checkedIn.has(member.id)} />
              <span className="sr-only">{label}</span>
            </motion.li>
          );
        })}
        {extra > 0 && <li className="font-numeric text-xs text-muted-foreground">+{extra}</li>}
      </ul>
      <p className="text-xs text-muted-foreground">
        <span className="font-numeric text-sm font-semibold text-foreground"><CountUp value={count} />/{members.length}</span> checked in this week
      </p>
    </div>
  );
}

export function HuddlePage(props: ShareProps) {
  const { client, workspaceId, userId, workspaceName = "your huddle" } = props;
  const [params, setParams] = useSearchParams();
  const tab = TABS.find(([value]) => value === params.get("tab"))?.[0] ?? "help";
  const unreadChat = useUnreadChat(client, workspaceId, userId, tab === "chat");
  // No one is excluded here: the roster includes the signed-in member.
  const members = useTeammates(client, workspaceId, "");
  const week = useLoad(useCallback(async () => {
    const { week_start: start } = await checkinsApi.current(client, workspaceId);
    const people = new Set<string>();
    // Check-ins arrive newest week first, so stop at the first older week.
    for (let page = 1; ; page += 1) {
      const { items, pagination } = await checkinsApi.list(client, workspaceId, page);
      const current = items.filter((item: WeeklyCheckin) => item.week_start === start);
      current.forEach(item => people.add(item.user_id));
      if (current.length < items.length || page >= pagination.total_pages) return people;
    }
  }, [client, workspaceId]));

  return (
    <MotionConfig reducedMotion="user">
      <div className="mx-auto max-w-[1380px] px-4 py-8 sm:px-6">
        <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
          <div>
            <h1 className="font-display text-2xl font-semibold tracking-tight text-foreground">Huddle</h1>
            <p className="mt-1 text-sm text-muted-foreground">Where {workspaceName} helps each other take the next step.</p>
          </div>
          {members.data && week.data && <HuddleRoster members={members.data} checkedIn={week.data} userId={userId} />}
        </header>
        <LayoutGroup id="huddle-tabs">
        <nav aria-label="Huddle views" className="mt-5 flex gap-6 border-b border-border">
          {TABS.map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-current={tab === value ? "page" : undefined}
              onClick={() => setParams({ tab: value })}
              className={`relative -mb-px rounded-t pb-3 pt-1 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
                tab === value ? "text-foreground" : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {label}
              {value === "chat" && unreadChat && (
                <span className="absolute -right-2.5 top-1.5 h-2 w-2 rounded-full bg-primary">
                  <span aria-hidden="true" className="absolute inset-0 rounded-full bg-primary opacity-60 motion-safe:animate-ping" />
                  <span className="sr-only">New messages</span>
                </span>
              )}
              {tab === value && (
                <motion.span
                  layoutId="underline"
                  aria-hidden="true"
                  className="absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-primary"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                />
              )}
            </button>
          ))}
        </nav>
        </LayoutGroup>
        {/* No filter here: one left on an ancestor would trap the fixed-position dialogs. */}
        <motion.div
          key={tab}
          className={tab === "chat" ? "mt-3" : "mt-6"}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: EASE_OUT }}
        >
          {tab === "week"
            ? <WeeklyCheckins key={workspaceId} {...props} onChanged={week.reload} />
            : tab === "chat"
              ? <HuddleChat key={workspaceId} {...props} />
              : <HelpRequests key={workspaceId} {...props} />}
        </motion.div>
      </div>
    </MotionConfig>
  );
}

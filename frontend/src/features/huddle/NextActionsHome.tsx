/** Actual source states create actionable cards; old applications never imply a deadline. */
import { useCallback } from "react";
import { Link } from "react-router";
import { DeadlineTag } from "../applications/DeadlineNote";
import { deadlineNote, type DeadlineNote } from "../applications/deadlineModel";
import { checkinsApi, helpApi, sharesApi } from "./api";
import { CARD, LoadNotice } from "./common";
import { useLoad } from "./hooks";
import { PersonalActions } from "./PersonalActions";
import { reviewAuthor } from "./reviewModel";
import type { ShareProps } from "./SharePostingDialog";

interface NextCard {
  id: string;
  title: string;
  text: string;
  href: string;
  deadline?: DeadlineNote | null;
}

/** Take one card from each source in turn, so a busy source can't hide the others. */
function takeTurns(sources: NextCard[][]): NextCard[] {
  const longest = Math.max(...sources.map(source => source.length));
  return Array.from({ length: longest }, (_, index) => sources.flatMap(source => source.slice(index, index + 1))).flat();
}

export function NextActionsHome({ client, workspaceId, userId }: ShareProps) {
  const state = useLoad(useCallback(async () => {
    const [shares, requests, week] = await Promise.all([
      sharesApi.list(client, workspaceId, "received", 1, true),
      helpApi.list(client, workspaceId, "all", 1, true),
      checkinsApi.current(client, workspaceId),
    ]);
    return { shares, requests, week };
  }, [client, workspaceId]));

  const direct: NextCard[] = [
    ...(state.data?.requests.items
      .filter(request => request.helper_id === userId && ["pending", "accepted"].includes(request.status))
      .map(request => ({
        id: request.id,
        title: request.status === "pending" ? "Answer a direct review request" : "Finish a direct résumé review",
        text: `${reviewAuthor(request.requester_name)}: ${request.question}`,
        href: `/huddle?tab=help&help=${request.id}`,
      })) ?? []),
    ...(state.data?.requests.items
      .filter(request => request.requester_id === userId && request.status === "completed" && !request.acknowledged_at)
      .map(request => ({
        id: request.id,
        title: "Read your teammate’s feedback",
        text: `Your review from ${reviewAuthor(request.helper_name)} is ready.`,
        href: `/huddle?tab=help&help=${request.id}`,
      })) ?? []),
  ];
  const workspaceReviews: NextCard[] = [
    ...(state.data?.requests.items
      .filter(request => request.audience === "workspace" && request.status === "open")
      .map(request => ({
        id: request.id,
        title: request.requester_id === userId ? "Your workspace review is open" : "Join a workspace review",
        text: `${reviewAuthor(request.requester_name)}: ${request.question} · ${request.comment_count} comments`,
        href: `/huddle?tab=help&help=${request.id}`,
      })) ?? []),
  ];
  const shares: NextCard[] = [
    ...(state.data?.shares.items
      .filter(item => !item.viewer_applied && item.viewer_decision !== "passed")
      .map(item => ({
        id: item.posting.id,
        title: item.viewer_decision === "saved" ? "Revisit a saved posting" : "Review a shared posting",
        text: `${item.posting.job_title} · ${item.posting.company_name}`,
        href: `/jobs?view=received&share=${item.posting.id}`,
        deadline: item.posting.deadline ? deadlineNote(item.posting.deadline, "not_applied") : null,
      })) ?? []),
  ];
  const cards = takeTurns([direct, shares, workspaceReviews]);
  const remaining = state.data
    ? Math.max(0, state.data.requests.pagination.total_items + state.data.shares.pagination.total_items - Math.min(cards.length, 6))
    : 0;

  return (
    <div className="space-y-4" id="next-actions">
      <section className={CARD} aria-label="Next actions">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-semibold">Next actions</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Shared postings, direct feedback and open workspace reviews.
            </p>
          </div>
          <Link to="/huddle?tab=week" className="text-xs font-medium text-primary">
            {state.data?.week.checkin ? "View this week’s check-in" : "Write this week’s check-in"}
          </Link>
        </div>
        <LoadNotice loading={state.loading} error={state.error} retry={state.reload} />
        {state.data && cards.length === 0 && (
          <p className="mt-4 text-sm text-muted-foreground">No shared postings or reviews need your attention.</p>
        )}
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {cards.slice(0, 6).map(card => (
            <Link
              key={card.id}
              to={card.href}
              className="rounded-xl border border-border bg-secondary/40 p-4 transition hover:border-primary/50"
            >
              <h3 className="text-sm font-medium text-foreground">{card.title}</h3>
              <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">{card.text}</p>
              {card.deadline && <span className="mt-2 block"><DeadlineTag note={card.deadline} /></span>}
            </Link>
          ))}
        </div>
        {remaining > 0 && (
          <p className="mt-3 text-xs text-muted-foreground">
            {remaining} more in <Link className="text-primary" to="/jobs?view=received">Shared with me</Link>
            {" and "}<Link className="text-primary" to="/huddle?tab=help">Résumé reviews</Link>.
          </p>
        )}
        {state.data && (
          <p className="mt-4 text-xs text-muted-foreground">Today {state.data.week.today} · {state.data.week.timezone}</p>
        )}
      </section>
      <PersonalActions client={client} workspaceId={workspaceId} today={state.data?.week.today ?? null} />
    </div>
  );
}

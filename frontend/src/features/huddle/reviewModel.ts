/** Describe a deliberately shared review without implying unread state or changing access. */
import type { HelpRequest } from "./types";

export function reviewIsOpen(request: HelpRequest): boolean {
  return request.audience === "workspace"
    ? request.status === "open"
    : request.status === "pending" || request.status === "accepted";
}

const STATUS: Record<HelpRequest["status"], { label: string; dot: string }> = {
  open: { label: "Open", dot: "bg-success" },
  pending: { label: "Waiting for a reply", dot: "bg-warning" },
  accepted: { label: "In review", dot: "bg-primary" },
  completed: { label: "Feedback given", dot: "bg-success" },
  closed: { label: "Closed", dot: "bg-muted-foreground" },
  declined: { label: "Declined", dot: "bg-muted-foreground" },
  cancelled: { label: "Cancelled", dot: "bg-muted-foreground" },
};

export function reviewStatus(request: HelpRequest) {
  return STATUS[request.status];
}

/** A direct request to answer, or finished feedback the requester hasn't acknowledged. */
export function reviewNeedsViewer(request: HelpRequest, userId: string): boolean {
  return request.requester_id === userId
    ? request.status === "completed" && !request.acknowledged_at
    : request.helper_id === userId && reviewIsOpen(request);
}

/** Keep server order inside each group and leave empty groups out. */
export function groupReviews(items: HelpRequest[], userId: string) {
  const waiting = items.filter(item => reviewNeedsViewer(item, userId));
  const rest = items.filter(item => !reviewNeedsViewer(item, userId));
  return [
    { label: "Waiting for you", items: waiting },
    { label: "Open", items: rest.filter(reviewIsOpen) },
    { label: "Finished", items: rest.filter(item => !reviewIsOpen(item)) },
  ].filter(group => group.items.length > 0);
}

export function reviewAuthor(name: string | null): string {
  return name?.trim() || "Deleted account";
}

export function reviewTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Time unavailable"
    : new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      }).format(date);
}

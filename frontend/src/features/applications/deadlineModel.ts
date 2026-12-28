/**
 * What Jobs and Applications say about a posting's deadline. The server works out the
 * dates and whether the posting may be closed; this words it for whoever is reading:
 * someone browsing Jobs, someone looking at a teammate's posting, or someone who has
 * already applied.
 */

import type { JobApplication, PostingDeadline } from "./types";

export interface DeadlineNote {
  /** Short enough for a list row: "Apply by Jan 15", "Deadline passed", "May be closed". */
  label: string;
  /** What to know beyond the label, or null when the label says it all. */
  detail: string | null;
  /**
   * "warn" only when you could still apply and the stated deadline is within a week or
   * past, or the job is gone. Many old postings are still open, so "May be closed" stays
   * quiet and doesn't drown those out.
   */
  tone: "plain" | "warn";
}

/**
 * Who the note is for. Jobs lists only postings their board still lists, so it can say
 * that; an application's posting may never have been on a board ApplyHuddle reads.
 */
export type DeadlineReader = "jobs" | "not_applied" | "applied";

const DAY_MS = 24 * 60 * 60 * 1000;
const DAY = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" });
const DAY_AND_YEAR = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" });

/**
 * What to say about a posting's deadline, or null when it states none and is recent. A
 * passed deadline or an old posting is a hint, not a fact, and the wording says so.
 */
export function deadlineNote(
  deadline: PostingDeadline,
  reader: DeadlineReader = "jobs",
  now = new Date(),
): DeadlineNote | null {
  const applied = reader === "applied";
  if (deadline.availability === "closed") {
    return {
      label: "Posting closed",
      detail: "The company no longer lists this job.",
      tone: applied ? "plain" : "warn",
    };
  }
  if (deadline.availability === "may_be_closed") {
    return {
      label: "May be closed",
      detail: {
        jobs: "Posted over 90 days ago with no stated deadline. The company still lists it, so check before you apply.",
        not_applied: "This posting is over 90 days old and states no deadline, so check before you apply.",
        applied: "This posting is over 90 days old and states no deadline.",
      }[reader],
      tone: "plain",
    };
  }
  if (!deadline.application_deadline) return null;
  // Midnight local time: a bare date would be read as UTC and show the day before.
  const day = new Date(`${deadline.application_deadline}T00:00:00`);
  if (deadline.availability === "deadline_passed") {
    const was = `${deadline.deadline_may_change ? "The planned deadline" : "The deadline"} was ${DAY_AND_YEAR.format(day)}.`;
    return {
      label: "Deadline passed",
      detail: {
        jobs: `${was} The company still lists this job, so check before you apply.`,
        not_applied: `${was} Check that the job is still open before you apply.`,
        applied: `${was} You've already applied.`,
      }[reader],
      tone: applied ? "plain" : "warn",
    };
  }
  const sameYear = day.getFullYear() === now.getFullYear();
  return {
    label: `${applied ? "Deadline" : "Apply by"} ${(sameYear ? DAY : DAY_AND_YEAR).format(day)}`,
    detail: deadline.deadline_may_change ? "The company says this date may change." : null,
    tone: !applied && day.getTime() - now.getTime() <= 7 * DAY_MS ? "warn" : "plain",
  };
}

/**
 * The note for an application, or null when its deadline no longer matters: the record is
 * marked closed, or you applied and it was rejected or withdrawn.
 */
export function applicationDeadlineNote(
  application: JobApplication,
  userId: string,
  now = new Date(),
): DeadlineNote | null {
  if (!application.deadline || application.status === "closed") return null;
  const applied = application.owner.id === userId || application.viewer_applied === true;
  if (applied && application.status !== "applied") return null;
  return deadlineNote(application.deadline, applied ? "applied" : "not_applied", now);
}

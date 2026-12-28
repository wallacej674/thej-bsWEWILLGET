/**
 * Check how a posting's deadline is worded on the Jobs page, on a teammate's posting, and
 * on one you've applied to.
 */

import { describe, expect, it } from "vitest";

import { applicationDeadlineNote, deadlineNote } from "./deadlineModel";
import type { JobApplication, PostingDeadline } from "./types";

describe("A posting's deadline", () => {
  const now = new Date(2026, 11, 22, 12);
  const open = { application_deadline: null, deadline_may_change: false, availability: "open" as const };

  it("says nothing about a recent posting that states none", () => {
    expect(deadlineNote(open, "jobs", now)).toBeNull();
  });

  it("gives the last day to apply, with the year when it isn't this one", () => {
    expect(deadlineNote({ ...open, application_deadline: "2026-12-31" }, "jobs", now)).toEqual({
      label: "Apply by Dec 31",
      detail: null,
      tone: "plain",
    });
    expect(deadlineNote({ ...open, application_deadline: "2027-01-15", deadline_may_change: true }, "jobs", now)).toEqual({
      label: "Apply by Jan 15, 2027",
      detail: "The company says this date may change.",
      tone: "plain",
    });
  });

  it("stands out in the last week", () => {
    expect(deadlineNote({ ...open, application_deadline: "2026-12-29" }, "jobs", now)?.tone).toBe("warn");
    expect(deadlineNote({ ...open, application_deadline: "2026-12-30" }, "jobs", now)?.tone).toBe("plain");
  });

  it("says when the deadline was once it has passed, and that the job is still listed", () => {
    const passed = { ...open, application_deadline: "2026-11-19", availability: "deadline_passed" as const };

    expect(deadlineNote(passed, "jobs", now)).toEqual({
      label: "Deadline passed",
      detail: "The deadline was Nov 19, 2026. The company still lists this job, so check before you apply.",
      tone: "warn",
    });
    expect(deadlineNote({ ...passed, deadline_may_change: true }, "jobs", now)?.detail).toMatch(/^The planned deadline was/);
  });

  it("only hints that an old posting may be closed, more quietly than a real deadline", () => {
    expect(deadlineNote({ ...open, availability: "may_be_closed" }, "jobs", now)).toMatchObject({
      label: "May be closed",
      tone: "plain",
    });
  });
});

describe("An application's deadline", () => {
  const now = new Date(2026, 11, 22, 12);
  const passed: PostingDeadline = {
    application_deadline: "2026-12-10",
    deadline_may_change: false,
    availability: "deadline_passed",
  };
  const soon: PostingDeadline = { ...passed, application_deadline: "2026-12-26", availability: "open" };
  const old: PostingDeadline = { ...passed, application_deadline: null, availability: "may_be_closed" };
  const closed: PostingDeadline = { ...soon, availability: "closed" };

  /** Only the fields the note depends on; "me" is the reader. */
  const note = (deadline: PostingDeadline | null, changes: Partial<JobApplication> = {}) =>
    applicationDeadlineNote(
      { status: "applied", owner: { id: "teammate" }, viewer_applied: false, deadline, ...changes } as JobApplication,
      "me",
      now,
    );
  const mine = { owner: { id: "me", display_name: "Me", avatar_url: null } };

  it("urges you on while you could still apply to a teammate's posting", () => {
    expect(note(soon)).toMatchObject({ label: "Apply by Dec 26", tone: "warn" });
    expect(note(passed)).toMatchObject({ label: "Deadline passed", tone: "warn" });
    expect(note(closed)).toMatchObject({ label: "Posting closed", tone: "warn" });
    expect(note(old)).toMatchObject({ label: "May be closed", tone: "plain" });
  });

  it("only informs you once you've applied, on your record or a teammate's", () => {
    for (const applied of [mine, { viewer_applied: true }]) {
      expect(note(soon, applied)).toEqual({ label: "Deadline Dec 26", detail: null, tone: "plain" });
      expect(note(passed, applied)).toEqual({
        label: "Deadline passed",
        detail: "The deadline was Dec 10, 2026. You've already applied.",
        tone: "plain",
      });
      expect(note(closed, applied)?.tone).toBe("plain");
      expect(note(old, applied)?.detail).not.toMatch(/before you apply/);
    }
  });

  it("says nothing when the deadline no longer matters, or there is nothing to say", () => {
    expect(note(soon, { status: "closed" })).toBeNull();
    expect(note(soon, { ...mine, status: "rejected" })).toBeNull();
    expect(note(null)).toBeNull();
    expect(note({ ...old, availability: "open" })).toBeNull();
    // A teammate's rejection doesn't stop you from applying.
    expect(note(soon, { status: "rejected" })?.label).toBe("Apply by Dec 26");
  });
});

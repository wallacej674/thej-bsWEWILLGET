/**
 * Check how posting highlights are built from an autofill review, grouped for display,
 * trimmed by removals, and stripped of review-only evidence before saving.
 */

import { describe, expect, it } from "vitest";

import {
  hasHighlights,
  highlightSections,
  highlightsForSaving,
  highlightsFromDetails,
  orderedSkills,
  withoutHighlight,
} from "./postingHighlightsModel";
import type { JobPostingDetails, PostingHighlights } from "./types";

const details: JobPostingDetails = {
  extraction_method: "llm",
  locations: [],
  remote_eligibility: [],
  compensation_ranges: [],
  skills: [
    { name: "SQL", requirement: "preferred", evidence: ["Familiarity with SQL"] },
    { name: "Python", requirement: "required", evidence: ["Experience with Python"] },
  ],
  qualifications: [
    { text: "Experience with Python", requirement: "required", category: "skill", evidence: ["Experience with Python"] },
    { text: "Familiarity with SQL", requirement: "preferred", category: "skill", evidence: ["Familiarity with SQL"] },
  ],
  responsibilities: ["Ship features"],
  review_items: [],
};

describe("posting highlights", () => {
  it("builds editable highlights from a review and saves them without evidence", () => {
    const highlights = highlightsFromDetails(details);
    expect(highlights?.skills[0].evidence).toEqual(["Familiarity with SQL"]);
    expect(highlightsForSaving(highlights)).toEqual({
      skills: [
        { name: "SQL", requirement: "preferred" },
        { name: "Python", requirement: "required" },
      ],
      qualifications: [
        { text: "Experience with Python", requirement: "required", category: "skill" },
        { text: "Familiarity with SQL", requirement: "preferred", category: "skill" },
      ],
      responsibilities: ["Ship features"],
    });
  });

  it("treats a review with nothing to show, or everything removed, as no highlights", () => {
    const empty = { ...details, skills: undefined, qualifications: [], responsibilities: [] };
    expect(highlightsFromDetails(empty)).toBeNull();
    const cleared: PostingHighlights = { skills: [], qualifications: [], responsibilities: [] };
    expect(hasHighlights(cleared)).toBe(false);
    expect(highlightsForSaving(cleared)).toBeNull();
  });

  it("puts required skills first and keeps the posting's order within each group", () => {
    expect(
      orderedSkills([
        { name: "React", requirement: "preferred" },
        { name: "Go", requirement: "unspecified" },
        { name: "Python", requirement: "required" },
        { name: "SQL", requirement: "preferred" },
        { name: "Algorithms", requirement: "required" },
      ]).map((skill) => skill.name),
    ).toEqual(["Python", "Algorithms", "React", "SQL", "Go"]);
  });

  it("groups qualifications into non-empty sections in reading order", () => {
    const highlights = highlightsFromDetails(details)!;
    expect(highlightSections(highlights).map((section) => section.title)).toEqual([
      "Must have",
      "Helps you stand out",
      "Day to day",
    ]);
  });

  it("leads with plain qualifications when the posting never says what is required", () => {
    const highlights: PostingHighlights = {
      skills: [],
      qualifications: [
        { text: "Strong React experience", requirement: "unspecified", category: "skill" },
        { text: "API design is a plus", requirement: "preferred", category: "skill" },
      ],
      responsibilities: [],
    };
    expect(highlightSections(highlights).map((section) => section.title)).toEqual([
      "Qualifications",
      "Helps you stand out",
    ]);
    const withRequired: PostingHighlights = {
      ...highlights,
      qualifications: [
        ...highlights.qualifications,
        { text: "5+ years of experience", requirement: "required", category: "experience" },
      ],
    };
    expect(highlightSections(withRequired).map((section) => section.title)).toEqual([
      "Must have",
      "Helps you stand out",
      "Also mentioned",
    ]);
  });

  it("removes exactly the chosen item", () => {
    const highlights = highlightsFromDetails(details)!;
    const withoutSql = withoutHighlight(highlights, { skill: highlights.skills[0] });
    expect(withoutSql.skills.map((skill) => skill.name)).toEqual(["Python"]);
    const withoutWork = withoutHighlight(withoutSql, { responsibility: "Ship features" });
    expect(withoutWork.responsibilities).toEqual([]);
    expect(highlights.responsibilities).toEqual(["Ship features"]);
  });
});

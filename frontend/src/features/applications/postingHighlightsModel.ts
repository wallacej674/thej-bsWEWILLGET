/**
 * Pure helpers for posting highlights: build them from an autofill review, group them
 * into the sections the views show, and strip review-only evidence before saving.
 */

import type {
  JobPostingDetails,
  PostingHighlights,
  Requirement,
} from "./types";

type Qualification = PostingHighlights["qualifications"][number];
type Skill = PostingHighlights["skills"][number];

export interface HighlightSection {
  key: "required" | "preferred" | "unspecified" | "responsibilities";
  title: string;
  qualifications?: Qualification[];
  responsibilities?: string[];
}

const RANK: Record<Requirement, number> = { required: 0, preferred: 1, unspecified: 2 };

/** True when there is at least one skill, qualification or responsibility to show. */
export function hasHighlights(
  highlights: PostingHighlights | null | undefined,
): highlights is PostingHighlights {
  return Boolean(
    highlights &&
      (highlights.skills.length ||
        highlights.qualifications.length ||
        highlights.responsibilities.length),
  );
}

/** Turn an autofill review into editable highlights, keeping evidence for the form. */
export function highlightsFromDetails(details: JobPostingDetails): PostingHighlights | null {
  const highlights: PostingHighlights = {
    skills: (details.skills ?? []).map(({ name, requirement, evidence }) => ({
      name,
      requirement,
      evidence,
    })),
    qualifications: details.qualifications.map(({ text, requirement, category, evidence }) => ({
      text,
      requirement,
      category,
      evidence,
    })),
    responsibilities: [...details.responsibilities],
  };
  return hasHighlights(highlights) ? highlights : null;
}

/** The saved shape: no evidence, and null when everything was removed. */
export function highlightsForSaving(
  highlights: PostingHighlights | null,
): PostingHighlights | null {
  if (!hasHighlights(highlights)) return null;
  return {
    skills: highlights.skills.map(({ name, requirement }) => ({ name, requirement })),
    qualifications: highlights.qualifications.map(({ text, requirement, category }) => ({
      text,
      requirement,
      category,
    })),
    responsibilities: highlights.responsibilities,
  };
}

/** Required skills first, then nice-to-haves, each in the posting's order. */
export function orderedSkills(skills: Skill[]): Skill[] {
  return skills
    .map((skill, index) => ({ skill, index }))
    .sort((a, b) => RANK[a.skill.requirement] - RANK[b.skill.requirement] || a.index - b.index)
    .map(({ skill }) => skill);
}

/**
 * The non-empty sections, in reading order: must-haves, stand-outs, the rest, the job.
 * Some postings never say what is required ("you might thrive if you…"); their
 * qualifications then lead as plain "Qualifications" instead of trailing as extras.
 */
export function highlightSections(highlights: PostingHighlights): HighlightSection[] {
  const byRequirement = (requirement: Requirement) =>
    highlights.qualifications.filter((item) => item.requirement === requirement);
  const required = byRequirement("required");
  const preferred = byRequirement("preferred");
  const unspecified = byRequirement("unspecified");
  const standOut: HighlightSection = { key: "preferred", title: "Helps you stand out", qualifications: preferred };
  const sections: HighlightSection[] = required.length
    ? [
        { key: "required", title: "Must have", qualifications: required },
        standOut,
        { key: "unspecified", title: "Also mentioned", qualifications: unspecified },
      ]
    : [{ key: "unspecified", title: "Qualifications", qualifications: unspecified }, standOut];
  sections.push({ key: "responsibilities", title: "Day to day", responsibilities: highlights.responsibilities });
  return sections.filter(
    (section) => (section.qualifications ?? section.responsibilities ?? []).length > 0,
  );
}

/** Remove one skill, qualification or responsibility, returning a new value. */
export function withoutHighlight(
  highlights: PostingHighlights,
  item: { skill: Skill } | { qualification: Qualification } | { responsibility: string },
): PostingHighlights {
  if ("skill" in item) {
    return { ...highlights, skills: highlights.skills.filter((skill) => skill !== item.skill) };
  }
  if ("qualification" in item) {
    return {
      ...highlights,
      qualifications: highlights.qualifications.filter((entry) => entry !== item.qualification),
    };
  }
  return {
    ...highlights,
    responsibilities: highlights.responsibilities.filter((entry) => entry !== item.responsibility),
  };
}

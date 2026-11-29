// Reward badges. Pure functions (no React, no browser globals), so they can be unit-tested with `npm test`.
// Worked out from the saved quiz answers and finished quizzes. Once earned, a badge is stored and kept,
// even if a root later goes back to "to revise" or old answers are dropped from storage.
//
// Stored shape: { "<badge id>": "<ISO time it was earned>", ... }

import { rootProgress } from "./progress.js";
import { loadAttempts, loadResults } from "./quizStore.js";

export const BADGE_KEY = "wasl.badges.v1";

// To change a rule, edit this list only. `stat` is a number from badgeStats(); `goal` is the value needed.
// Root goals depend on how many roots the surah has, so `goal` is a function of that total.
export const BADGES = [
  { id: "roots-10", group: "roots", mark: "10", name: "First Roots", stat: "learned",
    goal: () => 10, about: (n) => `Learn ${n} roots` },
  { id: "roots-third", group: "roots", mark: "⅓", name: "One Third", stat: "learned",
    goal: (total) => Math.ceil(total / 3), about: (n) => `Learn a third of the roots (${n})` },
  { id: "roots-half", group: "roots", mark: "½", name: "Halfway", stat: "learned",
    goal: (total) => Math.ceil(total / 2), about: (n) => `Learn half of the roots (${n})` },
  { id: "roots-all", group: "roots", mark: "كل", name: "Whole Surah", stat: "learned",
    goal: (total) => total, about: (n) => `Learn all ${n} roots` },
  { id: "perfect-1", group: "practice", mark: "✦", name: "Flawless", stat: "perfect",
    goal: () => 1, about: () => "Get full marks in a quiz" },
  { id: "perfect-5", group: "practice", mark: "✦5", name: "Consistent Excellence", stat: "perfect",
    goal: () => 5, about: (n) => `Get full marks in ${n} quizzes` },
  { id: "perfect-hard", group: "practice", mark: "III", name: "Hard Mastery", stat: "perfectHard",
    goal: () => 1, about: () => "Get full marks in a Hard quiz" },
  { id: "days-7", group: "practice", mark: "7", name: "Steady Learner", stat: "days",
    goal: () => 7, about: (n) => `Practise on ${n} different days` },
];

/** The numbers badges are judged on. `days` counts calendar days in the learner's own time zone. */
export function badgeStats(attempts, results) {
  const perfect = results.filter((r) => r.total > 0 && r.score === r.total);
  return {
    learned: rootProgress(attempts).filter((r) => r.status === "learned").length,
    perfect: perfect.length,
    perfectHard: perfect.filter((r) => r.level === "hard").length,
    days: new Set(attempts.map((a) => new Date(a.time).toDateString())).size,
  };
}

/**
 * Every badge with its goal, current value and the time it was earned (or null).
 * totalRoots = 0 means the root list has not loaded: root badges then cannot be newly earned.
 */
export function badgeList(stats, earned, totalRoots) {
  return BADGES.map((b) => {
    const known = b.group !== "roots" || totalRoots > 0;
    const goal = known ? b.goal(totalRoots) : null;
    const value = known ? Math.min(stats[b.stat], goal) : 0;
    return {
      id: b.id, group: b.group, mark: b.mark, name: b.name,
      about: b.about(goal ?? "..."), goal, value,
      reached: known && value >= goal,
      earned: earned[b.id] ?? null,
    };
  });
}

/** Never throws: blocked storage or corrupt data gives no earned badges. */
export function loadEarned(storage) {
  try {
    const saved = JSON.parse(storage.getItem(BADGE_KEY) || "{}");
    if (!saved || typeof saved !== "object" || Array.isArray(saved)) return {};
    return Object.fromEntries(Object.entries(saved).filter(([, time]) => typeof time === "string"));
  } catch {
    return {};
  }
}

/**
 * Check the saved quiz history, store any badge reached for the first time, and report:
 *   badges - the full list (see badgeList)
 *   fresh  - only the ones earned by this call, to announce them once
 */
export function awardBadges(storage, totalRoots, now = new Date()) {
  const earned = loadEarned(storage);
  const stats = badgeStats(loadAttempts(storage), loadResults(storage));
  const ids = badgeList(stats, earned, totalRoots).filter((b) => b.reached && !b.earned).map((b) => b.id);
  ids.forEach((id) => { earned[id] = now.toISOString(); });
  if (ids.length) {
    try { storage.setItem(BADGE_KEY, JSON.stringify(earned)); } catch { /* shown now, checked again next time */ }
  }
  const badges = badgeList(stats, earned, totalRoots);
  return { badges, fresh: badges.filter((b) => ids.includes(b.id)) };
}

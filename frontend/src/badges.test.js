import test from "node:test";
import assert from "node:assert/strict";
import { BADGES, BADGE_KEY, awardBadges, badgeList, badgeStats, loadEarned } from "./badges.js";
import { makeResult, saveAttempt, saveResult, loadResults, RESULTS_KEY, MAX_RESULTS } from "./quizStore.js";

const fake = (initial = {}) => {
  const m = new Map(Object.entries(initial));
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) };
};
const at = (day) => new Date(2026, 10, day, 12).toISOString();
const answer = (root, correct, day = 20) => ({ type: "root", root, correct, time: at(day) });
const result = (level, score, total) => ({ level, score, total, time: at(20) });
const byId = (list) => Object.fromEntries(list.map((b) => [b.id, b]));
const learn = (storage, n) => {
  for (let i = 0; i < n; i++) {
    saveAttempt(storage, answer(`r${i}`, true));
    saveAttempt(storage, answer(`r${i}`, true));
  }
};

test("there are eight badges with different ids", () => {
  assert.equal(BADGES.length, 8);
  assert.equal(new Set(BADGES.map((b) => b.id)).size, 8);
});

test("a finished quiz records its score", () => {
  const quiz = { level: "easy", questions: [{ answer: "A" }, { answer: "B" }] };
  assert.deepEqual(makeResult(quiz, ["A", "C"], new Date(at(20))),
    { level: "easy", score: 1, total: 2, time: at(20) });
});

test("results are capped and corrupt storage is ignored", () => {
  const s = fake({ [RESULTS_KEY]: JSON.stringify(Array(MAX_RESULTS).fill(result("easy", 1, 10))) });
  saveResult(s, result("hard", 24, 24));
  assert.equal(loadResults(s).length, MAX_RESULTS);
  assert.equal(loadResults(s).at(-1).level, "hard");
  assert.deepEqual(loadResults(fake({ [RESULTS_KEY]: "{oops" })), []);
  assert.deepEqual(loadEarned(fake({ [BADGE_KEY]: "[1]" })), {});
});

test("stats count learned roots, perfect quizzes and distinct days", () => {
  const stats = badgeStats(
    [answer("a", true, 1), answer("a", true, 2), answer("b", true, 2)],
    [result("easy", 10, 10), result("hard", 23, 24), result("hard", 24, 24)]);
  assert.deepEqual(stats, { learned: 1, perfect: 2, perfectHard: 1, days: 2 });
});

test("root goals follow the number of roots", () => {
  const list = byId(badgeList({ learned: 0, perfect: 0, perfectHard: 0, days: 0 }, {}, 128));
  assert.deepEqual(["roots-10", "roots-third", "roots-half", "roots-all"].map((id) => list[id].goal),
    [10, 43, 64, 128]);
});

test("a badge is announced once", () => {
  const s = fake();
  saveResult(s, result("easy", 10, 10));
  assert.deepEqual(awardBadges(s, 128).fresh.map((b) => b.id), ["perfect-1"]);
  assert.deepEqual(awardBadges(s, 128).fresh, []);
});

test("five perfect quizzes are needed for the second perfect badge", () => {
  const s = fake();
  for (let i = 0; i < 4; i++) saveResult(s, result("easy", 10, 10));
  assert.equal(byId(awardBadges(s, 128).badges)["perfect-5"].earned, null);
  saveResult(s, result("easy", 10, 10));
  assert.ok(byId(awardBadges(s, 128).badges)["perfect-5"].earned);
});

test("an earned badge is kept after the roots need revising again", () => {
  const s = fake();
  learn(s, 10);
  assert.deepEqual(awardBadges(s, 128).fresh.map((b) => b.id), ["roots-10"]);
  saveAttempt(s, answer("r0", false));
  const badge = byId(awardBadges(s, 128).badges)["roots-10"];
  assert.equal(badge.value, 9);
  assert.ok(badge.earned);
});

test("no root badge is awarded before the root list has loaded", () => {
  const s = fake();
  learn(s, 10);
  assert.deepEqual(awardBadges(s, 0).fresh, []);
});

test("blocked storage does not throw", () => {
  const blocked = { getItem() { throw new Error("no"); }, setItem() { throw new Error("no"); } };
  assert.equal(awardBadges(blocked, 128).badges.length, 8);
  assert.equal(awardBadges(null, 128).fresh.length, 0);
});

import { test } from "node:test";
import assert from "node:assert/strict";
import { answerSource } from "./answerSource.js";

test("nothing to show before an answer exists", () => {
  assert.equal(answerSource(null).kind, "none");
  assert.equal(answerSource(undefined).text, "");
});

test("an AI-written, verified answer is labelled as such", () => {
  const s = answerSource({ refused: false, generated_by: "llm", verification_errors: [] });
  assert.equal(s.kind, "ai");
  assert.match(s.text, /Written by AI/);
  assert.equal(s.canRetry, false);
});

test("a verifier rejection says the database answer is shown, and allows a retry", () => {
  const s = answerSource({ refused: false, generated_by: "template", verification_errors: ["quoted text is not in the evidence"] });
  assert.equal(s.kind, "database");
  assert.match(s.text, /did not pass the automatic check/);
  assert.equal(s.canRetry, true);
});

test("a provider failure says the AI is unavailable, and allows a retry", () => {
  const s = answerSource({ refused: false, generated_by: "template", verification_errors: [], llm_error: "could not reach the provider: TimeoutError" });
  assert.equal(s.kind, "database");
  assert.match(s.text, /unavailable/);
  assert.equal(s.canRetry, true);
});

test("a plain database answer with no AI involved is just labelled", () => {
  const s = answerSource({ refused: false, verification_errors: [] });
  assert.deepEqual(s, { kind: "database", text: "Database answer.", canRetry: false, reason: "" });
});

test("a rule-based refusal has no badge and no reason", () => {
  const s = answerSource({ refused: true, verification_errors: [] });
  assert.equal(s.kind, "refused");
  assert.equal(s.text, "");
  assert.equal(s.reason, "");
});

test("an AI refusal shows the model's reason, so a wrong refusal is visible", () => {
  const s = answerSource({ refused: true, generated_by: "llm", llm_reason: "The evidence does not contain the sound of Hell." });
  assert.equal(s.kind, "refused");
  assert.equal(s.reason, "The evidence does not contain the sound of Hell.");
});

test("a front-end error (refused, no generated_by) shows no reason", () => {
  assert.equal(answerSource({ answer: "Error: x", refused: true, citations: [], verification_errors: [] }).reason, "");
});

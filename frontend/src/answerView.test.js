import { test } from "node:test";
import assert from "node:assert/strict";
import { answerView, countLabel, versesLabel } from "./answerView.js";

test("no answer, no view", () => {
  assert.equal(answerView(null), null);
});

test("uses the layout the backend sent", () => {
  const v = answerView({ answer: "x", view: { headline: "H", sections: [{ title: "t" }], verses: [], note: "N" } });
  assert.equal(v.headline, "H");
  assert.equal(v.sections.length, 1);
  assert.equal(v.note, "N");
});

test("a reply without a layout falls back to the answer text", () => {
  const v = answerView({ answer: "I can only answer questions about Surah Al-Mulk." });
  assert.equal(v.headline, "I can only answer questions about Surah Al-Mulk.");
  assert.deepEqual(v.sections, []);
});

test("the repeated Evidence block is dropped from the fallback", () => {
  const v = answerView({ answer: "Short answer.\n\nEvidence:\nThe root appears 4 times..." });
  assert.equal(v.headline, "Short answer.");
});

test("counts read naturally", () => {
  assert.equal(countLabel(1), "once");
  assert.equal(countLabel(11), "11 times");
  assert.equal(versesLabel(1), "1 verse");
  assert.equal(versesLabel(10), "10 verses");
});

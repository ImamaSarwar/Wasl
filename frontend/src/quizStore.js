// Pure helpers for quiz results (no React, no browser globals), so they can be unit-tested with `npm test`.
// Results live in the browser's localStorage on this device only: no account, no server.
// The future dashboard reads this list; scores, learned roots and confused forms can all be derived from it.
//
// Stored shape: [{ level, type, kind, root, wordId, answer, chosen, correct, time }, ...]
// Finished quizzes are kept separately (RESULTS_KEY): [{ level, score, total, time }, ...]

export const QUIZ_KEY = "wasl.quiz.v1";
export const MAX_ATTEMPTS = 2000; // oldest are dropped beyond this
export const RESULTS_KEY = "wasl.quiz.results.v1";
export const MAX_RESULTS = 500;

const textOf = (q, id) => {
  const o = q.options.find((x) => x.id === id);
  return o?.ayah ? `67:${o.ayah}` : o?.text ?? null;
};

export function makeAttempt(level, q, chosenId, now = new Date()) {
  return {
    level,
    type: q.type,
    kind: q.kind ?? null,
    root: q.root,
    wordId: q.word?.word_id ?? null,
    answer: textOf(q, q.answer),
    chosen: textOf(q, chosenId),
    correct: chosenId === q.answer,
    time: now.toISOString(),
  };
}

/** Never throws: blocked storage or corrupt data gives an empty list. */
export function loadAttempts(storage) {
  try {
    const list = JSON.parse(storage.getItem(QUIZ_KEY) || "[]");
    return Array.isArray(list) ? list.filter((a) => a && typeof a.correct === "boolean") : [];
  } catch {
    return [];
  }
}

/** Append one attempt. Returns false if it could not be saved. */
export function saveAttempt(storage, attempt) {
  try {
    const list = [...loadAttempts(storage), attempt].slice(-MAX_ATTEMPTS);
    storage.setItem(QUIZ_KEY, JSON.stringify(list));
    return true;
  } catch {
    return false;
  }
}

/** The score of a finished quiz. `answers` holds the chosen option id for each question, in order. */
export function makeResult(quiz, answers, now = new Date()) {
  return {
    level: quiz.level,
    score: quiz.questions.filter((q, i) => answers[i] === q.answer).length,
    total: quiz.questions.length,
    time: now.toISOString(),
  };
}

/** Never throws, like loadAttempts. */
export function loadResults(storage) {
  try {
    const list = JSON.parse(storage.getItem(RESULTS_KEY) || "[]");
    return Array.isArray(list) ? list.filter((r) => r && Number.isFinite(r.score) && Number.isFinite(r.total)) : [];
  } catch {
    return [];
  }
}

/** Append one finished quiz. Returns false if it could not be saved. */
export function saveResult(storage, result) {
  try {
    storage.setItem(RESULTS_KEY, JSON.stringify([...loadResults(storage), result].slice(-MAX_RESULTS)));
    return true;
  } catch {
    return false;
  }
}

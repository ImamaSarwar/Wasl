// What the Ask box draws for one answer. The backend sends `view` (rag/present.py): a short headline,
// the evidence per word form, the ayahs, and a small-print note. If a reply has no `view` (a refusal, an
// older server) the plain `answer` text is used, minus the repeated "Evidence:" block.
export function countLabel(n) {
  return n === 1 ? "once" : `${n} times`;
}

export function versesLabel(n) {
  return n === 1 ? "1 verse" : `${n} verses`;
}

export function answerView(res) {
  if (!res) return null;
  const v = res.view;
  if (v && v.headline) {
    return {
      headline: v.headline,
      sections: v.sections || [],
      verses: v.verses || [],
      note: v.note || "",
    };
  }
  const head = String(res.answer || "").split("\n\nEvidence:\n")[0].trim();
  return { headline: head, sections: [], verses: [], note: "" };
}

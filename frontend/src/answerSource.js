// Where did an /api/ask answer come from? The backend says so in generated_by ("llm" or "template") and
// explains a fallback in verification_errors / llm_error. The assistant panel shows it, the way the Root lesson and
// the quiz feedback already do, so a learner can tell an AI-written answer from the database answer.
//
//   answerSource(res) -> { kind, text, canRetry, reason }
//     kind: "ai" | "database" | "refused" | "none"
export function answerSource(res) {
  if (!res) return { kind: "none", text: "", canRetry: false, reason: "" };

  if (res.refused) {
    // Refused by a rule (out of scope, other surah, nothing found): nothing to label.
    // Refused by the AI itself: show its one-line reason so a wrong refusal is visible, not silent.
    const reason = res.generated_by === "llm" && res.llm_reason ? String(res.llm_reason) : "";
    return { kind: "refused", text: "", canRetry: false, reason };
  }

  if (res.generated_by === "llm") {
    return {
      kind: "ai",
      text: "Written by AI from the database and checked automatically. Compare it with the verse.",
      canRetry: false,
      reason: "",
    };
  }

  if (res.verification_errors && res.verification_errors.length > 0) {
    return {
      kind: "database",
      text: "The AI answer did not pass the automatic check, so this is the database answer.",
      canRetry: true,
      reason: "",
    };
  }
  if (res.llm_error) {
    return {
      kind: "database",
      text: "The AI is unavailable right now, so this is the database answer.",
      canRetry: true,
      reason: "",
    };
  }
  return { kind: "database", text: "Database answer.", canRetry: false, reason: "" };
}

import { useState } from "react";
import { api } from "../api.js";
import { answerSource } from "../answerSource.js";

// Chat box for the RAG assistant. Talks to POST /api/ask (the same pipeline that was evaluated:
// resolver -> evidence -> optional AI wording -> verifier -> database fallback).
// Under each answer it says where the text came from (AI, checked automatically / database answer).
export default function AskBox({ onJumpToAyah }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);

  async function ask(question) {
    setBusy(true);
    try {
      setRes(await api.ask(question));
    } catch (err) {
      setRes({ answer: `Error: ${err.message}`, citations: [], refused: true, verification_errors: [] });
    } finally {
      setBusy(false);
    }
  }

  function submit(e) {
    e.preventDefault();
    if (!q.trim() || busy) return;
    ask(q);
  }

  const source = answerSource(res);

  return (
    <section className="card">
      <div className="card-head"><h2>Ask about the roots</h2></div>
      <form onSubmit={submit} className="ask-form">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder='e.g. "How is the root of khalaqa used in this surah?"'
        />
        <button disabled={busy}>{busy ? "..." : "Ask"}</button>
      </form>
      {res && (
        <div className={"answer" + (res.refused ? " refused" : "")} aria-live="polite">
          <p>{res.answer}</p>
          {res.citations?.length > 0 && (
            <p className="cites">
              Cited:{" "}
              {res.citations.map((n) => (
                <button key={n} className="link" onClick={() => onJumpToAyah(n)}>
                  [67:{n}]
                </button>
              ))}
            </p>
          )}
          {source.text && (
            <p className={"lesson-source ask-source " + source.kind} data-source={source.kind}>
              {source.text}
              {source.canRetry && (
                <button className="notes-link" disabled={busy} onClick={() => ask(q)}>Try again</button>
              )}
            </p>
          )}
          {source.reason && <p className="lesson-source ask-source refused">The AI said: {source.reason}</p>}
          {res.verification_errors?.length > 0 && (
            <ul className="error">{res.verification_errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
          )}
        </div>
      )}
    </section>
  );
}

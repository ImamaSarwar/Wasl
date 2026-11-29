import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { answerSource } from "../answerSource.js";
import { answerView, countLabel, versesLabel } from "../answerView.js";

// The RAG assistant: a floating button (bottom right) that opens a chat panel on any view.
// Talks to POST /api/ask (the same pipeline that was evaluated:
// resolver -> evidence -> optional AI wording -> verifier -> database fallback).
// Under each answer it says where the text came from (AI, checked automatically / database answer).
// The panel stays mounted when closed, so the conversation is still there when it is opened again.
// Each question is answered on its own: earlier messages are shown here but not sent to the server.

const EXAMPLES = [
  "How is the root of khalaqa used in this surah?",
  "What does the root ملك mean?",
  "Which ayahs talk about the sky?",
];
const SMALL_SCREEN = "(max-width: 560px)"; // the panel fills the screen; keep in step with styles.css

export default function ChatWidget({ onJumpToAyah }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [messages, setMessages] = useState([]); // [{ id, question, res: null while waiting }]
  const busy = messages.some((m) => !m.res);
  const input = useRef(null);
  const button = useRef(null);
  const thread = useRef(null);
  const latest = useRef(null);
  const nextId = useRef(0);

  // Focus the question box on opening; hand focus back to the chat button on closing. Done after the
  // render, because on small screens the button is hidden for as long as the panel is open.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (open) input.current?.focus({ preventScroll: true });
    else if (wasOpen.current) button.current?.focus({ preventScroll: true });
    wasOpen.current = open;
  }, [open]);

  // Show the newest question at the top of the panel, so its answer is read from the beginning.
  useEffect(() => {
    if (open && latest.current) thread.current.scrollTop = latest.current.offsetTop - 12;
  }, [open, messages]);

  const close = () => setOpen(false);

  // Ask a new question, or ask message `id` again ("Try again").
  async function ask(question, id = null) {
    if (busy || !question.trim()) return;
    const target = id ?? ++nextId.current;
    const put = (res) => setMessages((prev) => prev.map((m) => (m.id === target ? { ...m, res } : m)));
    if (id == null) setMessages((prev) => [...prev, { id: target, question: question.trim(), res: null }]);
    else put(null);
    try {
      put(await api.ask(question.trim()));
    } catch {
      put({ answer: "Could not reach the assistant. Check that the backend is running, then try again.",
            citations: [], refused: true, failed: true });
    }
  }

  function submit(e) {
    e.preventDefault();
    if (!q.trim() || busy) return;
    ask(q);
    setQ("");
  }

  function jump(n) {
    if (window.matchMedia(SMALL_SCREEN).matches) close(); // otherwise the panel hides the verse
    onJumpToAyah(n);
  }

  return (
    <div className={"chat" + (open ? " open" : "")} onKeyDown={(e) => open && e.key === "Escape" && close()}>
      <section id="chat-panel" className="chat-panel" role="dialog" aria-labelledby="chat-title" hidden={!open}>
        <div className="chat-head">
          <div>
            <h2 id="chat-title">Ask about the roots</h2>
            <p>Surah Al-Mulk learning assistant</p>
          </div>
          <button type="button" className="chat-close" aria-label="Close the assistant" title="Close (Esc)"
                  onClick={close}>
            <CloseIcon />
          </button>
        </div>

        <div className="chat-thread" ref={thread} aria-live="polite">
          {messages.length === 0 && (
            <div className="chat-empty">
              <span className="title-ar" lang="ar" dir="rtl">اسأل</span>
              <p>Ask about a word, a root or a theme in this surah. Each question is answered on its own.</p>
              {EXAMPLES.map((example) => (
                <button key={example} type="button" className="chat-example" dir="auto" onClick={() => ask(example)}>
                  {example}
                </button>
              ))}
            </div>
          )}
          {messages.map((m, i) => (
            <div key={m.id} ref={i === messages.length - 1 ? latest : undefined}>
              <p className="chat-question" dir="auto">{m.question}</p>
              {m.res ? (
                <Answer res={m.res} busy={busy} onRetry={() => ask(m.question, m.id)} onJump={jump} />
              ) : (
                <p className="hint">Looking through the surah...</p>
              )}
            </div>
          ))}
        </div>

        <form onSubmit={submit} className="ask-form">
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} dir="auto"
                 aria-label="Your question" placeholder="Type your question..." />
          <button disabled={busy || !q.trim()}>{busy ? "..." : "Ask"}</button>
        </form>
      </section>

      <button ref={button} type="button" className="chat-fab" aria-expanded={open} aria-controls="chat-panel"
              aria-label={open ? "Close the assistant" : "Ask about the roots"}
              title={open ? "Close" : "Ask about the roots"}
              onClick={() => (open ? close() : setOpen(true))}>
        {open ? <CloseIcon /> : <ChatIcon />}
      </button>
    </div>
  );
}

function Answer({ res, busy, onRetry, onJump }) {
  const source = answerSource(res);
  const view = answerView(res);
  return (
    <div className={"answer" + (res.refused ? " refused" : "")}>
      <p className="ask-headline" dir="auto">{view.headline}</p>
      {view.sections.map((sec) => (
        <div className="ev" key={sec.title}>
          <h3>
            Evidence · <span className="arabic-inline" lang="ar" dir="ltr">{sec.title}</span>
            {view.sections.length > 1 && <span className="ev-sum"> {sec.summary}</span>}
          </h3>
          {sec.forms.map((f) => (
            <details className="ev-form" key={f.arabic + f.meaning} open={f.ayahs.length <= 3}>
              <summary>
                <span className="arabic-inline" lang="ar" dir="rtl">{f.arabic}</span>
                {f.meaning && <span> {f.meaning}</span>}
                <span className="ev-sum"> · {countLabel(f.count)} · {versesLabel(f.ayahs.length)}</span>
              </summary>
              <ul>
                {f.ayahs.map((a) => (
                  <li key={a.ayah}>
                    <button type="button" className="link" onClick={() => onJump(a.ayah)}>[67:{a.ayah}]</button> {a.translation}
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </div>
      ))}
      {view.verses.length > 0 && (
        <div className="ev">
          <h3>{view.sections.length > 0 ? "Also relevant" : view.verses.length === 1 ? "Verse" : "Verses"}</h3>
          <ul>
            {view.verses.map((a) => (
              <li key={a.ayah}>
                <button type="button" className="link" onClick={() => onJump(a.ayah)}>[67:{a.ayah}]</button> {a.translation}
              </li>
            ))}
          </ul>
        </div>
      )}
      {res.citations?.length > 0 && (
        <p className="cites">
          Cited:{" "}
          {res.citations.map((n) => (
            <button key={n} type="button" className="link" onClick={() => onJump(n)}>
              [67:{n}]
            </button>
          ))}
        </p>
      )}
      {view.note && <p className="ev-note">{view.note}</p>}
      {source.text && (
        <p className={"lesson-source ask-source " + source.kind} data-source={source.kind}>
          {source.text}
          {source.canRetry && (
            <button type="button" className="notes-link" disabled={busy} onClick={onRetry}>Try again</button>
          )}
        </p>
      )}
      {res.failed && (
        <button type="button" className="notes-link" disabled={busy} onClick={onRetry}>Try again</button>
      )}
      {source.reason && <p className="lesson-source ask-source refused">The AI said: {source.reason}</p>}
      {res.verification_errors?.length > 0 && (
        <ul className="error">{res.verification_errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
      )}
    </div>
  );
}

const icon = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6,
               strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true };

function ChatIcon() {
  return (
    <svg {...icon} width="26" height="26">
      <path d="M21 11.5a8.5 8.5 0 0 1-12.4 7.55L3 21l1.95-5.6A8.5 8.5 0 1 1 21 11.5z" />
      <path d="M8.5 11.5h.01M12.5 11.5h.01M16.5 11.5h.01" strokeWidth="2.4" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg {...icon} width="22" height="22">
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { assistantApi } from "../../api/endpoints";
import type { ChatResponse, SourceRef } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { PageHeader } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";

interface Turn {
  question: string;
  animal: string;
  response?: ChatResponse;
  error?: string;
}

const SUGGESTIONS = [
  "I found a dog hit by a car. What should I do?",
  "What should I do if I find a baby bird?",
  "How often should my cat be dewormed?",
  "What can't I feed my dog?",
];

const HISTORY_KEY = "pawresq.assistant";

export function Assistant() {
  const { user } = useAuth();
  const key = `${HISTORY_KEY}.${user!.id}`;
  const [turns, setTurns] = useState<Turn[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(key) ?? "[]") as Turn[];
    } catch {
      return [];
    }
  });
  const [question, setQuestion] = useState("");
  const [animal, setAnimal] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const sources = useAsync(() => assistantApi.sources(), []);

  useEffect(() => {
    sessionStorage.setItem(key, JSON.stringify(turns.slice(-20)));
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, key]);

  const ask = async (q: string) => {
    const text = q.trim();
    if (text.length < 3 || busy) return;
    setQuestion("");
    setBusy(true);
    const turn: Turn = { question: text, animal };
    setTurns((t) => [...t, turn]);
    try {
      turn.response = await assistantApi.chat(text, animal || null);
    } catch (e) {
      turn.error = errorMessage(e);
    } finally {
      setTurns((t) => [...t.slice(0, -1), { ...turn }]);
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void ask(question);
  };

  return (
    <>
      <PageHeader
        title="Animal-care assistant"
        subtitle="General guidance from PAWRESQ's animal-care knowledge base. It does not replace a veterinarian."
        actions={turns.length > 0 && <button className="btn btn-ghost" onClick={() => setTurns([])}>Clear chat</button>}
      />
      <div className="chat-layout">
        <div className="chat">
          <div className="chat-log">
            {turns.length === 0 && (
              <div className="chat-empty">
                <div className="empty-icon">💬</div>
                <p>Ask about first aid, feeding, vaccination, deworming or handling animals safely.</p>
                <div className="chips">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {turns.map((t, i) => (
              <div key={i} className="turn">
                <div className="bubble bubble-user">{t.question}</div>
                {t.response ? <Answer r={t.response} /> : t.error ? <div className="bubble bubble-error">{t.error}</div> : <div className="bubble bubble-bot typing"><span /><span /><span /></div>}
              </div>
            ))}
            <div ref={end} />
          </div>
          <form className="chat-input" onSubmit={submit}>
            <select value={animal} onChange={(e) => setAnimal(e.target.value)} aria-label="Animal">
              <option value="">Any animal</option>
              <option value="dog">Dog</option>
              <option value="cat">Cat</option>
              <option value="bird">Bird</option>
            </select>
            <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask a question…" maxLength={1000} disabled={busy} />
            <button className="btn btn-primary" disabled={busy || question.trim().length < 3}>Ask</button>
          </form>
        </div>
        <aside className="card chat-side">
          <h2>Knowledge base</h2>
          {sources.data?.available ? (
            <ul className="simple-list">
              {sources.data.documents.map((d) => (
                <li key={d.source}><span>{d.title}</span><span className="muted small">{d.animal_type}</span></li>
              ))}
            </ul>
          ) : (
            <p className="muted">{sources.loading ? "Loading…" : "The knowledge base isn't available right now."}</p>
          )}
          <p className="muted small mt">In an emergency, <Link to="/emergencies/new">report it</Link> or call a vet straight away.</p>
        </aside>
      </div>
    </>
  );
}

function Answer({ r }: { r: ChatResponse }) {
  const [open, setOpen] = useState<number | null>(null);
  const source = r.sources.find((s) => s.ref === open);
  return (
    <div className="bubble bubble-bot">
      {r.urgent && (
        <div className="urgent">
          <strong>This may be an emergency.</strong>
          <Link to="/emergencies/new" className="btn btn-sm btn-danger">🚨 Report an emergency</Link>
        </div>
      )}
      {r.safety_notes.length > 0 && (
        <ul className="safety">
          {r.safety_notes.map((n, i) => <li key={i}>{n}</li>)}
        </ul>
      )}
      <div className="answer">{renderAnswer(r.answer, r.sources, setOpen)}</div>
      {r.mode === "retrieval_only" && <p className="muted small">The AI model is unavailable, so the most relevant passages are shown.</p>}
      {r.sources.length > 0 && (
        <div className="sources">
          <span className="muted small">Sources:</span>
          {r.sources.map((s) => (
            <button key={s.ref} className={`source-chip ${open === s.ref ? "on" : ""}`} onClick={() => setOpen(open === s.ref ? null : s.ref)}>
              [{s.ref}] {s.title}
            </button>
          ))}
        </div>
      )}
      {source && <SourceBox s={source} />}
      {r.disclaimer && <p className="disclaimer">{r.disclaimer}</p>}
    </div>
  );
}

function SourceBox({ s }: { s: SourceRef }) {
  return (
    <div className="source-box">
      <strong>[{s.ref}] {s.title}</strong> <span className="muted small">· {s.section}</span>
      <p>{s.excerpt}</p>
    </div>
  );
}

/** Light formatting: paragraphs, "- " / "1. " lists, **bold**, and clickable [n] references. */
function renderAnswer(text: string, sources: SourceRef[], open: (n: number) => void): ReactNode {
  const refs = new Set(sources.map((s) => s.ref));
  const inline = (line: string, key: string): ReactNode[] =>
    line.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, i) => {
      const k = `${key}-${i}`;
      if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={k}>{part.slice(2, -2)}</strong>;
      const m = part.match(/^\[(\d+)\]$/);
      if (m && refs.has(Number(m[1]))) {
        return <button key={k} className="ref" onClick={() => open(Number(m[1]))}>{m[1]}</button>;
      }
      return <span key={k}>{part}</span>;
    });

  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  const flush = () => {
    if (!list) return;
    const items = list.items.map((it, i) => <li key={i}>{inline(it, `li${blocks.length}-${i}`)}</li>);
    blocks.push(list.ordered ? <ol key={blocks.length}>{items}</ol> : <ul key={blocks.length}>{items}</ul>);
    list = null;
  };
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const ordered = !!numbered;
      if (!list || list.ordered !== ordered) {
        flush();
        list = { ordered, items: [] };
      }
      list.items.push((bullet ?? numbered)![1]);
      continue;
    }
    flush();
    if (line) blocks.push(<p key={blocks.length}>{inline(line.replace(/^#+\s*/, ""), `p${blocks.length}`)}</p>);
  }
  flush();
  return blocks;
}

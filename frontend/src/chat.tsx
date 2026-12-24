import { useState } from "react";
import { api } from "./main";
type Message = {
  question: string;
  answer: string;
  period: string;
  sources: string[];
  source: string;
  kpis: Record<string, number>;
};
export function Chat() {
  const [messages, set] = useState<Message[]>([]),
    [q, input] = useState(""),
    [busy, lock] = useState(false),
    [error, fail] = useState("");
  async function ask(question: string) {
    lock(true);
    fail("");
    try {
      const r = await api("/ai/chat", { question });
      set((prev) => [{ question, ...r }, ...prev]);
      input("");
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
    }
  }
  return (
    <>
      <p>
        Ask about hospital operations. Responses use approved aggregate queries.
        Gemini can prioritize figures when configured.
      </p>
      <section>
        {[
          "Visits today",
          "Longest waiting time",
          "Bed occupancy",
          "Medicine shortages",
          "Compare weekly revenue",
          "Weekly management report",
        ].map((s) => (
          <button key={s} disabled={busy} onClick={() => ask(s)}>
            {s}
          </button>
        ))}
      </section>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(q);
        }}
      >
        <label>
          Administrative question
          <input
            required
            minLength={2}
            maxLength={300}
            value={q}
            onChange={(e) => input(e.target.value)}
          />
        </label>
        <button className="primary" disabled={busy}>
          Ask
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {messages.map((m, i) => (
        <article key={i}>
          <h3>{m.question}</h3>
          <b>
            {m.period} · {m.source}
          </b>
          <p>{m.answer}</p>
          <small>{m.sources.join(", ")}</small>
          <a
            download="summary.txt"
            href={
              "data:text/plain;charset=utf-8," +
              encodeURIComponent([m.period, m.answer, m.sources].join("\n"))
            }
          >
            Export summary
          </a>
        </article>
      ))}
    </>
  );
}

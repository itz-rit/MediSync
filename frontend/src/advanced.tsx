import { portfolio } from "./cloud";
import { Reports } from "./reports";
import { Chat } from "./chat";
import { useEffect, useState } from "react";
import { api } from "./main";
type Row = Record<string, string>;
type Item = Record<string, unknown>;
const text = (v: unknown) =>
  typeof v === "object" ? JSON.stringify(v) : String(v ?? "—");
export function sections(role: string): Row {
  const admin = role.includes("Administrator");
  return {
    ...(admin
      ? {
          intelligence: "Intelligence overview",
          demand: "Patient demand",
          waiting: "Waiting times",
          risk: "No-show prediction",
          models: "Model performance",
          assistant: "AI assistant",
          analytics: "Business intelligence",
          reports: "Reports",
          automation: "Automation Centre",
        }
      : {}),
    ...(admin || role === "Pharmacist"
      ? { forecast: "Medicine forecasts" }
      : {}),
    ...(admin || role === "Nurse" ? { capacity: "Bed forecasts" } : {}),
    ...(role === "Super Administrator" ? { system: "System management" } : {}),
  } as Row;
}
export function Grid({
  rows,
  action,
}: {
  rows: Item[];
  action?: (r: Item) => React.ReactNode;
}) {
  const [limit, more] = useState(30);
  if (!rows.length) return <p>No matching data</p>;
  const keys = Object.keys(rows[0]);
  return (
    <div className="scroll panel">
      <table>
        <thead>
          <tr>
            {keys.map((k) => (
              <th key={k}>{k.replaceAll("_", " ")}</th>
            ))}
            {action && <th>Actions</th>}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, limit).map((r, i) => (
            <tr key={i}>
              {keys.map((k) => (
                <td key={k}>{text(r[k])}</td>
              ))}
              {action && <td>{action(r)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > limit && (
        <button onClick={() => more(limit + 50)}>Load more</button>
      )}
    </div>
  );
}
export function Bars({ rows, keys }: { rows: Item[]; keys: string[] }) {
  const max = Math.max(
    1,
    ...rows.flatMap((r) => keys.map((k) => Number(r[k]) || 0)),
  );
  return (
    <article>
      <small>{keys.join(" / ")}</small>
      <div style={{ display: "flex", gap: 2, height: 155, alignItems: "end" }}>
        {rows.map((r, i) => (
          <div
            key={i}
            style={{
              flex: 1,
              display: "flex",
              alignItems: "end",
              height: "100%",
            }}
          >
            {keys.map((k, j) => (
              <div
                key={k}
                tabIndex={0}
                aria-label={text(r.day || r.name) + " " + k + " " + text(r[k])}
                title={text(r.day || r.name) + " · " + k + " " + text(r[k])}
                style={{
                  flex: 1,
                  height: Math.max(1, (Number(r[k]) / max) * 100) + "%",
                  background: j ? "#12a999" : "#2677c6",
                }}
              />
            ))}
          </div>
        ))}
      </div>
      <section style={{ justifyContent: "space-between" }}>
        {[rows[0], rows.at(-1)].map((r, i) => (
          <small key={i}>{text(r?.day || r?.name)}</small>
        ))}
      </section>
    </article>
  );
}
export function Estimate({ id, risk = false }: { id: string; risk?: boolean }) {
  const [result, set] = useState("");
  return (
    <>
      <button
        onClick={async () => {
          try {
            const r = await api("/ml/" + (risk ? "no-show" : "waiting-time"), {
              appointment: id,
            });
            set(
              (risk
                ? r.risk + " · " + (100 * r.probability).toFixed(1) + "%"
                : r.minutes + " min") +
                " · " +
                r.method +
                " · " +
                r.timestamp +
                (r.available ? " · Synthetic demo" : " · Fallback"),
            );
          } catch (e) {
            set((e as Error).message);
          }
        }}
      >
        {risk ? "Estimate no-show" : "Predict wait"}
      </button>
      <small role="status">{result}</small>
    </>
  );
}
export function Advanced({
  page,
  role,
  today,
  data,
}: {
  page: string;
  role: string;
  today: string;
  data: Record<string, Row[]>;
}) {
  const [result, set] = useState<Item>(),
    [error, fail] = useState(""),
    [dep, choose] = useState(""),
    [from, start] = useState(today.slice(0, 8) + "01"),
    [to, end] = useState(today),
    [ver, reload] = useState(0);
  const params = new URLSearchParams({
    start: from,
    end: to,
    department: dep,
  }).toString();
  const paths: Row = {
    models: "/ml/metrics",
    intelligence: "/ai/insights",
    forecast: "/ml/medicine-demand",
    capacity: "/ml/bed-occupancy",
    automation: "/automation/workflows",
    system: "/system",
    reports: "/reports",
    analytics: "/analytics/overview?" + params,
    demand: "/analytics/appointments?" + params,
    waiting: "/analytics/departments?" + params,
  };
  useEffect(() => {
    let ok = true;
    set(undefined);
    fail("");
    async function read() {
      const out = paths[page] ? await api(paths[page]) : {};
      if (page === "automation") out.logs = await api("/automation/executions");
      if (ok) set(Array.isArray(out) ? { rows: out } : out);
    }
    read().catch((e) => {
      if (ok) fail(e.message);
    });
    return () => {
      ok = false;
    };
  }, [page, params, ver]);
  async function post(path: string, body = {}) {
    try {
      const r = await api(path, body);
      reload(ver + 1);
      if (r?.result) alert(r.result);
    } catch (e) {
      fail((e as Error).message);
    }
  }
  const rows = (key: string) => (result?.[key] || []) as Item[];
  const cards = (values: Item) => (
    <section className="stats">
      {Object.entries(values).map(([k, v]) => (
        <article key={k}>
          {k.replaceAll("_", " ")}
          <strong>{text(v)}</strong>
        </article>
      ))}
    </section>
  );
  const list =
    data.appointments?.filter(
      (a) =>
        a.slot.slice(0, 10) >= from &&
        a.slot.slice(0, 10) <= to &&
        (!dep ||
          data.doctors.find((d) => d.id === a.doctor)?.department === dep),
    ) || [];
  return (
    <main>
      <b>MEDISYNC · OPERATIONS</b>
      <h1>{sections(role)[page]}</h1>
      {["analytics", "waiting", "risk", "reports", "demand"].includes(page) && (
        <section className="actions">
          <label>
            From
            <input
              type="date"
              value={from}
              onChange={(e) => start(e.target.value)}
            />
          </label>
          <label>
            Through
            <input
              type="date"
              value={to}
              onChange={(e) => end(e.target.value)}
            />
          </label>
          <label>
            Department
            <select onChange={(e) => choose(e.target.value)}>
              <option value="">All departments</option>
              {data.departments.map((d) => (
                <option value={d.id} key={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          {[1, 7, 30].map((n) => (
            <button
              key={n}
              onClick={() => {
                start(
                  new Date(Date.parse(today) - (n - 1) * 86400000)
                    .toISOString()
                    .slice(0, 10),
                );
                end(today);
              }}
            >
              {n} days
            </button>
          ))}
        </section>
      )}
      {error && <p role="alert">{error}</p>}
      {!result && !error && <div className="loading">Loading records…</div>}
      {page === "assistant" && <Chat />}
      {result && (
        <>
          {[
            "forecast",
            "capacity",
            "models",
            "risk",
            "waiting",
            "intelligence",
          ].includes(page) && (
            <p>
              Experimental estimates based on synthetic data · Administrative
              planning only. Review all reminders and purchase decisions.
            </p>
          )}
          {page === "system" && (
            <>
              <button
                onClick={() => {
                  const message = prompt(
                    "Notice for administrators, reception and pharmacy",
                  );
                  if (message) post("/system/notice", { message });
                }}
              >
                Publish notice
              </button>
              <Grid
                rows={rows("users")}
                action={(r) => (
                  <button
                    onClick={() => post("/system/users/" + r.id + "/toggle")}
                  >
                    {r.enabled ? "Disable" : "Enable"}
                  </button>
                )}
              />
            </>
          )}
          {page === "reports" && <Reports result={result} params={params} />}
          {page === "models" && (
            <>
              <p>
                Trained {text(result.version)} · Available{" "}
                {text(result.available)}
              </p>
              {Object.entries(
                (result.metrics || {}) as Record<string, Item>,
              ).map(([key, v]) => (
                <details key={key}>
                  <summary>
                    {key} · {text(v.selected)} · {text(v.validation)} validation
                    rows
                  </summary>
                  <Grid
                    rows={Object.entries(v.scores as Record<string, Item>).map(
                      ([model, values]) => ({ model, ...values }),
                    )}
                  />
                  <Bars
                    rows={v.sample as Item[]}
                    keys={["actual", "predicted"]}
                  />
                  {portfolio ? (
                    <p>
                      Groups use department and four-hour appointment windows.
                      Scores use the newest 20% of eligible synthetic visits.
                    </p>
                  ) : (
                    <Grid
                      rows={Object.entries(v.importance as Item).map(
                        ([feature, weight]) => ({ feature, weight }),
                      )}
                    />
                  )}
                </details>
              ))}
              <h2>Recent predictions</h2>
              <Grid rows={rows("history")} />
            </>
          )}
          {["risk", "waiting"].includes(page) && (
            <Grid
              rows={list
                .filter(
                  (a) =>
                    a.status === (page === "risk" ? "Confirmed" : "Waiting"),
                )
                .map((a) => ({ slot: a.slot, appointment: a.id }))}
              action={(r) => (
                <Estimate id={String(r.appointment)} risk={page === "risk"} />
              )}
            />
          )}
          {page === "automation" && (
            <>
              {portfolio && (
                <>
                  <h2>n8n notification previews</h2>
                  <p>
                    Open a sample to inspect its fields. No email or webhook
                    leaves this demo.
                  </p>
                  {rows("previews").map((r, i) => (
                    <details key={i}>
                      <summary>{text(r.event).replace(/[._]/g, " ")}</summary>
                      {cards(r.fields as Item)}
                    </details>
                  ))}
                </>
              )}
              {cards(result.channels as Item)}
              {cards(result.events as Item)}
              <h2>Executions · {text(result.total)}</h2>
              {cards(result.executions as Item)}
              <p>Last execution {text(result.last)}</p>
              <button onClick={() => post("/automation/test")}>
                {portfolio
                  ? "Simulate notification"
                  : "Test notification connection"}
              </button>
              <Grid
                rows={rows("logs")}
                action={(r) =>
                  r.status === "Failed" && (
                    <button
                      onClick={() =>
                        post("/automation/events/" + r.id + "/retry")
                      }
                    >
                      Retry
                    </button>
                  )
                }
              />
            </>
          )}
          {["capacity", "forecast"].includes(page) && (
            <>
              <Bars
                rows={rows("rows")
                  .slice(0, 24)
                  .map((r) => ({ ...r, name: r.name || r.ward }))}
                keys={
                  page === "forecast"
                    ? ["stock", "month"]
                    : ["occupied", "capacity"]
                }
              />
              <Grid rows={rows("rows")} />
            </>
          )}
          {result.kpis !== undefined && cards(result.kpis as Item)}
          {result.tables !== undefined &&
            Object.entries(result.tables as Record<string, Item[]>).map(
              ([key, items]) => (
                <details key={key} open>
                  <summary>{key}</summary>
                  {items.length > 0 && (
                    <Bars
                      rows={items.slice(0, 90)}
                      keys={Object.keys(items[0])
                        .filter((k) => typeof items[0][k] === "number")
                        .slice(0, 2)}
                    />
                  )}
                  <Grid rows={items} />
                </details>
              ),
            )}
        </>
      )}
    </main>
  );
}

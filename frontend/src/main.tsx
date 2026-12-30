import { local, portfolio, signIn, signOut } from "./cloud";
import { useState, useEffect } from "react";
import { Estimate } from "./advanced";
import { Portal } from "./portal";
import { createRoot } from "react-dom/client";
import {
  CalendarDays,
  Users,
  Plus,
  Search,
  UserPlus,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";

type Person = { id: string; name: string; phone: string; archived: number };
type Visit = {
  id: string;
  patient: string;
  doctor: string;
  slot: string;
  status: string;
  number: number | null;
};
type Schedule = {
  today: string;
  patients: Person[];
  appointments: Visit[];
  doctors: { id: string; name: string; department: string }[];
  departments: { id: string; name: string }[];
};
export async function api(path: string, body?: object, binary = false) {
  const base =
    import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
  if (
    local && !portfolio
      ? !["localhost", "127.0.0.1"].includes(new URL(base).hostname)
      : new URL(base).protocol !== "https:" &&
        !(
          import.meta.env.DEV &&
          ["localhost", "127.0.0.1"].includes(location.hostname) &&
          [
            "http://127.0.0.1:8027/api/v1",
            "http://localhost:8000/api/v1",
            "http://127.0.0.1:8000/api/v1",
          ].includes(base)
        )
  )
    throw Error("Invalid API origin for the selected environment.");
  if (!local && path === "/login") return signIn(body || {});
  if (!local && path === "/logout") return signOut();
  const res = await fetch(base + path, {
    signal: AbortSignal.timeout(90000),
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + (sessionStorage.token || ""),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  }).catch(() => {
    throw Error(
      "The hospital API is unavailable. Check your connection and refresh before repeating a change.",
    );
  });
  if (res.status === 401 && path !== "/login" && path !== "/demo") {
    sessionStorage.clear();
    history.replaceState(null, "", location.pathname);
    location.reload();
  }
  if (binary && res.ok) return res.blob();
  if (!res.headers.get("content-type")?.includes("application/json"))
    throw Error("Server unavailable. Try again shortly.");
  const result = await res.json();
  if (!res.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Check your form fields.",
    );
  return result;
}
export function Reception() {
  const [day, date] = useState(
    new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(
      new Date(),
    ),
  );
  const [data, set] = useState<Schedule>(),
    [revision, reload] = useState(0);
  const [error, fail] = useState(""),
    [busy, lock] = useState(false);
  const [mode, show] = useState("Schedule"),
    [search, find] = useState("");
  const [modal, open] = useState(""),
    [doctor, choose] = useState(""),
    [patient, pick] = useState("");
  const [moving, move] = useState("");
  const [slots, list] = useState<string[]>([]);
  useEffect(() => {
    let active = true;
    set(undefined);
    fail("");
    api("/schedule?day=" + day)
      .then((d) => {
        if (active) set(d);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [day, revision]);
  useEffect(() => {
    let active = true;
    list([]);
    if (doctor && (modal === "Book appointment" || modal === "Reschedule"))
      api("/slots?day=" + day + "&doctor=" + doctor)
        .then((d) => {
          if (active) list(d);
        })
        .catch((e) => {
          if (active) fail(e.message);
        });
    return () => {
      active = false;
    };
  }, [doctor, day, modal]);
  async function submit(path: string, body: object) {
    lock(true);
    fail("");
    try {
      const result = await api(path, body);
      pick(path === "/patients" ? result.id : "");
      open(path === "/patients" ? "Book appointment" : "");
      reload((x) => x + 1);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
    }
  }
  function shift(n: number) {
    date(new Date(Date.parse(day) + 86400000 * n).toISOString().slice(0, 10));
  }
  const people = new Map(data?.patients.map((p) => [p.id, p]));
  const visits = data?.appointments || [];
  const waiting = visits
    .filter((v) => v.status === "Waiting")
    .sort((a, b) => Number(a.number) - Number(b.number));
  const rows = (mode === "Schedule" ? visits : waiting).filter((v) => {
    const p = people.get(v.patient);
    return (p?.name + " " + p?.phone)
      .toLowerCase()
      .includes(search.toLowerCase());
  });
  const alert = error && <p role="alert">{error}</p>;
  return (
    <>
      <main>
        <section>
          <div>
            <b>RECEPTION</b>
            <h1>Appointments</h1>
          </div>
          <button onClick={() => open("Register patient")}>
            <UserPlus /> Register patient
          </button>
          <button className="primary" onClick={() => open("Book appointment")}>
            <Plus /> Book appointment
          </button>
        </section>
        <section className="stats">
          {["Scheduled", "Confirmed", "Waiting in OPD"].map((label, i) => (
            <article key={label}>
              {label}
              <strong>
                {
                  [
                    visits.filter((v) => v.status !== "Cancelled").length,
                    visits.filter((v) => v.status === "Confirmed").length,
                    waiting.length,
                  ][i]
                }
              </strong>
            </article>
          ))}
        </section>
        <div className="panel">
          <section>
            {["Schedule", "OPD queue"].map((m, i) => (
              <button key={m} aria-pressed={mode === m} onClick={() => show(m)}>
                {i ? <Users /> : <CalendarDays />}
                {m}
              </button>
            ))}
            <label className="search">
              <Search />
              <input
                placeholder="Patient name or phone"
                aria-label="Search patients"
                value={search}
                onChange={(e) => find(e.target.value)}
              />
            </label>
          </section>
          <section>
            <button aria-label="Previous day" onClick={() => shift(-1)}>
              <ChevronLeft />
            </button>
            <input
              type="date"
              aria-label="Schedule date"
              value={day}
              onChange={(e) => e.target.value && date(e.target.value)}
            />
            <button aria-label="Next day" onClick={() => shift(1)}>
              <ChevronRight />
            </button>
            {data && <button onClick={() => date(data.today)}>Today</button>}
            <button onClick={() => reload((x) => x + 1)}>Refresh</button>
          </section>
          {!modal && alert}
          <div style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  {["Time", "Patient", "Doctor", "Status", "Actions"].map(
                    (x) => (
                      <th key={x}>{x}</th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {rows.map((v) => {
                  const p = people.get(v.patient),
                    d = data?.doctors.find((x) => x.id === v.doctor);
                  return (
                    <tr key={v.id}>
                      <td>{v.slot.slice(11)}</td>
                      <td>
                        {p?.name}
                        <small>{p?.phone}</small>
                      </td>
                      <td>
                        {d?.name}
                        <small>
                          {
                            data?.departments.find(
                              (x) => x.id === d?.department,
                            )?.name
                          }
                        </small>
                      </td>
                      <td>
                        <em className={v.status}>
                          {v.number ? "#" + v.number + " · " : ""}
                          {v.status}
                        </em>
                      </td>
                      <td>
                        {v.status === "Waiting" && <Estimate id={v.id} />}
                        {v.status === "Confirmed" && (
                          <>
                            <button
                              disabled={busy}
                              onClick={() => {
                                move(v.id);
                                choose(v.doctor);
                                pick(v.patient);
                                open("Reschedule");
                              }}
                            >
                              Reschedule
                            </button>
                            {data && day <= data.today && (
                              <button
                                disabled={busy}
                                onClick={() =>
                                  confirm("Mark as missed?") &&
                                  submit(
                                    "/appointments/" + v.id + "/no-show",
                                    {},
                                  )
                                }
                              >
                                No show
                              </button>
                            )}
                            {day === data?.today && (
                              <button
                                disabled={busy}
                                onClick={() =>
                                  submit(
                                    "/appointments/" + v.id + "/check-in",
                                    {},
                                  )
                                }
                              >
                                Check in
                              </button>
                            )}
                            <button
                              disabled={busy}
                              onClick={() =>
                                confirm(
                                  "Cancel appointment for " +
                                    p?.name +
                                    " at " +
                                    v.slot.slice(11) +
                                    "?",
                                ) &&
                                submit("/appointments/" + v.id + "/cancel", {})
                              }
                            >
                              Cancel
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {!rows.length && !error && (
            <p>{data ? "No matching appointments" : "Loading…"}</p>
          )}
        </div>
      </main>
      {modal && (
        <dialog
          ref={(el) => {
            if (el && !el.open) el.showModal();
          }}
          onCancel={(e) => {
            e.preventDefault();
            if (!busy) open("");
          }}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fields = Object.fromEntries(new FormData(e.currentTarget));
              if (modal === "Register patient") submit("/patients", fields);
              else
                submit(
                  modal === "Reschedule"
                    ? "/visits/" + moving + "/reschedule"
                    : "/appointments",
                  { patient, doctor, day, ...fields },
                );
            }}
          >
            <h2>{modal}</h2>
            {alert}
            {modal === "Register patient" ? (
              <>
                <label>
                  Full name
                  <input required name="name" maxLength={120} />
                </label>
                <label>
                  Phone (10 digits)
                  <input required name="phone" pattern="[0-9]{10}" />
                </label>
                <label>
                  Date of birth
                  <input required name="dob" type="date" max={data?.today} />
                </label>
              </>
            ) : (
              <>
                <label>
                  Appointment date
                  <input
                    required
                    type="date"
                    min={data?.today}
                    value={day}
                    onChange={(e) => {
                      if (e.target.value) {
                        list([]);
                        date(e.target.value);
                      }
                    }}
                  />
                </label>
                <label>
                  Patient
                  <select
                    required
                    disabled={modal === "Reschedule"}
                    value={patient}
                    onChange={(e) => pick(e.target.value)}
                  >
                    <option value="">Select patient</option>
                    {data?.patients
                      .filter((p) => !p.archived)
                      .map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} · {p.phone}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  Doctor
                  <select
                    required
                    value={doctor}
                    onChange={(e) => {
                      list([]);
                      choose(e.target.value);
                    }}
                  >
                    <option value="">Select doctor</option>
                    {data?.doctors.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} ·{" "}
                        {
                          data.departments.find((x) => x.id === d.department)
                            ?.name
                        }
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Available time
                  <select required name="slot">
                    <option value="">
                      {doctor && !slots.length
                        ? "No times available"
                        : "Select time"}
                    </option>
                    {slots.map((t) => (
                      <option key={t} value={t}>
                        {t.slice(11)}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
            <section>
              <button
                disabled={busy}
                type="button"
                onClick={() => {
                  open("");
                  fail("");
                }}
              >
                Close
              </button>
              <button disabled={busy || !data} className="primary">
                {modal}
              </button>
            </section>
          </form>
        </dialog>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Portal />);

import { useEffect, useState } from "react";
import { api } from "./main";
import "./tools.css";
type Row = Record<string, string>;
export function Tools({
  data,
  role,
  page,
  pages,
  today,
}: {
  data: Record<string, Row[]>;
  role: string;
  page: string;
  pages: Row;
  today: string;
}) {
  const [q, search] = useState(""),
    [dark, theme] = useState(localStorage.mode === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.mode = dark ? "dark" : "light";
  }, [dark]);
  const found = q
    ? Object.keys(pages)
        .flatMap((k) =>
          (data[k] || [])
            .filter((r) =>
              (r.name + " " + r.id + " " + (r.phone || ""))
                .toLowerCase()
                .includes(q.toLowerCase()),
            )
            .slice(0, 4)
            .map((r) => ({ k, r })),
        )
        .slice(0, 8)
    : [];
  const alerts = [
    ...(data.notifications || []).map((r) => r.message),
    ...(data.medicines || [])
      .filter((m) => +m.quantity <= +m.threshold || m.expiry < today)
      .map(
        (m) => m.name + " · " + (m.expiry < today ? "expired" : "low stock"),
      ),
    ...(data.appointments || [])
      .filter((a) => a.slot.startsWith(today) && a.status === "Confirmed")
      .map((a) => a.slot.slice(11) + " · Confirmed visit"),
  ];
  return (
    <div className="toolbar">
      <button
        aria-label="Toggle sidebar"
        onClick={() => document.body.classList.toggle("compact")}
      >
        ☰
      </button>
      <span>Home / {pages[page]}</span>
      <div className="finder">
        <input
          aria-label="Global search"
          placeholder="Search names or IDs"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        {q && (
          <div className="pop">
            {found.length
              ? found.map(({ k, r }) => (
                  <button
                    key={r.id}
                    onClick={() => {
                      search("");
                      sessionStorage.focusId = r.id;
                      location.hash = k;
                      window.dispatchEvent(
                        new CustomEvent("record", { detail: r.id }),
                      );
                    }}
                  >
                    {pages[k]} · {r.name || r.id.slice(0, 8)}
                  </button>
                ))
              : "No results"}
          </div>
        )}
      </div>
      <details>
        <summary>Alerts ({alerts.length})</summary>
        <div className="pop">
          {alerts.length
            ? alerts.map((a, i) => <p key={i}>{a}</p>)
            : "No alerts"}
        </div>
      </details>
      <details>
        <summary>Profile</summary>
        <div className="pop">
          {role}
          <button onClick={() => theme(!dark)}>
            {dark ? "Light" : "Dark"} mode
          </button>
        </div>
      </details>
    </div>
  );
}
export function Quick({
  data,
  role,
  today,
  update,
}: {
  data: Record<string, Row[]>;
  role: string;
  today: string;
  update: () => void;
}) {
  const [doctor, pick] = useState(""),
    [day, date] = useState(today),
    [times, list] = useState<string[]>([]),
    [msg, set] = useState("");
  useEffect(() => {
    let active = true;
    list([]);
    if (doctor)
      api("/slots?doctor=" + doctor + "&day=" + day)
        .then((t) => {
          if (active) list(t);
        })
        .catch((e) => set(e.message));
    return () => {
      active = false;
    };
  }, [doctor, day]);
  const cards: Row[] =
    role === "Pharmacist"
      ? data.prescriptions.filter((p) => p.status === "Issued")
      : role === "Nurse"
        ? data.admissions.filter((a) => !a.released)
        : role === "Doctor"
          ? data.appointments
              .filter(
                (a) => a.slot.slice(0, 10) >= today && a.status === "Confirmed",
              )
              .sort((a, b) => a.slot.localeCompare(b.slot))
          : [];
  return (
    <>
      {role === "Patient" && (
        <article>
          <h2>Book an appointment</h2>
          <section>
            <label>
              Doctor
              <select onChange={(e) => pick(e.target.value)}>
                <option value="">Choose a doctor</option>
                {data.doctors.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} · {d.specialty}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Date
              <input
                type="date"
                min={today}
                value={day}
                onChange={(e) => date(e.target.value)}
              />
            </label>
          </section>
          <section className="actions">
            {times.map((slot) => (
              <button
                key={slot}
                onClick={async () => {
                  if (confirm("Book " + slot + "?"))
                    try {
                      await api("/appointments", {
                        slot,
                        doctor,
                        day,
                        patient: data.patients[0].id,
                      });
                      set("Booking confirmed");
                      pick("");
                      update();
                    } catch (e) {
                      set((e as Error).message);
                    }
                }}
              >
                {slot.slice(11)}
              </button>
            ))}
          </section>
          <span role="status">{msg}</span>
        </article>
      )}
      {["Doctor", "Nurse", "Pharmacist"].includes(role) && (
        <article>
          <h2>
            {role === "Doctor"
              ? "Upcoming appointments"
              : role === "Nurse"
                ? "Assigned inpatients"
                : "Pending prescriptions"}{" "}
            · {cards.length}
          </h2>
          {cards.slice(0, 5).map((c) => (
            <p key={c.id}>
              {c.slot || c.created} ·{" "}
              {data.patients?.find((p) => p.id === c.patient)?.name ||
                c.id.slice(0, 8)}
            </p>
          ))}
        </article>
      )}
    </>
  );
}

import { sections, Advanced, Estimate } from "./advanced";
import { local, portfolio } from "./cloud";
import { Tools, Quick } from "./tools";
import { useState, useEffect } from "react";
import { Activity, LogOut, ArrowUpRight } from "lucide-react";
import { api, Reception } from "./main";
import "./portal.css";
type Row = Record<string, string>;
type Workspace = {
  role: string;
  doctor: string;
  today: string;
  data: Record<string, Row[]>;
};
type Form = { action: string; title: string; fields: string; values: Row };
const words = (s: string) => s.split(" ").filter(Boolean);
const label = (v: string) =>
  v
    .replaceAll("_", " ")
    .replace(/([A-Z])/g, " $1")
    .replace(/^./, (l) => l.toUpperCase());
const money = (v: number) =>
  "₹" +
  (v / 100).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const tabs: Row = {
  patients: "Patients",
  doctors: "Doctors",
  departments: "Departments",
  queue_tokens: "OPD queue",
  appointments: "Visits",
  wards: "Wards",
  beds: "Beds",
  admissions: "Admissions",
  prescriptions: "Prescriptions",
  medicines: "Inventory",
  suppliers: "Suppliers",
  stock_transactions: "Stock log",
  purchase_orders: "Purchases",
  invoices: "Billing",
  payments: "Payments",
};
const fields: Row = {
  patients: "name phone dob archived",
  departments: "name head status doctors visits volume wait",
  doctors: "name department specialty fee visits",
  appointments: "slot patient doctor status",
  queue_tokens: "number doctor patient slot status position estimate",
  wards: "name occupied total",
  beds: "name ward status",
  admissions: "patient bed created released",
  medicines: "name batch quantity expiry threshold cost price",
  prescriptions: "created patient doctor medicine dosage status",
  suppliers: "name phone",
  stock_transactions: "created medicine delta reason",
  purchase_orders: "created supplier medicine quantity status",
  invoices: "created patient service amount paid balance status",
  payments: "created invoice method amount",
};
const references: Row = {
  head: "doctors",
  department: "departments",
  patient: "patients",
  doctor: "doctors",
  medicine: "medicines",
  bed: "beds",
  ward: "wards",
  supplier: "suppliers",
  invoice: "invoices",
};
const amounts = words(
  "cost price fee discount amount paid balance admissionFee bedFee",
);
const countFields = [
  ...amounts,
  ...words("threshold capacity opening closing quantity"),
];
const baseDoctor =
  "name department specialty fee opening closing weekdays capacity overrides";
const roleTitles: Row = {
  "Super Administrator": "Hospital overview",
  "Hospital Administrator": "Operations overview",
  Doctor: "Consultation desk",
  Nurse: "Ward station",
  Patient: "My health records",
  Pharmacist: "Pharmacy desk",
  Receptionist: "Reception overview",
};
function Display() {
  const [rows, set] = useState<Row[]>([]);
  useEffect(() => {
    const refresh = () =>
      api("/display")
        .then(set)
        .catch(() => set([]));
    refresh();
    const id = setInterval(refresh, 10000);
    return () => clearInterval(id);
  }, []);
  return (
    <main>
      <h1>Outpatient tokens</h1>
      {!rows.length && <p>No active tokens</p>}
      {rows.map((r) => (
        <article key={r.number}>
          <strong>
            #{r.number} · {r.status}
          </strong>
          {r.name}
        </article>
      ))}
    </main>
  );
}
export function Portal() {
  const [page, route] = useState(location.hash.slice(1) || "overview");
  const [work, set] = useState<Workspace>(),
    [error, fail] = useState(""),
    [busy, lock] = useState(false),
    [toast, notice] = useState("");
  async function refresh() {
    try {
      set(await api("/workspace"));
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  }
  useEffect(() => {
    const nav = () => route(location.hash.slice(1) || "overview");
    window.addEventListener("hashchange", nav);
    if (sessionStorage.token && page !== "display") refresh();
    const timer = setInterval(() => {
      if (sessionStorage.token && page !== "display") refresh();
    }, 60000);
    return () => {
      window.removeEventListener("hashchange", nav);
      clearInterval(timer);
    };
  }, [page]);
  if (portfolio && !sessionStorage.token)
    return (
      <div className="login showcase">
        <section>
          <strong>
            <Activity /> MediSync AI
          </strong>
          <h1>
            One hospital.
            <br />
            Seven perspectives.
          </h1>
          <p>
            Follow a visit from the reception desk to the pharmacy, or explore
            hospital demand, revenue and bed occupancy.
          </p>
          <span>Meridian Hospital &nbsp; / &nbsp; Synthetic data</span>
        </section>
        <main>
          <small>INTERACTIVE PORTFOLIO</small>
          <h2>Try Live Demo</h2>
          <p>
            Choose a role to start a private 30-minute session. No registration
            required.
          </p>
          <div className="role-list">
            {[
              [
                "admin",
                "Hospital Administrator",
                "Analytics, AI insights and reports",
              ],
              ["super", "Super Administrator", "Access and activity"],
              ["reception", "Receptionist", "Patients and appointments"],
              ["doctor", "Doctor", "Queue and consultations"],
              ["nurse", "Nurse", "Vitals and inpatient care"],
              ["pharmacy", "Pharmacist", "Stock and dispensing"],
              ["patient", "Patient", "Visits and invoices"],
            ].map(([role, title, detail]) => (
              <button
                type="button"
                key={role}
                data-role={role}
                disabled={busy}
                onClick={async () => {
                  lock(true);
                  fail("");
                  try {
                    const entry = await api("/demo", { role });
                    sessionStorage.token = entry.token;
                    history.replaceState(null, "", location.pathname);
                    route("overview");
                    await refresh();
                  } catch (e) {
                    fail((e as Error).message);
                  } finally {
                    lock(false);
                  }
                }}
              >
                <span>
                  {title}
                  <small>{detail}</small>
                </span>
                <ArrowUpRight aria-hidden />
              </button>
            ))}
          </div>
          {busy && (
            <p role="status">
              Preparing your hospital. The free server may take a minute to wake
              up.
            </p>
          )}
          {error && <p role="alert">{error} Choose a role to retry.</p>}
          <p className="privacy">
            Use fictional details only. Payments and email are simulated. Switch
            roles to reset.
          </p>
        </main>
      </div>
    );
  if (page === "display") return <Display />;
  if (!sessionStorage.token)
    return (
      <div className="login">
        <section>
          <strong>
            <Activity /> MediSync AI
          </strong>
          <h1>Meridian Hospital</h1>
          <span>
            {local
              ? "Local training environment · Synthetic records"
              : "Authorized hospital access"}
          </span>
        </section>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            lock(true);
            try {
              sessionStorage.token = (
                await api(
                  "/login",
                  Object.fromEntries(new FormData(e.currentTarget)),
                )
              ).token;
              await refresh();
            } catch (e) {
              fail((e as Error).message);
            } finally {
              lock(false);
            }
          }}
        >
          <h2>Sign in to your workspace</h2>
          <label>
            {local ? "Username" : "Email"}
            <input autoComplete="username" required name="login" />
          </label>
          <label>
            Password
            <input
              autoComplete="current-password"
              required
              type="password"
              name="password"
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button disabled={busy} className="primary">
            {busy ? "Connecting to hospital…" : "Sign in"} <ArrowUpRight />
          </button>
          {local && <a href="#display">Open public token board</a>}
        </form>
      </div>
    );
  if (!work)
    return (
      <main className="loading">
        {error ||
          "Loading hospital records… A sleeping server may take a minute to start."}
        <button onClick={refresh}>Retry</button>
        <button
          onClick={() => {
            sessionStorage.clear();
            location.reload();
          }}
        >
          Return to sign in
        </button>
      </main>
    );
  const staff = [
    "Super Administrator",
    "Hospital Administrator",
    "Receptionist",
  ].includes(work.role);
  const pages: Row = {
    overview: "Dashboard",
    ...sections(work.role),
    ...(staff ? { schedule: "Appointments" } : {}),
    ...Object.fromEntries(Object.entries(tabs).filter(([k]) => work.data[k])),
  };
  return (
    <div className="shell">
      <aside>
        <strong>
          <Activity /> MediSync AI
        </strong>
        <small>Meridian Hospital</small>
        <nav>
          {Object.entries(pages).map(([k, v]) => (
            <a
              key={k}
              aria-current={page === k ? "page" : undefined}
              href={"#" + k}
            >
              {v}
            </a>
          ))}
          {local && !portfolio && work.role !== "Patient" && (
            <a href="#display" target="_blank">
              Token display ↗
            </a>
          )}
        </nav>
      </aside>
      <div className="body">
        <Tools {...work} page={page} pages={pages} />
        <header>
          <b>{work.role}</b>
          <small>
            {portfolio ? "Private demo" : local ? "Local demo" : "Hospital"} ·{" "}
            {work.today}
          </small>
          <button onClick={refresh}>Refresh</button>
          <button
            onClick={async () => {
              try {
                await api("/logout", {});
              } finally {
                sessionStorage.clear();
                history.replaceState(null, "", location.pathname);
                location.reload();
              }
            }}
          >
            <LogOut /> {portfolio ? "Switch role" : "Sign out"}
          </button>
        </header>
        {toast && (
          <div className="toast" role="status">
            {toast}
          </div>
        )}
        {error && <p role="alert">{error}</p>}
        {!Object.hasOwn(pages, page) ? (
          <main>
            <h1>Access denied</h1>
            <a href="#overview">Return to dashboard</a>
          </main>
        ) : sections(work.role)[page] ? (
          <Advanced {...work} page={page} key={page} />
        ) : page === "schedule" ? (
          <Reception />
        ) : (
          <Desk
            key={page}
            {...work}
            page={page}
            saved={async () => {
              await refresh();
              notice("Changes saved");
              setTimeout(() => notice(""), 3000);
            }}
          />
        )}
      </div>
    </div>
  );
}
function Desk({
  role,
  doctor,
  today,
  data,
  page,
  saved,
}: Workspace & { page: string; saved: () => Promise<void> }) {
  const [q, search] = useState(""),
    [filter, select] = useState(""),
    [sort, order] = useState(""),
    [offset, skip] = useState(0),
    [focus, view] = useState(sessionStorage.focusId || ""),
    [from, start] = useState(""),
    [until, end] = useState(""),
    [form, show] = useState<Form>(),
    [error, fail] = useState(""),
    [busy, lock] = useState(false),
    [times, setTimes] = useState<string[]>([]),
    [scope, narrow] = useState(""),
    [calendarDay, setDay] = useState(today);
  useEffect(() => {
    sessionStorage.removeItem("focusId");
    const show = (e: Event) => view((e as CustomEvent).detail);
    window.addEventListener("record", show);
    return () => window.removeEventListener("record", show);
  }, []);
  const admin = role.includes("Administrator"),
    desk = admin || role === "Receptionist",
    clinical = role === "Doctor",
    pharm = admin || role === "Pharmacist",
    ward = desk || role === "Nurse";
  const rows = (key: string) => data[key] || [];
  const index = new Map(
    Object.values(data)
      .flat()
      .map((r) => [r.id, r]),
  );
  const lookup = (id: string): Row => index.get(id) || {};
  const name = (id: string) => lookup(id).name || id?.slice(0, 8) || "—";
  const fmt = (key: string, v: string) =>
    key === "archived"
      ? +v
        ? "Archived"
        : "Active"
      : amounts.includes(key)
        ? money(+v || 0)
        : references[key]
          ? name(v)
          : String(v ?? "—").replace(/^(....-..-..)T/, "$1 ");
  const visits = rows("appointments"),
    tokens = rows("queue_tokens"),
    bills = rows("invoices"),
    stock = rows("medicines");
  const todayVisits = visits.filter((a) => a.slot.startsWith(today));
  const todays = tokens
    .filter((t) => lookup(t.appointment).slot?.startsWith(today))
    .sort((a, b) => +a.number - +b.number);
  const queue = todays.map((t) => {
    const a = lookup(t.appointment);
    const line = todays.filter(
      (x) => lookup(x.appointment).doctor === a.doctor,
    );
    const position = line.filter(
      (x) => x.status === "Waiting" && +x.number <= +t.number,
    ).length;
    return {
      ...t,
      patient: a.patient,
      doctor: a.doctor,
      slot: a.slot.slice(11),
      position: t.status === "Waiting" ? String(t.position ?? position) : "—",
      estimate:
        t.status === "Waiting"
          ? t.minutes !== undefined
            ? t.minutes + " min"
            : 15 *
                (position -
                  1 +
                  Number(
                    line.some((x) =>
                      ["Called", "Consulting"].includes(x.status),
                    ),
                  )) +
              " min"
          : "—",
    } as Row;
  });
  const stats = (r: Row) => {
    const docs =
      page === "departments"
        ? rows("doctors").filter((d) => d.department === r.id)
        : [r];
    const list = visits.filter((a) => docs.some((d) => d.id === a.doctor));
    const ids = new Set(list.map((a) => a.id));
    const waits = tokens
      .filter((t) => ids.has(t.appointment) && t.start)
      .map((t) => (Date.parse(t.start) - Date.parse(t.created)) / 60000);
    return {
      ...r,
      status: r.status || "Active",
      doctors: String(docs.length),
      visits: String(list.length),
      volume: String(new Set(list.map((a) => a.patient)).size),
      wait: waits.length
        ? Math.round(waits.reduce((a, b) => a + b, 0) / waits.length) + " min"
        : "—",
    } as Row;
  };
  const source: Row[] =
    page === "queue_tokens"
      ? queue
      : page === "doctors" || page === "departments"
        ? rows(page).map(stats)
        : page === "wards"
          ? rows(page).map((r) => {
              const beds = rows("beds").filter((b) => b.ward === r.id);
              return {
                ...r,
                total: String(beds.length),
                occupied: String(
                  beds.filter((b) => b.status === "Occupied").length,
                ),
              };
            })
          : page === "invoices"
            ? bills.map((b) => ({ ...b, balance: String(+b.amount - +b.paid) }))
            : rows(page);
  const current = source.find((r) => r.id === focus);
  const cols = words(fields[page] || "");
  const filtered = source.filter(
    (r) =>
      (!from || (r.slot || r.created || "").slice(0, 10) >= from) &&
      (!until || (r.slot || r.created || "").slice(0, 10) <= until) &&
      (!scope ||
        r.doctor === scope ||
        lookup(r.doctor).department === scope ||
        r.ward === scope) &&
      (!filter ||
        [r.status, fmt("archived", r.archived)].includes(filter) ||
        (filter === "Low stock" && +r.quantity <= +r.threshold) ||
        (filter === "Expired" && r.expiry < today) ||
        (filter === "Today" && r.slot?.startsWith(today))) &&
      [r.id, ...cols.map((k) => fmt(k, r[k]))]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  if (sort)
    filtered.sort(
      (a, b) =>
        (sort.startsWith("-") ? -1 : 1) *
        fmt(sort.replace("-", ""), a[sort.replace("-", "")]).localeCompare(
          fmt(sort.replace("-", ""), b[sort.replace("-", "")]),
          undefined,
          { numeric: true },
        ),
    );
  function edit(
    action: string,
    title: string,
    fields: string,
    values: Row = {},
  ) {
    fail("");
    show({ action, title, fields, values });
  }
  const btn = (
    action: string,
    title: string,
    fields = "",
    values: Row = {},
  ) => (
    <button onClick={() => edit(action, title, fields, values)}>{title}</button>
  );
  const docId = page === "doctors" ? focus : doctor;
  useEffect(() => {
    let active = true;
    setTimes([]);
    if (docId && (desk || clinical))
      api("/slots?doctor=" + docId + "&day=" + calendarDay)
        .then((t) => {
          if (active) setTimes(t);
        })
        .catch((e) => fail(e.message));
    return () => {
      active = false;
    };
  }, [docId, calendarDay, desk, clinical, form?.action]);
  const sum = (items: Row[], key: string) =>
    items.reduce((n, r) => n + Number(r[key]), 0);
  const revenue = (period: string) =>
    money(
      sum(
        rows("payments").filter((p) => p.created.startsWith(period)),
        "amount",
      ),
    );
  const valuation = money(stock.reduce((n, r) => n + +r.quantity * +r.cost, 0));
  const metrics: Record<string, string | number> = {};
  if (data.appointments) metrics["Visits today"] = todayVisits.length;
  if (data.queue_tokens)
    metrics["Waiting"] = queue.filter((t) => t.status === "Waiting").length;
  if (data.beds)
    metrics["Occupied beds"] = rows("beds").filter(
      (b) => b.status === "Occupied",
    ).length;
  if (data.medicines && pharm) {
    metrics["Inventory value"] = valuation;
    metrics["Low stock"] = stock.filter(
      (r) => +r.quantity <= +r.threshold,
    ).length;
    metrics["Expired"] = stock.filter((r) => r.expiry < today).length;
  }
  if (data.invoices) {
    metrics["Outstanding"] = money(sum(bills, "amount") - sum(bills, "paid"));
    if (desk) {
      metrics["Today received"] = revenue(today);
      metrics["Month received"] = revenue(today.slice(0, 7));
    }
  }
  if (data.prescriptions)
    metrics["Prescriptions"] = rows("prescriptions").length;
  const cards = (
    <section className="stats">
      {Object.entries(metrics).map(([key, v]) => (
        <article key={key}>
          {key}
          <strong>{v}</strong>
        </article>
      ))}
    </section>
  );
  function history(title: string, list: Row[], keys: string) {
    return (
      <details>
        <summary>
          {title} · {list.length}
        </summary>
        {list.length ? (
          list.map((r) => (
            <article key={r.id}>
              {words(keys).map((k) => (
                <div key={k}>
                  <b>{label(k)} </b>
                  {fmt(k, r[k])}
                </div>
              ))}
              {title === "Documents" && (
                <button
                  onClick={async () => {
                    try {
                      const a = document.createElement("a");
                      a.href =
                        "data:application/pdf;base64," +
                        (await api("/documents/" + r.id));
                      a.download = r.name + ".pdf";
                      a.click();
                    } catch (e) {
                      fail((e as Error).message);
                    }
                  }}
                >
                  Download PDF
                </button>
              )}
            </article>
          ))
        ) : (
          <p>No records</p>
        )}
      </details>
    );
  }
  function medical(patient: string) {
    const profile = lookup(patient);
    return (
      <>
        <h3>{profile.name}</h3>
        <p>{profile.id}</p>
        {profile.history !== undefined && (
          <article>
            History · {profile.history || "—"}
            <br />
            Allergies · {profile.allergies || "—"}
          </article>
        )}
        {Object.entries({
          appointments: "slot doctor status",
          consultations: "created doctor notes observations",
          vital_signs: "created readings",
          admissions: "created bed released",
          prescriptions:
            "created medicine dosage frequency duration instructions status",
          invoices: "created service amount paid status",
          documents: "name created",
        }).map(
          ([k, f]) =>
            data[k] && (
              <div key={k}>
                {history(
                  label(k),
                  rows(k).filter((r) => r.patient === patient),
                  f,
                )}
              </div>
            ),
        )}
      </>
    );
  }
  function actions(r: Row) {
    const id = { id: r.id };
    return (
      <section className="actions">
        {page === "patients" &&
          desk &&
          btn(
            "patient",
            "Edit patient",
            "name dob phone email address gender blood emergency archived" +
              (admin ? " history allergies" : ""),
            r,
          )}
        {page === "patients" &&
          (admin || clinical || role === "Nurse") &&
          btn("document", "Upload PDF", "name content", { patient: r.id })}
        {clinical &&
          ["patients", "queue_tokens", "appointments"].includes(page) &&
          btn("follow", "Book follow-up", "day slot", {
            patient: r.patient || r.id,
            doctor,
          })}
        {page === "doctors" && admin && (
          <>
            {btn("doctor", "Edit doctor", baseDoctor, r)}
            {btn("leave", "Add leave", "day", { doctor: r.id })}
          </>
        )}
        {page === "departments" &&
          admin &&
          btn("department", "Edit department", "name head status", r)}
        {page === "queue_tokens" && (desk || clinical) && (
          <>
            {r.status === "Waiting" && (
              <>
                <Estimate id={r.appointment} />
                {btn("call", "Call next", "", id)}
                {btn("transfer", "Transfer", "doctor", id)}
              </>
            )}
            {r.status === "Called" && (
              <>
                {btn("skip", "Skip", "", id)}
                {clinical && btn("start", "Start consultation", "", id)}
              </>
            )}
            {r.status === "Skipped" && btn("recall", "Recall", "", id)}
            {r.status === "Consulting" && clinical && (
              <>
                {btn(
                  "prescribe",
                  "Issue prescription",
                  "medicine dosage frequency duration instructions",
                  id,
                )}
                {btn(
                  "complete",
                  "Complete consultation",
                  "notes observations readings",
                  id,
                )}
              </>
            )}
          </>
        )}
        {page === "beds" && ward && r.status !== "Occupied" && (
          <>
            {desk &&
              r.status === "Available" &&
              btn("reserve", "Reserve bed", "patient minutes", {
                bed: r.id,
                minutes: "60",
              })}
            {desk &&
              r.status === "Reserved" &&
              btn("bed", "Cancel reservation", "", {
                bed: r.id,
                status: "Available",
              })}
            {btn("bed", "Change status", "status", {
              bed: r.id,
              status: r.status,
            })}
            {desk &&
              ["Available", "Reserved"].includes(r.status) &&
              btn("admit", "Admit patient", "patient", { bed: r.id })}
          </>
        )}
        {page === "admissions" && ward && !r.released && (
          <>
            {btn("move", "Transfer bed", "bed", id)}
            {btn(
              "discharge",
              "Discharge",
              "notes department admissionFee bedFee",
              id,
            )}
          </>
        )}
        {page === "medicines" && pharm && (
          <>
            {btn("purchase", "Receive stock", "quantity", id)}
            {btn("withdraw", "Stock out", "quantity", id)}
            {btn("threshold", "Reorder level", "threshold", r)}
          </>
        )}
        {page === "suppliers" &&
          pharm &&
          btn("supplier", "Edit supplier", "name phone", r)}
        {page === "prescriptions" &&
          pharm &&
          r.status === "Issued" &&
          btn("dispense", "Dispense", "quantity", id)}
        {page === "invoices" &&
          desk &&
          +r.balance > 0 &&
          btn("pay", "Simulate payment", "amount method", {
            ...id,
            amount: r.balance,
          })}
        {["prescriptions", "invoices"].includes(page) && (
          <button onClick={() => window.print()}>Print / Save PDF</button>
        )}
      </section>
    );
  }
  function detail(r: Row) {
    return (
      <div className="detail">
        <h2>
          {r.name || tabs[page]} · {r.id.slice(0, 8)}
        </h2>
        <div className="facts">
          {Object.keys(r)
            .filter((k) => !["hospital", "history", "allergies"].includes(k))
            .map((k) => (
              <div key={k}>
                <b>{label(k)}</b>
                {fmt(k, r[k])}
              </div>
            ))}
        </div>
        {actions(r)}
        {page === "patients" && medical(r.id)}
        {clinical &&
          ["queue_tokens", "appointments"].includes(page) &&
          medical(r.patient)}
        {page === "queue_tokens" &&
          data.history &&
          history(
            "Queue history",
            rows("history").filter((x) => x.appointment === r.appointment),
            "created status",
          )}
        {page === "appointments" &&
          data.history &&
          history(
            "Visit history",
            rows("history").filter((x) => x.appointment === r.id),
            "created status",
          )}
        {page === "departments" && (
          <>
            {history(
              "Assigned doctors",
              rows("doctors").filter((x) => x.department === r.id),
              "name specialty",
            )}
            {data.staff &&
              history(
                "Staff",
                rows("staff").filter((x) => x.department === r.id),
                "name job",
              )}
          </>
        )}
        {page === "doctors" && (
          <>
            {(desk || clinical) && (
              <>
                <label>
                  Availability
                  <input
                    type="date"
                    min={today}
                    value={calendarDay}
                    onChange={(e) => setDay(e.target.value)}
                  />
                </label>
                <article>
                  {times.map((t) => t.slice(11)).join(" · ") ||
                    "No available times"}
                </article>
              </>
            )}
            {rows("doctor_leaves")
              .filter((x) => x.doctor === r.id)
              .map((x) => (
                <section key={x.id}>
                  {x.day}
                  {admin && btn("restore", "Remove leave", "", { id: x.id })}
                </section>
              ))}
            {history(
              "Appointments",
              visits.filter((x) => x.doctor === r.id),
              "slot patient status",
            )}
          </>
        )}
        {page === "admissions" &&
          history(
            "Bed history",
            rows("transfers").filter((x) => x.admission === r.id),
            "created bed",
          )}
        {page === "invoices" && (
          <>
            {rows("items")
              .filter((x) => x.invoice === r.id)
              .map((x) => (
                <p key={x.id}>
                  {x.service} · {money(+x.amount)}
                </p>
              ))}
            {history(
              "Payments",
              rows("payments").filter((x) => x.invoice === r.id),
              "created amount method",
            )}
          </>
        )}
      </div>
    );
  }
  const reset = () => {
    skip(0);
    view("");
  };
  const filters =
    page === "patients"
      ? ["Active", "Archived"]
      : page === "medicines"
        ? ["Low stock", "Expired"]
        : [
            ...(page === "appointments" ? ["Today"] : []),
            ...new Set(source.map((r) => r.status).filter(Boolean)),
          ];
  const chart =
    page === "overview"
      ? role === "Pharmacist"
        ? stock
        : role === "Nurse"
          ? rows("beds")
          : visits
      : [];
  const groups = chart.reduce<Record<string, number>>((g, r) => {
    const k = r.status || r.category;
    g[k] = (g[k] || 0) + 1;
    return g;
  }, {});
  return (
    <main>
      <section>
        <div>
          <b>MERIDIAN HOSPITAL</b>
          <h1>{page === "overview" ? roleTitles[role] : tabs[page]}</h1>
        </div>
        {page === "patients" &&
          desk &&
          btn("register", "Register patient", "name phone dob")}
        {page === "doctors" &&
          admin &&
          btn("doctor", "Add doctor", baseDoctor, {
            opening: "8",
            closing: "20",
            weekdays: "0123456",
            capacity: "24",
          })}
        {page === "departments" &&
          admin &&
          btn("department", "Add department", "name status")}
        {page === "admissions" &&
          desk &&
          btn("admit", "Admit patient", "patient bed")}
        {page === "suppliers" &&
          pharm &&
          btn("supplier", "Add supplier", "name phone")}
        {page === "medicines" && pharm && (
          <>
            {btn(
              "batch",
              "New batch",
              "name generic category manufacturer batch expiry unit supplier cost price threshold",
            )}
            <button
              onClick={() => {
                const a = document.createElement("a");
                a.href = URL.createObjectURL(
                  new Blob(
                    [
                      [
                        cols,
                        ...filtered.map((r) => cols.map((k) => String(r[k]))),
                      ]
                        .map((row) =>
                          row
                            .map(
                              (v) =>
                                '"' +
                                v
                                  .replace(/^[=+@-]/, "'$&")
                                  .replaceAll('"', '""') +
                                '"',
                            )
                            .join(","),
                        )
                        .join("\n"),
                    ],
                    { type: "text/csv" },
                  ),
                );
                a.download = "inventory-paise.csv";
                a.click();
                URL.revokeObjectURL(a.href);
              }}
            >
              Export CSV
            </button>
          </>
        )}
        {page === "invoices" &&
          desk &&
          btn(
            "invoice",
            "New invoice",
            "patient department service amount discount",
            { discount: "0" },
          )}
      </section>
      {error && !form && <p role="alert">{error}</p>}
      {["overview", "medicines", "invoices"].includes(page) && cards}
      {page === "overview" ? (
        <>
          <Quick data={data} role={role} today={today} update={saved} />
          <section className="actions">
            {(clinical
              ? ["queue_tokens", "appointments", "patients"]
              : role === "Pharmacist"
                ? ["prescriptions", "medicines"]
                : role === "Nurse"
                  ? ["beds", "admissions"]
                  : role === "Patient"
                    ? ["patients", "prescriptions", "invoices"]
                    : ["schedule", "queue_tokens", "beds", "invoices"]
            ).map((k) => (
              <a key={k} href={"#" + k}>
                {tabs[k] || "Appointments"} ↗
              </a>
            ))}
          </section>
          <article>
            <h2>
              {role === "Pharmacist"
                ? "Inventory categories"
                : role === "Nurse"
                  ? "Bed status"
                  : "Appointment status"}
            </h2>
            {Object.entries(groups).map(([k, n]) => (
              <button className="bar" key={k} onClick={() => select(k)}>
                {k}
                <meter value={n} max={chart.length} />
                {n}
              </button>
            ))}
            {filter && (
              <p>
                {filter} · {((100 * groups[filter]) / chart.length).toFixed(1)}%
              </p>
            )}
            {!chart.length && <p>No records yet</p>}
          </article>
          {data.appointments &&
            history(
              "Today’s appointments",
              todayVisits.sort((a, b) => a.slot.localeCompare(b.slot)),
              "slot patient doctor status",
            )}
        </>
      ) : (
        <>
          <section className="actions">
            <input
              aria-label="Search records"
              placeholder="Search by name, ID or value"
              value={q}
              onChange={(e) => {
                search(e.target.value);
                reset();
              }}
            />
            {!!filters.length && (
              <select
                aria-label="Filter status"
                value={filter}
                onChange={(e) => {
                  select(e.target.value);
                  reset();
                }}
              >
                <option value="">All records</option>
                {filters.map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            )}
            {["beds", "queue_tokens", "appointments"].includes(page) && (
              <select
                aria-label="Filter assignment"
                onChange={(e) => {
                  narrow(e.target.value);
                  reset();
                }}
              >
                <option value="">All assignments</option>
                {(page === "beds"
                  ? rows("wards")
                  : [...rows("departments"), ...rows("doctors")]
                ).map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
              </select>
            )}
            <label>
              From
              <input
                type="date"
                value={from}
                onChange={(e) => {
                  start(e.target.value);
                  reset();
                }}
              />
            </label>
            <label>
              To
              <input
                type="date"
                value={until}
                onChange={(e) => {
                  end(e.target.value);
                  reset();
                }}
              />
            </label>
            <small>{filtered.length} records</small>
          </section>
          {page === "queue_tokens" && (
            <article>
              Current ·{" "}
              {filtered
                .filter((r) => ["Called", "Consulting"].includes(r.status))
                .map((r) => "#" + r.number)
                .join(", ") || "—"}{" "}
              &nbsp; Next ·{" "}
              {filtered
                .filter((r) => r.position === "1")
                .map((r) => "#" + r.number)
                .join(", ") || "—"}
              <small>
                Estimated at 15 minutes per preceding visit for the same doctor.
              </small>
            </article>
          )}
          {current && (
            <article className="selected">
              <button onClick={() => view("")}>Close record</button>
              {detail(current)}
            </article>
          )}
          {page === "beds" ? (
            <div className="grid">
              {filtered.map((r) => (
                <button
                  key={r.id}
                  className={r.status}
                  onClick={() => {
                    view(r.id);
                    window.scrollTo(0, 0);
                  }}
                >
                  {r.name}
                  <small>
                    {name(r.ward)} · {r.status}
                  </small>
                </button>
              ))}
            </div>
          ) : (
            <div className="panel scroll">
              <table>
                <thead>
                  <tr>
                    {cols.map((k) => (
                      <th key={k}>
                        <button
                          onClick={() => {
                            order(sort === k ? "-" + k : k);
                            skip(0);
                          }}
                        >
                          {label(k)}{" "}
                          {sort === k ? "↑" : sort === "-" + k ? "↓" : "↕"}
                        </button>
                      </th>
                    ))}
                    <th>Record</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.slice(offset, offset + 20).map((r) => (
                    <tr key={r.id}>
                      {cols.map((k) => (
                        <td key={k}>
                          {fmt(k, r[k])}
                          {k === "name" && <small>{r.id.slice(0, 8)}</small>}
                        </td>
                      ))}
                      <td>
                        <button
                          onClick={() => {
                            view(r.id);
                            window.scrollTo(0, 0);
                          }}
                        >
                          Open
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {!filtered.length && <p>No matching records</p>}
          {page !== "beds" && (
            <section className="actions">
              <button disabled={!offset} onClick={() => skip(offset - 20)}>
                Previous
              </button>
              Page {1 + offset / 20}
              <button
                disabled={offset + 20 >= filtered.length}
                onClick={() => skip(offset + 20)}
              >
                Next
              </button>
            </section>
          )}
        </>
      )}
      {form && (
        <dialog
          aria-label={form.title}
          ref={(el) => {
            if (el && !el.open) el.showModal();
          }}
          onCancel={(e) => {
            e.preventDefault();
            if (!busy) show(undefined);
          }}
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              lock(true);
              fail("");
              try {
                const payload: Row = { ...form.values };
                for (const [k, v] of new FormData(e.currentTarget)) {
                  if (v instanceof File) {
                    if (v.size > 2097152) throw Error("Maximum size 2 MB");
                    payload[k] = await new Promise((resolve, reject) => {
                      const reader = new FileReader();
                      reader.onload = () =>
                        resolve(String(reader.result).split(",")[1]);
                      reader.onerror = reject;
                      reader.readAsDataURL(v);
                    });
                  } else if (amounts.includes(k)) {
                    if (!/^\d+(\.\d{1,2})?$/.test(v))
                      throw Error("Use rupees with up to two decimal places");
                    const [r, p = ""] = v.split(".");
                    payload[k] = String(
                      Number(r) * 100 + Number(p.padEnd(2, "0")),
                    );
                  } else payload[k] = v;
                }
                const path =
                  form.action === "register"
                    ? "/patients"
                    : form.action === "follow"
                      ? "/appointments"
                      : "/actions/" + form.action;
                await api(
                  path,
                  Object.fromEntries(
                    Object.entries(payload)
                      .filter(([, v]) => v !== null)
                      .map(([k, v]) => [k, String(v)]),
                  ),
                );
                show(undefined);
                await saved();
              } catch (e) {
                fail((e as Error).message);
              } finally {
                lock(false);
              }
            }}
          >
            <h2>{form.title}</h2>
            {!form.fields && <span>Confirm this action?</span>}
            {words(form.fields).map((k) => {
              const choices: Row = {
                status:
                  form.action === "bed"
                    ? "Available Cleaning Maintenance"
                    : "Active Inactive",
                archived: "Active Archived",
                method: "Cash UPI Card",
              };
              const optional = words(
                "overrides head email address emergency gender blood history allergies",
              ).includes(k);
              const value = form.values[k] ?? (k === "capacity" ? "48" : "");
              return (
                <label key={k}>
                  {label(k)}{" "}
                  {amounts.includes(k)
                    ? "(₹)"
                    : k === "overrides"
                      ? "(optional, Mon=0, e.g. 0=8-12,2=10-16)"
                      : k === "weekdays"
                        ? "(0 Monday … 6 Sunday)"
                        : k === "content"
                          ? "(PDF up to 2 MB)"
                          : ""}
                  {references[k] ? (
                    <select name={k} defaultValue={value} required={!optional}>
                      <option value="">Choose {k}</option>
                      {rows(references[k])
                        .filter(
                          (r) =>
                            (k !== "bed" ||
                              ["Available", "Reserved"].includes(r.status)) &&
                            (k !== "patient" || !+r.archived) &&
                            (k !== "head" || r.department === focus),
                        )
                        .map((r) => (
                          <option value={r.id} key={r.id}>
                            {r.name} · {r.phone || r.batch || r.id.slice(0, 8)}
                          </option>
                        ))}
                    </select>
                  ) : choices[k] ? (
                    <select name={k} defaultValue={value}>
                      {words(choices[k]).map((v, i) => (
                        <option key={v} value={k === "archived" ? i : v}>
                          {v}
                        </option>
                      ))}
                    </select>
                  ) : k === "content" ? (
                    <input
                      required
                      type="file"
                      name={k}
                      accept="application/pdf"
                    />
                  ) : k === "slot" ? (
                    <select key={calendarDay} name="slot" required>
                      <option value="">Select time</option>
                      {times.map((t) => (
                        <option key={t} value={t}>
                          {t.slice(11)}
                        </option>
                      ))}
                    </select>
                  ) : k === "day" ? (
                    <input
                      type="date"
                      required
                      name="day"
                      min={today}
                      value={calendarDay}
                      onChange={(e) => {
                        setTimes([]);
                        setDay(e.target.value);
                      }}
                    />
                  ) : (
                    <input
                      name={k}
                      required={!optional}
                      defaultValue={
                        amounts.includes(k) && value !== ""
                          ? (Number(value) / 100).toFixed(2)
                          : value
                      }
                      step={amounts.includes(k) ? "0.01" : undefined}
                      type={
                        countFields.includes(k)
                          ? "number"
                          : ["expiry", "dob"].includes(k)
                            ? "date"
                            : k === "email"
                              ? "email"
                              : "text"
                      }
                      min={countFields.includes(k) ? 0 : undefined}
                      max={k === "dob" ? today : undefined}
                      pattern={k === "phone" ? "[0-9]{10}" : undefined}
                    />
                  )}
                </label>
              );
            })}
            {error && <p role="alert">{error}</p>}
            <section>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  fail("");
                  show(undefined);
                }}
              >
                Cancel
              </button>
              <button disabled={busy} className="primary">
                Confirm
              </button>
            </section>
          </form>
        </dialog>
      )}
    </main>
  );
}

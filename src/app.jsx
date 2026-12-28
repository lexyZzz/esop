import React, {
  useState as state,
  useEffect as effect,
  useRef as ref,
} from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Layers3,
  UsersRound,
  Calculator,
  ChartNoAxesCombined,
  ChartPie,
  ClipboardList,
  Settings,
  PanelLeft,
  Search,
  Bell,
  ChevronDown,
  ChevronsUpDown,
  ChevronRight,
  ArrowRight,
  Plus,
  Download,
  CalendarDays,
  ArrowUpRight,
  ArrowDownRight,
  Wallet,
  IndianRupee,
  FileSpreadsheet,
  X,
  Check,
  Upload,
  FileText,
  BookOpen,
  Building2,
  History,
  ChevronLeft,
  TrendingDown,
} from "lucide-react";
import "./style.css";

const nav = [
  ["Overview", LayoutDashboard],
  ["Grants", Layers3],
  ["Employees", UsersRound],
  ["Valuation", Calculator],
  ["Expenses", ChartNoAxesCombined],
  ["Forfeitures", TrendingDown],
  ["Cap table", ChartPie],
  ["Audit log", History],
  ["Settings", Settings],
  ["Methodology", BookOpen],
];
const colors = ["#099977", "#9174ea", "#5396e8", "#ed9849"];
const fmt = (n) =>
  new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(n);
const money = (n) => "₹" + fmt(n),
  precise = (n) =>
    "₹" +
    n.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
const short = (n) =>
  Math.abs(n) >= 1e7
    ? "₹" + (n / 1e7).toFixed(2) + " Cr"
    : Math.abs(n) >= 1e5
      ? "₹" + (n / 1e5).toFixed(2) + " L"
      : money(n);
const pct = (n) => (100 * n).toFixed(1) + "%";
const date = (d) =>
  new Date(d + "T00:00").toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
const initials = (s) =>
  s
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((t) => t[0])
    .join("")
    .toUpperCase();
const sum = (a, k) =>
  a.reduce((n, x) => n + (typeof k == "string" ? x[k] : k(x)), 0);
const fy = (d) => Number(d.slice(0, 4)) - (Number(d.slice(5, 7)) < 4 ? 1 : 0);
const year = (y) => "FY " + y + "–" + String(y + 1).slice(-2);
const months = "Apr May Jun Jul Aug Sep Oct Nov Dec Jan Feb Mar".split(" ");
const month = (y, i) =>
  new Date(Date.UTC(y, i + 3, 1)).toISOString().slice(0, 7);
const policyOptions = [
  "Ind AS 102",
  "ASC 718 · graded",
  "ASC 718 · straight",
  "ASC 718 · actual",
];
const fields =
  "employee department scheme start units spot strike rate dividend vol multiple term vest cliff step condition target probable forfeiture revision revised departure cohort".split(
    " ",
  );
const empty = (d) => ({
  employee: "",
  department: "Engineering",
  scheme: "ESOP " + d.slice(0, 4),
  start: d,
  units: 5000,
  spot: 500,
  strike: 250,
  rate: 6.5,
  vol: 35,
  dividend: 0,
  multiple: 2,
  term: 84,
  vest: 48,
  cliff: 12,
  step: 12,
  condition: "Service",
  target: 0,
  probable: true,
  forfeiture: 5,
  cohort: "",
});
function clean(form) {
  return Object.fromEntries(
    fields
      .filter((k) => form[k] != null && form[k] !== "")
      .map((k) => [k, form[k]]),
  );
}
async function api(path, body) {
  const upload = body instanceof FormData;
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          body: upload ? body : JSON.stringify(body),
          headers: upload ? {} : { "Content-Type": "application/json" },
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      Array.isArray(data.detail)
        ? data.detail.map((e) => e.loc.at(-1) + " · " + e.msg).join(", ")
        : data.detail || "Request failed",
    );
  return data;
}
function download(name, data) {
  const a = document.createElement("a"),
    json = name.endsWith("json");
  const cell = (x) =>
    '"' +
    (typeof x === "string" && /^[=+@-]/.test(x) ? "'" : "") +
    String(x ?? "").replaceAll('"', '""') +
    '"';
  const text = json
    ? JSON.stringify(data, null, 2)
    : "\ufeff" + data.map((row) => row.map(cell).join(",")).join("\r\n");
  a.href = URL.createObjectURL(new Blob([text]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
function Select({ value, onChange, items, icon: Icon, small }) {
  return (
    <div className={"select " + (small ? "small" : "")}>
      {Icon && <Icon size={16} />}
      <select
        aria-label={String(value)}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {items.map((x) => (
          <option
            key={x[0] && Array.isArray(x) ? x[0] : x}
            value={Array.isArray(x) ? x[0] : x}
          >
            {Array.isArray(x) ? x[1] : x}
          </option>
        ))}
      </select>
      <ChevronDown size={14} />
    </div>
  );
}
function Modal({ title, close, children, wide }) {
  return (
    <div
      className="shade"
      onMouseDown={(e) => e.target === e.currentTarget && close()}
    >
      <article
        role="dialog"
        aria-label={title}
        className={"modal " + (wide ? "wide" : "")}
      >
        <header>
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </header>
        <div className="body">{children}</div>
      </article>
    </div>
  );
}
function Table({ heads, children }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {heads.map((h, i) => (
              <th key={i}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}
function Field({
  label,
  value,
  set,
  opts,
  type = "number",
  required = true,
  ...props
}) {
  const handle = (e) =>
    set(
      type === "number" && e.target.value !== ""
        ? Number(e.target.value)
        : e.target.value,
    );
  return (
    <label>
      {label}
      {opts ? (
        <select value={value} onChange={handle}>
          {opts.map((x) => (
            <option key={x} value={Array.isArray(x) ? x[0] : x}>
              {Array.isArray(x) ? x[1] : x}
            </option>
          ))}
        </select>
      ) : (
        <input
          type={type}
          step="any"
          required={required}
          value={value ?? ""}
          onChange={handle}
          {...props}
        />
      )}
    </label>
  );
}
function curve(values, x, y) {
  return values
    .map((v, i) =>
      i
        ? "C" +
          (x(i - 1) + x(i)) / 2 +
          " " +
          y(values[i - 1]) +
          " " +
          (x(i - 1) + x(i)) / 2 +
          " " +
          y(v) +
          " " +
          x(i) +
          " " +
          y(v)
        : "M" + x(i) + " " + y(v),
    )
    .join(" ");
}
function Spark({ vals, i }) {
  const low = Math.min(...vals),
    range = Math.max(...vals) - low || 1;
  const path = curve(
    vals,
    (j) => 2 + (84 * j) / (vals.length - 1),
    (v) => 32 - (28 * (v - low)) / range,
  );
  return (
    <svg className="spark" aria-label="Monthly activity" viewBox="0 0 88 40">
      <defs>
        <linearGradient id={"s" + i} x2="0" y2="1">
          <stop stopColor={colors[i]} stopOpacity=".22" />
          <stop offset="1" stopColor={colors[i]} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={path + "V40H2Z"} fill={"url(#s" + i + ")"} />
      <path
        d={path}
        stroke={colors[i]}
        fill="none"
        strokeWidth="1.9"
        strokeLinecap="round"
      />
    </svg>
  );
}
function KPI({ title, value, i, icon: Icon, series, note, comparison }) {
  const delta = comparison?.[0] ? comparison[1] / comparison[0] - 1 : null;
  return (
    <section
      className="kpi"
      title={
        series
          ? "Sparkline shows monthly activity over the past 12 months. FY expense includes forecast periods."
          : undefined
      }
    >
      <div className="row">
        <span
          className="tile"
          style={{ color: colors[i], background: colors[i] + "19" }}
        >
          <Icon size={18} />
        </span>
        {title}
      </div>
      <strong>{value}</strong>
      <div className="trend">
        {note ||
          (delta == null ? (
            "No prior balance"
          ) : (
            <>
              <span className={delta < 0 ? "down" : ""}>
                {delta < 0 ? (
                  <ArrowDownRight size={14} />
                ) : (
                  <ArrowUpRight size={14} />
                )}
                {pct(Math.abs(delta))}
              </span>{" "}
              vs last year
            </>
          ))}
      </div>
      {series && <Spark vals={series} i={i} />}
    </section>
  );
}
function Chart({ a, b, labels, format = short, tick, decimal = false }) {
  const [hover, set] = state(null),
    box = ref(),
    [w, width] = state(620);
  effect(() => {
    const obs = new ResizeObserver(([e]) => width(e.contentRect.width));
    obs.observe(box.current);
    return () => obs.disconnect();
  }, []);
  const values = [...a, ...(b || [])],
    hi = Math.max(...values, decimal ? 1 : 1),
    lo = Math.min(...values);
  const raw = (hi - (lo > 0 ? lo * 0.9 : lo)) / 4,
    base = 10 ** Math.floor(Math.log10(raw));
  const step = decimal
    ? 0.25
    : ([1, 2, 2.5, 5, 7.5, 10].find((t) => t * base >= raw) || 10) * base;
  const min = decimal
    ? 0
    : Math.floor(Math.min(lo, lo > 0 ? lo * 0.9 : lo) / step) * step;
  const n = decimal ? 4 : Math.ceil((hi - min) / step),
    top = min + n * step;
  const x = (i) => 50 + ((w - 71) * i) / (a.length - 1),
    y = (v) => 13 + (192 * (top - v)) / (top - min);
  const fmtY = (v) =>
    tick
      ? tick(v)
      : Math.abs(v) >= 100000
        ? "₹" + +(v / 100000).toFixed(2) + "L"
        : Math.abs(v) >= 1000
          ? "₹" + +(v / 1000).toFixed(1) + "K"
          : money(v);
  const h = hover < a.length ? hover : null;
  return (
    <div className="chart" ref={box}>
      <svg
        width="100%"
        height="242"
        onPointerMove={(e) =>
          set(
            Math.max(
              0,
              Math.min(
                a.length - 1,
                Math.round(
                  ((e.clientX -
                    e.currentTarget.getBoundingClientRect().left -
                    50) /
                    (w - 71)) *
                    (a.length - 1),
                ),
              ),
            ),
          )
        }
        onPointerLeave={() => set(null)}
      >
        <defs>
          <linearGradient id="fill" x2="0" y2="1">
            <stop stopColor="#16ac86" stopOpacity=".2" />
            <stop offset="1" stopColor="#16ac86" stopOpacity=".008" />
          </linearGradient>
        </defs>
        {Array.from({ length: n + 1 }, (_, i) => min + step * i).map((v) => (
          <g key={v}>
            <path
              d={"M50 " + y(v) + "H" + (w - 18)}
              stroke="#e4e9e9"
              strokeDasharray="4 4"
            />
            <text x="0" y={y(v) + 4}>
              {fmtY(v)}
            </text>
          </g>
        ))}
        {labels.map((v, i) => (
          <text key={i} x={x(i)} y="232" textAnchor="middle">
            {w < 430 && i % 2 && a.length > 7 ? "" : v}
          </text>
        ))}
        <path d={curve(a, x, y) + "V205H50Z"} fill="url(#fill)" />
        {b && (
          <path
            d={curve(b, x, y)}
            fill="none"
            stroke={colors[1]}
            strokeWidth="2.5"
            strokeDasharray="6 5"
            strokeLinecap="round"
          />
        )}
        <path
          d={curve(a, x, y)}
          fill="none"
          stroke={colors[0]}
          strokeWidth="2.8"
          strokeLinecap="round"
        />
        {h != null && (
          <g>
            <path
              d={"M" + x(h) + " 10V205"}
              stroke="#a5adb5"
              strokeDasharray="4 4"
            />
            {[a, b].map(
              (s, i) =>
                s && (
                  <circle
                    key={i}
                    r="5"
                    cx={x(h)}
                    cy={y(s[h])}
                    fill={colors[i]}
                    stroke="white"
                    strokeWidth="2"
                  />
                ),
            )}
          </g>
        )}
      </svg>
      {h != null && (
        <div
          className="tooltip"
          style={{ left: Math.max(0, Math.min(w - 152, x(h) - 65)) }}
        >
          {labels[h]}
          <b>{format(a[h])}</b>
          {b && <b style={{ color: "#c3baff" }}>{format(b[h])}</b>}
        </div>
      )}
    </div>
  );
}
const Dot = ({ i }) => <i className="dot" style={{ background: colors[i] }} />;
function ExpenseChart({ grants, y }) {
  const [period, set] = state("Monthly");
  const series = (yrs) => {
    const arr = Array(period === "Monthly" ? 12 : 4).fill(0);
    for (const g of grants)
      for (const m of g.schedule)
        if (fy(m.date) === yrs)
          arr[
            Math.floor((((+m.date.slice(5, 7) + 8) % 12) * arr.length) / 12)
          ] += m.amount;
    return arr;
  };
  return (
    <section className="panel">
      <div className="between">
        <h2>Expense recognition</h2>
        <Select
          small
          items={["Monthly", "Quarterly"]}
          onChange={set}
          value={period}
        />
      </div>
      <div className="legend">
        <span>
          <i />
          {year(y)}
        </span>
        <span>
          <i />
          {year(y - 1)}
        </span>
      </div>
      <Chart
        a={series(y)}
        b={series(y - 1)}
        labels={period === "Monthly" ? months : ["Q1", "Q2", "Q3", "Q4"]}
        format={money}
      />
    </section>
  );
}
function Donut({ grants, go }) {
  const total = sum(grants, "units"),
    values = ["vested", "unvested", "forfeited"].map((k) => sum(grants, k));
  const [h, set] = state(null),
    names = ["Vested", "Unvested", "Forfeited"];
  return (
    <section className="panel donut">
      <div className="between">
        <h2>Vesting status</h2>
        <button
          aria-label="Explore grants"
          onClick={() => go("Grants")}
          className="icon"
        >
          <ArrowUpRight size={18} />
        </button>
      </div>
      <div className="ring">
        <svg viewBox="0 0 200 200">
          {!total && (
            <circle
              cx="100"
              cy="100"
              r="83"
              stroke="#eef2f2"
              strokeWidth="23"
              fill="none"
            />
          )}
          {values.map(
            (v, i) =>
              v > 0 && (
                <circle
                  key={i}
                  cx="100"
                  cy="100"
                  r="83"
                  fill="none"
                  stroke={colors[[0, 1, 3][i]]}
                  strokeWidth={h === i ? 28 : 23}
                  pathLength="100"
                  strokeDasharray={
                    Math.max(
                      0.05,
                      (100 * v) / total - (v === total ? 0 : 0.72),
                    ) + " 101"
                  }
                  strokeDashoffset={
                    (-100 * sum(values.slice(0, i), (v) => v)) / total
                  }
                  transform="rotate(-90 100 100)"
                  onPointerOver={() => set(i)}
                  onPointerLeave={() => set(null)}
                />
              ),
          )}
        </svg>
        <div>
          <b>{fmt(h == null ? total : values[h])}</b>
          <span>{h == null ? "Total options" : names[h]}</span>
        </div>
      </div>
      {values.map((v, i) => (
        <div
          key={i}
          className="slice"
          onMouseEnter={() => set(i)}
          onMouseLeave={() => set(null)}
        >
          <Dot i={[0, 1, 3][i]} />
          {names[i]}
          <b>{fmt(v)}</b>
          <span>{pct(v / (total || 1))}</span>
        </div>
      ))}
    </section>
  );
}
function Person({ g, i }) {
  return (
    <div className="row">
      <span className={"avatar a" + (i % 6)}>{initials(g.employee)}</span>
      <div>
        <b>{g.employee}</b>
        <small>{g.department}</small>
      </div>
    </div>
  );
}
const status = (g) =>
  g.planned
    ? "Planned"
    : g.forfeited
      ? "Forfeited"
      : g.vested === g.units
        ? "Vested"
        : g.vested
          ? "Vesting"
          : "Active";
function Grants({ grants, open, go, recent, people }) {
  const [query, Q] = state(""),
    [filter, F] = state("All statuses"),
    [page, P] = state(0);
  let rows = grants.filter(
    (g) =>
      (filter === "All statuses" || filter === status(g)) &&
      [g.id, g.employee, g.department, g.scheme]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  if (people)
    rows = [...new Set(rows.map((g) => g.employee))].map((name) => {
      const arr = rows.filter((g) => g.employee === name);
      return {
        ...arr[0],
        list: arr,
        total: sum(arr, "units"),
        balance: sum(arr, "vested"),
      };
    });
  const start = recent ? 0 : page * 12;
  return (
    <section className="list">
      <div className="between pad">
        {recent ? (
          <>
            <h2>Recent grants</h2>
            <button className="link" onClick={() => go("Grants")}>
              View all grants <ArrowRight size={15} />
            </button>
          </>
        ) : (
          <>
            <input
              className="find"
              placeholder={people ? "Search employees…" : "Search grants…"}
              value={query}
              onChange={(e) => {
                Q(e.target.value);
                P(0);
              }}
            />
            {!people && (
              <Select
                value={filter}
                onChange={(v) => {
                  F(v);
                  P(0);
                }}
                items={[
                  "All statuses",
                  "Planned",
                  "Active",
                  "Vesting",
                  "Vested",
                  "Forfeited",
                ]}
              />
            )}
          </>
        )}
      </div>
      <Table
        heads={
          people
            ? ["Employee", "Grants", "Options", "Vested", ""]
            : [
                "Employee",
                "Grant ID",
                "Grant date",
                "Options",
                "Fair value",
                "Status",
                "",
              ]
        }
      >
        {rows.slice(start, start + (recent ? 5 : 12)).map((g, i) => (
          <tr
            key={g.id}
            onClick={() =>
              open(people ? { kind: "employee", g } : { kind: "detail", g })
            }
          >
            <td>
              <Person g={g} i={i} />
            </td>
            {people ? (
              <>
                <td>{g.list.length}</td>
                <td>{fmt(g.total)}</td>
                <td>{fmt(g.balance)}</td>
              </>
            ) : (
              <>
                <td className="muted">{g.id}</td>
                <td>{date(g.start)}</td>
                <td>{fmt(g.units)}</td>
                <td>{money(g.value)}</td>
                <td>
                  <span className={"badge " + status(g)}>{status(g)}</span>
                </td>
              </>
            )}
            <td>
              <ChevronRight size={16} />
            </td>
          </tr>
        ))}
      </Table>
      {!rows.length && <p className="empty">No matching records</p>}
      {!recent && rows.length > 0 && (
        <div className="between pad">
          <span>
            {start + 1}–{Math.min(rows.length, start + 12)} of {rows.length}
          </span>
          <div className="row">
            <button disabled={!page} onClick={() => P(page - 1)}>
              <ChevronLeft />
            </button>
            <button
              disabled={start + 12 >= rows.length}
              onClick={() => P(page + 1)}
            >
              <ChevronRight />
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
function Inputs({ form, set, report, lab = false }) {
  const field = (k, label, opts, type = "number", props = {}) => (
    <Field
      label={label}
      value={form[k]}
      set={(v) => set({ ...form, [k]: v })}
      opts={opts}
      type={type}
      {...props}
    />
  );
  const [info, msg] = state("");
  async function peers(e) {
    try {
      const fd = new FormData();
      fd.append("file", e.target.files[0]);
      let r = await api("peers", fd);
      set({ ...form, vol: r.vol });
      msg(
        "Mean volatility from " +
          Object.keys(r.peers).length +
          " peers · " +
          r.vol +
          "%",
      );
    } catch (e) {
      msg(e.message);
    }
  }
  return (
    <>
      {!lab && (
        <>
          <h3>Grant details</h3>
          <div className="fields">
            {field("employee", "Employee name", null, "text", {
              placeholder: "Full name",
            })}
            {field("department", "Department", null, "text")}
            {field("scheme", "Scheme", null, "text")}
            {field("start", "Grant date", null, "date")}
          </div>
        </>
      )}
      <h3>Valuation assumptions</h3>
      <div className="fields">
        {field("units", "Options")}
        {field("spot", "Share price (₹)")}
        {field("strike", "Strike price (₹)")}
        {field("vol", "Volatility (%)")}
        {field("rate", "Risk-free rate (%)")}
        {field("dividend", "Dividend yield (%)")}
        {field("term", "Model term (months)")}
        {field("multiple", "Exercise multiple (0 = optimal)")}
      </div>
      <details>
        <summary>Estimate volatility from peer prices</summary>
        <p>
          Upload a CSV with symbol, date and close for each trading day. Uses
          the latest two years of adjusted closes per peer.
        </p>
        <input type="file" accept=".csv" onChange={peers} />
        <p>{info}</p>
      </details>
      {form.strike < form.spot && (
        <p>
          Strike is below the grant-date share price. Review the approved scheme
          and valuation inputs.
        </p>
      )}
      <h3>Vesting terms</h3>
      <div className="fields">
        {field("vest", "Vesting (months)")}
        {field("cliff", "Cliff (months)")}
        {field("step", "Frequency", [
          [1, "Monthly"],
          [3, "Quarterly"],
          [6, "Half-yearly"],
          [12, "Annually"],
        ])}
        {field(
          "condition",
          "Condition",
          ["Service", "Market", "Performance"],
          "text",
        )}
        {form.condition === "Market" &&
          field("target", "Price required at vest (₹)")}
        {form.condition === "Performance" && (
          <Field
            label="Performance outcome"
            opts={["Probable", "Not probable"]}
            value={form.probable ? "Probable" : "Not probable"}
            set={(v) => set({ ...form, probable: v === "Probable" })}
            type="text"
          />
        )}
        {!form.cohort && field("forfeiture", "Annual forfeiture (%)")}
        {!lab &&
          report &&
          field(
            "cohort",
            "Survival curve",
            [["", "Manual estimate"], ...Object.keys(report.curves)],
            "text",
          )}
      </div>
      {!lab && form.cohort && (
        <p>
          Saving uses the current cohort model and stores a snapshot of its
          curve.
        </p>
      )}
      {!lab && (
        <details open={!!form.revision || !!form.departure}>
          <summary>Revisions and departures</summary>
          <div className="fields">
            {field("revision", "Revision date", null, "date", {
              required: false,
            })}
            {field("revised", "Revised annual rate (%)", null, "number", {
              required: false,
            })}
            {field("departure", "Employee departure", null, "date", {
              required: false,
            })}
          </div>
        </details>
      )}
    </>
  );
}
function Lab({ today, open }) {
  const [g, set] = state({ ...empty(today), employee: "Scenario" }),
    [r, R] = state(null),
    [err, E] = state("");
  async function run(e) {
    e?.preventDefault();
    E("");
    try {
      R(await api("price", clean(g)));
    } catch (e) {
      E(e.message);
    }
  }
  effect(() => {
    run();
  }, []);
  return (
    <div className="split">
      <section className="panel">
        <form onSubmit={run}>
          <Inputs
            form={g}
            set={(v) => {
              set(v);
              R(null);
            }}
            lab
          />
          {err && <p className="error">{err}</p>}
          <button className="primary full">Run valuation</button>
        </form>
      </section>
      <div className="stack">
        {r ? (
          <>
            <section className="panel">
              <div className="between">
                <h2>{r.engine || "Binomial lattice"}</h2>
                <button
                  className="link"
                  onClick={() =>
                    open({ kind: "form", g: { ...g, employee: "" } })
                  }
                >
                  Use for grant <ArrowRight />
                </button>
              </div>
              <div className="big">
                {precise(r.price)} <small>per option</small>
              </div>
              Gross fair value {money(r.value)} · European benchmark{" "}
              {precise(r.benchmark)}
            </section>
            <section>
              <h2 className="pad">Vesting comparison</h2>
              <Table
                heads={[
                  "Frequency",
                  "FV / option",
                  "Year 1 cost",
                  "Total cost",
                ]}
              >
                {r.alternatives.map((x) => (
                  <tr key={x.label}>
                    <td>{x.label}</td>
                    <td>{precise(x.price)}</td>
                    <td>{money(x.year1)}</td>
                    <td>{money(x.cost)}</td>
                  </tr>
                ))}
              </Table>
            </section>
            <section>
              <h2 className="pad">Sensitivity per option</h2>
              <Table heads={["Volatility", "Term", "Fair value"]}>
                {r.sensitivity.map((x, i) => (
                  <tr key={i}>
                    <td>{x.vol}%</td>
                    <td>{x.term} months</td>
                    <td>{precise(x.price)}</td>
                  </tr>
                ))}
              </Table>
            </section>
          </>
        ) : (
          <section className="panel">
            Run the valuation to refresh the comparison.
          </section>
        )}
      </div>
    </div>
  );
}
function Expenses({ grants, y }) {
  let rows = [],
    total = 0;
  for (let i = 0; i < 4; i++) {
    const amount = sum(grants, (g) =>
      sum(g.schedule, (m) =>
        fy(m.date) === y &&
        Math.floor(((+m.date.slice(5, 7) + 8) % 12) / 3) === i
          ? m.amount
          : 0,
      ),
    );
    const adj = sum(grants, (g) =>
      sum(g.schedule, (m) =>
        fy(m.date) === y &&
        Math.floor(((+m.date.slice(5, 7) + 8) % 12) / 3) === i
          ? m.true_up
          : 0,
      ),
    );
    total += amount;
    rows.push([
      "Q" + (i + 1) + " · " + months[3 * i] + " – " + months[3 * i + 2],
      amount,
      adj,
      total,
      amount < 0 ? "Equity reserve" : "Staff cost",
      amount < 0 ? "Staff cost" : "Equity reserve",
    ]);
  }
  const heads = [
    "Quarter",
    "Expense (₹)",
    "Of which true-up (₹)",
    "FY cumulative (₹)",
    "Debit",
    "Credit",
  ];
  return (
    <div className="stack">
      <ExpenseChart grants={grants} y={y} />
      <section>
        <div className="between pad">
          <h2>Quarterly journal</h2>
          <button
            onClick={() =>
              download("journal.csv", [
                heads,
                ...rows.map((r) =>
                  r.map((v) => (typeof v === "number" ? v.toFixed(2) : v)),
                ),
              ])
            }
          >
            <Download /> CSV
          </button>
        </div>
        <Table heads={heads}>
          {rows.map((r) => (
            <tr key={r[0]}>
              {r.map((v, i) => (
                <td key={i}>{typeof v === "number" ? precise(v) : v}</td>
              ))}
            </tr>
          ))}
        </Table>
        <p className="pad">
          Includes future service estimates through March. Negative amounts
          reverse prior cost. Post the absolute amount to the indicated
          accounts.
        </p>
      </section>
    </div>
  );
}
function Models({ model: m }) {
  const [key, K] = state(Object.keys(m?.curves || {})[0]);
  if (!m)
    return (
      <section className="panel">
        <h2>No model loaded</h2>
        <p>
          Train on employee-grant history using survival.py and save the
          validated lookup to model.json. Manual assumptions remain available.
        </p>
      </section>
    );
  const curve = m.curves[key],
    labels = curve.map((_, i) => (i % 6 === 0 ? "M" + i : ""));
  return (
    <div className="stack">
      <section className="panel">
        <div className="between">
          <h2>
            {m.selected} selected · {m.records} {m.demo ? "synthetic " : ""}
            grants
          </h2>
          <button onClick={() => download("survival.json", m)}>
            <Download /> Model JSON
          </button>
        </div>
        <p>
          {m.events} events through {date(m.cutoff)}. The forest must beat Cox
          on both concordance and weighted calibration error across five
          employee-grouped folds.
        </p>
        <Table heads={["Model", "Harrell’s C ↑", "12-month error ↓"]}>
          {Object.entries(m.metrics).map(([k, v]) => (
            <tr key={k}>
              <td>
                {k} {k === m.selected ? "✓" : ""}
              </td>
              <td>{v.c.toFixed(3)}</td>
              <td>{pct(v.mae)}</td>
            </tr>
          ))}
        </Table>
      </section>
      <section className="panel">
        <div className="between">
          <h2>Service survival</h2>
          <Select value={key} items={Object.keys(m.curves)} onChange={K} />
        </div>
        <p>
          Grade / prior tenure in months / department · {pct(1 - curve[12])}{" "}
          expected forfeiture by month 12
        </p>
        <Chart a={curve} labels={labels} tick={pct} format={pct} decimal />
      </section>
      <section>
        <h2 className="pad">Cohort calibration at month 12</h2>
        <Table
          heads={["Grade / tenure", "Grants", "Kaplan–Meier", "Cox PH", "RSF"]}
        >
          {m.calibration.map((x) => (
            <tr key={x.group}>
              <td>{x.group}</td>
              <td>{x.n}</td>
              <td>{pct(x.actual)}</td>
              <td>{pct(x["Cox PH"])}</td>
              <td>{pct(x.RSF)}</td>
            </tr>
          ))}
        </Table>
      </section>
    </div>
  );
}
function Capital({ grants, space }) {
  const key = "capital-" + space;
  const [s, set] = state(
    () =>
      JSON.parse(localStorage.getItem(key) || "null") || {
        Founders: 3200000,
        "Series A": 1100000,
        "Series B": 700000,
        Employees: 160000,
        exercise: 60,
        accelerate: 20,
        round: 0,
        pool: 0,
        limit: 15,
        exit: 250,
      },
  );
  const field = (k, label = k, max = 1e10) => (
    <Field
      key={k}
      label={label}
      value={s[k]}
      min={0}
      max={max}
      set={(v) => {
        const next = { ...s, [k]: Math.min(max, Math.max(0, Number(v))) };
        set(next);
        localStorage.setItem(key, JSON.stringify(next));
      }}
    />
  );
  const classes = ["Founders", "Series A", "Series B", "Employees"];
  const base = sum(classes, (k) => s[k]);
  const exercised = sum(grants, (g) =>
    Math.floor(
      ((g.vested + (g.unvested * s.accelerate) / 100) * s.exercise) / 100,
    ),
  );
  const after = base + exercised + s.round + s.pool;
  const rows = [
    ...classes.map((k) => [
      k,
      s[k],
      s[k] + (k === "Employees" ? exercised : 0),
    ]),
    ["New investors", 0, s.round],
    ["New pool", 0, s.pool],
  ];
  return (
    <div className="stack">
      <section className="panel">
        <h2>Exercise & funding scenario</h2>
        <p>
          Enter existing shares, then model new issuance. Assumes all conditions
          are met and the new pool is fully issued at exit.
        </p>
        <div className="fields four">
          {classes.map((k) => field(k))}
          {field("round", "New round shares")}
          {field("pool", "Additional pool")}
          {field("limit", "Dilution ceiling (%)", 99)}
          {field("exit", "Exit proceeds (₹ Cr)")}
        </div>
        <div className="fields">
          {["exercise", "accelerate"].map((k, i) => (
            <Field
              key={k}
              label={
                (i ? "Unvested accelerated" : "Eligible options exercised") +
                " · " +
                s[k] +
                "%"
              }
              type="range"
              min={0}
              max={100}
              step={1}
              value={s[k]}
              set={(v) => set({ ...s, [k]: +v })}
            />
          ))}
        </div>
      </section>
      <div className="cards three">
        <KPI
          title="Options exercised"
          value={fmt(exercised)}
          icon={Layers3}
          i={0}
          note="Whole shares per grant"
        />
        <KPI
          title="Dilution"
          value={pct(1 - base / (after || 1))}
          icon={ChartPie}
          i={1}
          note={
            1 - base / (after || 1) > s.limit / 100
              ? "Over dilution ceiling"
              : "Within ceiling"
          }
        />
        <KPI
          title="Maximum new pool"
          value={fmt(
            Math.max(
              0,
              Math.floor(
                base / (1 - s.limit / 100) - base - exercised - s.round,
              ),
            ),
          )}
          icon={UsersRound}
          i={2}
          note="At the chosen ceiling"
        />
      </div>
      <section>
        <h2 className="pad">Ownership & exit waterfall</h2>
        <Table
          heads={[
            "Class",
            "Current",
            "Scenario",
            "Ownership",
            "Gross proceeds",
          ]}
        >
          {rows.map(([k, b, a]) => (
            <tr key={k}>
              <td>{k}</td>
              <td>{pct(b / (base || 1))}</td>
              <td>{fmt(a)}</td>
              <td>
                <div className="bar">
                  <span style={{ width: pct(a / (after || 1)) }} />
                </div>{" "}
                {pct(a / (after || 1))}
              </td>
              <td>{short((s.exit * 1e7 * a) / (after || 1))}</td>
            </tr>
          ))}
        </Table>
        <p className="pad">
          Illustrative pro rata distribution on {fmt(after)} shares, before
          exercise costs, preferences and taxes. Scenario inputs stay in this
          browser.
        </p>
      </section>
    </div>
  );
}
function HistoryLog({ space }) {
  const [rows, set] = state([]);
  effect(() => {
    api(space + "/audit").then(set);
  }, [space]);
  return (
    <section>
      <div className="between pad">
        <h2>Recorded changes</h2>
        <button onClick={() => download("audit.json", rows)}>
          <Download /> JSON
        </button>
      </div>
      {rows.map((r, i) => (
        <details className="record" key={i}>
          <summary>
            {r.action} · {r.user} · {new Date(r.stamp).toLocaleString("en-IN")}
          </summary>
          <pre>{JSON.stringify(r.data, null, 2)}</pre>
        </details>
      ))}
      {!rows.length && <p className="pad">No activity yet</p>}
    </section>
  );
}
function Guide() {
  return (
    <section className="panel prose">
      <h2>Model scope</h2>
      <p>
        Equity-settled calls in INR. Version 2 integrates the share price
        distribution at vesting and uses a moment-matched binomial tree for
        optimal American exercise after vesting. A positive exercise multiple
        forces exercise when the share price reaches that multiple of strike.
        The model approximates continuous monitoring. Yields are continuously
        compounded. Black–Scholes provides a European comparison only.
      </p>
      <h3>Vesting and conditions</h3>
      <p>
        The cliff releases accrued units, followed by periodic tranches. Market
        awards test a share price at each vesting date. Relative TSR and
        path-dependent barriers are outside this model. Performance awards use a
        single probable or not-probable assessment. Vesting status measures
        service only.
      </p>
      <h3>Recognition</h3>
      <p>
        Each tranche is expensed from grant to vest on monthly anniversaries.
        Service estimates affect expected units. Actual service through vest
        replaces the estimate. Market failure alone does not reverse cost. ASC
        718 straight-line applies only to service awards, with a vested floor.
        Actual mode books service forfeitures as they occur.
      </p>
      <h3>Review before posting</h3>
      <p>
        Confirm term, target, exercise behavior, peer selection, G-Sec yield,
        departures and performance outcomes independently. The register assumes
        no exercises or expirations. Values are planning estimates.
      </p>
      <a
        href="https://www.mca.gov.in/Ministry/pdf/IndAS102_2019.pdf"
        target="_blank"
        rel="noreferrer"
      >
        Ind AS 102 ↗
      </a>
      　
      <a
        href="https://dart.deloitte.com/USDART/home/publications/archive/deloitte-publications/heads-up/2016/fasb-simplifies-accounting-for-share-based"
        target="_blank"
        rel="noreferrer"
      >
        ASC 718 guidance ↗
      </a>
    </section>
  );
}
function App() {
  const loadId = ref(0);
  const [page, setPage] = state("Overview"),
    [data, D] = state(null),
    [space, S] = state(localStorage.space || "demo"),
    [policy, B] = state(localStorage.policy || policyOptions[0]),
    [y, Y] = state(null);
  const [modal, M] = state(null),
    [q, Q] = state(""),
    [menu, U] = state(""),
    [err, E] = state(""),
    [busy, W] = state(false),
    [toast, T] = state(""),
    [collapse, C] = state(false),
    [mobile, A] = state(false);
  const [form, F] = state({}),
    [file, L] = state(null),
    [company, H] = state(localStorage.company || "My company");
  const close = () => {
    M(null);
    U("");
    E("");
    A(false);
  };
  const open = (m) => {
    close();
    Q("");
    L(null);
    if (m.kind === "form") F(m.g || empty(data.end));
    M(m);
  };
  const go = (p) => {
    close();
    setPage(p);
    window.scrollTo(0, 0);
  };
  const refresh = async () => {
    const request = ++loadId.current;
    try {
      const query = "?policy=" + encodeURIComponent(policy);
      const first = await api(space + "/portfolio" + query);
      const end = y && y < fy(first.today) ? y + 1 + "-03-31" : first.today;
      const r =
        end === first.today
          ? first
          : await api(space + "/portfolio" + query + "&asof=" + end);
      if (request !== loadId.current) return;
      D({ ...r, end });
      if (!y) Y(fy(first.today));
    } catch (e) {
      E(e.message);
    }
  };
  effect(() => {
    refresh();
  }, [space, policy, y]);
  effect(() => {
    const key = (e) => {
      if (e.key === "Escape") close();
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        open({ kind: "search" });
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const message = (t) => {
    T(t);
    setTimeout(() => T(""), 3200);
  };
  async function save(e) {
    e.preventDefault();
    E("");
    W(true);
    try {
      let result;
      if (file) {
        const fd = new FormData();
        fd.append("file", file);
        result = await api(space + "/import", fd);
      } else
        result = await api(
          space + "/grants" + (form.id ? "?uid=" + form.id : ""),
          clean(form),
        );
      close();
      await refresh();
      message(
        result.saved + " grant" + (result.saved === 1 ? "" : "s") + " saved",
      );
      if (form.start > data.end && !file)
        message("Saved · grant falls after this reporting cutoff");
    } catch (e) {
      E(e.message);
    } finally {
      W(false);
    }
  }
  if (!data || !y)
    return <div className="empty">{err || "Loading portfolio…"}</div>;
  const { end, today, model, user } = data,
    grants = data.grants.filter((g) => g.start <= end);
  const current = fy(today),
    register =
      y === current
        ? data.grants.map((g) => ({ ...g, planned: g.start > today }))
        : grants,
    demo = space === "demo",
    org = demo ? "Aster Labs" : company;

  const priorDate = new Date(end + "T00:00:00Z");
  priorDate.setUTCFullYear(priorDate.getUTCFullYear() - 1);
  const prior = grants.filter(
    (g) => g.start <= priorDate.toISOString().slice(0, 10),
  );
  const totals = (list, yr) => [
    sum(list, "units"),
    sum(list, "value"),
    sum(grants, (g) =>
      sum(g.schedule, (m) => (fy(m.date) === yr ? m.amount : 0)),
    ),
    new Set(list.map((g) => g.employee)).size,
  ];
  const previous = totals(prior, y - 1),
    now = totals(grants, y);
  const history = Array.from({ length: 12 }, (_, i) => {
    const when = new Date(end + "T00:00:00Z");
    when.setUTCDate(1);
    when.setUTCMonth(when.getUTCMonth() + i - 11);
    const d = when.toISOString().slice(0, 7);
    const list = grants.filter((g) => g.start.slice(0, 7) === d);
    return [
      sum(list, "units"),
      sum(list, "value"),
      sum(grants, (g) =>
        sum(g.schedule, (m) => (m.date.slice(0, 7) === d ? m.amount : 0)),
      ),
      new Set(list.map((g) => g.employee)).size,
    ];
  });
  const cards = [
    ["Options granted", Layers3, fmt(now[0])],
    ["Total fair value", IndianRupee, short(now[1])],
    ["FY expense", Wallet, short(now[2])],
    ["Employees", UsersRound, fmt(now[3])],
  ];
  const choice = (
    <Select
      value={policy}
      items={policyOptions}
      onChange={(v) => {
        B(v);
        localStorage.policy = v;
      }}
    />
  );
  const report = () => open({ kind: "export" }),
    add = () => open({ kind: "form" });
  const workspace = (v) => {
    if (v !== space) {
      localStorage.space = v;
      S(v);
      D(null);
      Y(null);
    }
    go("Overview");
  };
  const section = (start, end) =>
    nav.slice(start, end).map(([p, I]) => (
      <button
        key={p}
        title={p}
        className={page === p ? "active" : ""}
        onClick={() => go(p)}
      >
        <I size={19} />
        <span>{p}</span>
      </button>
    ));
  const toggle = (k) => U(menu === k ? "" : k);
  const pickSearch = () =>
    grants
      .filter((g) =>
        (g.employee + " " + g.id + " " + g.department)
          .toLowerCase()
          .includes(q.toLowerCase()),
      )
      .slice(0, 8);
  const g = modal?.g;
  const actions = {
    Overview: "Portfolio overview",
    Valuation: "Grant valuation",
    Expenses: "Expense recognition",
    Forfeitures: "Forfeiture analysis",
    "Cap table": "Cap table & dilution",
  };
  return (
    <div
      className={
        "layout " + (collapse ? "collapsed " : "") + (mobile ? "mobile" : "")
      }
    >
      {(menu || mobile) && <div className="dismiss" onClick={close} />}
      <aside>
        <div className="logo">
          <svg width="34" height="34" viewBox="0 0 36 36">
            <path fill="#087b60" d="M1 6h10l8 16-5 10z" />
            <path fill="#0b9e77" d="M14 6h9l2 4-5 10z" />
            <path fill="#1bb88a" d="M27 6h9L23 32h-9z" />
          </svg>
          <span>Vestly</span>
        </div>
        <div className="switch">
          <button
            className="org"
            title="Switch workspace"
            onClick={() => toggle("org")}
          >
            <span className="orgicon">
              <Building2 size={18} />
            </span>
            <span>
              <b>{org}</b>
              <small>{demo ? "Demo workspace" : "Company workspace"}</small>
            </span>
            <ChevronsUpDown size={15} />
          </button>
          {menu === "org" && (
            <div className="pop">
              <button onClick={() => workspace("demo")}>
                Aster Labs · Demo {demo && <Check />}
              </button>
              <button onClick={() => workspace("company")}>
                {company} {!demo && <Check />}
              </button>
            </div>
          )}
        </div>
        <nav>
          <h4>Workspace</h4>
          {section(0, 3)}
          <h4>Analysis</h4>
          {section(3, 7)}
          <h4>Administration</h4>
          {section(7, 9)}
        </nav>
        <div className="asidebottom">
          <nav>{section(9, 10)}</nav>
          <div className="footnote">
            <span /> Local workspace
          </div>
        </div>
      </aside>
      <main>
        <div className="top">
          <div className="row">
            <button
              aria-label="Toggle navigation"
              className="icon"
              onClick={() =>
                window.innerWidth <= 900 ? A(!mobile) : C(!collapse)
              }
            >
              <PanelLeft size={19} />
            </button>
            <i className="divider" />
            <button className="search" onClick={() => open({ kind: "search" })}>
              <Search size={17} />
              <span>Search grants, employees...</span>
              <kbd>Ctrl K</kbd>
            </button>
          </div>
          <div className="row">
            <button
              className="icon bell"
              aria-label="Notifications"
              onClick={() => toggle("bell")}
            >
              <Bell size={20} />
              {grants.length > 0 && <i />}
            </button>
            {menu === "bell" && (
              <div className="pop alerts">
                <h3>Notifications</h3>
                <p>
                  {
                    grants.filter(
                      (g) =>
                        g.parts.some(
                          (p) =>
                            p.date > end &&
                            p.date <=
                              new Date(Date.parse(end) + 30 * 86400000)
                                .toISOString()
                                .slice(0, 10),
                        ) && !g.departure,
                    ).length
                  }{" "}
                  grants have a vesting date within 30 days of cutoff.
                </p>
                <button onClick={() => go("Audit log")}>
                  Review activity <ArrowRight />
                </button>
              </div>
            )}
            <i className="divider" />
            <button className="account" onClick={() => toggle("user")}>
              <span className="avatar">{demo ? "AM" : initials(user)}</span>
              <span>
                <b>{demo ? "Ananya Mehta" : user}</b>
                <small>{demo ? "Finance Admin" : "Company workspace"}</small>
              </span>
              <ChevronDown size={15} />
            </button>
            {menu === "user" && (
              <div className="pop user">
                <button onClick={() => go("Settings")}>
                  Workspace settings
                </button>
                <button onClick={() => go("Audit log")}>Audit log</button>
              </div>
            )}
          </div>
        </div>
        <div className="content">
          <div className="heading between">
            <div>
              <h1>{actions[page] || page}</h1>
              <div className="subtitle">
                As of {date(end)} <em /> {policy} <em /> INR
              </div>
            </div>
            <div className="row actions">
              {[
                "Overview",
                "Grants",
                "Employees",
                "Expenses",
                "Cap table",
              ].includes(page) && (
                <Select
                  icon={CalendarDays}
                  value={y}
                  items={Array.from({ length: 6 }, (_, i) => [
                    current - i,
                    year(current - i),
                  ])}
                  onChange={(v) => Y(+v)}
                />
              )}
              {page === "Grants" ? (
                <button onClick={() => open({ kind: "import" })}>
                  <Upload /> Import
                </button>
              ) : (
                ["Overview", "Expenses", "Employees"].includes(page) && (
                  <button onClick={report}>
                    <Download /> Export
                  </button>
                )
              )}
              {["Overview", "Grants"].includes(page) && (
                <button onClick={add} className="primary">
                  <Plus /> New grant
                </button>
              )}
              {page === "Expenses" && choice}
            </div>
          </div>
          {err && !modal && <p className="error">{err}</p>}
          {page === "Overview" && (
            <div className="stack">
              <div className="cards">
                {cards.map(([title, I, value], i) => (
                  <KPI
                    key={i}
                    title={title}
                    value={value}
                    i={i}
                    icon={I}
                    series={history.map((r) => r[i])}
                    comparison={[previous[i], now[i]]}
                  />
                ))}
              </div>
              <div className="graphs">
                <ExpenseChart grants={grants} y={y} />
                <Donut grants={grants} go={go} />
              </div>
              <Grants grants={grants} open={open} go={go} recent />
            </div>
          )}
          {["Employees", "Grants"].includes(page) && (
            <Grants
              key={page + y}
              grants={register}
              open={open}
              people={page === "Employees"}
            />
          )}
          {page === "Valuation" && <Lab today={today} open={open} />}
          {page === "Expenses" && <Expenses grants={grants} y={y} />}
          {page === "Forfeitures" && <Models model={model} />}
          {page === "Cap table" && <Capital grants={grants} space={space} />}
          {page === "Audit log" && <HistoryLog space={space} />}
          {page === "Methodology" && <Guide />}
          {page === "Settings" && (
            <section className="panel prose">
              <h2>Workspace settings</h2>
              <p>
                {demo
                  ? "Aster Labs uses synthetic data. Switch to your separate company register to add actual grants."
                  : "Company grant records persist in the local database."}
              </p>
              {!demo && (
                <Field
                  label="Display name"
                  type="text"
                  value={company}
                  set={(v) => {
                    H(v);
                    localStorage.company = v;
                  }}
                />
              )}
              <button onClick={() => workspace(demo ? "company" : "demo")}>
                Switch to {demo ? company : "Aster Labs"}
              </button>
              <h3>Recognition policy</h3>
              {choice}
              <p>
                India · April to March · INR. This selection changes modeled
                costs throughout the workspace.
              </p>
              <button onClick={() => go("Methodology")}>
                View methodology <ArrowRight />
              </button>
            </section>
          )}
        </div>
      </main>
      {modal?.kind === "form" && (
        <Modal
          title={form.id ? "Edit " + form.id : "New grant"}
          close={close}
          wide
        >
          <form onSubmit={save}>
            <Inputs form={form} set={F} report={model} />
            {err && <p className="error">{err}</p>}
            <footer>
              <button type="button" onClick={close}>
                Cancel
              </button>
              <button disabled={busy} className="primary">
                {busy ? "Saving…" : form.id ? "Save changes" : "Create grant"}
              </button>
            </footer>
          </form>
        </Modal>
      )}
      {modal?.kind === "search" && (
        <Modal title="Search workspace" close={close}>
          <input
            className="find"
            autoFocus
            placeholder="Employee, department or grant ID"
            value={q}
            onChange={(e) => Q(e.target.value)}
          />
          {pickSearch().map((g, i) => (
            <button
              key={g.id}
              className="result"
              onClick={() => open({ kind: "detail", g })}
            >
              <Person g={g} i={i} />
              {g.id}
            </button>
          ))}
          {!pickSearch().length && <p>No results</p>}
        </Modal>
      )}
      {modal?.kind === "employee" && (
        <Modal title={g.employee} close={close}>
          {g.list.map((x) => (
            <button
              key={x.id}
              className="result"
              onClick={() => open({ kind: "detail", g: x })}
            >
              {x.id} · {x.scheme} <b>{fmt(x.units)} options</b>
              <ChevronRight />
            </button>
          ))}
        </Modal>
      )}
      {modal?.kind === "detail" && (
        <Modal title={g.employee + " · " + g.id} close={close} wide>
          <div className="between">
            <span>
              {g.scheme} · {date(g.start)}
            </span>
            <button onClick={() => open({ kind: "form", g })}>
              Edit grant
            </button>
          </div>
          <h3>
            {fmt(g.units)} options · {precise(g.price)} each
          </h3>
          <p>
            {g.condition} · Strike {money(g.strike)} · Volatility {g.vol}% ·{" "}
            {g.term} months
          </p>
          <p>
            Grant fair value {money(g.value)} · Expected cost {money(g.cost)}
          </p>
          <Table heads={["Vest date", "Units", "FV / option", "Expected cost"]}>
            {g.parts.map((t) => (
              <tr key={t.month}>
                <td>{date(t.date)}</td>
                <td>{fmt(t.units)}</td>
                <td>{precise(t.price)}</td>
                <td>{precise(t.expected)}</td>
              </tr>
            ))}
          </Table>
          <footer>
            <button
              onClick={() =>
                download(g.id + ".csv", [
                  ["Date", "Expense", "Of which true-up", "Cumulative"],
                  ...g.schedule.map((m) => [
                    m.date,
                    m.amount,
                    m.true_up,
                    m.cumulative,
                  ]),
                ])
              }
            >
              <Download /> Monthly schedule
            </button>
          </footer>
        </Modal>
      )}
      {modal?.kind === "import" && (
        <Modal title="Import grants" close={close}>
          <p>
            Use the template column names in a CSV or XLSX file. Dates use
            YYYY-MM-DD. All rows are validated before saving.
          </p>
          <button
            onClick={() => {
              const example = { ...empty(today), employee: "Sample employee" };
              download("grants-template.csv", [
                fields,
                fields.map((k) => example[k]),
              ]);
            }}
          >
            <Download /> CSV template
          </button>
          <form onSubmit={save}>
            <input
              type="file"
              required
              accept=".csv,.xlsx"
              onChange={(e) => L(e.target.files[0])}
            />
            {err && <p className="error">{err}</p>}
            <footer>
              <button className="primary" disabled={busy}>
                {busy ? "Validating…" : "Import grants"}
              </button>
            </footer>
          </form>
        </Modal>
      )}
      {modal?.kind === "export" && (
        <Modal title="Export portfolio" close={close}>
          <p>
            {org} · {date(end)} · {policy}
          </p>
          <a
            className="result"
            href={
              "/api/" +
              space +
              "/report?policy=" +
              encodeURIComponent(policy) +
              "&asof=" +
              end
            }
            onClick={close}
          >
            <FileText />
            Valuation report · PDF
            <Download />
          </a>
          <button
            className="result"
            onClick={() => {
              const keys = [
                ...fields,
                "id",
                "price",
                "value",
                "cost",
                "vested",
                "unvested",
                "forfeited",
              ];
              download("portfolio.csv", [
                keys,
                ...grants.map((g) => keys.map((k) => g[k])),
              ]);
              close();
            }}
          >
            <FileSpreadsheet />
            Grant register · CSV
            <Download />
          </button>
          <button
            className="result"
            onClick={() => {
              download("valuation.json", { policy, end, grants, model });
              close();
            }}
          >
            <ClipboardList />
            Full calculations · JSON
            <Download />
          </button>
        </Modal>
      )}
      {toast && (
        <div className="toast">
          <Check />
          {toast}
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);

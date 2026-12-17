import React, { useState, useRef, useEffect } from "react";
import {
  Upload,
  Database,
  ArrowLeft,
  ArrowUpRight,
  Download,
  ChartNoAxesColumn,
  Search,
  ArrowUp,
  RefreshCcw,
} from "lucide-react";
import "./analyst.css";

const fmt = (v) =>
  v == null
    ? "Missing"
    : typeof v === "number"
      ? v.toLocaleString(undefined, { maximumFractionDigits: 5 })
      : v;
const base = {
  operation: "count",
  metric: "",
  group: "",
  filter: "",
  comparison: "=",
  value: "",
  period: "",
  sort: "highest",
  limit: 100,
};
const names = {
  count: "Rows",
  sum: "Total",
  avg: "Average",
  min: "Minimum",
  max: "Maximum",
  distinct: "Unique",
};
function csv(name, rows) {
  const text = rows
    .map((row) =>
      row
        .map((x) => {
          const s = String(x ?? "");
          return (
            '"' +
            (typeof x === "string" && /^\s*[=+@\-\t\r]/.test(s) ? "'" : "") +
            s.replaceAll('"', '""') +
            '"'
          );
        })
        .join(","),
    )
    .join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(["\ufeff", text], { type: "text/csv;charset=utf-8" }),
  );
  link.download = name + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
function findings(rows, cols, index) {
  const info = [];
  const points = rows.map((r) => r[index]).filter((x) => typeof x === "number");
  if (points.length < 3) return info;
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const avg = mean(points),
    sd = Math.sqrt(mean(points.map((x) => (x - avg) ** 2)));
  const unusual = points.filter((x) => Math.abs(x - avg) > 2 * sd);
  info.push(
    cols[index].name +
      " averages " +
      fmt(avg) +
      " across " +
      fmt(points.length) +
      " numeric values. " +
      unusual.length +
      " fall more than two standard deviations from the mean.",
  );
  let best = null;
  cols.forEach(({ name, kind }, i) => {
    if (i === index || kind !== "number") return;
    const pairs = rows.filter((r) => r[index] != null && r[i] != null);
    if (pairs.length < 3) return;
    const a = mean(pairs.map((r) => r[index])),
      b = mean(pairs.map((r) => r[i]));
    let ab = 0,
      aa = 0,
      bb = 0;
    for (const row of pairs) {
      const x = row[index] - a,
        y = row[i] - b;
      ab += x * y;
      aa += x * x;
      bb += y * y;
    }
    const r = ab / Math.sqrt(aa * bb);
    if (Number.isFinite(r) && (!best || Math.abs(best.r) < Math.abs(r)))
      best = { name, r, n: pairs.length };
  });
  if (best)
    info.push(
      "Strongest linear association with " +
        cols[index].name +
        " is " +
        best.name +
        " (Pearson r = " +
        best.r.toFixed(2) +
        ", " +
        best.n +
        " pairs).",
    );
  return info;
}
function Grid({ headers, rows }) {
  const [term, search] = useState(""),
    [page, go] = useState(0);
  const filtered = term
    ? rows.filter((r) =>
        r.some((x) =>
          String(x ?? "")
            .toLowerCase()
            .includes(term.toLowerCase()),
        ),
      )
    : rows;
  return (
    <>
      <div className="aRow">
        <Search />
        <input
          aria-label="Search rows"
          placeholder="Search rows"
          value={term}
          onChange={(e) => {
            search(e.target.value);
            go(0);
          }}
        />
        <small>{filtered.length} matches</small>
      </div>
      <div className="aScroll">
        <table>
          <thead>
            <tr>
              {headers.map((h, i) => (
                <th key={i}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.slice(page, page + 15).map((r, i) => (
              <tr key={i}>
                {r.map((v, k) => (
                  <td key={k}>{fmt(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="aRow">
        <button disabled={!page} onClick={() => go(page - 15)}>
          Previous
        </button>
        <small>
          Page {1 + page / 15} of {Math.max(1, Math.ceil(filtered.length / 15))}
        </small>
        <button
          disabled={page + 15 >= filtered.length}
          onClick={() => go(page + 15)}
        >
          Next
        </button>
      </div>
    </>
  );
}
function Chart({ values, type }) {
  const [focus, point] = useState(0);
  if (!values.length) return <p>No matching rows. Change the filter.</p>;
  if (values.length === 1)
    return (
      <div className="aMetric">
        {fmt(values[0][1])}
        <small>{fmt(values[0][0])}</small>
      </div>
    );
  const data = values.filter((r) => r[1] != null).slice(0, 30);
  if (!data.length) return <p>No numeric results</p>;
  const min = Math.min(0, ...data.map((r) => r[1])),
    max = Math.max(0, ...data.map((r) => r[1])),
    x = (i) => 25 + ((i + 0.5) * 750) / data.length,
    y = (v) => 185 - (165 * (v - min)) / (max - min || 1);
  return (
    <div className="aChart">
      <div className="aRow">
        <b>
          {fmt(data[focus]?.[0])} · {fmt(data[focus]?.[1])}
        </b>
        <small>{data.length} plotted · hover or tap</small>
      </div>
      <svg viewBox="0 0 800 218" role="img" aria-label="Query results">
        {[20, 75, 130, 185, y(0)].map((a, i) => (
          <path
            key={i}
            d={"M25 " + a + " H775"}
            stroke="var(--line)"
            strokeDasharray={i === 4 ? "" : "4 5"}
          />
        ))}
        {type === "Line" && (
          <polyline
            fill="none"
            stroke="var(--accent)"
            strokeWidth="3"
            points={data.map(([, v], i) => [x(i), y(v)].join(",")).join(" ")}
          />
        )}
        {data.map(([label, v], i) => (
          <g
            key={i}
            tabIndex={0}
            aria-label={fmt(label) + " " + fmt(v)}
            onFocus={() => point(i)}
            onPointerMove={() => point(i)}
            onClick={() => point(i)}
            fill={focus === i ? "var(--accent)" : "var(--ink)"}
          >
            {type === "Bars" ? (
              <rect
                x={x(i) - 230 / data.length}
                y={Math.min(y(0), y(v))}
                width={460 / data.length}
                height={Math.max(1, Math.abs(y(v) - y(0)))}
                rx="3"
              />
            ) : (
              <circle cx={x(i)} cy={y(v)} r={focus === i ? 7 : 4} />
            )}
            {i % Math.ceil(data.length / 6) === 0 && (
              <text x={x(i)} y="208" textAnchor="middle" fontSize="14">
                {String(fmt(label)).slice(0, 10)}
              </text>
            )}
            <rect
              x={x(i) - 375 / data.length}
              y="0"
              width={750 / data.length}
              height="215"
              fill="transparent"
            />
          </g>
        ))}
      </svg>
    </div>
  );
}
export default function Analyst({ api, model, back, demoAccess }) {
  const worker = useRef(),
    file = useRef(),
    picker = useRef(),
    pending = useRef();
  const [dataset, setData] = useState(null),
    [plan, setPlan] = useState(base),
    [result, setResult] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [question, ask] = useState(""),
    [view, tab] = useState("Analysis"),
    [chart, plot] = useState("Bars"),
    [engine, choose] = useState(""),
    [code, secret] = useState("");
  useEffect(
    () => () => {
      worker.current?.terminate();
      clearTimeout(pending.current);
    },
    [],
  );
  function request(msg) {
    if (!worker.current)
      worker.current = new Worker(
        new URL("./analyst.worker.js", import.meta.url),
        { type: "module" },
      );
    return new Promise((resolve, reject) => {
      const w = worker.current;
      const stop = () => {
        w.terminate();
        worker.current = null;
        setData(null);
        reject(Error("Data engine stopped. Reload a smaller file."));
      };
      pending.current = setTimeout(stop, 20000);
      w.onmessage = (e) => {
        clearTimeout(pending.current);
        if (e.data.error) reject(Error(e.data.error));
        else resolve(e.data);
      };
      w.onerror = () => {
        clearTimeout(pending.current);
        stop();
      };
      w.postMessage(msg);
    });
  }
  async function run(fn) {
    if (busy) return;
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function calculate(spec, source = "Controls") {
    const res = await request({ plan: spec });
    setPlan(spec);
    setResult({ ...res, spec, source });
    tab("Analysis");
    plot(spec.period ? "Line" : "Bars");
  }
  function load(f, sheet = "", clean = false, restore = false, remote = "") {
    run(async () => {
      const data = remote
        ? (await api("snapshot", { engine: remote, code })).data
        : undefined;
      const d = await request({ file: f, sheet, clean, restore, data });
      file.current = f;
      const demo = restore ? dataset.demo : !remote && !f;
      const name = restore ? dataset.name : f?.name || remote || "Sample store";
      setData({ ...d, name, demo, clean, sheet: sheet || d.sheets[0] || "" });
      setResult(null);
      secret("");
      choose("");
      ask("");
      const metric = d.columns.find((c) => c.kind === "number")?.name || "";
      const group =
        d.columns.find((c) => c.kind !== "number" && c.unique <= 30)?.name ||
        "";
      const next = demo
        ? {
            ...base,
            operation: "sum",
            group: "Product",
            metric: "Revenue",
            filter: "Status",
            value: "paid",
          }
        : { ...base, operation: metric ? "sum" : "count", metric, group };
      setPlan(next);
      await calculate(next, "Starting view");
    });
  }
  const cols = dataset?.columns || [],
    rows = dataset?.rows || [],
    spec = result?.spec;
  const headers = cols.map((c) => c.name);
  const insights = React.useMemo(
    () => findings(rows, cols, headers.indexOf(spec?.metric)),
    [dataset, spec],
  );
  const change = (settings) => setPlan({ ...plan, ...settings });
  const options = cols.map((c) => <option key={c.name}>{c.name}</option>);
  const label = spec
    ? names[spec.operation] +
      (spec.operation === "count" ? "" : " of " + spec.metric) +
      (spec.group ? " by " + (spec.period || spec.group) : "") +
      (spec.filter
        ? " · " + spec.filter + " " + spec.comparison + " " + spec.value
        : "")
    : "";
  const stats = result?.values.filter((r) => r[1] != null) || [];
  const top = stats.reduce((a, b) => (!a || b[1] > a[1] ? b : a), null);
  const summary =
    stats.length > 1
      ? (spec.period && spec.sort === "label"
          ? "From " +
            stats[0][0] +
            " to " +
            stats.at(-1)[0] +
            ", the result changed by " +
            fmt(stats.at(-1)[1] - stats[0][1]) +
            ". "
          : "") +
        "Highest displayed value is " +
        fmt(top[1]) +
        " for " +
        fmt(top[0]) +
        "."
      : "";
  const report = [label, summary, ...insights].filter(Boolean);
  return (
    <main className="analyst">
      <div className="aRow">
        <button onClick={back}>
          <ArrowLeft /> Chat
        </button>
        <span className="aSpace" />
        <button onClick={() => picker.current.click()}>
          <Upload />
          Import
        </button>
        <button onClick={() => choose(engine ? "" : "postgres")}>
          <Database />
          Connect
        </button>
      </div>
      <input
        hidden
        ref={picker}
        type="file"
        accept=".csv,.xlsx,.sqlite,.sqlite3,.db"
        onChange={(e) => {
          const f = e.target.files[0];
          if (f) load(f);
          e.target.value = "";
        }}
      />
      <h1 className={dataset ? "compact" : ""}>
        Data <em>Analyst</em>
      </h1>
      <fieldset disabled={busy}>
        {engine && (
          <section>
            <h3>Read-only snapshot</h3>
            <p>
              {demoAccess
                ? "Demo access active. PostgreSQL contains subscriptions and MySQL contains orders. Leave the optional code blank to load the demo."
                : "For demo access, sign out and sign in with the authorized Google account. Other sources require a separate access code."}{" "}
              <a
                href="https://github.com/Charles-Dsouza3/RouteForge/blob/main/ANALYST.md"
                target="_blank"
                rel="noreferrer"
              >
                Setup guide ↗
              </a>
            </p>
            <div className="aRow">
              <select
                aria-label="Database"
                value={engine}
                onChange={(e) => choose(e.target.value)}
              >
                <option value="postgres">PostgreSQL</option>
                <option value="mysql">MySQL</option>
              </select>
              <input
                type="password"
                autoComplete="off"
                aria-label="Source access code"
                placeholder={
                  demoAccess
                    ? "Optional custom source code"
                    : "Source access code"
                }
                value={code}
                onChange={(e) => secret(e.target.value)}
              />
              <button
                className="solid"
                onClick={() => load(null, "", false, false, engine)}
              >
                Load snapshot
              </button>
            </div>
          </section>
        )}
        {!dataset ? (
          <section
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]);
            }}
          >
            <ChartNoAxesColumn />
            <h2>What’s in your data?</h2>
            <p>
              Drop a CSV, Excel (.xlsx) or SQLite file here. Explore it locally,
              ask a question or download a report.
            </p>
            <button className="solid" onClick={() => picker.current.click()}>
              Choose file <Upload />
            </button>
            <small>8 MB · 10,000 rows · 80 columns</small>
            <button onClick={() => load(null)}>
              Explore the sample store <ArrowUpRight />
            </button>
          </section>
        ) : (
          <>
            <div className="aRow">
              <b>{dataset.name}</b>
              <small>
                {fmt(rows.length)} rows · {cols.length} fields
              </small>
              {dataset.sheets.length > 0 && (
                <select
                  aria-label="Sheet or table"
                  value={dataset.sheet}
                  onChange={(e) => load(file.current, e.target.value)}
                >
                  {dataset.sheets.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              )}
              <span className="aSpace" />
              <button
                onClick={() => {
                  worker.current?.terminate();
                  worker.current = null;
                  file.current = null;
                  setData(null);
                  setResult(null);
                  fail("");
                  ask("");
                }}
              >
                Clear data
              </button>
            </div>
            {dataset.demo && (
              <small>
                One row per order item. Revenue is in cents before filtering by
                payment status.
              </small>
            )}
            <section>
              <form
                className="aRow"
                onSubmit={(e) => {
                  e.preventDefault();
                  run(async () => {
                    const out = await api("analysis", {
                      model,
                      question,
                      columns: cols.map(({ name, kind }) => ({ name, kind })),
                    });
                    await calculate(out.plan, out.model);
                  });
                }}
              >
                <input
                  aria-label="Ask about data"
                  value={question}
                  onChange={(e) => ask(e.target.value)}
                  maxLength={1200}
                  placeholder={
                    dataset.demo
                      ? "What is total revenue by city for paid orders?"
                      : "Ask about " + headers.slice(0, 3).join(", ") + "…"
                  }
                />
                <button className="solid" disabled={!question.trim()}>
                  <ArrowUp />
                  Analyze
                </button>
              </form>
              <small>
                AI receives your question and column names and types. Rows stay
                in this tab. Leaving Data Analyst clears the workspace.
              </small>
            </section>
            <nav className="aRow">
              {["Analysis", "Data", "Quality"].map((x) => (
                <button
                  key={x}
                  aria-pressed={view === x}
                  onClick={() => tab(x)}
                >
                  {x}
                </button>
              ))}
            </nav>
            {view === "Analysis" ? (
              <>
                <details className="aControls">
                  <summary>Adjust calculation and filters</summary>
                  <div className="aRow controls">
                    <label>
                      Measure
                      <select
                        value={plan.operation}
                        onChange={(e) =>
                          change({
                            operation: e.target.value,
                            metric:
                              e.target.value === "count"
                                ? ""
                                : cols.find((c) => c.kind === "number")?.name ||
                                  "",
                          })
                        }
                      >
                        {Object.entries(names).map(([k, n]) => (
                          <option key={k} value={k}>
                            {n}
                          </option>
                        ))}
                      </select>
                    </label>
                    {plan.operation !== "count" && (
                      <label>
                        Field
                        <select
                          value={plan.metric}
                          onChange={(e) => change({ metric: e.target.value })}
                        >
                          <option value="">Choose</option>
                          {cols
                            .filter(
                              (c) =>
                                plan.operation === "distinct" ||
                                c.kind === "number",
                            )
                            .map((c) => (
                              <option key={c.name}>{c.name}</option>
                            ))}
                        </select>
                      </label>
                    )}
                    <label>
                      Group by
                      <select
                        value={plan.group}
                        onChange={(e) =>
                          change({ group: e.target.value, period: "" })
                        }
                      >
                        <option value="">All rows</option>
                        {options}
                      </select>
                    </label>
                    {cols.some(
                      (c) => c.kind === "date" && c.name === plan.group,
                    ) && (
                      <label>
                        Period
                        <select
                          value={plan.period}
                          onChange={(e) =>
                            change({ period: e.target.value, sort: "label" })
                          }
                        >
                          <option value="">Exact</option>
                          <option>month</option>
                          <option>year</option>
                        </select>
                      </label>
                    )}
                    <label>
                      Sort
                      <select
                        value={plan.sort}
                        onChange={(e) => change({ sort: e.target.value })}
                      >
                        <option>highest</option>
                        <option>lowest</option>
                        <option>label</option>
                      </select>
                    </label>
                    <label>
                      Limit
                      <input
                        type="number"
                        min="1"
                        max="200"
                        value={plan.limit}
                        onChange={(e) => change({ limit: e.target.value })}
                      />
                    </label>
                    <label>
                      Filter
                      <select
                        value={plan.filter}
                        onChange={(e) =>
                          change({ filter: e.target.value, value: "" })
                        }
                      >
                        <option value="">None</option>
                        {options}
                      </select>
                    </label>
                    {plan.filter && (
                      <>
                        <select
                          aria-label="Comparison"
                          value={plan.comparison}
                          onChange={(e) =>
                            change({ comparison: e.target.value })
                          }
                        >
                          {["=", "!=", ">", ">=", "<", "<="].map((x) => (
                            <option key={x}>{x}</option>
                          ))}
                        </select>
                        <input
                          aria-label="Filter value"
                          value={plan.value}
                          placeholder="Value"
                          onChange={(e) => change({ value: e.target.value })}
                        />
                      </>
                    )}
                    <button
                      className="solid"
                      disabled={plan.operation !== "count" && !plan.metric}
                      onClick={() => run(() => calculate(plan))}
                    >
                      Apply
                    </button>
                  </div>
                </details>
                {result && (
                  <section>
                    <div className="aRow">
                      <h3>{label}</h3>
                      <span className="aSpace" />
                      {["Bars", "Line", "Table"].map((x) => (
                        <button
                          aria-pressed={chart === x}
                          key={x}
                          onClick={() => plot(x)}
                        >
                          {x}
                        </button>
                      ))}
                    </div>
                    <small>
                      {result.source} · {result.values.length} results · limit{" "}
                      {spec.limit}
                    </small>
                    {chart === "Table" ? (
                      <Grid
                        headers={[spec.group || "Group", names[spec.operation]]}
                        rows={result.values}
                      />
                    ) : (
                      <Chart
                        key={JSON.stringify(spec)}
                        values={result.values}
                        type={chart}
                      />
                    )}
                    <p>{summary}</p>
                    {insights.length > 0 && (
                      <details>
                        <summary>Dataset insights · all rows</summary>
                        {insights.map((line) => (
                          <p key={line}>{line}</p>
                        ))}
                      </details>
                    )}
                    <details>
                      <summary>Inspect SQL</summary>
                      <pre>
                        {result.sql}
                        {"\n"}Parameters {JSON.stringify(result.params)}
                      </pre>
                    </details>
                    <div className="aRow">
                      <button
                        onClick={() =>
                          csv("results", [
                            [spec.group || "Group", label],
                            ...result.values,
                          ])
                        }
                      >
                        <Download />
                        Results CSV
                      </button>
                      <button
                        onClick={() =>
                          csv("report", [
                            [dataset.name],
                            ...report.map((x) => [x]),
                            ["Insights use all rows"],
                            ["SQL", result.sql, JSON.stringify(result.params)],
                            [],
                            [spec.group || "Group", label],
                            ...result.values,
                          ])
                        }
                      >
                        <Download />
                        Report
                      </button>
                      <button onClick={() => window.print()}>
                        Print / PDF
                      </button>
                    </div>
                  </section>
                )}
              </>
            ) : view === "Data" ? (
              <section>
                <button onClick={() => csv("dataset", [headers, ...rows])}>
                  <Download />
                  Export dataset
                </button>
                <Grid headers={headers} rows={rows} />
              </section>
            ) : (
              <section>
                <h3>
                  {dataset.duplicates} duplicate rows ·{" "}
                  {cols.reduce((n, c) => n + c.missing, 0)} missing cells
                </h3>
                <button
                  onClick={() =>
                    load(file.current, dataset.sheet, !dataset.clean, true)
                  }
                >
                  <RefreshCcw />
                  {dataset.clean
                    ? "Restore original"
                    : "Trim spaces and remove duplicate rows"}
                </button>
                <small>
                  Rebuilds the starting view. Your source remains unchanged.
                </small>
                <Grid
                  headers={["Field", "Type", "Unique", "Missing", "Check"]}
                  rows={cols.map((c) => [
                    c.name,
                    c.kind,
                    c.unique,
                    c.missing,
                    [
                      c.mixed ? "Mixed numbers and text" : "",
                      c.spaces ? "Whitespace" : "",
                    ]
                      .filter(Boolean)
                      .join(", ") || "—",
                  ])}
                />
              </section>
            )}
          </>
        )}
      </fieldset>
      {busy && <div role="status">Analyzing…</div>}
      {error && <p role="alert">{error}</p>}
    </main>
  );
}

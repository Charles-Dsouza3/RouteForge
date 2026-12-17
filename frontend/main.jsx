import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { animate, stagger } from "animejs";
import {
  ArrowUpRight,
  ArrowRight,
  Database,
  Layers,
  GitBranch,
  Pause,
  Play,
  ChevronDown,
  X,
  LoaderCircle,
  BookOpen,
} from "lucide-react";
import "@fontsource-variable/space-grotesk";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import Knot from "./Knot";
import "./style.css";

const examples = {
  sql: [
    ["Paid revenue", "Show paid revenue in cents."],
    ["Customer count", "How many customers are there?"],
    ["Order status", "Count orders by status, status first, sorted by status."],
    ["Unsold products", "Which product names were never ordered?"],
  ],
  ask: [
    [
      "Release checks",
      "Read release.md and the demo/beacon README. Who approves and which Python version is required?",
    ],
    [
      "CI failure",
      "Compare Gmail message m2 with demo/beacon issues. Identify the failing test and platform.",
    ],
    [
      "Launch plan",
      "Read Gmail message m1 and release.md then explain the Beacon launch plan including owner, day and approver.",
    ],
  ],
};
async function api(path, body) {
  const response = await fetch("/api/" + path, {
    signal: AbortSignal.timeout(90000),
    ...(body
      ? {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error("The backend is waking up. Please retry in a moment.");
  const data = await response.json();
  if (!response.ok) throw Error(data.error || "Request failed. Please retry.");
  return data;
}
function Output({ data }) {
  const { result: r } = data;
  return (
    <article>
      <div className="metrics">
        <strong>{data.mode}</strong> /{" "}
        {data.tier === "big" ? "Reasoning" : "Fast"} / {data.reason} / {data.ms}{" "}
        ms {data.tokens ? "/ " + data.tokens + " tokens" : ""}
      </div>
      <p>{r.explanation || r.answer}</p>
      {r.sql ? (
        <>
          <pre>{r.sql}</pre>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {r.columns.map((c, i) => (
                    <th key={i}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {r.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((v, j) => (
                      <td key={j}>{v ?? "NULL"}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <small>Sources / {r.sources.join(" · ")}</small>
      )}
    </article>
  );
}
function App() {
  const [task, setTask] = useState("sql"),
    [q, setQ] = useState(examples.sql[0][1]),
    [tier, setTier] = useState("auto"),
    [live, setLive] = useState(false),
    [health, status] = useState("connecting"),
    [busy, setBusy] = useState(false),
    [error, fail] = useState(""),
    [data, show] = useState(null),
    [paused, pause] = useState(false),
    [page, open] = useState(""),
    [bench, report] = useState(null);
  const modal = useRef(null),
    out = useRef(null);
  function check() {
    api("health")
      .then((h) => status(h.live ? "ready" : "demo"))
      .catch(() => status("offline"));
  }
  useEffect(() => {
    check();
    let id = setInterval(check, 60000);
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
      animate(".enter", {
        opacity: [0, 1],
        y: [16, 0],
        duration: 700,
        delay: stagger(80),
        ease: "outExpo",
      });
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    if (data || error)
      out.current.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [data, error]);
  function panel(name) {
    open(name);
    modal.current.showModal();
    if (name === "Benchmark")
      api("benchmark")
        .then(report)
        .catch(() => report(false));
  }
  function edit(value) {
    setQ(value);
    show(null);
    fail("");
  }
  async function run(e) {
    e.preventDefault();
    if (busy || !q.trim()) return;
    if (!live && !examples[task].some(([, s]) => s === q)) {
      fail(
        health === "ready"
          ? "Switch to Live to run a custom question."
          : "Custom prompts require live inference. Try a replay example below.",
      );
      return;
    }
    setBusy(true);
    show(null);
    fail("");
    try {
      show(await api("run", { question: q, task, tier, live }));
    } catch (e) {
      fail(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <header>
        <div className="frame nav">
          <a href="/" className="brand">
            <img src="/mark.svg" width="33" alt="" />
            RouteForge
          </a>
          <nav>
            <button
              className="current"
              onClick={() => document.querySelector("textarea").focus()}
            >
              Playground
            </button>
            <button onClick={() => panel("Benchmark")}>Benchmark</button>
            <button onClick={() => panel("Guide")}>Guide</button>
          </nav>
          <a
            className="github"
            href="https://github.com/Charles-Dsouza3/RouteForge"
            target="_blank"
            rel="noreferrer"
          >
            GitHub <ArrowUpRight size={16} />
          </a>
        </div>
      </header>
      <main className="frame">
        <section className="hero">
          <div>
            <small className="enter eyebrow">
              <i /> Model routing playground
            </small>
            <h1 className="enter">
              One prompt.
              <br />
              <em>Two routes.</em>
            </h1>
            <p className="enter">
              Ask a question. RouteForge picks a fast or reasoning model and
              shows you how it got the answer.
            </p>
          </div>
          <div className="art">
            <Knot paused={paused} busy={busy} tier={data?.tier || tier} />
            <span className="cross">+</span>
            <span className="cross end">+</span>
            <small>FIG. 01 / {busy ? "Routing" : data?.tier || tier}</small>
            <button
              aria-label={paused ? "Play animation" : "Pause animation"}
              onClick={() => pause(!paused)}
            >
              {paused ? <Play /> : <Pause />}
            </button>
          </div>
        </section>
        <section className="enter workspace">
          <div className="bar">
            <div className="tabs">
              {[
                ["sql", Database, "SQL store"],
                ["ask", Layers, "MCP tools"],
              ].map(([key, Icon, title]) => (
                <button
                  key={key}
                  disabled={busy}
                  aria-pressed={task === key}
                  onClick={() => {
                    setTask(key);
                    edit(examples[key][0][1]);
                  }}
                >
                  <Icon />
                  {title}
                </button>
              ))}
            </div>
            <button
              className="state"
              disabled={busy}
              onClick={() => {
                if (health === "ready") {
                  setLive(!live);
                  show(null);
                  fail("");
                } else {
                  check();
                  panel("Guide");
                }
              }}
            >
              <b className={live ? "lit" : ""} />
              {live
                ? "Live"
                : health === "connecting"
                  ? "Connecting"
                  : health === "offline"
                    ? "Retry API"
                    : "Replay"}{" "}
              <ChevronDown />
            </button>
          </div>
          <form onSubmit={run}>
            <textarea
              aria-label="Question"
              maxLength="600"
              disabled={busy}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                )
                  run(e);
              }}
              value={q}
              onChange={(e) => edit(e.target.value)}
              placeholder={
                live
                  ? "Ask a question about the sample data…"
                  : "Choose a replay example…"
              }
            />
            <div className="bar bottom">
              <label>
                <GitBranch />
                <select
                  aria-label="Model routing"
                  disabled={busy}
                  value={tier}
                  onChange={(e) => {
                    setTier(e.target.value);
                    show(null);
                  }}
                >
                  <option value="auto">Auto route</option>
                  <option value="small">Fast</option>
                  <option value="big">Reasoning</option>
                </select>
                <ChevronDown />
              </label>
              <button disabled={!q.trim() || busy} className="run">
                {busy ? "Routing…" : "Run prompt"}
                {busy ? <LoaderCircle className="spin" /> : <ArrowRight />}
              </button>
            </div>
          </form>
          <div className="samples">
            <small>Try</small>
            {examples[task].map(([name, s]) => (
              <button disabled={busy} key={s} onClick={() => edit(s)}>
                <ArrowUpRight />
                {name}
              </button>
            ))}
          </div>
          {live && (
            <p className="notice">
              Live prompts go to OpenRouter. Use sample data only.
            </p>
          )}
          <div ref={out} aria-live="polite">
            {error && <p className="notice">{error}</p>}
            {data && <Output data={data} />}
          </div>
        </section>
        <footer>
          <small>RouteForge / 01</small>
          <button onClick={() => panel("Guide")}>
            <BookOpen /> How routing works
          </button>
        </footer>
      </main>
      <dialog
        ref={modal}
        onClick={(e) => {
          if (e.target === modal.current) modal.current.close();
        }}
      >
        <div>
          <div className="bar">
            <h2>{page}</h2>
            <button aria-label="Close" onClick={() => modal.current.close()}>
              <X />
            </button>
          </div>
          {page === "Guide" ? (
            <>
              <h3>01 / Choose a source</h3>
              <p>
                SQL store runs read-only queries on sample orders, customers,
                products, reviews and items. MCP tools search fictional email,
                notes and a sample GitHub repository.
              </p>
              <h3>02 / Choose a route</h3>
              <p>
                Auto sends short lookups to Fast. Analytics, reasoning and
                multi-source questions go to Reasoning. Use the route menu to
                override it.
              </p>
              <h3>03 / Check the evidence</h3>
              <p>
                Replay uses scripted responses with real SQL execution or MCP
                calls.{" "}
                {health === "ready"
                  ? "Click Replay to switch to live OpenRouter models."
                  : "Live inference is currently unavailable."}{" "}
                Review the returned rows or tool names before relying on an
                answer.
              </p>
            </>
          ) : (
            <>
              <p>
                Offline replay · 30 SQL and safety cases, plus 4 tool tasks.
                Times measure the test harness only.
              </p>
              {bench ? (
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Route",
                          "Passed",
                          "p50 ms",
                          "p95 ms",
                          "Score /5",
                        ].map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(bench.runs).map(([n, r]) => (
                        <tr key={n}>
                          <td>{n}</td>
                          <td>
                            {r.passed}/{r.count}
                          </td>
                          <td>{r.p50.toFixed(2)}</td>
                          <td>{r.p95.toFixed(2)}</td>
                          <td>{r.quality}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : bench === false ? (
                "Unable to load the report. Please reopen to retry."
              ) : (
                "Loading…"
              )}
            </>
          )}
        </div>
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);

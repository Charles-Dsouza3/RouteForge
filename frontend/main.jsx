import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import { flushSync } from "react-dom";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ArrowUp,
  ArrowUpRight,
  Plus,
  X,
  Trash2,
  Copy,
  PanelLeft,
  FileText,
  Paperclip,
  LogOut,
  Download,
  Check,
  Pause,
  Play,
  GitBranch,
  MessageCircle,
  Database,
} from "lucide-react";
import "@fontsource-variable/space-grotesk";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import { Orbit, Currents } from "./Motion";
import { revealTheme } from "./themeReveal";
import "./auth.css";
import "./style.css";
import {
  ProfileIcon,
  displayName,
  ModelPicker,
  Sidebar,
  Connections,
  models,
} from "./Workspace";
import "./workspace.css";
import Media from "./Media";
import Computer from "./Computer";
import { Tools, appNames, intent } from "./Actions";
const Launch = React.createContext(null);

async function api(action, body = {}) {
  const response = await fetch("/api/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(95000),
  });
  const data = await response
    .json()
    .catch(() => ({ error: "Unable to reach RouteForge. Please retry." }));
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}
const Analyst = React.lazy(() => import("./Analyst"));
const themes = ["Paper", "Midnight", "Burgundy"];
const modes = {
  chat: [
    MessageCircle,
    "Chat",
    "Ask anything…",
    ["Explain a concept", "Help me write", "Plan a project"],
  ],
  agent: [
    GitBranch,
    "Agent",
    "Describe a task for your connected tools…",
    ["Review my code", "Draft a patch", "Summarize findings"],
  ],
  store: [
    Database,
    "Data Analyst",
    "Ask about orders, products or customers…",
    ["Paid revenue", "Customer count", "Unsold products"],
  ],
};
const prompts = {
  chat: [
    "Explain how a transformer works with a simple example.",
    "Help me write a concise project proposal. Ask me for the details you need.",
    "Help me break my next project into milestones. Ask about my goal first.",
  ],
  agent: [
    "Review the attached source and identify the two most important improvements.",
    "Inspect the connected source and propose a focused improvement as a unified diff.",
    "Summarize the key findings and suggest three next steps.",
  ],
  store: [
    "Show paid revenue in cents.",
    "How many customers are there?",
    "Which product names were never ordered?",
  ],
};
function Theme() {
  const [theme, set] = useState(() => {
    try {
      const saved = localStorage.getItem("routeforge.theme");
      if (themes.includes(saved)) return saved;
    } catch {}
    return document.documentElement.dataset.rfTheme || "Paper";
  });
  React.useLayoutEffect(() => {
    const root = document.documentElement;
    const restore = () => {
      if (root.dataset.rfTheme !== theme) root.dataset.rfTheme = theme;
    };
    restore();
    const watch = new MutationObserver(restore);
    watch.observe(root, {
      attributes: true,
      attributeFilter: ["data-rf-theme"],
    });
    function sync() {
      try {
        const next = localStorage.getItem("routeforge.theme");
        if (themes.includes(next)) set(next);
      } catch {}
    }
    window.addEventListener("pageshow", sync);
    window.addEventListener("storage", sync);
    return () => {
      watch.disconnect();
      window.removeEventListener("pageshow", sync);
      window.removeEventListener("storage", sync);
    };
  }, [theme]);
  useEffect(() => {
    document.querySelector('meta[name="theme-color"]').content =
      getComputedStyle(document.documentElement)
        .getPropertyValue("--paper")
        .trim();
  }, [theme]);
  return (
    <div className="palette" aria-label="Theme">
      {themes.map((t) => (
        <button
          key={t}
          title={t}
          aria-label={t}
          aria-pressed={theme === t}
          onClick={(e) => {
            try {
              localStorage.setItem("routeforge.theme", t);
            } catch {}
            revealTheme(e.currentTarget, () => {
              document.documentElement.dataset.rfTheme = t;

              flushSync(() => set(t));
            });
          }}
        />
      ))}
    </div>
  );
}
function GoogleButton({ purpose = "login", children }) {
  const [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [secret, setSecret] = useState("");
  async function start() {
    let password = "";
    if (purpose === "link") {
      password = secret;
      if (!password) return;
    }
    if (
      purpose === "delete" &&
      !confirm(
        "Delete this account and all conversations and notes after Google verification?",
      )
    )
      return;
    wait(true);
    try {
      const { url } = await api("google-start", { purpose, password });
      location.assign(url);
    } catch (e) {
      fail(e.message);
      wait(false);
    }
  }
  return (
    <div className="google">
      {purpose === "link" && (
        <input
          type="password"
          autoComplete="current-password"
          aria-label="Current password to link Google"
          placeholder="Current RouteForge password"
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
        />
      )}
      <button
        type="button"
        disabled={busy || (purpose === "link" && !secret)}
        onClick={start}
      >
        <svg aria-hidden="true" viewBox="0 0 24 24">
          <path
            fill="#4285F4"
            d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.76h3.57c2.09-1.92 3.27-4.76 3.27-8.09Z"
          />
          <path
            fill="#34A853"
            d="M12 23c2.97 0 5.46-.98 7.29-2.66l-3.57-2.76c-.99.66-2.25 1.05-3.72 1.05-2.86 0-5.29-1.93-6.16-4.53H2.15v2.84A11 11 0 0 0 12 23Z"
          />
          <path
            fill="#FBBC05"
            d="M5.84 14.1a6.6 6.6 0 0 1 0-4.2V7.06H2.15a11 11 0 0 0 0 9.88Z"
          />
          <path
            fill="#EA4335"
            d="M12 5.37c1.62 0 3.07.56 4.21 1.65l3.15-3.15A10.6 10.6 0 0 0 12 1 11 11 0 0 0 2.15 7.06L5.84 9.9C6.71 7.3 9.14 5.37 12 5.37Z"
          />
        </svg>
        {busy ? "Opening Google…" : children}
      </button>
      {error && <small role="alert">{error}</small>}
    </div>
  );
}
function Auth({ initial, done, exit }) {
  const [reg, set] = useState(initial === "signup"),
    [changed, change] = useState(false),
    [err, fail] = useState(""),
    [busy, wait] = useState(false);
  async function submit(e) {
    e.preventDefault();
    const { name, password, confirm } = Object.fromEntries(
      new FormData(e.target),
    );
    if (reg && password !== confirm) return fail("Passwords don’t match.");
    wait(true);
    fail("");
    try {
      done(await api(reg ? "signup" : "login", { name, password }));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <section
      className={
        "auth-stage " +
        (reg ? "is-registering " : "") +
        (changed ? "has-switched" : "")
      }
    >
      {[false, true].map((right) => (
        <div
          key={String(right)}
          aria-hidden={right !== reg}
          className={"auth-poster " + (right ? "poster-right" : "poster-left")}
        >
          <h1>
            Route<em>Forge</em>
          </h1>
          <svg
            className="auth-wave"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <path d="M 72 0 C 87 14 103 28 94 49 C 87 67 76 79 84 100 H 102 V 0 Z" />
          </svg>
        </div>
      ))}
      <form className="auth-form" key={String(reg)} onSubmit={submit}>
        <h2>{reg ? "Create account" : "Welcome back"}</h2>
        <GoogleButton>
          {reg ? "Sign up with Google" : "Sign in with Google"}
        </GoogleButton>
        <div className="separator">or</div>
        <label>
          Username
          <input
            name="name"
            autoComplete="username"
            required
            pattern="[A-Za-z0-9_\-]{3,32}"
            placeholder="3–32 letters, numbers, _ or -"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            autoComplete={reg ? "new-password" : "current-password"}
            required
            minLength={12}
            maxLength={128}
            placeholder="At least 12 characters"
          />
        </label>
        {reg && (
          <>
            <label>
              Confirm password
              <input
                type="password"
                name="confirm"
                required
                autoComplete="new-password"
              />
            </label>
            <small>
              Save your password. Account recovery isn’t available yet.
            </small>
          </>
        )}
        {err && <small role="alert">{err}</small>}
        <button className="solid" disabled={busy}>
          {busy ? "Please wait…" : reg ? "Sign up" : "Sign in"}
        </button>
        <button
          disabled={busy}
          type="button"
          onClick={() => {
            change(true);
            set(!reg);
            fail("");
          }}
        >
          {reg ? "Already registered? Sign in" : "New here? Sign up"}
        </button>
        <button type="button" className="quiet" disabled={busy} onClick={exit}>
          Back to home
        </button>
      </form>
    </section>
  );
}
function CopyText({ text }) {
  const [ok, set] = useState(false);
  return (
    <button
      title="Copy"
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        set(true);
        setTimeout(() => set(false), 1800);
      }}
    >
      {ok ? <Check /> : <Copy />}
      {ok ? "Copied" : "Copy"}
    </button>
  );
}
function Code({ children }) {
  const launch = React.useContext(Launch);
  const text = String(children.props.children);
  const [editing, setEditing] = useState(false);
  const [body, update] = useState(text);
  const ext =
    {
      python: "py",
      javascript: "js",
      typescript: "ts",
      html: "html",
      css: "css",
      json: "json",
      diff: "patch",
      jsx: "jsx",
      tsx: "tsx",
      markdown: "md",
    }[children.props.className?.replace("language-", "")] || "txt";
  return (
    <div className="code">
      <div className="actions">
        <button onClick={() => setEditing(!editing)}>
          {editing ? "Finish editing" : "Edit"}
        </button>
        <CopyText text={body} />
        {/language-(powershell|pwsh|cmd|batch|bat|bash|sh|shell)\b/i.test(
          children.props.className || "",
        ) && (
          <button
            onClick={() =>
              launch({
                app: "computer",
                shell: /cmd|bat/i.test(children.props.className)
                  ? "cmd"
                  : /bash|sh$/.test(children.props.className)
                    ? "sh"
                    : "powershell",
                code: body.trim(),
              })
            }
          >
            Review in terminal
          </button>
        )}
        <button onClick={() => launch({ app: "github", code: body })}>
          <GitBranch />
          GitHub
        </button>
        <a
          href={"data:text/plain;charset=utf-8," + encodeURIComponent(body)}
          download={"routeforge." + ext}
        >
          <Download />
          Save .{ext}
        </a>
      </div>
      {editing ? (
        <>
          <textarea
            aria-label="Edit code"
            rows={12}
            value={body}
            onChange={(e) => update(e.target.value)}
          />
          <small>Local draft. Download to keep your edits.</small>
        </>
      ) : (
        <pre>
          <code>{body}</code>
        </pre>
      )}
    </div>
  );
}
function Message({ m, save }) {
  const launch = React.useContext(Launch);
  const url = "data:text/plain;charset=utf-8," + encodeURIComponent(m.content);
  return m.role === "user" ? (
    <div className="bubble">{m.content}</div>
  ) : (
    <article>
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          img: () => null,
          pre: Code,
          a: ({ href, children }) => (
            <a href={href} rel="noopener noreferrer" target="_blank">
              {children}
            </a>
          ),
        }}
      >
        {m.content}
      </Markdown>
      <small className="source">
        {[m.model?.split("/").pop().replace(":free", ""), ...(m.sources || [])]
          .filter(Boolean)
          .join(" · ")}
      </small>
      <div className="actions">
        <CopyText text={m.content} />
        <button
          onClick={() =>
            launch({ app: "gmail", compose: true, body: m.content })
          }
        >
          Email
        </button>
        <button onClick={() => save(m.content)}>
          <FileText />
          Save note
        </button>
        <a href={url} download="routeforge.md">
          <Download />
          Download
        </a>
      </div>
    </article>
  );
}
function App() {
  const computer = useRef({});
  const [model, choose] = useState(() =>
    models.some(([k]) => k === localStorage.rfModel)
      ? localStorage.rfModel
      : "auto",
  );
  useEffect(() => {
    localStorage.rfModel = model;
  }, [model]);
  const wide = () => matchMedia("(min-width:1050px)").matches;
  const [profile, set] = useState({}),
    [auth, show] = useState(""),
    [mode, switchTo] = useState("chat"),
    [q, edit] = useState(""),
    [messages, list] = useState([]),
    [chat, id] = useState(null),
    [busy, wait] = useState(false),
    [err, fail] = useState(""),
    [drawer, toggle] = useState(wide),
    [paused, pause] = useState(false);
  useEffect(() => {
    const media = matchMedia("(min-width:1050px)");
    const adapt = (e) => toggle(e.matches);
    media.addEventListener("change", adapt);
    return () => media.removeEventListener("change", adapt);
  }, []);
  const [seed, init] = useState({});
  const [repo, connect] = useState(""),
    [title, note] = useState(""),
    [file, attach] = useState(null),
    [panel, open] = useState(""),
    [draft, write] = useState("");
  const input = useRef(),
    modal = useRef(),
    end = useRef();
  const refresh = async () => set(await api("session"));
  useEffect(() => {
    const result = new URLSearchParams(location.search).get("google");
    if (result) {
      window.history.replaceState({}, "", "/");
      if (result !== "linked")
        fail(
          {
            missing:
              "Google did not return a name. Please check your Google profile.",
            taken: "That Google account already has a RouteForge workspace.",
            cancelled: "Google sign-in cancelled.",
            expired: "Sign-in expired. Please try again.",
            mismatch: "Choose the Google account linked to this workspace.",
          }[result] || "Google could not verify this login. Please try again.",
        );
    }
    refresh().catch(() =>
      fail("Could not load your session. Refresh to retry."),
    );
  }, []);
  useEffect(() => {
    if (messages.length || busy) end.current?.scrollIntoView({ block: "end" });
  }, [messages, busy]);
  const user = profile.user,
    empty = !messages.length && !busy;
  useEffect(() => {
    if (!profile.user) return;
    const result = new URLSearchParams(location.search).get("connection");
    if (result) {
      window.history.replaceState({}, "", location.pathname);
      switchTo("agent");
      if (Object.hasOwn(appNames, result)) launch({ app: result });
      else dialog("Connect tools");
      if (["cancelled", "failed"].includes(result))
        fail("Connection was not completed. You can retry.");
    }
  }, [profile.user]);
  useEffect(() => {
    document.body.classList.toggle(
      "expanded",
      Boolean(drawer && user && !auth),
    );
  }, [drawer, user, auth]);
  function launch(data) {
    init({ repo, ...data });
    dialog(appNames[data.app]);
  }
  function source(name, body, prompt) {
    switchTo("agent");
    connect("");
    note("");
    attach({ name, body: body.slice(0, 12000) });
    edit(prompt);
    modal.current.close();
  }
  function dialog(p) {
    if (!user) return show("login");
    fail("");
    open(p);
    modal.current.showModal();
  }
  function reset() {
    id(null);
    list([]);
    edit("");
    if (!wide()) toggle(false);
    fail("");
    note("");
    connect("");
    attach(null);
    switchTo("chat");
  }
  async function act(fn) {
    try {
      fail("");
      await fn();
    } catch (e) {
      if (e.message.includes("Sign in to continue")) location.reload();
      else fail(e.message);
    }
  }
  async function submit(e) {
    e.preventDefault();
    if (!user) return show("login");
    if (!q.trim() || busy) return;
    if (
      mode === "chat" &&
      /^(?:please )?(?:draw|(?:generate|create|make) (?:an? )?(?:image|picture|illustration|photo)\b)/i.test(
        q,
      )
    )
      return dialog("Create image");
    if (
      mode === "chat" &&
      /^(?:scan|extract|read|analyze) (?:this |an? |my )?(?:pdf|document|image|screenshot)\b/i.test(
        q,
      )
    )
      return dialog("Read document");
    const action = mode !== "store" && intent(q);
    if (action) return launch(action);
    const url = q
      .match(/https:\/\/github\.com\/([\w-]+\/[\w.-]+)/)?.[1]
      ?.replace(/\.git$|\.$/, "");
    if (
      url &&
      !repo &&
      /explain|understand|review|summari[sz]e|inspect/i.test(q)
    ) {
      switchTo("agent");
      connect(url);
      fail(
        "Repository selected. Send again to share its contents with OpenRouter or Groq.",
      );
      return;
    }
    if (mode === "agent" && !repo && !title && !file)
      return dialog("Connect tools");
    wait(true);
    await act(async () => {
      const r = await api("run", {
        mode,
        model,
        chat,
        question: q,
        ...(mode === "agent" ? { repo, title, body: file?.body || "" } : {}),
      });
      id(r.chat);
      list([...messages, ...r.turn]);
      edit("");
      await refresh();
    });
    wait(false);
  }
  const filePick = async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    if (f.size > 12000) return alert("Choose a text file smaller than 12 KB.");
    const body = await f.text();
    if (!body.trim() || body.includes("\0"))
      return alert("Choose a nonempty text file.");
    attach({ name: f.name, body });
    note("");
  };
  return (
    <>
      <Currents paused={paused} />
      <header>
        <div className="left">
          {user && (
            <button aria-label="Chat history" onClick={() => toggle(!drawer)}>
              <PanelLeft />
            </button>
          )}
          <button
            className="brand"
            disabled={busy}
            onClick={() => {
              show("");
              reset();
            }}
          >
            <img width="31" src="/mark.svg" alt="" />
            RouteForge
          </button>
          {user && (
            <ModelPicker
              providers={profile.providers}
              media={dialog}
              busy={busy}
              value={model}
              choose={choose}
            />
          )}
        </div>
        <div className="right">
          <Theme />
          {!auth &&
            (user ? (
              <>
                <button title="New chat" disabled={busy} onClick={reset}>
                  <Plus />
                  <span>New chat</span>
                </button>
                <button
                  className="avatar"
                  aria-label="Account"
                  title="Account"
                  onClick={() => dialog("Account")}
                >
                  <ProfileIcon profile={profile} />
                </button>
              </>
            ) : (
              <>
                <button onClick={() => show("login")}>Sign in</button>
                <button className="solid" onClick={() => show("signup")}>
                  Sign up
                </button>
              </>
            ))}
        </div>
      </header>
      {auth ? (
        <Auth
          initial={auth}
          exit={() => show("")}
          done={(v) => {
            set(v);
            show("");
            fail("");
          }}
        />
      ) : (
        <>
          {drawer && user && (
            <Sidebar
              profile={profile}
              chat={chat}
              messages={messages}
              close={() => toggle(false)}
              reset={reset}
              dialog={dialog}
              busy={busy}
              tools={() => {
                switchTo("agent");
                dialog("Connect tools");
                if (!wide()) toggle(false);
              }}
              load={(key) =>
                act(async () => {
                  const data = await api("read", { chat: key });
                  reset();
                  id(key);
                  list(data.messages);
                })
              }
              rename={(key, title) =>
                act(async () => {
                  await api("rename", { chat: key, title });
                  await refresh();
                })
              }
              remove={(key) =>
                confirm("Delete this conversation?") &&
                act(async () => {
                  await api("delete", { chat: key });
                  if (key === chat) reset();
                  await refresh();
                })
              }
              viewNote={(n) =>
                act(async () => {
                  write((await api("read-note", { title: n })).body);
                  dialog("Saved note");
                })
              }
              deleteNote={(n) =>
                confirm("Delete this note?") &&
                act(async () => {
                  await api("delete-note", { title: n });
                  if (n === title) note("");
                  await refresh();
                })
              }
            />
          )}
          {user && mode === "store" ? (
            <React.Suspense fallback={<main>Loading Data Analyst…</main>}>
              <Analyst
                demoAccess={profile.demoAccess}
                api={api}
                model={model}
                back={() => switchTo("chat")}
              />
            </React.Suspense>
          ) : (
            <main className={empty ? "home" : "thread"}>
              {empty ? (
                <section className="hero">
                  <div className="art">
                    <Orbit paused={paused} mode={mode} />
                    <button
                      aria-label="Toggle animation"
                      aria-pressed={!paused}
                      onClick={() => pause(!paused)}
                    >
                      {paused ? <Play /> : <Pause />}
                    </button>
                  </div>
                  <h1>
                    {mode === "chat" ? (
                      <>
                        What’s on <em>your mind?</em>
                      </>
                    ) : mode === "agent" ? (
                      <>
                        What should we <em>build?</em>
                      </>
                    ) : (
                      <>
                        Explore the <em>store.</em>
                      </>
                    )}
                  </h1>
                  <p>
                    {mode === "chat"
                      ? "Ask a question, work through an idea, or switch to Agent for a task."
                      : mode === "agent"
                        ? "Explore a repository, check Gmail, or analyze a profile."
                        : "Ask about products, orders and customers in the sample dataset."}
                  </p>
                </section>
              ) : (
                <section className="messages">
                  <Launch.Provider value={launch}>
                    {messages.map((m, i) => (
                      <Message
                        m={m}
                        key={i}
                        save={(text) => {
                          write(text.slice(0, 12000));
                          dialog("Save note");
                        }}
                      />
                    ))}
                  </Launch.Provider>
                  {busy && (
                    <>
                      <div className="bubble">{q}</div>
                      <p className="thinking">
                        {mode === "agent"
                          ? "Checking connected tools…"
                          : "Thinking…"}
                      </p>
                    </>
                  )}
                  <div ref={end} />
                </section>
              )}
              <section className="dock">
                {err && <p role="alert">{err}</p>}
                <form className="composer" onSubmit={submit}>
                  <textarea
                    ref={input}
                    rows="2"
                    aria-label="Message"
                    value={q}
                    maxLength={5000}
                    placeholder={modes[mode][2]}
                    disabled={busy}
                    onChange={(e) => edit(e.target.value)}
                    onKeyDown={(e) => {
                      if (
                        e.key === "Enter" &&
                        !e.shiftKey &&
                        !e.nativeEvent.isComposing
                      )
                        submit(e);
                    }}
                  />
                  {user && mode === "chat" && (
                    <div className="mediaTools">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => dialog("Read document")}
                      >
                        <Paperclip />
                        Image or PDF
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => dialog("Create image")}
                      >
                        <Plus />
                        Create image
                      </button>
                    </div>
                  )}
                  {mode === "agent" && (
                    <button
                      type="button"
                      className="tool"
                      disabled={busy}
                      onClick={() => dialog("Connect tools")}
                    >
                      <Paperclip />
                      {[repo, title, file?.name].filter(Boolean).join(" + ") ||
                        "Connect tools"}
                    </button>
                  )}
                  <div className="line">
                    <div className="modes">
                      {Object.entries(modes)
                        .filter(([key]) => user || key !== "store")
                        .map(([key, [Icon, label]]) => (
                          <button
                            type="button"
                            key={key}
                            aria-pressed={key === mode}
                            disabled={busy}
                            onClick={() => {
                              switchTo(key);
                              fail("");
                              input.current.focus();
                            }}
                          >
                            <Icon />
                            {label}
                          </button>
                        ))}
                    </div>
                    <button
                      className="send"
                      aria-label="Send message"
                      disabled={busy || !q.trim()}
                    >
                      <ArrowUp />
                    </button>
                  </div>
                </form>
                {empty && (
                  <div className="suggest">
                    {modes[mode][3].map((s, i) => (
                      <button
                        key={s}
                        onClick={() => {
                          edit(prompts[mode][i]);
                          input.current.focus();
                        }}
                      >
                        <ArrowUpRight />
                        {s}
                      </button>
                    ))}
                  </div>
                )}
                <small>
                  {user
                    ? "Messages are saved to your account. Prompts and selected content may go to OpenRouter or Groq."
                    : "Sign in to send a message. Prompts may be processed by OpenRouter or Groq."}
                </small>
              </section>
            </main>
          )}
          <dialog
            ref={modal}
            onClose={() => {
              open("");
              init({});
            }}
          >
            <div className="line">
              <h2>{panel}</h2>
              <button onClick={() => modal.current.close()} aria-label="Close">
                <X />
              </button>
            </div>
            {["Create image", "Read document"].includes(panel) ? (
              <Media
                image={panel === "Create image"}
                available={
                  profile.providers?.[
                    panel === "Create image" ? "cloudflare" : "openrouter"
                  ]
                }
                api={api}
                initial={q}
                save={async (r) => {
                  reset();
                  id(r.chat);
                  list(r.turn);
                  modal.current.close();
                  await refresh();
                }}
              />
            ) : panel === "This computer" ? (
              <Computer
                seed={seed}
                session={computer}
                back={() => open("Connect tools")}
                attach={source}
              />
            ) : Object.values(appNames).includes(panel) ? (
              <Tools
                key={panel}
                api={api}
                seed={seed}
                back={() => open("Connect tools")}
                attach={source}
                explain={(name) => {
                  switchTo("agent");
                  attach(null);
                  note("");
                  connect(name);
                  edit(
                    "Explain this repository, its architecture, entry points and how to get started. Cite the files you inspected.",
                  );
                  modal.current.close();
                }}
              />
            ) : panel === "Connect tools" ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  connect(
                    e.target.repo.value
                      .trim()
                      .replace(/^https:\/\/github.com\//, "")
                      .replace(/\/$/, ""),
                  );
                  modal.current.close();
                }}
              >
                <Connections
                  launch={launch}
                  api={api}
                  select={(v) => {
                    attach(v);
                    note("");
                    modal.current.close();
                  }}
                />
                <label>
                  GitHub repository · connect above for private access
                  <input
                    name="repo"
                    placeholder="owner/repository"
                    defaultValue={repo}
                    maxLength={160}
                  />
                </label>
                <label>
                  Text or code file · 12 KB
                  <input type="file" onChange={filePick} />
                </label>
                {file && (
                  <button type="button" onClick={() => attach(null)}>
                    {file.name}
                    <X />
                  </button>
                )}
                <label>
                  Or choose a saved note
                  <select
                    value={title}
                    onChange={(e) => {
                      note(e.target.value);
                      attach(null);
                    }}
                  >
                    <option value="">None</option>
                    {profile.notes?.map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
                <small>
                  Selected sources can go to OpenRouter or Groq. Keep secrets
                  out of attachments. Use GitHub above to review a commit or
                  Gmail to send a message.
                </small>
                <button className="solid">Done</button>
              </form>
            ) : panel === "Account" ? (
              <>
                <div className="accountProfile">
                  <b className="avatar">
                    <ProfileIcon profile={profile} />
                  </b>
                  <strong>{displayName(profile)}</strong>
                </div>
                {profile.googleLinked ? (
                  <section className="profileRefresh">
                    <small>
                      Use the Google account linked to this workspace to update
                      your name and photo.
                    </small>
                    <GoogleButton purpose="refresh">
                      Refresh Google profile
                    </GoogleButton>
                  </section>
                ) : (
                  <details>
                    <summary>Link Google account</summary>
                    <small>
                      Keep your existing conversations when signing in with
                      Google.
                    </small>
                    <GoogleButton purpose="link">
                      Link Google account
                    </GoogleButton>
                  </details>
                )}
                <button
                  disabled={busy}
                  onClick={() =>
                    act(async () => {
                      await api("logout");
                      location.reload();
                    })
                  }
                >
                  <LogOut />
                  Sign out
                </button>
                <details>
                  <summary>Delete account</summary>
                  {profile.googleOnly ? (
                    <GoogleButton purpose="delete">
                      Verify with Google to delete
                    </GoogleButton>
                  ) : (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const password = e.target.password.value;
                        if (
                          confirm(
                            "Permanently delete your account, conversations and notes?",
                          )
                        )
                          act(async () => {
                            await api("close-account", {
                              name: user,
                              password,
                            });
                            location.reload();
                          });
                      }}
                    >
                      <input
                        name="password"
                        type="password"
                        placeholder="Current password"
                        required
                      />
                      <button disabled={busy}>Delete permanently</button>
                    </form>
                  )}
                </details>
              </>
            ) : panel === "Save note" ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const title = e.target.title.value.trim();
                  act(async () => {
                    await api("save-note", { title, body: draft });
                    await refresh();
                    modal.current.close();
                  });
                }}
              >
                <input
                  required
                  name="title"
                  placeholder="Note name"
                  maxLength={100}
                />
                <textarea
                  required
                  rows="10"
                  value={draft}
                  onChange={(e) => write(e.target.value)}
                  maxLength={12000}
                />
                <button className="solid">Save</button>
              </form>
            ) : (
              <pre>{draft}</pre>
            )}
            {err && <p role="alert">{err}</p>}
          </dialog>
        </>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);

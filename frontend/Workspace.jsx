import React, { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Check,
  Search,
  Pin,
  PenLine,
  Trash2,
  X,
  Plus,
  PanelLeft,
  Plug,
  Terminal,
  FileText,
  MessageCircle,
  Download,
  ArrowUpRight,
  Settings,
  Mail,
  Calendar,
  Linkedin,
  Ellipsis,
  GitBranch,
} from "lucide-react";

export const models = [
  ["auto", "Auto", "Chooses a model for each question"],
  ["qwen", "Qwen 3.8 27B", "Groq · fast responses"],
  ["ultra", "Nemotron 3 Ultra", "OpenRouter · complex reasoning"],
  ["oss", "GPT-OSS 120B", "Groq · fast reasoning"],
  ["flint", "Flint 1.1", "OpenRouter · coding"],
  ["vision", "Nemotron Super VL", "OpenRouter · vision and text"],
  ["gemma", "Gemma 4 26B", "Google · quick answers"],
  ["glm", "GLM 5.3", "Z.ai · complex tasks"],
  ["nemotron", "Nemotron Lightning", "NVIDIA · coding and analysis"],
  ["gemma31", "Gemma 4 31B", "Google · general reasoning"],
];
export function ModelPicker({ value, choose, busy, providers, media }) {
  const [open, set] = useState(false),
    ref = useRef();
  useEffect(() => {
    const close = (e) => {
      if (!ref.current.contains(e.target) || e.key === "Escape") set(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, []);
  return (
    <div className="pick" ref={ref}>
      <button
        type="button"
        disabled={busy}
        aria-label="Choose model"
        aria-expanded={open}
        onClick={() => set(!open)}
      >
        {models.find((m) => m[0] === value)?.[1]} <ChevronDown />
      </button>
      {open && (
        <div className="modelmenu">
          <button
            onClick={() => {
              set(false);
              media("Read document");
            }}
          >
            <FileText />
            Read document or image
          </button>
          <button
            onClick={() => {
              set(false);
              media("Create image");
            }}
          >
            Create image{" "}
            <small>{providers?.cloudflare ? "FLUX" : "Setup required"}</small>
          </button>
          <small>Model for next message</small>
          {models.map(([key, name, desc]) => (
            <button
              type="button"
              key={key}
              disabled={desc.startsWith("Groq") && !providers?.groq}
              onClick={() => {
                choose(key);
                set(false);
              }}
            >
              <div>
                {name}
                <small>
                  {desc}
                  {desc.startsWith("Groq") && !providers?.groq
                    ? " · Setup required"
                    : ""}
                </small>
              </div>
              {key === value && <Check />}
            </button>
          ))}
          <small>
            Free models share rate limits. Only Auto switches models when busy.
          </small>
        </div>
      )}
    </div>
  );
}
function group(time) {
  const d = new Date(time * 1000),
    today = new Date();
  today.setHours(0, 0, 0, 0);
  if (d >= today) return "Today";
  today.setDate(today.getDate() - 1);
  if (d >= today) return "Yesterday";
  today.setDate(today.getDate() - 6);
  return d >= today ? "Previous 7 days" : "Earlier";
}
export function Sidebar({
  profile,
  chat,
  messages,
  close,
  reset,
  dialog,
  load,
  remove,
  rename,
  busy,
  viewNote,
  deleteNote,
  tools,
}) {
  const [term, search] = useState(""),
    [menu, more] = useState(null);
  const key = "rf-pins:" + profile.user;
  const [pins, pin] = useState(() =>
    JSON.parse(localStorage.getItem(key) || "[]"),
  );
  const matches = (name) => name.toLowerCase().includes(term.toLowerCase());
  const notes = profile.notes.filter(matches);
  const chats = profile.chats.filter(([, name]) => matches(name));
  const exportChat = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(
        [
          messages
            .map(
              (m) =>
                "## " +
                (m.role === "assistant" ? "RouteForge" : "You") +
                "\n\n" +
                m.content,
            )
            .join("\n\n"),
        ],
        { type: "text/markdown" },
      ),
    );
    a.download = "routeforge-chat.md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  return (
    <>
      <button
        type="button"
        className="shade"
        aria-label="Close history"
        onClick={close}
      />
      <aside
        className="rail"
        onKeyDown={(e) => {
          if (e.key === "Escape") menu ? more(null) : close();
        }}
      >
        <div className="line">
          <button
            type="button"
            className="brand"
            onClick={reset}
            disabled={busy}
          >
            <img width="26" alt="" src="/mark.svg" />
            RouteForge
          </button>
          <button type="button" title="Collapse sidebar" onClick={close}>
            <PanelLeft />
          </button>
        </div>
        <button
          type="button"
          className="create"
          onClick={reset}
          disabled={busy}
        >
          <Plus />
          New chat
        </button>
        <div className="find">
          <Search />
          <input
            placeholder="Search chats and notes"
            aria-label="Search chats and notes"
            value={term}
            onChange={(e) => search(e.target.value)}
          />
          {term && (
            <button type="button" onClick={() => search("")}>
              <X />
            </button>
          )}
        </div>
        <button type="button" disabled={busy} onClick={tools}>
          <Plug />
          Connections
        </button>
        {messages.length > 0 && (
          <button type="button" onClick={exportChat}>
            <Download />
            Export conversation
          </button>
        )}
        <div className="railbody">
          {["Pinned", "Today", "Yesterday", "Previous 7 days", "Earlier"].map(
            (g) => {
              const rows = chats.filter(
                ([id, , time]) =>
                  (pins.includes(id) ? "Pinned" : group(time)) === g,
              );
              return rows.length ? (
                <section key={g}>
                  <h3>{g}</h3>
                  {rows.map(([id, title]) => (
                    <div key={id}>
                      <div
                        className={"entry " + (id === chat ? "selected" : "")}
                      >
                        <button
                          type="button"
                          disabled={busy}
                          title={title}
                          onClick={() => {
                            load(id);
                            more(null);
                          }}
                        >
                          {pins.includes(id) ? <Pin /> : <MessageCircle />}
                          <span>{title}</span>
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          aria-label={"Options for " + title}
                          onClick={() => more(menu === id ? null : id)}
                        >
                          <Ellipsis />
                        </button>
                      </div>
                      {menu === id && (
                        <div className="mini">
                          <button
                            type="button"
                            onClick={() => {
                              const next = pins.includes(id)
                                ? pins.filter((p) => p !== id)
                                : [id, ...pins];
                              pin(next);
                              localStorage.setItem(key, JSON.stringify(next));
                              more(null);
                            }}
                          >
                            <Pin />
                            {pins.includes(id) ? "Unpin" : "Pin"}
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              const n = prompt(
                                "Conversation title",
                                title,
                              )?.trim();
                              if (n) rename(id, n.slice(0, 100));
                              more(null);
                            }}
                          >
                            <PenLine />
                            Rename
                          </button>
                          <button
                            type="button"
                            aria-label="Delete chat"
                            onClick={() => {
                              remove(id);
                              more(null);
                            }}
                          >
                            <Trash2 />
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </section>
              ) : null;
            },
          )}
          {!chats.length && (
            <small>
              {term ? "No matching chats." : "Conversations appear here."}
            </small>
          )}
          <section>
            <h3>Saved notes · {notes.length}</h3>
            {notes.map((n) => (
              <div className="entry" key={n}>
                <button type="button" onClick={() => viewNote(n)}>
                  <FileText />
                  <span>{n}</span>
                </button>
                <button
                  type="button"
                  aria-label="Delete note"
                  onClick={() => deleteNote(n)}
                >
                  <Trash2 />
                </button>
              </div>
            ))}
            {!notes.length && (
              <small>Use Save note under a reply to keep it here.</small>
            )}
          </section>
        </div>
        <button
          type="button"
          className="foot"
          onClick={() => dialog("Account")}
        >
          <b className="avatar">
            <ProfileIcon profile={profile} />
          </b>
          <span className="accountName">{displayName(profile)}</span>
          <Settings />
        </button>
      </aside>
    </>
  );
}

const links = {
  github: [GitBranch, "GitHub", "Private repos, files and commits"],
  gmail: [Mail, "Gmail", "Search, read and send"],
  calendar: [Calendar, "Google Calendar", "Upcoming events"],
  linkedin: [Linkedin, "LinkedIn", "Profile and company lookup"],
};
export function Connections({ api, select, launch }) {
  const [state, set] = useState({}),
    [name, pick] = useState(""),
    [data, items] = useState([]),
    [term, search] = useState(""),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function act(fn) {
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
  useEffect(() => {
    act(async () => set(await api("connections")));
  }, []);
  function browse(k, question = "") {
    pick(k);
    items([]);
    act(async () =>
      items((await api("preview", { provider: k, question })).items),
    );
  }
  return (
    <section className="links">
      <h3>Apps</h3>
      <div className="appitem">
        <Terminal />
        <div>
          This computer<small>Local files and terminal</small>
        </div>
        <button type="button" onClick={() => launch({ app: "computer" })}>
          Open
        </button>
      </div>
      {Object.entries(links).map(([k, [Icon, label, desc]]) => (
        <div className="appitem" key={k}>
          <Icon />
          <div>
            {label}
            <small>{desc}</small>
          </div>
          <button
            type="button"
            disabled={busy || !state[k]}
            onClick={() => {
              search("");
              if (k !== "calendar") launch({ app: k });
              else if (state[k] === "available")
                act(async () => {
                  const { url } = await api("connect", { provider: k });
                  location.assign(url);
                });
              else if (state[k] === "connected") browse(k);
              else pick(k === name ? "" : k);
            }}
          >
            {state[k] === "connected"
              ? "Browse"
              : state[k] === "available"
                ? "Connect"
                : "Setup"}
          </button>
        </div>
      ))}
      {name && state[name] === "setup" && (
        <div className="hint">
          This server still needs {"Google"} OAuth credentials. You can attach a
          text export instead.
          <a
            href="https://github.com/Charles-Dsouza3/RouteForge/blob/main/CONNECTIONS.md"
            target="_blank"
            rel="noreferrer"
          >
            Setup instructions <ArrowUpRight />
          </a>
        </div>
      )}
      {name && state[name] === "connected" && (
        <>
          {name !== "linkedin" && (
            <div className="find">
              <input
                value={term}
                placeholder="Search"
                onChange={(e) => search(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    browse(name, term);
                  }
                }}
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => browse(name, term)}
              >
                <Search />
              </button>
            </div>
          )}
          <small>
            Select one item to attach. It goes to AI providers when you send
            your prompt.
          </small>
          {data.map((text, i) => (
            <button
              type="button"
              key={i}
              className="preview"
              onClick={() =>
                select({ name: links[name][1], body: text.slice(0, 12000) })
              }
            >
              {text}
            </button>
          ))}
          {!busy && !data.length && <small>No items found.</small>}
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              act(async () => {
                set(await api("disconnect", { provider: name }));
                items([]);
                pick("");
              })
            }
          >
            Disconnect {links[name][1]}
          </button>
        </>
      )}
      {busy && <small>Loading…</small>}
      {error && <small role="alert">{error}</small>}
      <h3>
        <GitBranch /> Repository & files
      </h3>
    </section>
  );
}

export function displayName(profile) {
  return (
    profile.displayName ||
    (profile.googleOnly ? "Google account" : profile.user)
  );
}
export function ProfileIcon({ profile }) {
  const [failed, setFailed] = useState(null);
  if (profile.picture && failed !== profile.picture)
    return (
      <img
        className="portrait"
        alt=""
        referrerPolicy="no-referrer"
        src={profile.picture}
        onError={() => setFailed(profile.picture)}
      />
    );
  return Array.from(displayName(profile).trim())[0]?.toUpperCase() || "?";
}

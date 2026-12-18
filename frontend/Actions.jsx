import React, { useState, useEffect } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  FileText,
  Folder,
  GitBranch,
  Mail,
  Search,
  Send,
} from "lucide-react";
import "./actions.css";

export const appNames = {
  computer: "This computer",
  gmail: "Gmail",
  github: "GitHub",
  linkedin: "LinkedIn",
};
export function intent(text) {
  const local = text
    .trim()
    .match(/^\/(cmd|powershell|sh|terminal|files)(?:\s+([\s\S]*))?$/i);
  if (local)
    return {
      app: "computer",
      shell:
        local[1].toLowerCase() === "files"
          ? null
          : local[1].toLowerCase() === "terminal"
            ? "powershell"
            : local[1].toLowerCase(),
      code: local[2] || "",
    };

  const address = text.match(/[\w.+%'-]+@[\w.-]+\.\w+/)?.[0] || "";
  if (
    /\b(send|compose|write|draft)\b.{0,35}\b(e-?mail|mail)\b/i.test(text) ||
    (/^(?:please )?email /i.test(text) && address)
  ) {
    const body =
      text.match(
        /\b(?:saying|that says|with the message|body:)\s+([\s\S]+)/i,
      )?.[1] || "";
    return {
      app: "gmail",
      compose: true,
      to: address,
      subject:
        text.match(/subject[: ]+([^,\n]+?)(?= saying| body:|,|\n|$)/i)?.[1] ||
        (/^hello[.!]?$/i.test(body) ? "Hello" : ""),
      body,
    };
  }
  if (
    /\b(inbox|gmail|my (?:unread |recent |latest )?(?:emails?|mail))\b/i.test(
      text,
    ) &&
    /\b(find|check|show|read|search|summari[sz]e|list|open)\b/i.test(text)
  )
    return { app: "gmail", query: /unread/i.test(text) ? "is:unread" : "" };
  if (
    /\blinkedin\b/i.test(text) &&
    /\b(lookup|extract|find|show|look up|read)\b/i.test(text)
  )
    return {
      app: "linkedin",
      query: text.match(
        /https:\/\/(?:www\.)?linkedin\.com\/company\/[\w-]+/,
      )?.[0],
    };
  if (
    /\b(push|commit)\b/i.test(text) &&
    /\b(repo|repository|github|files?|changes|this|code)\b/i.test(text) &&
    !/^(how|what|explain|review|why|summarize)/i.test(text)
  )
    return { app: "github" };
  return null;
}

export function Tools({ seed, api, back, attach, explain }) {
  const { app } = seed;
  const [connected, set] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [review, stage] = useState(null),
    [receipt, finish] = useState(null);
  async function run(fn) {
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
    run(async () => set((await api("connections"))[app]));
  }, []);
  useEffect(() => {
    document.querySelector("dialog[open]")?.scrollTo(0, 0);
  }, [review, receipt, app]);
  const call = (op, data = {}) => api("tool", { op, ...data });
  const View = { gmail: Inbox, github: Repo, linkedin: Profiles }[app];
  const ready = connected === "connected";
  return (
    <section className="desk">
      <div className="line">
        <button onClick={back}>
          <ArrowLeft />
          All tools
        </button>
        {ready && (
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("disconnect", { provider: app });
                back();
              })
            }
          >
            Disconnect
          </button>
        )}
      </div>
      {connected && !ready && (
        <div className="notice">
          <p>
            {app === "github"
              ? "GitHub OAuth requests broad repo access for private repositories and writes. To inspect a public repository without connecting, use All tools."
              : app === "gmail"
                ? "Grant Gmail read and send permissions to search, open and send messages."
                : "Connect for your own profile. Other lookups require LinkedIn approval."}{" "}
            Save work before leaving this page.
          </p>
          <button
            className="solid"
            disabled={busy || connected === "setup"}
            onClick={() =>
              run(async () =>
                location.assign((await api("connect", { provider: app })).url),
              )
            }
          >
            {connected === "setup"
              ? "Setup required"
              : "Connect " + appNames[app]}
          </button>
        </div>
      )}
      {connected && (ready || app === "linkedin") && (
        <fieldset hidden={!!(review || receipt)} disabled={busy}>
          <View
            {...{ call, run, seed, attach, explain, ready }}
            review={(op, data) => run(async () => stage(await call(op, data)))}
          />
        </fieldset>
      )}
      {review && (
        <>
          <strong>
            Review {app === "gmail" ? "email" : "commit"} · expires in 5 minutes
          </strong>
          <pre className="proof" dir="ltr">
            {review.summary.split("\n").map((line, i) => (
              <span
                key={i}
                className={
                  app === "github" && i > 3
                    ? line.startsWith("+")
                      ? "added"
                      : line.startsWith("-")
                        ? "removed"
                        : ""
                    : ""
                }
              >
                {line}
                {"\n"}
              </span>
            ))}
          </pre>
          <div className="line">
            <button disabled={busy} onClick={() => stage(null)}>
              Edit
            </button>
            <button
              disabled={busy}
              className="solid"
              onClick={() =>
                run(async () => {
                  const key = review.key;
                  stage(null);
                  finish(await call("confirm", { key }));
                })
              }
            >
              <Send />
              {app === "gmail" ? "Confirm and send" : "Commit and push"}
            </button>
          </div>
        </>
      )}
      {receipt && (
        <div className="notice">
          <strong>
            <Check /> {receipt.receipt}
          </strong>
          {receipt.url?.startsWith("https://github.com/") && (
            <a href={receipt.url} target="_blank" rel="noreferrer">
              View on GitHub <ArrowUpRight />
            </a>
          )}
          <button onClick={back}>Done</button>
        </div>
      )}
      {busy && <small role="status">Working…</small>}
      {error && <small role="alert">{error}</small>}
    </section>
  );
}

function Inbox({ call, run, seed, attach, review }) {
  const [compose, write] = useState(!!seed.compose),
    [query, search] = useState(seed.query || ""),
    [page, set] = useState(null),
    [item, open] = useState(null);
  const [to, address] = useState(seed.to || ""),
    [subject, title] = useState(seed.subject || ""),
    [body, edit] = useState(seed.body || "");
  function load(key = "") {
    run(async () => {
      set(await call("inbox", { query, key }));
      open(null);
    });
  }
  useEffect(() => {
    if (!seed.compose) load();
  }, []);
  if (compose)
    return (
      <>
        <div className="line">
          <strong>New message</strong>
          <button
            onClick={() => {
              write(false);
              if (!page) load();
            }}
          >
            Back to inbox
          </button>
        </div>
        <label>
          To
          <input
            type="email"
            autoComplete="off"
            placeholder="recipient@example.com"
            value={to}
            onChange={(e) => address(e.target.value)}
          />
        </label>
        <label>
          Subject
          <input
            maxLength={250}
            value={subject}
            onChange={(e) => title(e.target.value)}
          />
        </label>
        <label>
          Message
          <textarea
            rows={9}
            value={body}
            maxLength={40000}
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        <button
          className="solid"
          disabled={!to || !subject || !body}
          onClick={() => review("mail", { to: to.trim(), subject, body })}
        >
          Review email
        </button>
      </>
    );
  if (item)
    return (
      <>
        <button onClick={() => open(null)}>
          <ArrowLeft />
          Results
        </button>
        <strong>{item.title}</strong>
        <small>
          {item.sender} · {item.date}
        </small>
        <pre className="proof">{item.body}</pre>
        <button
          onClick={() => {
            address(item.sender.match(/<([^>]+)>/)?.[1] || item.sender);
            title("Re: " + item.title);
            edit("");
            write(true);
          }}
        >
          Write to sender
        </button>
        <button
          className="solid"
          onClick={() =>
            attach(
              item.title,
              [item.title, item.sender, item.body].join("\n"),
              "Summarize this email and list any deadlines.",
            )
          }
        >
          Attach to Agent
        </button>
        <Privacy />
      </>
    );
  return (
    <>
      <div className="line">
        <strong>Inbox</strong>
        <button onClick={() => write(true)}>
          <Mail />
          Compose
        </button>
      </div>
      <div className="line">
        <input
          aria-label="Search Gmail"
          placeholder="from:someone@example.com is:unread"
          value={query}
          onChange={(e) => {
            search(e.target.value);
            set(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") load();
          }}
        />
        <button aria-label="Search" onClick={() => load()}>
          <Search />
        </button>
      </div>
      <div className="results">
        {page?.items.map((m) => (
          <button
            key={m.id}
            onClick={() =>
              run(async () => open(await call("read", { key: m.id })))
            }
          >
            <b>{m.title}</b>
            <small>
              {m.sender} · {m.date}
            </small>
            <span>{m.body}</span>
          </button>
        ))}
      </div>
      {page && !page.items.length && <small>No matching messages</small>}
      {page?.next && (
        <button onClick={() => load(page.next)}>Older messages →</button>
      )}
    </>
  );
}

function Privacy() {
  return (
    <small>
      Agent receives up to 12,000 characters. Sending a prompt shares the source
      with the selected AI provider and may include it in saved replies.
    </small>
  );
}

function Repo({ seed, call, run, review, attach, explain }) {
  const [repo, set] = useState(seed.repo || ""),
    [branch, ref] = useState(""),
    [path, at] = useState(""),
    [repos, list] = useState([]),
    [branches, options] = useState([]),
    [files, show] = useState([]),
    [body, edit] = useState(seed.code || ""),
    [sha, base] = useState(""),
    [subject, title] = useState("");
  const target = { repo, branch, path };
  useEffect(() => {
    run(async () => {
      const data = await call("repos");
      list(data.items);
      ref(data.items.find((x) => x.repo === repo)?.branch || "");
    });
  }, []);
  function reset() {
    show([]);
    base("");
    edit(seed.code || "");
    at("");
  }
  function load(p) {
    run(async () => {
      const data = await call("file", { ...target, path: p });
      reset();
      if (data.items) show(data.items);
      else {
        at(p);
        edit(data.body);
        base(data.sha);
      }
    });
  }
  return (
    <>
      <label>
        Repository
        <input
          list="repos"
          value={repo}
          placeholder="owner/repository"
          onChange={(e) => {
            const name = e.target.value
              .replace(/^https:\/\/github.com\//, "")
              .replace(/\/$/, "");
            set(name);
            ref(repos.find((x) => x.repo === name)?.branch || "");
            reset();
            options([]);
          }}
        />
      </label>
      <datalist id="repos">
        {repos.map((x) => (
          <option key={x.repo}>{x.repo}</option>
        ))}
      </datalist>
      <button disabled={!repo} onClick={() => explain(repo)}>
        <GitBranch />
        Explain repository · default branch
      </button>
      <small>
        Agent can send files from this repository to the selected AI provider
        when you submit a prompt.
      </small>
      <div className="line">
        <input
          aria-label="Branch"
          placeholder="Branch"
          list="branches"
          value={branch}
          onChange={(e) => {
            ref(e.target.value);
            reset();
          }}
        />
        <button
          disabled={!repo}
          onClick={() =>
            run(async () => {
              const data = await call("branches", { repo });
              options(data.items);
              if (!branch) ref(data.items[0] || "");
            })
          }
        >
          Branches
        </button>
        <button disabled={!branch} onClick={() => load("")}>
          Browse
        </button>
      </div>
      {!!branches.length && (
        <label>
          Select a branch
          <select
            value={branch}
            onChange={(e) => {
              ref(e.target.value);
              reset();
            }}
          >
            {branches.map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
        </label>
      )}
      <datalist id="branches">
        {branches.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </datalist>
      {!!files.length && (
        <div className="results">
          {files.map((x) => (
            <button key={x.path} onClick={() => load(x.path)}>
              {x.type === "dir" ? <Folder /> : <FileText />}
              {x.path}
            </button>
          ))}
        </div>
      )}
      <div className="line">
        <input
          aria-label="File path"
          placeholder="Path to new or existing file"
          value={path}
          onChange={(e) => {
            at(e.target.value);
            base("");
          }}
        />
        <button disabled={!branch || !path} onClick={() => load(path)}>
          Load file
        </button>
      </div>
      <label>
        {sha ? "Edit existing file" : "Create file · load first to edit"}
        <textarea
          className="editor"
          spellCheck={false}
          rows={8}
          value={body}
          maxLength={40000}
          onChange={(e) => edit(e.target.value)}
        />
      </label>
      {seed.code && sha && (
        <button onClick={() => edit(seed.code)}>
          Replace editor with proposed code
        </button>
      )}
      {!!body && (
        <>
          <button
            onClick={() =>
              attach(
                path || "Code",
                body,
                "Review this file and suggest improvements.",
              )
            }
          >
            Attach text to Agent
          </button>
          <Privacy />
        </>
      )}
      <input
        aria-label="Commit message"
        maxLength={250}
        placeholder="Commit message"
        value={subject}
        onChange={(e) => title(e.target.value)}
      />
      <button
        className="solid"
        disabled={!repo || !path || !branch || !subject || !body}
        onClick={() => review("commit", { ...target, body, sha, subject })}
      >
        Review diff
      </button>
    </>
  );
}

function Profiles({ seed, call, run, ready, attach }) {
  const [op, pick] = useState(
      ready ? (seed.query ? "company" : "self") : "paste",
    ),
    [query, search] = useState(seed.query || ""),
    [fields, set] = useState(null);
  return (
    <>
      <label>
        Source
        <select
          value={op}
          onChange={(e) => {
            pick(e.target.value);
            search("");
            set(null);
          }}
        >
          {ready && (
            <>
              <option value="self">My profile</option>
              <option value="company">Company · approved apps</option>
              <option value="person">Person · approved partners</option>
            </>
          )}
          <option value="paste">Profile text · person or company</option>
        </select>
      </label>
      {op === "paste" ? (
        <>
          <label>
            Paste only text you have permission to share
            <textarea
              rows={8}
              value={query}
              maxLength={12000}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <button
            className="solid"
            disabled={!query.trim()}
            onClick={() =>
              attach(
                "Profile text",
                query,
                "Extract the person or company name, headline, roles, industry, location and key facts in a table. Mark missing fields unknown. Use only the supplied text.",
              )
            }
          >
            Prepare extraction in Agent
          </button>
          <Privacy />
        </>
      ) : (
        <>
          {op !== "self" && (
            <input
              aria-label="Lookup"
              value={query}
              placeholder={
                op === "company"
                  ? "LinkedIn company URL or slug"
                  : "App-specific member ID"
              }
              onChange={(e) => {
                search(e.target.value);
                set(null);
              }}
            />
          )}
          <button
            className="solid"
            onClick={() =>
              run(async () => set((await call(op, { query })).fields))
            }
          >
            Look up profile
          </button>
          {fields && (
            <dl>
              {Object.entries(fields).map(([k, v]) => (
                <React.Fragment key={k}>
                  <dt>{k}</dt>
                  <dd>{typeof v === "string" ? v : JSON.stringify(v)}</dd>
                </React.Fragment>
              ))}
            </dl>
          )}
          <small>
            Partner results are view only. If access is unavailable, choose
            Profile text above.
          </small>
        </>
      )}
    </>
  );
}

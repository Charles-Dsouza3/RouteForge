import React, { useState, useRef, useEffect } from "react";
import {
  ArrowLeft,
  FolderOpen,
  Terminal,
  Download,
  FileText,
  Folder,
  ChevronRight,
  Copy,
} from "lucide-react";

const shells = { powershell: "PowerShell", cmd: "Command Prompt", sh: "Shell" };
const sensitive =
  /(^|\/)(\.git|\.env[^/]*|\.ssh|\.aws|\.gnupg|\.npmrc|\.netrc|\.pypirc|\.kube|\.docker|credentials(?:\.json)?|id_(rsa|ed25519|ecdsa)|[^/]+\.(key|pem|p12|pfx|kdbx))($|\/)/i;
async function local(token, data) {
  let res;
  try {
    res = await fetch("http://127.0.0.1:47183/local", {
      method: "POST",
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + token,
      },
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(data.op === "run" ? 240000 : 8000),
    });
  } catch {
    throw Error(
      data.op === "run"
        ? "Check your terminal before retrying. The command may have run."
        : "Start the companion on this computer and allow local network access in your browser.",
    );
  }
  const result = await res.json();
  if (!res.ok) throw Error(result.error || "Local request denied.");
  return result;
}
export default function Computer({ seed, session, back, attach }) {
  const [tab, choose] = useState(seed.shell ? "terminal" : "files"),
    [pair, setPair] = useState(session.current.pair),
    [key, type] = useState(""),
    [shell, pick] = useState(
      seed.shell || session.current.pair?.shells[0] || "powershell",
    ),
    [command, edit] = useState(seed.code || ""),
    [result, show] = useState(null),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [root, setRoot] = useState(session.current.root),
    [path, go] = useState([]),
    [items, list] = useState([]),
    [preview, view] = useState(null),
    [query, search] = useState(""),
    [limit, more] = useState(80);
  const file = useRef(),
    folder = useRef();
  async function run(fn) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      if (e.name !== "AbortError") fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function browse(handle, parents) {
    const entries = [];
    for await (const item of handle.values()) {
      if (!sensitive.test(item.name)) entries.push(item);
      if (entries.length >= 5000) break;
    }
    list(
      entries.sort(
        (a, b) => a.kind.localeCompare(b.kind) || a.name.localeCompare(b.name),
      ),
    );
    go(parents);
    search("");
    view(null);
    more(80);
  }
  useEffect(() => {
    if (root) run(() => browse(root, []));
  }, []);
  async function textOf(f) {
    if (sensitive.test(f.webkitRelativePath || f.name))
      throw Error("This looks like a credential file. Choose another file.");
    if (f.size > 2 * 1024 * 1024)
      throw Error(
        "Choose a text file under 2 MB. Use Image or PDF for documents.",
      );
    const data = await f.text();
    if (data.includes("\0") || !data.trim())
      throw Error("Choose a nonempty text or source file.");
    return data;
  }
  async function read(f) {
    view({ name: f.name, body: await textOf(f) });
  }
  async function batch(files) {
    if (files.length === 1) return read(files[0]);
    if (files.length > 12 || files.reduce((s, f) => s + f.size, 0) > 48000)
      throw Error(
        "Select up to 12 small text files with 12,000 characters combined.",
      );
    const blocks = await Promise.all(
      files.map(async (f) => "--- " + f.name + " ---\n" + (await textOf(f))),
    );
    const body = blocks.join("\n\n");
    if (body.length > 12000)
      throw Error(
        "Choose fewer files. The combined preview must fit 12,000 characters.",
      );
    view({ name: files.length + " files", body });
  }
  function take(name, body) {
    attach(name, body, "Explain the selected material and suggest next steps.");
  }
  const filtered = items.filter((x) =>
    x.name.toLowerCase().includes(query.toLowerCase()),
  );
  const active = pair?.shells.includes(shell) ? shell : pair?.shells[0];
  return (
    <section className="desk pc">
      <button onClick={back}>
        <ArrowLeft />
        All tools
      </button>
      <div className="pcTabs">
        {["files", "terminal"].map((k) => (
          <button
            key={k}
            disabled={busy}
            aria-pressed={tab === k}
            onClick={() => {
              choose(k);
              fail("");
            }}
          >
            {k === "files" ? (
              <>
                <FolderOpen />
                Files
              </>
            ) : (
              <>
                <Terminal />
                Terminal
              </>
            )}
          </button>
        ))}
      </div>
      <fieldset disabled={busy}>
        {tab === "files" ? (
          <>
            <small>
              Browse a folder on this device. Only text you attach and send goes
              to the AI provider. Select multiple files with Open files. Review
              for secrets first.
            </small>
            <div className="line">
              <button
                className="solid"
                onClick={() =>
                  run(async () => {
                    if (!window.showDirectoryPicker) {
                      folder.current.click();
                      return;
                    }
                    const handle = await window.showDirectoryPicker({
                      mode: "read",
                    });
                    await browse(handle, []);
                    session.current.root = handle;
                    setRoot(handle);
                  })
                }
              >
                <FolderOpen />
                Choose folder
              </button>
              <button onClick={() => file.current.click()}>Open files</button>
              {(items.length > 0 || root || preview) && (
                <button
                  onClick={() => {
                    delete session.current.root;
                    setRoot(null);
                    list([]);
                    go([]);
                    view(null);
                    search("");
                  }}
                >
                  Clear
                </button>
              )}
            </div>
            <input
              hidden
              type="file"
              ref={file}
              multiple
              onChange={(e) => {
                const files = Array.from(e.target.files);
                if (files.length) run(() => batch(files));
                e.target.value = "";
              }}
            />
            <input
              hidden
              type="file"
              webkitdirectory=""
              multiple
              ref={folder}
              onChange={(e) => {
                list(
                  Array.from(e.target.files)
                    .filter((f) => !sensitive.test(f.webkitRelativePath))
                    .slice(0, 5000)
                    .map((f) => ({
                      name: f.webkitRelativePath,
                      getFile: () => f,
                    })),
                );
                search("");
                view(null);
                more(80);
                e.target.value = "";
              }}
            />
            {preview ? (
              <>
                <button onClick={() => view(null)}>
                  <ArrowLeft />
                  {preview.name}
                </button>
                <pre className="proof">{preview.body.slice(0, 12000)}</pre>
                <button
                  className="solid"
                  onClick={() => take(preview.name, preview.body)}
                >
                  Attach{" "}
                  {preview.body.length > 12000
                    ? "first 12,000 characters"
                    : "to Agent"}
                </button>
              </>
            ) : (
              <>
                {root && (
                  <div className="line">
                    <strong>
                      {[root, ...path].map((x) => x.name).join(" / ")}
                    </strong>
                    {path.length > 0 && (
                      <button
                        onClick={() =>
                          run(() =>
                            browse(path.at(-2) || root, path.slice(0, -1)),
                          )
                        }
                      >
                        Up one level
                      </button>
                    )}
                  </div>
                )}
                {(root || items.length > 0) && (
                  <>
                    <input
                      type="search"
                      aria-label="Find files"
                      placeholder="Filter names…"
                      value={query}
                      onChange={(e) => {
                        search(e.target.value);
                        more(80);
                      }}
                    />
                    <div className="results">
                      {filtered.slice(0, limit).map((x) => (
                        <button
                          key={x.name}
                          onClick={() =>
                            run(async () =>
                              x.kind === "directory"
                                ? browse(x, [...path, x])
                                : read(await x.getFile()),
                            )
                          }
                        >
                          {x.kind === "directory" ? <Folder /> : <FileText />}
                          {x.name}
                        </button>
                      ))}
                    </div>
                    <small>
                      {filtered.length} entries · common credential names
                      excluded
                      {items.length === 5000 ? " · first 5,000 only" : ""}
                    </small>
                    {limit < filtered.length && (
                      <button onClick={() => more(limit + 80)}>
                        Show more
                      </button>
                    )}
                  </>
                )}
              </>
            )}
          </>
        ) : (
          <>
            {!pair ? (
              <>
                <strong>Pair a terminal on this computer</strong>
                <small>
                  Requires Python 3.11+ and a desktop browser. Open a normal
                  terminal in your project folder. Download and review the
                  companion, then run it with Python.
                </small>
                <a
                  className="solid"
                  href="/routeforge_local.py"
                  download="routeforge_local.py"
                >
                  <Download />
                  Download companion
                </a>
                <pre className="proof">
                  {'py "$HOME\\Downloads\\routeforge_local.py"'}
                </pre>
                <small>
                  PowerShell example. For macOS or Linux use python3
                  ~/Downloads/routeforge_local.py. Keep the terminal open and
                  allow local network access if prompted. Pairing lasts one
                  hour. Restart the companion after refreshing this page.
                </small>
                <label>
                  One-use key
                  <input
                    type="password"
                    autoComplete="off"
                    value={key}
                    onChange={(e) => type(e.target.value)}
                    placeholder="Paste from your terminal"
                  />
                </label>
                <button
                  className="solid"
                  disabled={!key.trim()}
                  onClick={() =>
                    run(async () => {
                      const info = await local(key.trim(), { op: "pair" });
                      type("");
                      session.current.pair = info;
                      setPair(info);
                    })
                  }
                >
                  Pair terminal <ChevronRight />
                </button>
              </>
            ) : (
              <>
                <div className="line">
                  <b>Connected · {pair.folder}</b>
                  <button
                    onClick={() =>
                      run(async () => {
                        delete session.current.pair;
                        setPair(null);
                        show(null);
                        await local(pair.token, { op: "disconnect" });
                      })
                    }
                  >
                    Disconnect
                  </button>
                </div>
                <label>
                  Shell
                  <select value={active} onChange={(e) => pick(e.target.value)}>
                    {pair.shells.map((k) => (
                      <option key={k} value={k}>
                        {shells[k]}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
            {(pair || command) && (
              <label>
                Command
                <textarea
                  rows={4}
                  spellCheck={false}
                  maxLength={6000}
                  className="editor"
                  value={command}
                  onChange={(e) => edit(e.target.value)}
                  placeholder={
                    active === "cmd"
                      ? "dir"
                      : active === "sh"
                        ? "pwd"
                        : "Get-Location"
                  }
                />
              </label>
            )}
            {pair && (
              <>
                <small>
                  Each command starts a fresh shell with your account
                  permissions. It can access files outside this folder. Approve
                  only commands you understand. Closing this dialog does not
                  cancel a running command.
                </small>
                <button
                  className="solid"
                  disabled={!command.trim()}
                  onClick={() =>
                    run(async () => {
                      show(null);
                      show(
                        await local(pair.token, {
                          op: "run",
                          shell: active,
                          command,
                        }),
                      );
                    })
                  }
                >
                  Review in local terminal
                </button>
                {result && (
                  <>
                    <strong>
                      Exit {result.exit}
                      {result.truncated ? " · truncated" : ""}
                    </strong>
                    <pre className="proof">{result.output || "No output"}</pre>
                    {result.output && (
                      <>
                        <small>
                          Check the output for secrets. Sending shares the
                          attached text with your AI provider.
                        </small>
                        <div className="line">
                          <button
                            onClick={() =>
                              navigator.clipboard.writeText(result.output)
                            }
                          >
                            <Copy />
                            Copy
                          </button>
                          <button
                            onClick={() =>
                              take("Terminal output", result.output)
                            }
                          >
                            Attach{" "}
                            {result.output.length > 12000
                              ? "first 12,000 characters"
                              : "to Agent"}
                          </button>
                        </div>
                      </>
                    )}
                  </>
                )}
              </>
            )}
          </>
        )}
      </fieldset>
      {busy && (
        <small role="status">
          {tab === "terminal" && pair
            ? "Check your local terminal to approve the command and share its output."
            : "Connecting…"}
        </small>
      )}
      {error && <small role="alert">{error}</small>}
    </section>
  );
}

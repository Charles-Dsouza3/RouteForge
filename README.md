# RouteForge

[Open RouteForge](https://routeforge-pied.vercel.app) · [Service status](https://routeforge-api-szzu.onrender.com/api/health)

RouteForge requires Python 3.11 or newer. It combines conversational chat, a tool-enabled coding assistant and guarded store analytics. The web app and the local Python CLI have different permissions.

## Web app

Create a username and a password of 12–128 characters. Save them in a password manager. There is no email reset. Use the history sidebar to reopen or delete conversations. Account settings include sign out and permanent account deletion.

- **Chat** answers ordinary questions and uses up to 12 recent messages as context. Conversations are limited to 60 turns each.
- **Agent** explains public and authorized private repositories, selected mail, notes and text files. [Connect tools](CONNECTIONS.md) to search Gmail, review and send email, browse GitHub branches, commit text changes or work with LinkedIn profiles. The model has no write tools. You review and confirm each send or commit in the browser.
- **[Data Analyst](ANALYST.md)** opens spreadsheets, SQLite files and configured read-only database snapshots. Build charts, clean rows, inspect SQL and export reports. The sample store is available inside this workspace.

The account database stores Argon2id password hashes, hashed session IDs, chats and notes. Selected content and prompts can be sent to OpenRouter or Groq. Avoid sensitive data. The frontend proxies /api to Render via Vercel. This single-worker deployment uses in-memory rate limits. Model and public GitHub quotas may also apply.

### Run locally

Install the Python project as below. Apply schema.sql to a separate PostgreSQL database. Set DATABASE_URL to a restricted role with table access and configure OPENROUTER_SMALL, OPENROUTER_BIG and OPENROUTER_API_KEY in the server environment. Run python -m uvicorn assistant.web:app from this directory. In frontend/ run npm ci and npm run dev with Node 22.12 or newer. Open http://localhost:5173. Use npm run build for production. Update the allowed frontend origin and the API rewrite before hosting your own instance.

The design includes VoiceLedger’s theme reveal and Kinetic and BookEase’s liquid account transitions. Paper, Midnight and Burgundy are stored locally in the browser.

## Python CLI
## First run

Run commands from this checkout's root. Data, tests and reports are relative to the current directory. In PowerShell use the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
routeforge seed
pytest -q
routeforge evaluate
routeforge benchmark
```

On macOS or Linux activate with `source .venv/bin/activate`. The included database is ready to use. Seed creates a missing file and preserves an existing one. The last three commands need no model, credentials or internet after installation. For example, the paid revenue query should return **15000 cents**, excluding the pending and cancelled orders.

## Run with models

With Ollama running locally and sufficient memory, pull the defaults or select two installed tool-capable models using the environment variables below.

```powershell
ollama pull qwen3:4b
ollama pull qwen3:14b
routeforge sql "Show paid revenue in cents."
routeforge sql "Which city is Ana in?" --no-route
routeforge ask "Read release.md and the demo/beacon README. Who approves and which Python version is required?" --model big
routeforge ask "Create todo.md containing Run pytest" --allow-write
routeforge evaluate --live
routeforge benchmark --live
```

### Configuration

Use `.env.example` as a reference for shell variables. No file is loaded automatically. Set values in the current shell, for example `$env:SQL_MODEL="big"`. On Unix use `export SQL_MODEL=big`.

| Setting | Behavior |
| --- | --- |
| PROVIDER | ollama by default. Override with --provider ollama or --provider openrouter |
| OLLAMA_SMALL, OLLAMA_BIG | qwen3:4b and qwen3:14b on 127.0.0.1 port 11434 |
| OPENROUTER_SMALL, OPENROUTER_BIG | Choose distinct currently available tool-capable IDs ending in :free. Supply OPENROUTER_API_KEY privately |
| MODEL | Session tier, small or big |
| SQL_MODEL, ASK_MODEL | Task-specific tier, takes priority over MODEL |
| --model small or --model big | Highest priority. --no-route defaults to small |
| GITHUB_MODE, GMAIL_MODE | Each defaults to fixture. Set individually to live to enable network access |

For example, after setting both free IDs and the key, run `routeforge ask "Summarize demo/beacon README" --provider openrouter --model small`. The generic openrouter/free alias is also accepted but can change the underlying model. Use explicit IDs for comparisons. A provider change applies to both tiers. Model availability and limits depend on the provider.

The router checks analytics, reasoning and multiple source references before falling back to a 35-word threshold. The CLI returns the decision and actual model attempts. Interactive requests retry transient errors twice with exponential backoff and jitter, honor short numeric Retry-After values and switch tiers within the chosen provider on exhaustion or longer delays. A successful fallback sticks for the rest of the request. Overrides select the initial tier. Benchmark runs disable fallback and ignore session and task tiers so the strategies stay distinct.

## Trust boundaries

- **MCP** runs three official SDK v2 stdio servers. The host discovers names and schemas, prefixes tools by server, validates arguments and limits calls and rounds. A successful read produces a source entry. Inspect the source list alongside the answer. A citation alone cannot prove every claim. Tool output can contain malicious instructions. Selecting OpenRouter shares questions and model-visible tool output with external services. Use local models for private data.
- **Notes** use flat UTF-8 .md and .txt files up to 32 KiB in data/notes. The host hides writes until --allow-write and prompts for every create or append. Standalone server clients have direct write access. Run only with trusted clients in a directory protected against concurrent untrusted filesystem changes.
- **GitHub** uses public GET requests or GITHUB_TOKEN for repositories the token can read. Grant minimum read permissions. Tools return bounded first pages. Try demo/beacon in fixture mode.
- **Gmail** expects an existing OAuth access token in GMAIL_ACCESS_TOKEN granted only https://www.googleapis.com/auth/gmail.readonly. Refresh expired tokens outside this app. No mail sending, attachment downloads or HTML rendering. Fixture searches use substrings. Live searches use Gmail syntax.
- **SQL** rejects obvious unsafe instructions before inference. This conservative filter can reject harmless phrasing. SQLGlot parses one SELECT, checks table references and nonrecursive CTEs and caps the outer LIMIT at 200. SQLite independently opens mode=ro with query_only, trusted_schema disabled, an authorizer, size limits and a one-second progress deadline. The agent retries twice with the schema and exact validation or execution failure. A deterministic renderer describes the first three rows and includes the entire capped result. Use the supplied schema and a trusted database file. This CLI is intended for a single local user.

Start a server independently with `python -m mcp_servers.notes_server`, `python -m mcp_servers.github_server` or `python -m mcp_servers.gmail_server`. Each waits for an MCP client on standard input.

## Reading the evidence

| Command | What it exercises |
| --- | --- |
| routeforge evaluate | 24 reference queries and six expected refusals |
| routeforge evaluate --live --model router | Same questions with model-generated SQL. Also accepts small or big |
| routeforge benchmark | 34 cases per strategy, including four MCP tasks. Scripted SQL and tool calls |
| routeforge benchmark --live | Same 102 cases with real inference and isolated fixture tools |

A miss causes exit code 1. Each benchmark replaces [the summary](reports/benchmark_summary.md) and [per-query evidence](reports/benchmark_results.json). Archive them before comparing runs. Replay validates the execution path, scoring and fixture contracts. Its timings cannot establish which model is faster or more accurate.

The SQL oracle in tests/sql_30_questions.json is separate from data/fixtures/replay.json. It checks ordered values, including NULL and empty results, with floating-point tolerance. Refusals must occur before model invocation. Tool tasks check target facts, successful source calls and bracketed citations. The rubric is documented in the summary. Review prose for unsupported additions. The benchmark uses in-process MCP transports, fixture notes and synthetic GitHub and Gmail records even with --live. It never needs live mailbox access.

Per-query timing begins before routing and ends after scoring. The report uses median, nearest-rank p95, mean and elapsed strategy time. Sequential execution and warm caches can favor later runs. Repeat on the same hardware with identical IDs before drawing conclusions. Usage is recorded when reported. A full live run may exceed a free quota.

## Development

- src/assistant owns CLI and MCP orchestration. src/llm owns routing, configuration and transport.
- src/mcp_servers keeps service-specific logic separate. src/sql_agent owns the schema, policy, execution and explanation.
- src/eval owns scoring and reporting. Add a question by writing its expected rows independently, then add replay SQL and check both paths.
- Run `ruff check`, `ruff format --check` and `pytest -q`. The CI workflow runs offline checks on Linux and Windows. Tests exercise a deliberately wrong provider response, throttling, SQLite enforcement with the parser bypassed, error correction, timeouts and MCP write refusal.


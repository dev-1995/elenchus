# Elenchus

Multi-agent debate with **CLI and UI** support. Use the CLI for automation and headless runs, or the live web UI to start debates and watch the flow. Validate API keys, run a structured debate via a shared scratchpad with agreement per point, and get a build-ready spec. Supports multiple providers (OpenAI, Gemini, Claude), **free web search** (no API keys; automatic in Docker), and a React UI with Normal/Graph/Diagram views. Turn content, agreements, and the final plan are rendered as **Markdown** in the UI.

**One-liner setup, works with your existing setup.** Elenchus uses your **existing env keys** (`OPENAI_API_KEY`, `GOOGLE_API_KEY` or `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`)—no config files or complex setup. Install, set (or keep) your keys, and run. Docker adds free web search with no extra keys.

## Install

```bash
cd ~/personal/elenchus
python3 -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e .
```

Defaults: UI port 8586, scratchpad `scratchpad.jsonl`, max 5 rounds per point. Optional TTS: `pip install -e ".[tts]"`.

## Environment variables

- **OpenAI**: `OPENAI_API_KEY` (required for debate and for installing Codex CLI).
- **Gemini**: `GOOGLE_API_KEY` or `GEMINI_API_KEY` (one required for debate, or use Claude instead).
- **Claude**: `ANTHROPIC_API_KEY` (optional; if set and Gemini keys are not set, Claude is used as the second agent). API-only; no CLI install.
- **Web search (optional):** In Docker, free web search is enabled automatically. For local runs, set `SEARXNG_URL` (e.g. `http://localhost:8585`) to enable it; the UI shows "Web search: on" when active.
- **Context compression:** Optional: `ELENCHUS_MAX_CONTEXT_CHARS` (default 32000), `ELENCHUS_RECENT_TURNS` (default 10), `ELENCHUS_RAW_SCRATCHPAD=1` to disable compression.
- **Session storage:** Past debate sessions are stored in SQLite (default: `./data/elenchus.db`; in Docker: `ELENCHUS_DB_PATH=/data/elenchus.db`). Each session has a numeric ID; the UI shows "Saved as session #N" when a debate completes. For an in-memory DB (no file, data lost on restart), set `ELENCHUS_DB_PATH=:memory:`.

## Usage

**CLI** — run debates from the terminal (with or without opening the UI):

```bash
# Validate API keys only
elenchus check-keys

# Install provider CLIs based on which keys are set (requires Node/npm)
elenchus install-clis [--yes] [--dry-run]

# Run a debate (starts UI and opens browser by default; port 8586)
elenchus run "How should we design the auth flow for our B2B app?"

# Run with live thinking voice (each model has a distinct voice)
elenchus run "Your problem" --tts

# Run without UI (CLI-only, headless)
elenchus run "Your problem here" --no-ui

# Write final plan to file
elenchus run "Problem" --out plan.md
```

**UI** — run the server and use the web interface to start new debates and view past sessions:

```bash
# Production: single container or run server directly
docker compose up --build   # → http://localhost:8586
# or: elenchus run          # → http://localhost:8586

# Development only: hot reload when editing code (see Docker section)
docker compose -f docker-compose.dev.yml up --build   # → http://localhost:5173
```

## Install CLIs (Codex / Gemini)

The `install-clis` command installs the official provider CLIs when the corresponding API key is set:

- `OPENAI_API_KEY` → Codex CLI: `npm install -g @openai/codex` (binary: `codex`)
- `GOOGLE_API_KEY` or `GEMINI_API_KEY` → **Gemini CLI**: `npm install -g @google/gemini-cli` (binary: `gemini`). For usage and MCP config, see the [official Gemini CLI docs](https://google-gemini.github.io/gemini-cli/) only (not the Gemini SDK).

**Requirements**: Node.js 18+ and npm. If you prefer Homebrew:

- Codex: `brew install --cask codex`
- Gemini: `brew install gemini-cli`

## UI port

Default port for the live UI is 8586. Override with `ELENCHUS_UI_PORT` or `--port`.

## Optional: user skills

You can customize how agents behave by adding skill files under `~/.elenchus/skills/`:

- **Shared**: `~/.elenchus/skills/SKILL.md` — content is appended to every agent’s system prompt.
- **Per provider**: `~/.elenchus/skills/openai/SKILL.md`, `~/.elenchus/skills/gemini/SKILL.md`, or `~/.elenchus/skills/claude/SKILL.md` — appended only for that provider.

Use plain markdown (e.g. “Always cite ISO 27001 when discussing security”, “Prefer phased rollouts”). Content is injected before each turn; no code changes required.

## Docker

**Production** — app + **free web search** (SearXNG) in one stack. No API keys for search; setup is automatic.

```bash
docker compose up --build
# Open http://localhost:8586. Web search is on by default.
docker compose up --build -d   # rebuild and restart after code changes
```

**Development** — same stack with hot reload (volume mounts):

```bash
docker compose -f docker-compose.dev.yml up --build
# Open http://localhost:5173. Web search is on by default.
```

Turn content, final plan, and remarks render as **Markdown** (and Mermaid diagrams). For local (non-Docker) runs, set `SEARXNG_URL` to enable web search.

## Cursor CLI / ACP (experimental)

You can run debates from [Cursor's Agent CLI](https://cursor.com/docs/cli/using) or chat by asking the agent to run Elenchus (e.g. "run a debate on …" and invoke `elenchus run "…"`). Point the agent at this repo and ensure API keys are set in the environment.

**Future / experimental**: Cursor could be wired in as a debater agent (e.g. run `cursor` / `agent` as a subprocess per turn or use [ACP](https://cursor.com/docs/cli/acp) over stdio). Not implemented yet; contributions welcome.

## License

MIT

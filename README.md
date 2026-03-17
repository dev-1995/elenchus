# Elenchus

> **Multi-agent debate with CLI and UI.** Stress-test ideas with two AI agents, get a build-ready spec, and optional free web search—no extra API keys in Docker.

---

## ✨ Why Elenchus?

| | |
|---|---|
| **🚀 One-line setup** | Uses your **existing env keys**—no config files, no complex setup. |
| **🔑 Your keys only** | `OPENAI_API_KEY` + one of `GOOGLE_API_KEY` / `GEMINI_API_KEY` / `ANTHROPIC_API_KEY`. Install, set keys, run. |
| **🌐 Free web search** | In Docker, web search is on by default (SearXNG). No search API keys. |
| **📝 CLI + UI** | Automate with the CLI or run debates in the live React UI (Normal / Graph / Diagram views). |

Supports **OpenAI**, **Gemini**, and **Claude**. Turn content, agreements, and the final plan render as **Markdown** (and Mermaid) in the UI.

---

## 📦 Install

```bash
cd ~/personal/elenchus
python3 -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e .
```

**Defaults:** UI port `8586`, scratchpad `scratchpad.jsonl`, max 5 rounds per point.

**Optional TTS:** `pip install -e ".[tts]"` for live thinking voice.

---

## 🔑 Environment variables

| Purpose | Variable | Notes |
|--------|----------|--------|
| **OpenAI** | `OPENAI_API_KEY` | Required for debate and Codex CLI install. |
| **Gemini** | `GOOGLE_API_KEY` or `GEMINI_API_KEY` | One required for debate (or use Claude). |
| **Claude** | `ANTHROPIC_API_KEY` | Optional; used as second agent if Gemini keys not set. API-only. |
| **Web search** | `SEARXNG_URL` | Optional. In Docker, search is automatic. Local: set e.g. `http://localhost:8585`; UI shows "Web search: on". |
| **Context** | `ELENCHUS_MAX_CONTEXT_CHARS`, `ELENCHUS_RECENT_TURNS`, `ELENCHUS_RAW_SCRATCHPAD=1` | Optional; see defaults in Usage. |
| **Sessions** | `ELENCHUS_DB_PATH` | SQLite path (default `./data/elenchus.db`). Docker: `/data/elenchus.db`. Use `:memory:` for no persistence. |

---

## 🚀 Usage

### CLI

Run debates from the terminal (with or without opening the UI):

```bash
elenchus check-keys                                    # Validate API keys
elenchus install-clis [--yes] [--dry-run]               # Install provider CLIs (Node/npm)
elenchus run "How should we design the auth flow?"     # Start debate + UI (port 8586)
elenchus run "Your problem" --tts                      # With live thinking voice
elenchus run "Your problem" --no-ui                    # Headless, no browser
elenchus run "Problem" --out plan.md                   # Write final plan to file
```

### UI

Start the server and use the web app to run new debates and view past sessions:

```bash
docker compose up --build                    # → http://localhost:8586
# or: elenchus run

docker compose -f docker-compose.dev.yml up  # Dev: hot reload → http://localhost:5173
```

---

## 📥 Install CLIs (Codex / Gemini)

When the matching API key is set, `install-clis` installs the official CLIs:

| Key | CLI | Install |
|-----|-----|--------|
| `OPENAI_API_KEY` | Codex | `npm install -g @openai/codex` or `brew install --cask codex` |
| `GOOGLE_API_KEY` / `GEMINI_API_KEY` | Gemini | `npm install -g @google/gemini-cli` or `brew install gemini-cli` |

**Gemini usage & MCP:** see the [official Gemini CLI docs](https://google-gemini.github.io/gemini-cli/) only (not the SDK).

**Requirements:** Node.js 18+ and npm.

---

## ⚙️ Optional

- **UI port:** Default `8586`. Override with `ELENCHUS_UI_PORT` or `--port`.
- **User skills:** Add `~/.elenchus/skills/SKILL.md` (shared) or `~/.elenchus/skills/openai|gemini|claude/SKILL.md` (per provider). Plain markdown is appended to the system prompt (e.g. “Always cite ISO 27001 for security”, “Prefer phased rollouts”).

---

## 🐳 Docker

| Mode | Command | URL |
|------|---------|-----|
| **Production** | `docker compose up --build` | http://localhost:8586 |
| **Development** | `docker compose -f docker-compose.dev.yml up --build` | http://localhost:5173 |

Web search (SearXNG) is included and on by default—no API keys. Turn content and final plan render as **Markdown** and Mermaid. For local (non-Docker) runs, set `SEARXNG_URL` to enable search.

---

## 🔌 Cursor CLI / ACP (experimental)

Run debates from [Cursor's Agent CLI](https://cursor.com/docs/cli/using) or chat by asking the agent to run Elenchus. Ensure API keys are set in the environment.

**Future:** Cursor as a debater agent (e.g. ACP over stdio)—not implemented yet; contributions welcome.

---

## License

MIT

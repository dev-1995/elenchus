"""Optional web search via SearXNG (open-source, self-hosted). Agents are instructed to cite sources."""

import json
import os
import urllib.parse
import urllib.request
from typing import Optional

MAX_RESULTS = 5
MAX_SNIPPET_LEN = 300
REQUEST_TIMEOUT = 15


def get_searxng_url() -> Optional[str]:
    """Return base URL of SearXNG instance (e.g. http://localhost:8585). No trailing slash."""
    url = (os.environ.get("SEARXNG_URL") or "").strip()
    return url or None


def search_web(query: str) -> str:
    """
    Run a web search via SearXNG for the given query. Used by agents via the web_search tool.
    Returns a formatted string of results (title, URL, snippet) or an error message if unavailable.
    """
    base = get_searxng_url()
    if not base:
        return "Web search is not configured (SEARXNG_URL not set)."

    path = "/search"
    params = {"q": query, "format": "json"}
    url = base.rstrip("/") + path + "?" + urllib.parse.urlencode(params)
    try:
        headers = {
            "User-Agent": "Elenchus/1.0",
            "X-Forwarded-For": "127.0.0.1",
            "X-Real-IP": "127.0.0.1",
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        return f"Web search failed: {e}"

    results = data.get("results") if isinstance(data, dict) else []
    if not results:
        return "No results found for that query."

    lines: list[str] = []
    for i, r in enumerate(list(results)[:MAX_RESULTS], 1):
        if not isinstance(r, dict):
            continue
        title = r.get("title") or ""
        url = r.get("url") or ""
        content = r.get("content") or ""
        if len(content) > MAX_SNIPPET_LEN:
            content = content[:MAX_SNIPPET_LEN].rsplit(" ", 1)[0] + "…"
        lines.append(f"[{i}] **{title}** ({url})\n   {content}")
    return "\n\n".join(lines)


def fetch_research(problem: str, aspect: str) -> str:
    """
    Run a web search via SearXNG for the given problem + aspect. Returns a formatted string of
    results (title, URL, snippet) for injection into the agent prompt, or empty string
    if SEARXNG_URL is not set or search fails. (Legacy: prefer agents using search_web tool.)
    """
    base = get_searxng_url()
    if not base:
        return ""

    query = f"{problem} {aspect} best practices standards industry"
    path = "/search"
    params = {"q": query, "format": "json"}
    url = base.rstrip("/") + path + "?" + urllib.parse.urlencode(params)

    try:
        # Satisfy SearXNG bot detection when called from backend (e.g. Docker)
        headers = {
            "User-Agent": "Elenchus/1.0",
            "X-Forwarded-For": "127.0.0.1",
            "X-Real-IP": "127.0.0.1",
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return ""

    results = data.get("results") if isinstance(data, dict) else []
    if not results:
        return ""

    lines: list[str] = []
    for i, r in enumerate(list(results)[:MAX_RESULTS], 1):
        if not isinstance(r, dict):
            continue
        title = r.get("title") or ""
        url = r.get("url") or ""
        content = r.get("content") or ""
        if len(content) > MAX_SNIPPET_LEN:
            content = content[:MAX_SNIPPET_LEN].rsplit(" ", 1)[0] + "…"
        lines.append(f"[{i}] **{title}** ({url})\n   {content}")
    return "\n\n".join(lines)


def research_context_block(problem: str, aspect: str) -> str:
    """
    Return a block to prepend to the user message: research results plus citation instruction.
    Empty if no research available.
    """
    raw = fetch_research(problem, aspect)
    if not raw:
        return ""
    return (
        "**You MUST use the following web search results to make informed decisions.** "
        "Ground your position in industry standards, best practices, and market research. "
        "Base your proposal (or disagreement) on evidence from these sources.\n\n"
        "Web search results:\n\n"
        + raw
        + "\n\n"
        "**Instruction:** Use the above research to support your position. Cite as clickable links: [Source: title (url)] or [title](url). If using [1][2], list refs at end as [1]: url, [2]: url. "
        "Do not ignore this research—reference it when making your point.\n\n"
        "---\n\n"
    )

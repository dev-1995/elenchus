"""Wrappers for OpenAI and Gemini: single turn with system prompt + scratchpad context. Supports web_search tool for agent-driven research."""

import json
import os
from pathlib import Path
from typing import Any

from .keys import get_anthropic_key, get_gemini_key, get_openai_key
from . import research
from .scratchpad import (
    compress_scratchpad_for_context,
    parse_agreement_from_text,
    read_scratchpad,
)


# Context budget (~8k tokens at ~4 chars/token). Compression keeps problem + agreements + recent turns.
MAX_SCRATCHPAD_CHARS = int(os.environ.get("ELENCHUS_MAX_CONTEXT_CHARS", "32000"))
RECENT_TURNS = int(os.environ.get("ELENCHUS_RECENT_TURNS", "10"))
MAX_TOOL_ITERATIONS = 5

OPENAI_WEB_SEARCH_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current information, industry standards, best practices, or market research. Use this to ground your position in evidence before proposing or disagreeing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query (e.g. 'auth flow best practices B2B', 'industry standards for X')"},
                },
                "required": ["query"],
            },
        },
    },
]


def _scratchpad_context(records: list[dict[str, Any]]) -> str:
    """Build scratchpad context: compressed (problem + agreed + recent window) or raw if disabled."""
    if os.environ.get("ELENCHUS_RAW_SCRATCHPAD", "").strip().lower() in ("1", "true", "yes"):
        return json.dumps(records, indent=2, ensure_ascii=False)
    return compress_scratchpad_for_context(
        records,
        max_chars=MAX_SCRATCHPAD_CHARS,
        recent_turns=RECENT_TURNS,
    )


def _build_messages(system: str, scratchpad_content: str, user_turn: str) -> list[dict[str, str]]:
    """Build message list for API: system + scratchpad as context + current user prompt. All content must be str."""
    msgs: list[dict[str, str]] = []
    if system:
        msgs.append({"role": "system", "content": str(system)})
    if scratchpad_content:
        if len(scratchpad_content) > MAX_SCRATCHPAD_CHARS:
            scratchpad_content = scratchpad_content[-MAX_SCRATCHPAD_CHARS:]
            if not scratchpad_content.startswith("## "):
                scratchpad_content = "... (trimmed)\n\n" + scratchpad_content
        msgs.append({"role": "user", "content": f"Current scratchpad (conversation so far):\n\n{scratchpad_content}"})
    msgs.append({"role": "user", "content": str(user_turn)})
    return msgs


def call_openai(
    system: str,
    user_message: str,
    scratchpad_path: Path | None = None,
    model: str = "gpt-4o-mini",
) -> str:
    """Call OpenAI API; return assistant content. Uses OPENAI_API_KEY. Supports web_search tool when SearXNG is configured."""
    from openai import OpenAI

    key = get_openai_key()
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    client = OpenAI(api_key=key)
    scratchpad_content = ""
    if scratchpad_path and scratchpad_path.exists():
        records = read_scratchpad(scratchpad_path)
        scratchpad_content = _scratchpad_context(records)
    messages = _build_messages(str(system), scratchpad_content, str(user_message))
    tools = OPENAI_WEB_SEARCH_TOOLS if research.get_searxng_url() else None
    iters = 0
    while iters < MAX_TOOL_ITERATIONS:
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.4,
            max_tokens=2048,
            tools=tools,
            tool_choice="auto" if tools else "none",
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return (msg.content or "").strip()
        # Append assistant message with tool_calls, then tool results
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })
        for tc in msg.tool_calls:
            if tc.function.name == "web_search":
                try:
                    args = json.loads(tc.function.arguments) if isinstance(tc.function.arguments, str) else tc.function.arguments
                    query = args.get("query", "")
                    result = research.search_web(query)
                except Exception as e:
                    result = f"Error: {e}"
            else:
                result = "Unknown tool."
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
        iters += 1
    # Fallback: last response might have content
    return (messages[-1].get("content") or "").strip() if messages else ""


def call_gemini(
    system: str,
    user_message: str,
    scratchpad_path: Path | None = None,
    model: str = "gemini-2.0-flash",
) -> str:
    """Call Gemini API; return assistant content. Uses GOOGLE_API_KEY or GEMINI_API_KEY."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        import google.generativeai as genai

    key = get_gemini_key()
    if not key:
        raise RuntimeError("GOOGLE_API_KEY / GEMINI_API_KEY is not set")
    genai.configure(api_key=key)
    scratchpad_content = ""
    if scratchpad_path and scratchpad_path.exists():
        records = read_scratchpad(scratchpad_path)
        scratchpad_content = _scratchpad_context(records)
    full_prompt = ""
    if system:
        full_prompt += system + "\n\n"
    if scratchpad_content:
        full_prompt += "Current scratchpad (conversation so far):\n\n" + scratchpad_content + "\n\n"
    full_prompt += user_message
    gemini_model = genai.GenerativeModel(model)
    response = gemini_model.generate_content(
        full_prompt,
        generation_config=genai.types.GenerationConfig(
            temperature=0.4,
            max_output_tokens=2048,
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini returned empty response")
    return response.text.strip()


def call_claude(
    system: str,
    user_message: str,
    scratchpad_path: Path | None = None,
    model: str = "claude-3-5-haiku-20241022",
) -> str:
    """Call Anthropic API (Claude); return assistant content. Uses ANTHROPIC_API_KEY."""
    import anthropic

    key = get_anthropic_key()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    client = anthropic.Anthropic(api_key=key)
    scratchpad_content = ""
    if scratchpad_path and scratchpad_path.exists():
        records = read_scratchpad(scratchpad_path)
        scratchpad_content = _scratchpad_context(records)
    full_system = system
    if scratchpad_content:
        full_system += "\n\nCurrent scratchpad (conversation so far):\n\n" + scratchpad_content
    resp = client.messages.create(
        model=model,
        max_tokens=2048,
        system=full_system,
        messages=[{"role": "user", "content": user_message}],
    )
    text = resp.content[0].text if resp.content else ""
    return text.strip()


def parse_turn_response(content: str) -> dict[str, Any]:
    """
    Parse agent response into structured fields. Tries JSON first, then AGREE/DISAGREE from text.
    Returns dict with keys: stance (agree|disagree), statement, rationale, industry_practice, raw.
    """
    out: dict[str, Any] = {"raw": content, "stance": None, "statement": None, "rationale": None, "industry_practice": None}
    stripped = content.strip()
    # Try JSON (e.g. {"stance": "agree", "statement": "...", "rationale": "...", "industry_practice": "..."})
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
            out["stance"] = obj.get("stance") or obj.get("agreed")
            out["statement"] = obj.get("statement") or obj.get("agreed_statement")
            out["rationale"] = obj.get("rationale") or obj.get("content")
            out["industry_practice"] = obj.get("industry_practice")
            if out["stance"] and out["statement"]:
                return out
        except json.JSONDecodeError:
            pass
    stance, stmt = parse_agreement_from_text(content)
    if stance and stmt:
        out["stance"] = stance
        out["statement"] = stmt
        out["rationale"] = content
    return out

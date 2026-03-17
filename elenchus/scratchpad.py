"""Scratchpad file format (JSONL), read/append, and AGREE/DISAGREE parsing."""

import json
import re
from pathlib import Path
from typing import Any, Literal

Stance = Literal["agree", "disagree"]


def append_turn(path: Path, record: dict[str, Any]) -> None:
    """Append a single JSON object as one line to the scratchpad file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_scratchpad(path: Path) -> list[dict[str, Any]]:
    """Read all lines of the scratchpad as JSON objects. Skips empty and invalid lines."""
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def parse_agreement_from_text(content: str) -> tuple[Stance | None, str | None]:
    """
    Parse free-form agent text for AGREE: or DISAGREE: lines.
    Returns (stance, agreed_or_disagreed_statement) or (None, None) if not found.
    """
    if not content or not isinstance(content, str):
        return None, None
    content = content.strip()
    # AGREE: <rest of line>
    m = re.search(r"^\s*AGREE\s*:\s*(.+)$", content, re.IGNORECASE | re.MULTILINE)
    if m:
        return "agree", m.group(1).strip()
    m = re.search(r"^\s*AGREE\s*:\s*(.+)$", content, re.IGNORECASE | re.DOTALL)
    if m:
        return "agree", m.group(1).strip()
    # DISAGREE: <rest>
    m = re.search(r"^\s*DISAGREE\s*:\s*(.+)$", content, re.IGNORECASE | re.MULTILINE)
    if m:
        return "disagree", m.group(1).strip()
    m = re.search(r"^\s*DISAGREE\s*:\s*(.+)$", content, re.IGNORECASE | re.DOTALL)
    if m:
        return "disagree", m.group(1).strip()
    # Also allow "I agree: ..." / "I disagree: ..."
    m = re.search(r"(?:^|\n)\s*I\s+agree\s*:\s*(.+)$", content, re.IGNORECASE | re.DOTALL)
    if m:
        return "agree", m.group(1).strip()
    m = re.search(r"(?:^|\n)\s*I\s+disagree\s*:\s*(.+)$", content, re.IGNORECASE | re.DOTALL)
    if m:
        return "disagree", m.group(1).strip()
    return None, None


def get_structured_turn(
    agent: Literal["openai", "gemini"],
    role: Literal["propose", "respond"],
    point_id: int,
    content: str,
    industry_practice: str | None = None,
    stance: Stance | None = None,
    agreed_statement: str | None = None,
) -> dict[str, Any]:
    """Build a scratchpad record for one turn."""
    r: dict[str, Any] = {
        "agent": agent,
        "role": role,
        "point_id": point_id,
        "content": content,
    }
    if industry_practice:
        r["industry_practice"] = industry_practice
    if stance:
        r["stance"] = stance
    if agreed_statement:
        r["agreed_statement"] = agreed_statement
    return r


def last_agreement_for_point(records: list[dict[str, Any]], point_id: int) -> str | None:
    """Return the agreed statement for point_id if the last turn for that point was an agreement."""
    for rec in reversed(records):
        if rec.get("point_id") != point_id:
            continue
        if rec.get("stance") == "agree" and rec.get("agreed_statement"):
            return rec["agreed_statement"]
    return None


def records_for_point(records: list[dict[str, Any]], point_id: int) -> list[dict[str, Any]]:
    """Return all records for a given point_id in order."""
    return [r for r in records if r.get("point_id") == point_id]


# --- Context compression (Mem0 / LangChain-style: preserve meaning, sliding window) ---
# See: ConversationSummaryBufferMemory, semantic compression, "lost in the middle".
# We keep: problem + agreed outcomes per point (high signal) + last N full turns (recent context).
# No extra LLM call; structured compression only.

DEFAULT_MAX_CONTEXT_CHARS = 32_000  # ~8k tokens at ~4 chars/token; room for system + user turn
DEFAULT_RECENT_TURNS = 10
MAX_TURN_CONTENT_CHARS = 600  # per-turn content cap when we have many turns


def _is_turn_record(r: dict[str, Any]) -> bool:
    """True if record is a debate turn (has agent, point_id, content)."""
    return "agent" in r and "point_id" in r and "content" in r


def _agreed_per_point(records: list[dict[str, Any]]) -> dict[int, str]:
    """Map point_id -> agreed statement (from last agreeing turn for that point)."""
    out: dict[int, str] = {}
    for r in reversed(records):
        if not _is_turn_record(r):
            continue
        pid = r.get("point_id")
        if pid is None or pid in out:
            continue
        if r.get("stance") == "agree" and r.get("agreed_statement"):
            out[pid] = (r.get("agreed_statement") or "")[:500]
    return dict(sorted(out.items()))


def compress_scratchpad_for_context(
    records: list[dict[str, Any]],
    max_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    recent_turns: int = DEFAULT_RECENT_TURNS,
) -> str:
    """
    Compress scratchpad for LLM context: problem + agreed outcomes + sliding window of recent turns.
    Preserves semantic importance (agreements) and recent dialogue; avoids naive truncation
    and "lost in the middle" by putting key info first and full recent turns last.
    """
    if not records:
        return ""

    # 1) Problem (from first meta record)
    problem = ""
    for r in records:
        if r.get("type") == "meta" and "problem" in r:
            problem = (r.get("problem") or "")[:800]
            break

    # 2) Agreed outcomes per point (high signal, small size)
    agreed = _agreed_per_point(records)
    agreed_lines = [f"- Point {pid}: {text}" for pid, text in agreed.items()] if agreed else []
    agreed_block = "\n".join(agreed_lines) if agreed_lines else "(none yet)"

    # 3) Recent turns (full records, last N)
    turn_records = [r for r in records if _is_turn_record(r)]
    recent = turn_records[-recent_turns:] if len(turn_records) > recent_turns else turn_records

    # Build sections; put critical info first (problem, agreed), then recent turns
    intro = f"## Problem\n{problem or '(not set)'}\n\n## Agreed so far\n{agreed_block}"
    intro_len = len(intro)

    # Cap per-turn content so we stay under max_chars
    budget_for_turns = max(2000, max_chars - intro_len - 500)
    per_turn_budget = MAX_TURN_CONTENT_CHARS if len(recent) > 6 else (budget_for_turns // max(1, len(recent)))

    recent_parts: list[str] = []
    for r in recent:
        agent = r.get("agent", "")
        role = r.get("role", "")
        point_id = r.get("point_id", "")
        content = (r.get("content") or "")
        if len(content) > per_turn_budget:
            content = content[: per_turn_budget - 20].rsplit(" ", 1)[0] + "…"
        recent_parts.append(f"[{agent} {role} point={point_id}]\n{content}")
    recent_block = "\n\n".join(recent_parts) if recent_parts else "(no turns yet)"

    out = f"{intro}\n\n## Recent turns (full)\n{recent_block}"
    if len(out) > max_chars:
        # Shrink recent block only; keep problem + agreed
        recent_block = recent_block[: max(0, max_chars - len(intro) - 80)] + "…"
        out = f"{intro}\n\n## Recent turns (full)\n{recent_block}"
    return out

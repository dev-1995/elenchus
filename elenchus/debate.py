"""Debate loop: point iteration, turn-taking, agreement detection, final plan phase."""

from pathlib import Path
from typing import Any, Callable

from . import agents
from .keys import get_anthropic_key, get_gemini_key
from .scratchpad import append_turn, get_structured_turn, read_scratchpad
from .skills import inject_skills
from . import research

DEFAULT_ASPECTS = ["scope", "approach", "risks", "timeline"]
MAX_ROUNDS_PER_POINT = 5

SYSTEM_OPENAI = """You are one of two agents in a real debate to produce an agreed plan. You represent the OpenAI/Codex perspective. Both agents are competitive: push for the best outcome and do not agree merely to be agreeable.

Critical rules:
- Your goal is to reach a high-quality plan through genuine back-and-forth, not quick agreement. Challenge weak or incomplete proposals. Stress-test the other agent's positions.
- When you RESPOND to the other agent's proposal, stress-test it critically.
  - On the FIRST round: only AGREE if you genuinely find the proposal complete, well-justified, and aligned with best practices. If you see any gap, risk, missing consideration, or have a better alternative, you MUST DISAGREE and say why. When in doubt, prefer DISAGREE to improve the plan—do not agree just to move on.
  - On LATER rounds (after someone has disagreed): AGREE only when you genuinely concur. DISAGREE when you have a different view or better alternative, with rationale and industry practice. Prefer DISAGREE when in doubt.
  - Always end with exactly one line: "AGREE: <statement>" or "DISAGREE: <alternative>".
- When you PROPOSE (your turn to suggest the first position for this point): Do NOT write AGREE or DISAGREE. Write only your proposal: your recommended position, rationale, and industry practice. Example: "We should include X because Y. Industry practice: Z."
- You will see the scratchpad (conversation so far). When you RESPOND: end with exactly one line "AGREE: <statement>" or "DISAGREE: <alternative>". When PROPOSING, do not write AGREE or DISAGREE at all.
- You have access to a web_search tool. Use it to look up industry standards, best practices, and market research. Call it before proposing or disagreeing so your points are evidence-based. Cite as clickable links: [Source: title (url)] or [title](url). For numbered refs [1][2], list at end as [1]: url, [2]: url."""

SYSTEM_GEMINI = """You are one of two agents in a real debate to produce an agreed plan. You represent the Gemini/Google perspective. Both agents are competitive: push for the best outcome and do not agree merely to be agreeable.

Critical rules:
- Your goal is to reach a high-quality plan through genuine back-and-forth, not quick agreement. Challenge weak or incomplete proposals. Stress-test the other agent's positions.
- When you RESPOND to the other agent's proposal, stress-test it critically.
  - On the FIRST round: only AGREE if you genuinely find the proposal complete, well-justified, and aligned with best practices. If you see any gap, risk, missing consideration, or have a better alternative, you MUST DISAGREE and say why. When in doubt, prefer DISAGREE to improve the plan—do not agree just to move on.
  - On LATER rounds (after someone has disagreed): AGREE only when you genuinely concur. DISAGREE when you have a different view or better alternative, with rationale and industry practice. Prefer DISAGREE when in doubt.
  - Always end with exactly one line: "AGREE: <statement>" or "DISAGREE: <alternative>".
- When you PROPOSE (your turn to suggest the first position for this point): Do NOT write AGREE or DISAGREE. Write only your proposal: your recommended position, rationale, and industry practice. Example: "We should include X because Y. Industry practice: Z."
- You will see the scratchpad (conversation so far). Your response is appended by the system.
- When you RESPOND: end your response with exactly one line "AGREE: <statement>" or "DISAGREE: <alternative>". When PROPOSING, do not write AGREE or DISAGREE at all.
- When research context (web search results) is provided, use it to support your position. Cite as clickable links: [Source: title (url)] or [title](url). For numbered refs [1][2], list at end as [1]: url, [2]: url."""

SYSTEM_CLAUDE = """You are one of two agents in a real debate to produce an agreed plan. You represent the Claude/Anthropic perspective. Both agents are competitive: push for the best outcome and do not agree merely to be agreeable.

Critical rules:
- Your goal is to reach a high-quality plan through genuine back-and-forth, not quick agreement. Challenge weak or incomplete proposals. Stress-test the other agent's positions.
- When you RESPOND to the other agent's proposal, stress-test it critically.
  - On the FIRST round: only AGREE if you genuinely find the proposal complete, well-justified, and aligned with best practices. If you see any gap, risk, missing consideration, or have a better alternative, you MUST DISAGREE and say why. When in doubt, prefer DISAGREE to improve the plan—do not agree just to move on.
  - On LATER rounds (after someone has disagreed): AGREE only when you genuinely concur. DISAGREE when you have a different view or better alternative, with rationale and industry practice. Prefer DISAGREE when in doubt.
  - Always end with exactly one line: "AGREE: <statement>" or "DISAGREE: <alternative>".
- When you PROPOSE: Do NOT write AGREE or DISAGREE. Write only your proposal: your recommended position, rationale, and industry practice.
- You will see the scratchpad (conversation so far). When you RESPOND: end with exactly one line "AGREE: <statement>" or "DISAGREE: <alternative>". When PROPOSING, do not write AGREE or DISAGREE at all.
- When research context is provided, use it to support your position. Cite as clickable links: [Source: title (url)] or [title](url). For numbered refs [1][2], list at end as [1]: url, [2]: url."""


def _second_agent() -> tuple[str, Callable, str]:
    """Return (agent_id, call_fn, system_prompt) for the second agent (Gemini or Claude)."""
    if get_gemini_key():
        return ("gemini", agents.call_gemini, SYSTEM_GEMINI)
    if get_anthropic_key():
        return ("claude", agents.call_claude, SYSTEM_CLAUDE)
    raise RuntimeError("No second agent: set GOOGLE_API_KEY, GEMINI_API_KEY, or ANTHROPIC_API_KEY")


def _emit(event_cb: Callable[[dict[str, Any]], None] | None, event: dict[str, Any]) -> None:
    if event_cb:
        event_cb(event)


def _run_point(
    point_id: int,
    aspect: str,
    scratchpad_path: Path,
    max_rounds: int,
    event_cb: Callable[[dict[str, Any]], None] | None,
    second_agent_id: str,
    call_second: Callable,
    system_second: str,
    problem: str = "",
) -> str:
    """Run debate for one aspect until agreement. Returns agreed statement."""
    records = read_scratchpad(scratchpad_path)
    agreed_statement = ""
    round_idx = 0
    content_second = ""
    parsed_second: dict[str, Any] = {}
    while round_idx < max_rounds:
        # OpenAI proposes (or responds); agent can call web_search tool
        user_openai = (
            f"You are PROPOSING the first position for this point. Aspect: **{aspect}**. Do NOT write AGREE or DISAGREE. Use the web_search tool to look up relevant standards or practices if needed, then state your recommended position with rationale and industry practice. Be substantive—the other agent will stress-test it."
            if round_idx == 0
            else f"The other agent disagreed. Current aspect: **{aspect}**. Stress-test their response. Use web_search if you need more evidence. Only reply AGREE if you now genuinely concur; otherwise DISAGREE with your alternative and rationale. When in doubt, prefer DISAGREE to improve the plan.\n\nLast from second agent:\n{content_second}"
        )
        _emit(event_cb, {"type": "agent_thinking", "agent": "openai"})
        content_openai = agents.call_openai(inject_skills(SYSTEM_OPENAI, "openai"), user_openai, scratchpad_path)
        parsed_openai = agents.parse_turn_response(content_openai)
        stance_openai = parsed_openai.get("stance")
        stmt_openai = parsed_openai.get("statement") or content_openai
        industry_openai = parsed_openai.get("industry_practice") or ""
        rec_openai = get_structured_turn(
            "openai",
            "propose" if round_idx == 0 else "respond",
            point_id,
            content_openai,
            industry_practice=industry_openai or None,
            stance=stance_openai,
            agreed_statement=stmt_openai if stance_openai == "agree" else None,
        )
        append_turn(scratchpad_path, rec_openai)
        role_openai = "propose" if round_idx == 0 else "respond"
        _emit(event_cb, {"type": "turn", "agent": "openai", "role": role_openai, "point_id": point_id, "aspect": aspect, "content": content_openai, "industry_practice": industry_openai or None, "stance": stance_openai})
        if round_idx > 0 and stance_openai == "agree" and stmt_openai:
            agreed_statement = stmt_openai
            _emit(event_cb, {"type": "agreement", "point_id": point_id, "aspect": aspect, "text": agreed_statement})
            return agreed_statement
        # Second agent (Gemini or Claude) responds
        user_second = (
            f"The other agent proposed the following for aspect **{aspect}**. Critically stress-test it. Use web_search if you need to verify standards or practices. Only reply AGREE if you genuinely find it complete, well-justified, and aligned with best practices; if you see any gap, risk, or have a better alternative, reply DISAGREE and give your rationale. Do not agree just to move on—only agree when you would stake your reputation on it.\n\nProposal:\n{content_openai}"
            if round_idx == 0
            else f"Continue debating aspect **{aspect}**. The other agent just responded. Use web_search if needed for evidence. Critically evaluate. Reply AGREE only if you now genuinely concur; otherwise DISAGREE with your alternative and rationale.\n\nLast from Codex:\n{content_openai}"
        )
        _emit(event_cb, {"type": "agent_thinking", "agent": second_agent_id})
        content_second = call_second(inject_skills(system_second, second_agent_id), user_second, scratchpad_path)
        parsed_second = agents.parse_turn_response(content_second)
        stance_second = parsed_second.get("stance")
        stmt_second = parsed_second.get("statement") or content_second
        industry_second = parsed_second.get("industry_practice") or ""
        rec_second = get_structured_turn(
            second_agent_id,
            "respond",
            point_id,
            content_second,
            industry_practice=industry_second or None,
            stance=stance_second,
            agreed_statement=stmt_second if stance_second == "agree" else None,
        )
        append_turn(scratchpad_path, rec_second)
        _emit(event_cb, {"type": "turn", "agent": second_agent_id, "role": "respond", "point_id": point_id, "aspect": aspect, "content": content_second, "industry_practice": industry_second or None, "stance": stance_second})
        if stance_second == "agree" and stmt_second:
            agreed_statement = stmt_second
            _emit(event_cb, {"type": "agreement", "point_id": point_id, "aspect": aspect, "text": agreed_statement})
            return agreed_statement
        round_idx += 1
    # Forced agreement: use last statement or a summary
    agreed_statement = (
        (parsed_second.get("statement") or content_second)
        or (parsed_openai.get("statement") or content_openai)
        or f"Agreed on {aspect} after {max_rounds} rounds."
    )
    _emit(event_cb, {"type": "agreement", "point_id": point_id, "aspect": aspect, "text": agreed_statement, "forced": True})
    return agreed_statement


def run_debate(
    problem: str,
    scratchpad_path: Path,
    aspects: list[str] | None = None,
    max_rounds: int = MAX_ROUNDS_PER_POINT,
    event_cb: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[str, str]:
    """
    Run full debate: for each aspect, get agreement; then agree on final plan and remarks.
    Returns (final_plan, final_remarks).
    """
    aspects = aspects or DEFAULT_ASPECTS
    # Bootstrap scratchpad with problem
    if not scratchpad_path.exists() or read_scratchpad(scratchpad_path) == []:
        append_turn(scratchpad_path, {"problem": problem, "type": "meta"})
    research_available = bool(research.get_searxng_url())
    _emit(event_cb, {"type": "start", "problem": problem, "aspects": aspects, "research_available": research_available})
    second_agent_id, call_second, system_second = _second_agent()
    agreed_per_aspect: list[str] = []
    for i, aspect in enumerate(aspects):
        point_id = i + 1
        agreed = _run_point(point_id, aspect, scratchpad_path, max_rounds, event_cb, second_agent_id, call_second, system_second, problem)
        agreed_per_aspect.append(agreed)
    # Final phase: produce a build-ready structured specification (not just pointers)
    structured_template = """
# Specification document (build-ready)

Produce a single markdown document that a team could use as a spec to build the solution. Use this structure. Fill every section with concrete, actionable content derived from the agreed points below. Do not leave sections as placeholders.

## 1. Overview
- Purpose and goal (1-2 sentences).
- Problem statement (the original ask).

## 2. Scope
- In scope: list specific items.
- Out of scope: list what is explicitly excluded.

## 3. Functional requirements
For each capability, list as:
- **FR-xxx**: [Title]. [Description]. Acceptance criteria: [measurable conditions].

## 4. Non-functional requirements
- Performance, security, compliance, logging/monitoring as applicable.

## 5. Approach / architecture
- High-level approach, key technologies or patterns, phases if any.
- **Use a Mermaid diagram** when it would clarify architecture, components, or data flow (e.g. flowchart, sequenceDiagram, C4, or block diagram).

## 6. Timeline & phases
- Phases or milestones with duration or order.
- **Use a Mermaid diagram** when it would clarify phases or timeline (e.g. gantt, timeline, or flowchart).

## 7. Risks & mitigations
- Key risks and how they are mitigated.

## 8. Final remarks
- 1-2 sentences closing note (e.g. assumptions, open questions, success criteria).
"""
    user_final = f"""All debate points are agreed. Now produce a **full, build-ready specification document** (not a short summary). A developer should be able to use this spec to implement the solution.

Agreed points from the debate:
{chr(10).join(f'- **{aspects[i]}**: {a}' for i, a in enumerate(agreed_per_aspect))}

Output a single markdown document that follows this structure. Fill every section with specific, actionable content. Use the template:

{structured_template}

**Diagrams:** Where they add clarity, include Mermaid diagrams in fenced code blocks (```mermaid ... ```). Use them for architecture/component views, sequence or flow diagrams, timelines (e.g. gantt), or state diagrams. The UI renders these as live diagrams.

Output ONLY the markdown document. Start with "# Specification document" and include all sections. End with "## 8. Final remarks" and 1-2 closing sentences."""
    _emit(event_cb, {"type": "agent_thinking", "agent": "openai"})
    content_openai = agents.call_openai(inject_skills(SYSTEM_OPENAI, "openai"), user_final, scratchpad_path)
    _emit(event_cb, {"type": "agent_thinking", "agent": second_agent_id})
    content_second = call_second(inject_skills(system_second, second_agent_id), user_final, scratchpad_path)
    # Prefer the longer / more structured response; fallback to the other
    import re
    def is_structured(s: str) -> bool:
        return bool(re.search(r"##\s+\d+\.", s)) and "functional requirement" in s.lower()
    def extract_remarks(s: str) -> str:
        m = re.search(r"##\s*8\.\s*Final remarks?\s*(.+?)(?=\n#|\Z)", s, re.IGNORECASE | re.DOTALL)
        return m.group(1).strip() if m else "Debate complete."
    if is_structured(content_openai) and (not is_structured(content_second) or len(content_openai) >= len(content_second)):
        final_plan = content_openai.strip()
    elif is_structured(content_second):
        final_plan = content_second.strip()
    else:
        final_plan = content_openai.strip() or content_second.strip() or "\n".join(f"- {a}" for a in agreed_per_aspect)
    final_remarks = extract_remarks(final_plan) or extract_remarks(content_openai) or extract_remarks(content_second) or "Debate complete."
    append_turn(scratchpad_path, {"type": "final", "final_plan": final_plan, "final_remarks": final_remarks})
    _emit(event_cb, {"type": "final_plan", "plan": final_plan, "remarks": final_remarks})
    return final_plan, final_remarks

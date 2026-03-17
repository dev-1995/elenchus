"""Optional user skills from ~/.elenchus/skills/ — content is appended to agent system prompts."""

from pathlib import Path

SKILLS_DIR = Path.home() / ".elenchus" / "skills"
SKILL_FILE = "SKILL.md"


def _read_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def load_skill_content(provider: str) -> str:
    """
    Load skill content for a provider. Reads:
    - SKILLS_DIR/SKILL.md (shared, for all agents)
    - SKILLS_DIR/{provider}/SKILL.md (provider-specific, e.g. openai, gemini, claude)
    Returns concatenated content (shared then provider), or empty string if nothing found.
    """
    parts: list[str] = []
    shared = SKILLS_DIR / SKILL_FILE
    if shared.exists():
        content = _read_file(shared)
        if content:
            parts.append(content)
    provider_dir = SKILLS_DIR / provider
    provider_skill = provider_dir / SKILL_FILE
    if provider_skill.exists():
        content = _read_file(provider_skill)
        if content:
            parts.append(content)
    if not parts:
        return ""
    return "\n\n--- User skill (from ~/.elenchus/skills/) ---\n\n" + "\n\n".join(parts)


def inject_skills(system_prompt: str, provider: str) -> str:
    """Append skill content for the given provider to the system prompt, if any."""
    extra = load_skill_content(provider)
    if not extra:
        return system_prompt
    return system_prompt + "\n\n" + extra

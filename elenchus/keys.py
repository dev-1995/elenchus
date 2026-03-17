"""API key loading and validation for OpenAI and Gemini."""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class KeyStatus:
    """Result of checking one provider's key."""

    provider: str
    present: bool
    valid: bool
    message: str


def get_openai_key() -> Optional[str]:
    """Return OPENAI_API_KEY from environment."""
    return os.environ.get("OPENAI_API_KEY") or None


def get_gemini_key() -> Optional[str]:
    """Return GOOGLE_API_KEY or GEMINI_API_KEY from environment."""
    return os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or None


def get_anthropic_key() -> Optional[str]:
    """Return ANTHROPIC_API_KEY from environment."""
    return os.environ.get("ANTHROPIC_API_KEY") or None


def check_openai_key(validate_api: bool = False) -> KeyStatus:
    """Check if OpenAI key is set and optionally validate with a minimal API call."""
    key = get_openai_key()
    if not key or not key.strip():
        return KeyStatus(
            provider="OpenAI",
            present=False,
            valid=False,
            message="OPENAI_API_KEY is not set. Export it: export OPENAI_API_KEY=sk-...",
        )
    if not validate_api:
        return KeyStatus(
            provider="OpenAI",
            present=True,
            valid=True,
            message="OPENAI_API_KEY is set.",
        )
    try:
        import openai

        client = openai.OpenAI(api_key=key)
        client.models.list()
        return KeyStatus(
            provider="OpenAI",
            present=True,
            valid=True,
            message="OPENAI_API_KEY is set and valid.",
        )
    except Exception as e:
        return KeyStatus(
            provider="OpenAI",
            present=True,
            valid=False,
            message=f"OPENAI_API_KEY is set but validation failed: {e}",
        )


def check_gemini_key(validate_api: bool = False) -> KeyStatus:
    """Check if Gemini key is set and optionally validate with a minimal API call."""
    key = get_gemini_key()
    if not key or not key.strip():
        return KeyStatus(
            provider="Gemini",
            present=False,
            valid=False,
            message="GOOGLE_API_KEY and GEMINI_API_KEY are not set. Export one: export GOOGLE_API_KEY=...",
        )
    if not validate_api:
        return KeyStatus(
            provider="Gemini",
            present=True,
            valid=True,
            message="Gemini API key is set.",
        )
    try:
        import google.generativeai as genai

        genai.configure(api_key=key)
        list(genai.list_models())
        return KeyStatus(
            provider="Gemini",
            present=True,
            valid=True,
            message="Gemini API key is set and valid.",
        )
    except Exception as e:
        return KeyStatus(
            provider="Gemini",
            present=True,
            valid=False,
            message=f"Gemini API key is set but validation failed: {e}",
        )


def check_anthropic_key(validate_api: bool = False) -> KeyStatus:
    """Check if Anthropic (Claude) key is set and optionally validate with a minimal API call."""
    key = get_anthropic_key()
    if not key or not key.strip():
        return KeyStatus(
            provider="Anthropic (Claude)",
            present=False,
            valid=False,
            message="ANTHROPIC_API_KEY is not set. Export it: export ANTHROPIC_API_KEY=sk-ant-...",
        )
    if not validate_api:
        return KeyStatus(
            provider="Anthropic (Claude)",
            present=True,
            valid=True,
            message="ANTHROPIC_API_KEY is set.",
        )
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}],
        )
        return KeyStatus(
            provider="Anthropic (Claude)",
            present=True,
            valid=True,
            message="ANTHROPIC_API_KEY is set and valid.",
        )
    except Exception as e:
        return KeyStatus(
            provider="Anthropic (Claude)",
            present=True,
            valid=False,
            message=f"ANTHROPIC_API_KEY is set but validation failed: {e}",
        )


def check_all_keys(validate_api: bool = False) -> list[KeyStatus]:
    """Check OpenAI, Gemini, and Anthropic keys. Returns list of KeyStatus."""
    return [
        check_openai_key(validate_api=validate_api),
        check_gemini_key(validate_api=validate_api),
        check_anthropic_key(validate_api=validate_api),
    ]


def require_keys_for_debate() -> None:
    """
    Ensure OpenAI and at least one of (Gemini or Claude) keys are present.
    Raises SystemExit with a clear message if keys are missing.
    """
    openai_ok = get_openai_key() and get_openai_key().strip()
    gemini_ok = get_gemini_key() and get_gemini_key().strip()
    anthropic_ok = get_anthropic_key() and get_anthropic_key().strip()
    if not openai_ok:
        print("  OpenAI: OPENAI_API_KEY is not set. Export it to run a debate.", file=__import__("sys").stderr)
    if not gemini_ok and not anthropic_ok:
        print("  Set GOOGLE_API_KEY or GEMINI_API_KEY or ANTHROPIC_API_KEY for the second agent.", file=__import__("sys").stderr)
    if not openai_ok or (not gemini_ok and not anthropic_ok):
        raise SystemExit(
            "Set OPENAI_API_KEY and at least one of (GOOGLE_API_KEY, GEMINI_API_KEY, ANTHROPIC_API_KEY) to run a debate."
        )

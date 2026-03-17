"""Install provider CLIs (Codex, Gemini) based on which API keys are set in env."""

import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Literal

from .keys import get_anthropic_key, get_gemini_key, get_openai_key

Provider = Literal["openai", "gemini", "claude"]

CLI_CONFIG: dict[Provider, tuple[str, str, str]] = {
    "openai": ("codex", "npm install -g @openai/codex", "OPENAI_API_KEY"),
    "gemini": ("gemini", "npm install -g @google/gemini-cli", "GOOGLE_API_KEY or GEMINI_API_KEY"),
    "claude": ("claude", "", "ANTHROPIC_API_KEY (API only; no CLI install)"),
}


def clis_for_env_keys() -> list[Provider]:
    """Return list of providers whose API keys are set."""
    out: list[Provider] = []
    if get_openai_key():
        out.append("openai")
    if get_gemini_key():
        out.append("gemini")
    if get_anthropic_key():
        out.append("claude")
    return out


def is_cli_installed(provider: Provider) -> bool:
    """Return True if the provider's CLI binary is on PATH."""
    binary = CLI_CONFIG[provider][0]
    return shutil.which(binary) is not None


def _node_available() -> bool:
    return shutil.which("npm") is not None and shutil.which("node") is not None


@dataclass
class InstallResult:
    provider: Provider
    already_installed: bool
    success: bool
    message: str
    dry_run: bool


def install_cli(provider: Provider, dry_run: bool = False, yes: bool = True) -> InstallResult:
    """
    Install the CLI for the given provider (openai -> codex, gemini -> gemini-cli).
    Claude is API-only; no CLI to install. Uses npm install -g. If dry_run, only report what would be done.
    """
    binary, cmd, key_hint = CLI_CONFIG[provider]
    if provider == "claude":
        return InstallResult(
            provider=provider,
            already_installed=True,
            success=True,
            message="Anthropic (Claude) uses API only; no CLI to install.",
            dry_run=dry_run,
        )
    if is_cli_installed(provider):
        return InstallResult(
            provider=provider,
            already_installed=True,
            success=True,
            message=f"{binary} is already on PATH.",
            dry_run=dry_run,
        )
    if not _node_available():
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=False,
            message="Node.js and npm are required to install CLIs. Install Node from https://nodejs.org/ or use: brew install node",
            dry_run=dry_run,
        )
    if dry_run:
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=True,
            message=f"Would run: {cmd}",
            dry_run=True,
        )
    try:
        subprocess.run(
            cmd.split(),
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=True,
            message=f"Installed {binary} successfully.",
            dry_run=False,
        )
    except subprocess.CalledProcessError as e:
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=False,
            message=f"Install failed: {e.stderr or str(e)}",
            dry_run=False,
        )
    except FileNotFoundError:
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=False,
            message="npm not found. Install Node.js from https://nodejs.org/",
            dry_run=False,
        )
    except subprocess.TimeoutExpired:
        return InstallResult(
            provider=provider,
            already_installed=False,
            success=False,
            message="Install timed out after 120s.",
            dry_run=False,
        )


def run_install_clis(dry_run: bool = False, yes: bool = True) -> list[InstallResult]:
    """For each provider with a key set, ensure CLI is installed. Returns list of results."""
    providers = clis_for_env_keys()
    if not providers:
        print("No API keys set. Set OPENAI_API_KEY and/or GOOGLE_API_KEY (or GEMINI_API_KEY).", file=sys.stderr)
        return []
    results: list[InstallResult] = []
    for p in providers:
        results.append(install_cli(p, dry_run=dry_run, yes=yes))
    return results

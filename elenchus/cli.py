"""CLI entrypoint: run, check-keys, install-clis."""

import argparse
import sys
import webbrowser
from pathlib import Path
from threading import Thread

from . import server
from .debate import run_debate
from .installer import run_install_clis
from .keys import check_all_keys, require_keys_for_debate

# UI dir: prefer built React app (ui/dist) when present, else static ui
_repo_root = Path(__file__).resolve().parent.parent
UI_DIR = _repo_root / "ui" / "dist" if (_repo_root / "ui" / "dist" / "index.html").exists() else _repo_root / "ui"


def cmd_check_keys(args: argparse.Namespace) -> int:
    statuses = check_all_keys(validate_api=args.validate)
    ok = all(s.present and s.valid for s in statuses)
    for s in statuses:
        print(f"  {s.provider}: {s.message}")
    return 0 if ok else 1


def cmd_install_clis(args: argparse.Namespace) -> int:
    results = run_install_clis(dry_run=args.dry_run, yes=args.yes)
    if not results:
        return 1
    exit_code = 0
    for r in results:
        if r.already_installed:
            print(f"  {r.provider}: {r.message}")
        elif r.success:
            print(f"  {r.provider}: {r.message}")
        else:
            print(f"  {r.provider}: {r.message}", file=sys.stderr)
            exit_code = 1
    return exit_code


def cmd_run(args: argparse.Namespace) -> int:
    require_keys_for_debate()
    problem = args.problem
    if not problem or not problem.strip():
        print("Provide a problem statement: elenchus run \"Your problem here\"", file=sys.stderr)
        return 1
    scratchpad_path = Path(args.scratchpad)
    out_file = Path(args.out) if args.out else None
    port = int(__import__("os").environ.get("ELENCHUS_UI_PORT", str(args.port)))
    run_ui = not args.no_ui

    if run_ui:
        def run_flask():
            server.run_server(UI_DIR, port=port, debug=False)

        t = Thread(target=run_flask, daemon=True)
        t.start()
        import time
        time.sleep(1.5)
        url = f"http://127.0.0.1:{port}/"
        webbrowser.open(url)
        print(f"Live UI: {url}")
        time.sleep(2)

    event_cb = server.push_event if run_ui else None
    get_session_payload = None
    if run_ui:
        from .session_collector import make_collector
        event_cb, get_session_payload = make_collector(event_cb)
    if getattr(args, "tts", False):
        try:
            from .tts_voice import make_speak_callback
            event_cb = make_speak_callback(event_cb, speak_turns=True, speak_agreements=True)
        except ImportError as e:
            print("TTS requested but tts_voice failed to load. Install: pip install kittentts sounddevice", file=sys.stderr)
            print(f"  {e}", file=sys.stderr)
    try:
        final_plan, final_remarks = run_debate(
            problem.strip(),
            scratchpad_path,
            max_rounds=args.max_rounds,
            event_cb=event_cb,
        )
    except Exception as e:
        print(f"Debate failed: {e}", file=sys.stderr)
        return 1

    if run_ui and get_session_payload:
        try:
            import requests
            payload = get_session_payload()
            r = requests.post(f"http://127.0.0.1:{port}/api/sessions", json=payload, timeout=5)
            if r.status_code in (200, 201):
                print("Session saved to past chats.")
            else:
                print(f"Could not save session: {r.status_code}", file=sys.stderr)
        except Exception as e:
            print(f"Could not save session: {e}", file=sys.stderr)

    print("\n--- Final plan ---\n")
    print(final_plan)
    print("\n--- Final remarks ---\n")
    print(final_remarks)
    if out_file:
        out_file.write_text(f"# Final plan\n\n{final_plan}\n\n# Final remarks\n\n{final_remarks}\n", encoding="utf-8")
        print(f"\nWritten to {out_file}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="elenchus", description="Multi-agent debate CLI with live UI.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # check-keys
    p_check = subparsers.add_parser("check-keys", help="Validate OpenAI and Gemini API keys")
    p_check.add_argument("--validate", action="store_true", help="Call APIs to validate keys")
    p_check.set_defaults(func=cmd_check_keys)

    # install-clis
    p_install = subparsers.add_parser("install-clis", help="Install provider CLIs based on env keys")
    p_install.add_argument("--yes", "-y", action="store_true", help="Skip prompts")
    p_install.add_argument("--dry-run", action="store_true", help="Only print what would be installed")
    p_install.set_defaults(func=cmd_install_clis)

    # run
    p_run = subparsers.add_parser("run", help="Run debate on a problem statement")
    p_run.add_argument("problem", nargs="?", default="", help="Problem statement")
    p_run.add_argument("--no-ui", action="store_true", help="Do not start UI server or open browser")
    p_run.add_argument("--out", "-o", help="Write final plan and remarks to file")
    p_run.add_argument("--scratchpad", default="scratchpad.jsonl", help="Path to scratchpad file (default: scratchpad.jsonl)")
    p_run.add_argument("--max-rounds", type=int, default=5, help="Max rounds per point (default: 5)")
    p_run.add_argument("--port", "-p", type=int, default=8586, help="UI port (default: 8586)")
    p_run.add_argument("--tts", action="store_true", help="Speak each turn and agreement aloud (KittenTTS; install kittentts, sounddevice)")
    p_run.set_defaults(func=cmd_run)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

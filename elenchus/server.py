"""Minimal Flask app: serve UI, SSE endpoint, API for past sessions and live debate run."""

import json
import os
import queue
import tempfile
import threading
from pathlib import Path

from flask import Flask, Response, request, send_from_directory

from . import storage

# Broadcast: each SSE client gets its own queue
_client_queues: list[queue.Queue[dict]] = []
_client_lock = threading.Lock()
_debate_running = False
_debate_lock = threading.Lock()
_ui_dir: Path | None = None


def set_ui_dir(path: Path) -> None:
    global _ui_dir
    _ui_dir = path


def push_event(event: dict) -> None:
    """Broadcast event to all connected SSE clients."""
    with _client_lock:
        for q in _client_queues:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass


def sse_stream():
    """Generator yielding SSE-formatted events (one queue per client)."""
    client_queue: queue.Queue[dict] = queue.Queue()
    with _client_lock:
        _client_queues.append(client_queue)
    try:
        yield f"data: {json.dumps({'type': 'connected'})}\n\n"
        while True:
            try:
                event = client_queue.get(timeout=30)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") == "final_plan":
                    break
            except queue.Empty:
                yield f"data: {json.dumps({'type': 'ping'})}\n\n"
    finally:
        with _client_lock:
            if client_queue in _client_queues:
                _client_queues.remove(client_queue)


def create_app(ui_dir: Path) -> Flask:
    global _ui_dir
    _ui_dir = Path(ui_dir).resolve()
    app = Flask(__name__)
    # Ensure sessions table exists so past chat history can be stored
    try:
        storage.init_db()
    except Exception:
        pass
    serve_ui = _ui_dir.exists() and _ui_dir.is_dir() and (_ui_dir / "index.html").exists()

    if serve_ui:
        @app.route("/")
        def index():
            return send_from_directory(str(_ui_dir), "index.html")

    @app.route("/events")
    def events():
        return Response(
            sse_stream(),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.route("/api/sessions", methods=["GET"])
    def api_list_sessions():
        limit = request.args.get("limit", type=int) or 50
        sessions = storage.list_sessions(limit=limit)
        return Response(json.dumps(sessions), mimetype="application/json")

    @app.route("/api/sessions/<int:session_id>", methods=["GET"])
    def api_get_session(session_id: int):
        s = storage.get_session(session_id)
        if s is None:
            return Response(json.dumps({"error": "Not found"}), status=404, mimetype="application/json")
        return Response(json.dumps(s), mimetype="application/json")

    @app.route("/api/sessions", methods=["POST"])
    def api_create_session():
        try:
            body = request.get_json(force=True, silent=True) or {}
            problem = body.get("problem") or ""
            aspects = body.get("aspects")
            if isinstance(aspects, str):
                aspects = json.loads(aspects) if aspects else []
            plan = body.get("plan") or ""
            remarks = body.get("remarks") or ""
            points = body.get("points")
            if not isinstance(points, list):
                points = []
            sid = storage.insert_session(problem, aspects, plan, remarks, points)
            return Response(json.dumps({"id": sid}), status=201, mimetype="application/json")
        except Exception as e:
            return Response(json.dumps({"error": str(e)}), status=400, mimetype="application/json")

    @app.route("/api/debate/run", methods=["POST"])
    def api_debate_run():
        """Start a debate from the UI. Body: { problem, max_rounds?, aspects? }. Returns 202 or 409 if already running."""
        global _debate_running
        with _debate_lock:
            if _debate_running:
                return Response(
                    json.dumps({"error": "A debate is already running"}),
                    status=409,
                    mimetype="application/json",
                )
            _debate_running = True

        try:
            body = request.get_json(force=True, silent=True) or {}
            problem = (body.get("problem") or "").strip()
            if not problem:
                return Response(
                    json.dumps({"error": "problem is required"}),
                    status=400,
                    mimetype="application/json",
                )
            max_rounds = body.get("max_rounds")
            if max_rounds is not None:
                max_rounds = int(max_rounds)
            aspects = body.get("aspects")
            if aspects is not None and not isinstance(aspects, list):
                aspects = [aspects] if aspects else None
        except (TypeError, ValueError) as e:
            with _debate_lock:
                _debate_running = False
            return Response(json.dumps({"error": str(e)}), status=400, mimetype="application/json")

        def run_in_thread():
            global _debate_running
            import logging
            log = logging.getLogger(__name__)
            from .debate import run_debate
            from .session_collector import make_collector
            fd, path = tempfile.mkstemp(suffix=".jsonl")
            os.close(fd)
            payload = None
            sid = None
            try:
                scratchpad_path = Path(path)
                # Forward all events except final_plan; we emit final_plan after saving so it includes session_id
                def event_cb_with_session(event):
                    if event.get("type") == "final_plan":
                        return
                    push_event(event)
                event_cb, get_payload = make_collector(event_cb_with_session)
                run_debate(problem, scratchpad_path, aspects=aspects, max_rounds=max_rounds or 5, event_cb=event_cb)
                payload = get_payload()
                sid = storage.insert_session(
                    payload.get("problem", ""),
                    payload.get("aspects"),
                    payload.get("plan", ""),
                    payload.get("remarks", ""),
                    payload.get("points", []),
                )
                if sid:
                    log.info("Session saved: id=%s", sid)
            except Exception as e:
                log.exception("Debate or session save failed: %s", e)
            finally:
                # Always emit final_plan so the UI shows the plan even when save failed
                if payload is not None:
                    push_event({
                        "type": "final_plan",
                        "plan": payload.get("plan", ""),
                        "remarks": payload.get("remarks", ""),
                        "session_id": sid,
                    })
                try:
                    Path(path).unlink(missing_ok=True)
                except Exception:
                    pass
                with _debate_lock:
                    _debate_running = False

        t = threading.Thread(target=run_in_thread, daemon=True)
        t.start()
        return Response(json.dumps({"status": "started"}), status=202, mimetype="application/json")

    @app.route("/api/debate/status", methods=["GET"])
    def api_debate_status():
        """Return whether a debate is currently running."""
        with _debate_lock:
            running = _debate_running
        return Response(json.dumps({"running": running}), mimetype="application/json")

    @app.route("/api/config", methods=["GET"])
    def api_config():
        """Return public config (e.g. whether web search is available)."""
        from .research import get_searxng_url
        return Response(
            json.dumps({"searxng_configured": bool(get_searxng_url())}),
            mimetype="application/json",
        )

    if serve_ui:
        @app.route("/<path:path>")
        def static_files(path: str):
            """Serve static assets from UI dir (e.g. JS, CSS, favicon)."""
            return send_from_directory(str(_ui_dir), path)
    else:
        @app.route("/")
        def index_dev():
            return Response(
                "Elenchus backend (dev). Use the frontend at http://localhost:5173",
                mimetype="text/plain",
            )

    return app


def run_server(ui_dir: Path, port: int = 8586, debug: bool = False) -> None:
    """Run Flask dev server. Blocks."""
    app = create_app(ui_dir)
    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)

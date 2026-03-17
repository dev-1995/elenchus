"""Lightweight SQLite storage for past debate sessions (container volume-friendly)."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Default: ./data/elenchus.db; in container set ELENCHUS_DB_PATH e.g. /data/elenchus.db
_DB_PATH: str | None = None


def get_db_path() -> Path:
    global _DB_PATH
    if _DB_PATH is not None:
        return Path(_DB_PATH)
    path = os.environ.get("ELENCHUS_DB_PATH", "")
    if path:
        p = Path(path)
    else:
        p = Path(__file__).resolve().parent.parent / "data" / "elenchus.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    _DB_PATH = str(p)
    return p


def _conn():
    return sqlite3.connect(str(get_db_path()), check_same_thread=False)


def init_db() -> None:
    """Create sessions table if not exists."""
    with _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                problem TEXT NOT NULL,
                aspects_json TEXT,
                plan TEXT,
                remarks TEXT,
                points_json TEXT,
                created_at TEXT NOT NULL
            )
        """)


def insert_session(problem: str, aspects: list[str] | None, plan: str, remarks: str, points: list[dict[str, Any]]) -> int:
    """Store a completed session. Returns new row id."""
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    aspects_json = json.dumps(aspects or [])
    points_json = json.dumps(points, ensure_ascii=False)
    with _conn() as c:
        c.execute(
            "INSERT INTO sessions (problem, aspects_json, plan, remarks, points_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (problem, aspects_json, plan or "", remarks or "", points_json, now),
        )
        return c.lastrowid or 0


def list_sessions(limit: int = 50) -> list[dict[str, Any]]:
    """Return recent sessions (id, problem, created_at, excerpt of plan)."""
    init_db()
    with _conn() as c:
        c.row_factory = sqlite3.Row
        rows = c.execute(
            "SELECT id, problem, aspects_json, plan, remarks, created_at FROM sessions ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        plan_preview = (r["plan"] or "")[:200].replace("\n", " ") if r["plan"] else ""
        out.append({
            "id": r["id"],
            "problem": r["problem"] or "",
            "aspects": json.loads(r["aspects_json"] or "[]"),
            "plan_preview": plan_preview,
            "created_at": r["created_at"],
        })
    return out


def get_session(session_id: int) -> dict[str, Any] | None:
    """Return full session by id or None."""
    init_db()
    with _conn() as c:
        c.row_factory = sqlite3.Row
        row = c.execute(
            "SELECT id, problem, aspects_json, plan, remarks, points_json, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "problem": row["problem"] or "",
        "aspects": json.loads(row["aspects_json"] or "[]"),
        "plan": row["plan"] or "",
        "remarks": row["remarks"] or "",
        "points": json.loads(row["points_json"] or "[]"),
        "created_at": row["created_at"],
    }

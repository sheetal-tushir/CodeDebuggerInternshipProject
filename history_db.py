"""
history_db.py
==============
Lightweight persistent storage using SQLite — a real file on disk, so debug
history and gamification state survive page refreshes and work across
browser tabs on the same running server instance. This replaces the
previous purely in-memory `st.session_state` history, which vanished on
every page reload.

Honesty check on what this does and doesn't fix: SQLite here is a local
file next to the app. On a host with persistent disk, it survives restarts
too. On an *ephemeral* filesystem (e.g. a fresh container on every deploy,
which is how some free-tier PaaS hosts behave), the file is wiped on the
next deploy — that specific case would need an external managed database
(e.g. a Postgres add-on) instead of a local file. This module fixes the
much more common complaint — history disappearing on every page refresh —
without requiring the user to provision any external service.
"""

import json
import os
import sqlite3
import time
from typing import Dict, List, Optional

DB_PATH = os.environ.get("DEBUGGER_DB_PATH", "debug_history.db")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL,
            preview TEXT,
            language TEXT,
            health_score INTEGER,
            chunked INTEGER,
            code TEXT,
            response_json TEXT
        )
    """)
    conn.execute("CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT)")
    return conn


def save_run(code: str, response: dict, language: str = "python") -> int:
    conn = _connect()
    metrics = response.get("metrics", {})
    preview = code.strip().splitlines()[0][:60] if code.strip() else "(empty)"
    # chunks contain the raw source split up already covered by `code` — no
    # need to duplicate it in the stored JSON blob.
    slim_response = {k: v for k, v in response.items() if k not in ("chunks", "input_code")}
    cur = conn.execute(
        "INSERT INTO runs (created_at, preview, language, health_score, chunked, code, response_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            time.time(), preview, language,
            response.get("health_score", 0),
            1 if metrics.get("chunked") else 0,
            code,
            json.dumps(slim_response, default=str),
        ),
    )
    conn.commit()
    run_id = cur.lastrowid
    conn.close()
    return run_id


def list_recent_runs(limit: int = 20) -> List[Dict]:
    conn = _connect()
    cur = conn.execute(
        "SELECT id, created_at, preview, language, health_score, chunked FROM runs "
        "ORDER BY id DESC LIMIT ?", (limit,)
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "created_at": r[1], "preview": r[2], "language": r[3],
         "health_score": r[4], "chunked": bool(r[5])}
        for r in rows
    ]


def get_run(run_id: int) -> Optional[Dict]:
    conn = _connect()
    cur = conn.execute("SELECT code, response_json FROM runs WHERE id = ?", (run_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    code, response_json = row
    return {"code": code, "response": json.loads(response_json)}


def delete_all_history():
    conn = _connect()
    conn.execute("DELETE FROM runs")
    conn.commit()
    conn.close()


def get_state(key: str, default=None):
    conn = _connect()
    cur = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return default
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError):
        return default


def set_state(key: str, value):
    conn = _connect()
    conn.execute(
        "INSERT INTO app_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps(value)),
    )
    conn.commit()
    conn.close()

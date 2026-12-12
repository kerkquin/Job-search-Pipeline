"""SQLite storage: one row per application or lead, plus a small key/value table.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import json
import os
import sqlite3
from datetime import datetime


def connect(path: str) -> sqlite3.Connection:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5, check_same_thread=False)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS apps(id TEXT PRIMARY KEY, data TEXT NOT NULL, updated TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)")
    conn.commit()
    return conn


def _row(id_: str, data: str) -> dict:
    d = json.loads(data)
    d["id"] = id_
    return d


def list_apps(conn) -> list:
    return [_row(i, d) for i, d in conn.execute("SELECT id, data FROM apps ORDER BY id")]


def get_app(conn, id: str):
    r = conn.execute("SELECT id, data FROM apps WHERE id=?", (id,)).fetchone()
    return _row(*r) if r else None


def put_app(conn, id: str, data: dict) -> None:
    clean = {k: v for k, v in data.items() if k != "id"}
    with conn:
        conn.execute(
            "INSERT INTO apps(id, data, updated) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET data=excluded.data, updated=excluded.updated",
            (id, json.dumps(clean), datetime.now().isoformat(timespec="seconds")),
        )


def insert_app(conn, id: str, data: dict) -> bool:
    """Insert only; returns False (and changes nothing) if the id already exists."""
    clean = {k: v for k, v in data.items() if k != "id"}
    try:
        with conn:
            conn.execute("INSERT INTO apps(id, data, updated) VALUES(?,?,?)",
                         (id, json.dumps(clean), datetime.now().isoformat(timespec="seconds")))
        return True
    except sqlite3.IntegrityError:
        return False


def delete_app(conn, id: str) -> bool:
    with conn:
        return conn.execute("DELETE FROM apps WHERE id=?", (id,)).rowcount > 0


def get_meta(conn, key: str):
    r = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r[0] if r else None


def set_meta(conn, key: str, value: str) -> None:
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES(?,?)", (key, value))

"""SQLite-backed projects, immutable run inputs, decisions, cache and usage ledger."""
from __future__ import annotations
import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def uid(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"

def digest(value) -> str:
    raw = value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()

class Store:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "citationcop.sqlite3"
        self.lock = threading.RLock()
        with self.db() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS objects (id TEXT PRIMARY KEY, kind TEXT NOT NULL, project_id TEXT, created TEXT, data TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS object_kind ON objects(kind, project_id);
            CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS usage (id TEXT PRIMARY KEY, created TEXT, run_id TEXT, status TEXT, reserved REAL, input_tokens INTEGER, output_tokens INTEGER, cost REAL, data TEXT);
            ''')

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def put(self, id: str, kind: str, data: dict, project_id: str = ""):
        with self.lock, self.db() as db:
            db.execute("INSERT INTO objects VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data", (id,kind,project_id,now(),json.dumps(data)))

    def get(self, id: str, kind: str | None = None) -> dict:
        with self.db() as db:
            row = db.execute("SELECT kind,data FROM objects WHERE id=?", (id,)).fetchone()
        if not row or (kind and row["kind"] != kind):
            raise KeyError(id)
        return json.loads(row["data"])

    def list(self, kind: str, project_id: str | None = None) -> list[dict]:
        with self.db() as db:
            if project_id is None:
                rows = db.execute("SELECT data FROM objects WHERE kind=? ORDER BY created DESC", (kind,)).fetchall()
            else:
                rows = db.execute("SELECT data FROM objects WHERE kind=? AND project_id=? ORDER BY created DESC", (kind,project_id)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def delete_project(self, id: str):
        with self.lock, self.db() as db:
            db.execute("DELETE FROM objects WHERE id=? OR project_id=?", (id,id))
            # Cached prompts may contain manuscript text; clear all cache on deletion.
            db.execute("DELETE FROM cache")
            # Preserve numerical usage for cost controls, but remove textual payloads.
            db.execute("UPDATE usage SET data='{}'")

    def cache_get(self, key: str):
        with self.db() as db:
            row = db.execute("SELECT data FROM cache WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def cache_set(self, key: str, data: dict):
        with self.lock, self.db() as db:
            db.execute("INSERT OR REPLACE INTO cache VALUES (?,?)", (key,json.dumps(data)))

    def reserve(self, run_id: str, amount: float, daily_limit: float, call_limit: int, details: dict) -> str:
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            day = now()[:10]
            spent = db.execute("SELECT COALESCE(SUM(CASE WHEN status='reserved' THEN reserved ELSE MAX(cost,reserved) END),0) FROM usage WHERE created LIKE ?", (day+'%',)).fetchone()[0]
            calls = db.execute("SELECT COUNT(*) FROM usage WHERE run_id=?", (run_id,)).fetchone()[0]
            if calls >= call_limit:
                raise RuntimeError("Per-run LLM call limit reached. Remaining claims will be marked not assessed.")
            if spent + amount > daily_limit + 1e-9:
                raise RuntimeError("Daily application LLM budget reached. No additional call was sent.")
            id = uid("call")
            db.execute("INSERT INTO usage VALUES (?,?,?,?,?,?,?,?,?)",(id,now(),run_id,"reserved",amount,0,0,0,json.dumps(details)))
            return id

    def finish_usage(self, id: str, input_tokens: int, output_tokens: int, cost: float, details: dict, status: str = "completed"):
        with self.lock, self.db() as db:
            # Failed requests retain their reservation because a timeout may still be billable.
            db.execute("UPDATE usage SET status=?,input_tokens=?,output_tokens=?,cost=?,reserved=CASE WHEN ?='completed' THEN 0 ELSE reserved END,data=? WHERE id=?",(status,input_tokens,output_tokens,cost,status,json.dumps(details),id))

    def usage(self, run_id: str | None = None):
        with self.db() as db:
            rows = db.execute("SELECT * FROM usage" + (" WHERE run_id=?" if run_id else "") + " ORDER BY created DESC", (run_id,) if run_id else ()).fetchall()
        return [{**dict(r),"data":json.loads(r["data"])} for r in rows]

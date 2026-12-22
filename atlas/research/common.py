"""Local-only research storage. Public summaries and restricted evaluation artifacts stay separate."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

LABEL = "Synthetic data • Portfolio simulation"


def current_utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def emit(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def init_research(conn):
    # execute individually to preserve any open caller transaction
    for sql in (
        """CREATE TABLE IF NOT EXISTS research_runs (
        id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES projects(id), kind TEXT NOT NULL,
        name TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
        parameters TEXT NOT NULL, result TEXT NOT NULL)""",
        """CREATE INDEX IF NOT EXISTS ix_research_runs ON research_runs(project_id,kind,id)""",
        """CREATE TABLE IF NOT EXISTS research_risk (
        attempt_id INTEGER PRIMARY KEY REFERENCES attempts(id), project_id INTEGER NOT NULL REFERENCES projects(id),
        score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100), model TEXT NOT NULL, hard_failure INTEGER NOT NULL,
        independent_sample INTEGER NOT NULL, predicted_at TEXT NOT NULL)""",
        """CREATE INDEX IF NOT EXISTS ix_research_risk ON research_risk(project_id,score DESC,attempt_id)""",
        """CREATE TABLE IF NOT EXISTS research_bands (
        project_id INTEGER PRIMARY KEY REFERENCES projects(id), boundaries TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS research_requests (
        user_id INTEGER NOT NULL REFERENCES users(id),project_id INTEGER NOT NULL REFERENCES projects(id),request_key TEXT NOT NULL,
        signature TEXT NOT NULL,response TEXT NOT NULL,PRIMARY KEY(user_id,request_key))""",
        """CREATE TABLE IF NOT EXISTS research_trace_authors (
        run_id INTEGER PRIMARY KEY REFERENCES research_runs(id), user_id INTEGER NOT NULL REFERENCES users(id))""",
        """CREATE TABLE IF NOT EXISTS research_ratings (
        id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES research_runs(id), user_id INTEGER NOT NULL REFERENCES users(id),
        passed INTEGER NOT NULL CHECK(passed IN (0,1)), rationale TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(run_id,user_id))""",
        """CREATE TABLE IF NOT EXISTS research_dispositions (
        id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES research_risk(attempt_id),
        user_id INTEGER NOT NULL REFERENCES users(id), decision TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL)""",
    ):
        conn.execute(sql)


def save(conn, project_id, kind, name, params, result, rationale=""):
    init_research(conn)
    cur = conn.execute("""INSERT INTO research_runs(project_id,kind,name,rationale,created_at,parameters,result)
        VALUES (?,?,?,?,?,?,?)""", (project_id, kind, name, rationale, current_utc(),
        json.dumps(params,allow_nan=False), json.dumps(result,allow_nan=False)))
    return cur.lastrowid


def table_exists(conn, name):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())

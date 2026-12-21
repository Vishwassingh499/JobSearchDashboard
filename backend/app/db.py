import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .options import DEFAULT_SETTINGS, LEVELS, ROLES

DB_PATH = Path(os.getenv("JOBDASH_DB", Path(__file__).resolve().parent.parent / "data" / "jobs.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS resume (
    id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT, text TEXT NOT NULL,
    analysis TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, external_id TEXT,
    company TEXT, title TEXT, location TEXT, url TEXT, description TEXT,
    posted_at TEXT, match_score INTEGER DEFAULT 0, matched TEXT DEFAULT '[]',
    missing TEXT DEFAULT '[]', dismissed INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source, external_id)
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL REFERENCES jobs(id),
    status TEXT NOT NULL DEFAULT 'draft', tailored_resume TEXT, suggestions TEXT DEFAULT '{}',
    cover_note TEXT, notes TEXT DEFAULT '', applied_at TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL REFERENCES applications(id),
    ts TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT, note TEXT, message_id TEXT
);
CREATE TABLE IF NOT EXISTS prep (
    job_id INTEGER PRIMARY KEY REFERENCES jobs(id), content TEXT NOT NULL, ai_used INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_events_msg ON events(application_id, message_id) WHERE message_id IS NOT NULL;
"""


@contextmanager
def conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        # Columns added after the first release; older databases are upgraded in place.
        for table, column, ddl in (
            ("resume", "original_name", "TEXT"), ("resume", "base_docx", "BLOB"), ("resume", "format_kind", "TEXT"), ("resume", "format_note", "TEXT"),
            ("applications", "edits", "TEXT"), ("applications", "resume_id", "INTEGER"),
            ("jobs", "ats", "TEXT"), ("jobs", "apply_url", "TEXT"), ("jobs", "via", "TEXT"),
        ):
            if column not in {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def get_settings() -> dict:
    with conn() as c:
        rows = c.execute("SELECT key, value FROM settings").fetchall()
    out = dict(DEFAULT_SETTINGS)
    out.update({r["key"]: json.loads(r["value"]) for r in rows if r["key"] != "apply_profile"})
    # Heal values saved by older versions (renamed roles, removed settings).
    if out["role"] not in ROLES:
        out["role"] = DEFAULT_SETTINGS["role"]
    out["levels"] = [lv for lv in out["levels"] if lv in LEVELS]
    return out


def save_settings(values: dict):
    with conn() as c:
        for k, v in values.items():
            if k in DEFAULT_SETTINGS:
                c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (k, json.dumps(v)))


def get_profile(defaults: dict) -> dict:
    with conn() as c:
        row = c.execute("SELECT value FROM settings WHERE key='apply_profile'").fetchone()
    return {**defaults, **(json.loads(row["value"]) if row else {})}


def save_profile(profile: dict):
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('apply_profile', ?)", (json.dumps(profile),))


def rows(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args).fetchall()]

"""Database connection and initialization helpers (SQLite + SQL schema/seed)."""
import os
import shutil
import sqlite3
from contextlib import contextmanager

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(ROOT_DIR, "database")
DEFAULT_DB_PATH = os.path.join(DB_DIR, "sig_waykanan.db")
if os.environ.get("SIG_DB_PATH"):
    DB_PATH = os.environ["SIG_DB_PATH"]
elif os.environ.get("VERCEL") or not os.access(DB_DIR, os.W_OK):
    DB_PATH = "/tmp/sig_waykanan.db"
else:
    DB_PATH = DEFAULT_DB_PATH
SCHEMA_PATH = os.path.join(DB_DIR, "schema.sql")
SEED_PATH = os.path.join(DB_DIR, "seed.sql")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_db_initialized():
    """Initialize SQLite DB from schema.sql + seed.sql if missing or empty."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    need_init = not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0
    if not need_init:
        conn = get_connection()
        try:
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='kecamatan'"
            )
            if cur.fetchone() is None:
                need_init = True
            else:
                cnt = conn.execute("SELECT COUNT(*) FROM kecamatan").fetchone()[0]
                if cnt == 0:
                    need_init = True
        finally:
            conn.close()

    if need_init:
        if DB_PATH != DEFAULT_DB_PATH and os.path.exists(DEFAULT_DB_PATH):
            shutil.copy2(DEFAULT_DB_PATH, DB_PATH)
        else:
            reset_to_baseline()


def reset_to_baseline():
    """Rebuild database from schema.sql and seed.sql (5 baseline periods)."""
    conn = get_connection()
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        with open(SEED_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
    finally:
        conn.close()

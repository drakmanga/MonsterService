"""Accesso SQLite per Monster Vault."""
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "monster.db"
FOTO_DIR = DATA_DIR / "foto"

SCHEMA = """
CREATE TABLE IF NOT EXISTS cans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    line TEXT NOT NULL DEFAULT 'Altra',
    description TEXT NOT NULL DEFAULT '',
    barcode TEXT NOT NULL DEFAULT '',
    photo_path TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS lookup_cache (
    barcode TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def get_db() -> sqlite3.Connection:
    DATA_DIR.mkdir(exist_ok=True)
    FOTO_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn

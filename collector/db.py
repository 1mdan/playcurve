import sqlite3
from pathlib import Path

DB_PATH = Path("data/playcurve.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    appid INTEGER PRIMARY KEY,
    name TEXT,
    developer TEXT,
    publisher TEXT,
    owners_min INTEGER,
    owners_max INTEGER,
    price_cents INTEGER,
    positive INTEGER,
    negative INTEGER,
    ccu INTEGER,
    app_type TEXT,
    release_date TEXT,
    genres TEXT,
    details_status TEXT,
    history_status TEXT
);
CREATE TABLE IF NOT EXISTS monthly (
    appid INTEGER NOT NULL,
    month TEXT NOT NULL,
    avg_players REAL,
    peak_players INTEGER,
    PRIMARY KEY (appid, month)
);
"""


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
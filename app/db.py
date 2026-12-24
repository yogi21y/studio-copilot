"""SQLite storage: schema, seed from data/*.csv, and small helpers."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from .config import ROOT

DATA = ROOT / "data"

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    shoot_type TEXT NOT NULL,
    description TEXT,
    shoot_date TEXT,
    amount INTEGER NOT NULL DEFAULT 0,
    stage TEXT NOT NULL,
    follow_up_date TEXT,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS packages (
    name TEXT PRIMARY KEY,
    shoot_type TEXT NOT NULL,
    price INTEGER NOT NULL,
    hours REAL NOT NULL,
    includes TEXT
);
CREATE TABLE IF NOT EXISTS followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL REFERENCES leads(id),
    due_date TEXT NOT NULL,
    note TEXT,
    status TEXT NOT NULL,
    created_by TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (lead_id, due_date)
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_name TEXT NOT NULL,
    model TEXT NOT NULL,
    effort TEXT,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0,
    tools TEXT,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    seed(conn)
    return conn


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def seed(conn: sqlite3.Connection) -> None:
    """Load the read-only datasets once; later starts keep what is there."""
    if conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0:
        rows = _read_csv(DATA / "leads.csv")
        conn.executemany(
            "INSERT INTO leads VALUES (:id, :name, :phone, :shoot_type, :description,"
            " NULLIF(:shoot_date, ''), :amount, :stage, NULLIF(:follow_up_date, ''), :created)",
            rows,
        )
    if conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0] == 0:
        rows = _read_csv(DATA / "packages.csv")
        conn.executemany(
            "INSERT INTO packages VALUES (:name, :shoot_type, :price, :hours, :includes)", rows
        )
    conn.commit()

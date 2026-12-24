"""Two of the three limit layers (architecture.md section 5).

Counts come from the runs table, so a restart does not reset them.
Times in the runs table are UTC (SQLite datetime('now')).
"""
from __future__ import annotations

import sqlite3

COUNTED_STATUSES = ("ok", "refusal", "error", "max_rounds")


def messages_last_hour(conn: sqlite3.Connection, user_name: str) -> int:
    marks = ",".join("?" * len(COUNTED_STATUSES))
    return conn.execute(
        f"SELECT COUNT(*) FROM runs WHERE user_name = ? AND status IN ({marks})"
        " AND created_at > datetime('now', '-1 hour')",
        (user_name, *COUNTED_STATUSES),
    ).fetchone()[0]


def spend_today(conn: sqlite3.Connection) -> float:
    return conn.execute(
        "SELECT COALESCE(SUM(cost_usd), 0) FROM runs WHERE date(created_at) = date('now')"
    ).fetchone()[0]


def check(conn: sqlite3.Connection, user_name: str, hourly_limit: int,
          daily_cap_usd: float) -> str | None:
    """Return None when the turn may run, or the status that blocks it."""
    if messages_last_hour(conn, user_name) >= hourly_limit:
        return "rate_limited"
    if spend_today(conn) >= daily_cap_usd:
        return "cap_reached"
    return None

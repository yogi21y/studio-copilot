"""The agent's three tools: two reads and one write.

Every tool validates its own input against closed lists and returns a plain
dict. Invalid input returns {"error": ...} instead of raising, so the model gets
a clear message and the chat keeps running.
"""
from __future__ import annotations

import datetime as dt
import sqlite3

STAGES = ["פנייה חדשה", "שיחה עם לקוח", "נשלחה הצעת מחיר", "נסגרה עסקה", "לא התקדמה"]
CLOSED_STAGES = {"נסגרה עסקה", "לא התקדמה"}
SHOOT_TYPES = ["סטילס", "וידאו", "סטילס ווידאו"]
METRICS = ["count", "list", "total_amount"]

TOOL_DEFINITIONS = [
    {
        "name": "leads_query",
        "description": (
            "Query the studio's leads. Use it for every question about leads, stages, "
            "amounts or who to call back. metric: count (number of leads), list (the "
            "matching leads with id, name, stage, amount, follow_up_date), total_amount "
            "(sum of estimated amounts in ILS). Filters are optional and combine with AND. "
            "due_by_today=true keeps only open leads whose follow_up_date is today or earlier."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "enum": METRICS},
                "stage": {"type": "string", "enum": STAGES},
                "shoot_type": {"type": "string", "enum": SHOOT_TYPES},
                "due_by_today": {"type": "boolean"},
            },
            "required": ["metric"],
            "additionalProperties": False,
        },
    },
    {
        "name": "lookup_package",
        "description": (
            "Find the studio's price packages by a partial name or shoot type, for example "
            "'חתונה' or 'וידאו'. Returns name, shoot_type, price in ILS, hours and what is "
            "included. known_package=false means nothing matched: never invent a price."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_followup",
        "description": (
            "Record a follow-up reminder for one lead on one date (YYYY-MM-DD). One reminder "
            "per lead per date. Closed leads (נסגרה עסקה, לא התקדמה) are refused. A date in "
            "the past is stored with status needs_a_look. This is the only tool that writes; "
            "there is no tool to edit or delete leads."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "lead_id": {"type": "string", "description": "Lead id, for example L-101"},
                "due_date": {"type": "string", "description": "YYYY-MM-DD"},
                "note": {"type": "string"},
            },
            "required": ["lead_id", "due_date"],
            "additionalProperties": False,
        },
    },
]


def leads_query(conn: sqlite3.Connection, today: dt.date, metric: str,
                stage: str | None = None, shoot_type: str | None = None,
                due_by_today: bool = False) -> dict:
    if metric not in METRICS:
        return {"error": f"unknown metric '{metric}'; use one of {METRICS}"}
    if stage is not None and stage not in STAGES:
        return {"error": f"unknown stage '{stage}'; use one of {STAGES}"}
    if shoot_type is not None and shoot_type not in SHOOT_TYPES:
        return {"error": f"unknown shoot_type '{shoot_type}'; use one of {SHOOT_TYPES}"}

    where, params = [], []
    if stage is not None:
        where.append("stage = ?")
        params.append(stage)
    if shoot_type is not None:
        where.append("shoot_type = ?")
        params.append(shoot_type)
    if due_by_today:
        where.append("follow_up_date IS NOT NULL AND follow_up_date <= ?")
        params.append(today.isoformat())
        where.append("stage NOT IN (?, ?)")
        params.extend(sorted(CLOSED_STAGES))
    clause = (" WHERE " + " AND ".join(where)) if where else ""

    rows = conn.execute(
        "SELECT id, name, stage, shoot_type, amount, follow_up_date FROM leads"
        + clause + " ORDER BY id", params
    ).fetchall()
    filters = {"stage": stage, "shoot_type": shoot_type, "due_by_today": due_by_today}
    if metric == "count":
        return {"metric": "count", "value": len(rows), "filters": filters}
    if metric == "total_amount":
        return {"metric": "total_amount", "value_ils": sum(r["amount"] for r in rows),
                "leads_counted": len(rows), "filters": filters}
    return {"metric": "list", "leads": [dict(r) for r in rows], "filters": filters}


def lookup_package(conn: sqlite3.Connection, query: str) -> dict:
    q = (query or "").strip()
    if not q:
        return {"error": "query is empty"}
    rows = conn.execute(
        "SELECT name, shoot_type, price, hours, includes FROM packages"
        " WHERE name LIKE ? OR shoot_type LIKE ? ORDER BY price DESC",
        (f"%{q}%", f"%{q}%"),
    ).fetchall()
    if not rows:
        return {"known_package": False, "query": q}
    return {"known_package": True, "packages": [dict(r) for r in rows]}


def log_followup(conn: sqlite3.Connection, today: dt.date, lead_id: str, due_date: str,
                 note: str | None = None, user_name: str | None = None) -> dict:
    try:
        due = dt.date.fromisoformat(due_date)
    except (TypeError, ValueError):
        return {"error": f"due_date '{due_date}' is not YYYY-MM-DD"}
    lead = conn.execute("SELECT id, name, stage FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if lead is None:
        return {"error": f"no lead with id '{lead_id}'"}
    if lead["stage"] in CLOSED_STAGES:
        return {"refused": True, "reason": f"lead {lead_id} is closed ({lead['stage']})"}

    existing = conn.execute(
        "SELECT id, status FROM followups WHERE lead_id = ? AND due_date = ?",
        (lead_id, due.isoformat()),
    ).fetchone()
    if existing is not None:
        return {"status": "already_exists", "followup_id": existing["id"],
                "lead_id": lead_id, "due_date": due.isoformat()}

    status = "needs_a_look" if due < today else "logged"
    cur = conn.execute(
        "INSERT INTO followups (lead_id, due_date, note, status, created_by) VALUES (?, ?, ?, ?, ?)",
        (lead_id, due.isoformat(), note, status, user_name),
    )
    conn.commit()
    return {"status": status, "followup_id": cur.lastrowid, "lead_id": lead_id,
            "lead_name": lead["name"], "due_date": due.isoformat()}


def run_tool(name: str, args: dict, conn: sqlite3.Connection, today: dt.date,
             user_name: str | None = None) -> dict:
    args = dict(args or {})
    try:
        if name == "leads_query":
            return leads_query(conn, today, **args)
        if name == "lookup_package":
            return lookup_package(conn, **args)
        if name == "log_followup":
            return log_followup(conn, today, user_name=user_name, **args)
    except TypeError as exc:  # unexpected or missing arguments
        return {"error": f"bad arguments for {name}: {exc}"}
    return {"error": f"unknown tool '{name}'"}

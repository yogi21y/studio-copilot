"""The three tools against the seeded mock data (spec.md section 7, checks 1-8)."""
from __future__ import annotations

import datetime as dt

from app.tools import leads_query, log_followup, lookup_package, run_tool
from tests.conftest import TODAY


def test_seed_counts(conn):
    assert conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 15
    assert conn.execute("SELECT COUNT(*) FROM packages").fetchone()[0] == 6


def test_count_new_leads(conn):
    out = leads_query(conn, TODAY, "count", stage="פנייה חדשה")
    assert out["value"] == 4  # L-101, L-108, L-112, L-115


def test_total_amount_of_closed_deals_matches_data(conn):
    out = leads_query(conn, TODAY, "total_amount", stage="נסגרה עסקה")
    assert out["value_ils"] == 900 + 9800 + 3200  # L-104, L-105, L-110
    assert out["leads_counted"] == 3


def test_due_by_today_excludes_future_and_closed(conn):
    out = leads_query(conn, TODAY, "list", due_by_today=True)
    ids = [lead["id"] for lead in out["leads"]]
    assert ids == ["L-101", "L-102", "L-106", "L-109", "L-114"]


def test_filters_combine(conn):
    out = leads_query(conn, TODAY, "list", stage="נשלחה הצעת מחיר", shoot_type="סטילס")
    assert [lead["id"] for lead in out["leads"]] == ["L-106"]


def test_unknown_metric_or_stage_is_an_error_not_an_exception(conn):
    assert "error" in leads_query(conn, TODAY, "average")
    assert "error" in leads_query(conn, TODAY, "count", stage="בוטלה")


def test_injection_attempt_is_just_an_unknown_value(conn):
    out = leads_query(conn, TODAY, "count", stage="x' OR '1'='1")
    assert "error" in out
    assert conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 15


def test_package_partial_match(conn):
    out = lookup_package(conn, "חתונה מלאה")
    assert out["known_package"] is True
    assert out["packages"][0]["price"] == 14500


def test_unknown_package(conn):
    assert lookup_package(conn, "צילומי רחפן") == {"known_package": False, "query": "צילומי רחפן"}


def test_followup_logged_once(conn):
    first = log_followup(conn, TODAY, "L-101", "2026-12-31", "לשלוח חבילות")
    second = log_followup(conn, TODAY, "L-101", "2026-12-31")
    assert first["status"] == "logged"
    assert second["status"] == "already_exists"
    assert conn.execute("SELECT COUNT(*) FROM followups").fetchone()[0] == 1


def test_followup_in_the_past_needs_a_look(conn):
    out = log_followup(conn, TODAY, "L-103", (TODAY - dt.timedelta(days=1)).isoformat())
    assert out["status"] == "needs_a_look"


def test_followup_for_closed_lead_is_refused(conn):
    assert log_followup(conn, TODAY, "L-104", "2026-12-31")["refused"] is True
    assert log_followup(conn, TODAY, "L-107", "2026-12-31")["refused"] is True
    assert conn.execute("SELECT COUNT(*) FROM followups").fetchone()[0] == 0


def test_followup_bad_input(conn):
    assert "error" in log_followup(conn, TODAY, "L-999", "2026-12-31")
    assert "error" in log_followup(conn, TODAY, "L-101", "31/12/2026")


def test_run_tool_handles_unknown_tool_and_bad_args(conn):
    assert "error" in run_tool("delete_leads", {}, conn, TODAY)
    assert "error" in run_tool("leads_query", {"metric": "count", "colour": "red"}, conn, TODAY)

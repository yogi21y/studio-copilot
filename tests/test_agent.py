"""The agent loop with a scripted fake model (no network, no key, no cost)."""
from __future__ import annotations

import json

from app.agent import run_turn
from app.costs import cost_usd
from tests.conftest import response, text, tool_use


def test_tool_round_then_answer(fake, settings, conn):
    client = fake([
        response(tool_use("leads_query", {"metric": "count", "stage": "פנייה חדשה"})),
        response(text("יש 4 פניות חדשות.")),
    ])
    history = []
    result = run_turn(client, settings, conn, "יוגב", history, "כמה פניות חדשות יש?")

    assert result.status == "ok"
    assert result.reply == "יש 4 פניות חדשות."
    assert result.tools_called == ["leads_query"]
    assert result.tool_calls[0]["output"]["value"] == 4
    # the tool result went back to the model in the second request
    second = client.requests[1]["messages"][-1]["content"][0]
    assert second["type"] == "tool_result" and json.loads(second["content"])["value"] == 4
    assert len(history) == 2


def test_request_shape(fake, settings, conn):
    client = fake([response(text("שלום"))])
    run_turn(client, settings, conn, "יוגב", [], "היי")
    req = client.requests[0]
    assert req["model"] == "claude-opus-5-5"
    assert req["output_config"] == {"effort": "medium"}
    assert "2026-12-24" in req["system"]
    assert {t["name"] for t in req["tools"]} == {"leads_query", "lookup_package", "log_followup"}


def test_run_row_counts_tokens_cost_and_tools(fake, settings, conn):
    client = fake([
        response(tool_use("lookup_package", {"query": "חתונה"}), input_tokens=2000, output_tokens=50),
        response(text("14,500 ש\"ח"), input_tokens=2500, output_tokens=40),
    ])
    run_turn(client, settings, conn, "יוגב", [], "כמה עולה חתונה?")
    row = conn.execute("SELECT * FROM runs").fetchone()
    assert (row["input_tokens"], row["output_tokens"]) == (4500, 90)
    assert row["cost_usd"] == cost_usd("claude-opus-5-5", 4500, 90)
    assert json.loads(row["tools"]) == ["lookup_package"]
    assert row["status"] == "ok"


def test_tool_error_goes_back_as_is_error(fake, settings, conn):
    client = fake([
        response(tool_use("log_followup", {"lead_id": "L-999", "due_date": "2026-12-31"})),
        response(text("אין פנייה כזו.")),
    ])
    run_turn(client, settings, conn, "יוגב", [], "תזכורת ל-L-999")
    assert client.requests[1]["messages"][-1]["content"][0]["is_error"] is True


def test_history_is_capped(fake, make_settings, conn):
    s = make_settings(history_limit=4)
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(10)]
    client = fake([response(text("ok"))])
    run_turn(client, s, conn, "יוגב", history, "חדש")
    sent = client.requests[0]["messages"]
    assert [m["content"] for m in sent] == ["m6", "m7", "m8", "m9", "חדש"]


def test_max_rounds_stops_the_loop(fake, make_settings, conn):
    s = make_settings(max_tool_rounds=2)
    loop = [response(tool_use("leads_query", {"metric": "count"}, f"tu_{i}")) for i in range(3)]
    result = run_turn(fake(loop), s, conn, "יוגב", [], "?")
    assert result.status == "max_rounds"
    assert len(result.tools_called) == 2


def test_refusal_is_logged(fake, settings, conn):
    result = run_turn(fake([response(stop_reason="refusal")]), settings, conn, "יוגב", [], "?")
    assert result.status == "refusal"
    assert conn.execute("SELECT status FROM runs").fetchone()[0] == "refusal"


def test_api_error_does_not_crash(fake, settings, conn):
    result = run_turn(fake([ConnectionError("down")]), settings, conn, "יוגב", [], "?")
    assert result.status == "error"
    assert conn.execute("SELECT status FROM runs").fetchone()[0] == "error"

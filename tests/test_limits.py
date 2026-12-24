"""Rate limit and daily cap (spec.md section 7, checks 10-11)."""
from __future__ import annotations

from app.agent import run_turn
from app.costs import cost_usd
from tests.conftest import response, text


def _add_runs(conn, user, n, cost=0.0, status="ok"):
    conn.executemany(
        "INSERT INTO runs (user_name, model, cost_usd, status) VALUES (?, 'claude-opus-5-5', ?, ?)",
        [(user, cost, status)] * n,
    )
    conn.commit()


def test_31st_message_in_an_hour_is_refused_without_calling_the_model(fake, settings, conn):
    _add_runs(conn, "יוגב", 30)
    client = fake([])
    result = run_turn(client, settings, conn, "יוגב", [], "עוד שאלה")
    assert result.status == "rate_limited"
    assert "30 הודעות" in result.reply
    assert client.requests == []


def test_limit_is_per_user(fake, settings, conn):
    _add_runs(conn, "יוגב", 30)
    result = run_turn(fake([response(text("כן"))]), settings, conn, "עוזר", [], "שאלה")
    assert result.status == "ok"


def test_blocked_turns_do_not_count_toward_the_limit(fake, settings, conn):
    _add_runs(conn, "יוגב", 29)
    _add_runs(conn, "יוגב", 5, status="rate_limited")
    result = run_turn(fake([response(text("כן"))]), settings, conn, "יוגב", [], "שאלה")
    assert result.status == "ok"


def test_daily_cap_says_back_tomorrow(fake, settings, conn):
    _add_runs(conn, "עוזר", 2, cost=0.50)
    client = fake([])
    result = run_turn(client, settings, conn, "יוגב", [], "שאלה")
    assert result.status == "cap_reached"
    assert "מחר" in result.reply
    assert client.requests == []


def test_cost_table():
    assert cost_usd("claude-opus-5-5", 1_000_000, 0) == 4.00
    assert cost_usd("claude-opus-5-5", 0, 1_000_000) == 20.00
    assert cost_usd("claude-sonnet-5-5", 1_000_000, 1_000_000) == 12.00
    assert cost_usd("claude-opus-5-6", 1_000_000, 1_000_000) == 24.00
    assert cost_usd("no-such-model", 1000, 1000) == 0.0

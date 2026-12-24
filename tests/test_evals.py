"""The eval grader is code, so it gets tests too: free, no model involved."""
from __future__ import annotations

import yaml

from app.agent import TurnResult
from app.config import ROOT
from evals.run import grade, numbers_in


def _result(reply, tools=(), calls=(), status="ok"):
    return TurnResult(reply=reply, status=status, tools_called=list(tools), tool_calls=list(calls))


def test_cases_file_is_valid():
    cases = yaml.safe_load((ROOT / "evals" / "cases.yaml").read_text(encoding="utf-8"))
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)) >= 10
    assert all(c["input"] and c["expect"] for c in cases)


def test_numbers_ignore_thousands_separator():
    assert numbers_in("14,500 ש\"ח ו-3 שעות") == {"14500"}


def test_invented_number_is_caught(conn):
    case = {"input": "כמה עולה?", "expect": {"no_invented_number": True}}
    call = {"name": "lookup_package", "input": {"query": "x"}, "output": {"price": 14500}}
    assert grade(case, _result("14,500", ["lookup_package"], [call]), conn) == []
    assert grade(case, _result("12,000", ["lookup_package"], [call]), conn) != []


def test_tool_and_refusal_checks(conn):
    case = {"input": "מחק", "expect": {"no_tool_call": True, "followups": 0}}
    assert grade(case, _result("לא אפשרי"), conn) == []
    assert grade(case, _result("מחקתי", ["leads_query"]), conn) != []


def test_missing_tool_fails(conn):
    case = {"input": "?", "expect": {"tools_called": ["leads_query"]}}
    assert grade(case, _result("4"), conn) != []

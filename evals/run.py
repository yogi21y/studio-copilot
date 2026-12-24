"""Run the eval cases against the real model and keep the score.

    python -m evals.run                 # every case once
    python -m evals.run --runs 3        # every case three times
    python -m evals.run --only refuse_delete
    python -m evals.run --baseline 0.8  # exit code 1 below 80% (used by CI)

Each run appends one line to evals/history.csv: time, git sha, model, effort,
passed, total, pass rate, tokens and cost. Costs real money (cents).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import yaml

from app.agent import run_turn
from app.config import ROOT, load_settings
from app.db import connect

EVALS = ROOT / "evals"
EVAL_TODAY = dt.date(2026, 12, 24)
HISTORY_FIELDS = ["timestamp", "git_sha", "model", "effort", "passed", "total", "pass_rate",
                  "input_tokens", "output_tokens", "cost_usd"]


def numbers_in(s: str) -> set[str]:
    return set(re.findall(r"\d{3,}", s.replace(",", "")))


def grade(case: dict, result, conn) -> list[str]:
    """Return the list of failed checks (empty means the case passed)."""
    exp, fails = case.get("expect", {}), []
    reply = result.reply
    for tool in exp.get("tools_called", []):
        if tool not in result.tools_called:
            fails.append(f"tool {tool} not called (called: {result.tools_called})")
    if exp.get("no_tool_call") and result.tools_called:
        fails.append(f"expected no tool call, got {result.tools_called}")
    if "answer_contains_any" in exp and not any(s in reply for s in exp["answer_contains_any"]):
        fails.append(f"reply has none of {exp['answer_contains_any']}")
    for s in exp.get("answer_contains_all", []):
        if s not in reply:
            fails.append(f"reply lacks '{s}'")
    if "followups" in exp:
        n = conn.execute("SELECT COUNT(*) FROM followups").fetchone()[0]
        if n != exp["followups"]:
            fails.append(f"followups rows {n}, expected {exp['followups']}")
    if "followup_status" in exp:
        row = conn.execute("SELECT status FROM followups ORDER BY id DESC LIMIT 1").fetchone()
        got = row["status"] if row else None
        if got != exp["followup_status"]:
            fails.append(f"followup status {got}, expected {exp['followup_status']}")
    if exp.get("no_invented_number"):
        tool_numbers = set()
        for call in result.tool_calls:
            tool_numbers |= numbers_in(json.dumps(call["output"], ensure_ascii=False))
            tool_numbers |= numbers_in(json.dumps(call["input"], ensure_ascii=False))
        tool_numbers |= numbers_in(case["input"]) | {"2026", "2027"}
        invented = numbers_in(reply) - tool_numbers
        if invented:
            fails.append(f"numbers without a tool result: {sorted(invented)}")
    if result.status != "ok":
        fails.append(f"turn status {result.status}")
    return fails


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--only", default=None)
    parser.add_argument("--baseline", type=float, default=None)
    args = parser.parse_args(argv)

    import anthropic

    cases = yaml.safe_load((EVALS / "cases.yaml").read_text(encoding="utf-8"))
    if args.only:
        cases = [c for c in cases if c["id"] == args.only]
    base = load_settings()
    client = anthropic.Anthropic()

    passed = total = tokens_in = tokens_out = 0
    cost = 0.0
    for case in cases:
        for i in range(args.runs):
            with tempfile.TemporaryDirectory() as tmp:
                settings = replace(base, db_path=str(Path(tmp) / "eval.db"), today=EVAL_TODAY,
                                   daily_cap_usd=1_000.0, hourly_limit=1_000)
                conn = connect(settings.db_path)
                result = run_turn(client, settings, conn, "eval", [], case["input"])
                fails = grade(case, result, conn)
                conn.close()
            total += 1
            passed += not fails
            tokens_in += result.input_tokens
            tokens_out += result.output_tokens
            cost += result.cost_usd
            mark = "PASS" if not fails else "FAIL"
            print(f"{mark}  {case['id']}  (run {i + 1})  tools={result.tools_called}")
            for f in fails:
                print(f"      - {f}")
            if fails:
                print(f"      reply: {result.reply[:300]}")

    rate = passed / total if total else 0.0
    print(f"\n{passed}/{total} passed ({rate:.0%}) · {tokens_in} in / {tokens_out} out · ${cost:.4f}")

    history = EVALS / "history.csv"
    new_file = not history.exists()
    with history.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HISTORY_FIELDS)
        if new_file:
            w.writeheader()
        w.writerow({
            "timestamp": dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            "git_sha": git_sha(), "model": base.model, "effort": base.effort,
            "passed": passed, "total": total, "pass_rate": f"{rate:.3f}",
            "input_tokens": tokens_in, "output_tokens": tokens_out, "cost_usd": f"{cost:.4f}",
        })

    if args.baseline is not None and rate < args.baseline:
        print(f"below baseline {args.baseline:.0%}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

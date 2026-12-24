"""The agent loop: one user turn, up to MAX_TOOL_ROUNDS tool rounds.

The model client is passed in, so tests use a scripted fake and never touch the
network. One row in `runs` per user turn, with the tokens and cost of every
model call in that turn added together.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field

from . import limits
from .config import ROOT, Settings
from .costs import cost_usd
from .tools import STAGES, TOOL_DEFINITIONS, run_tool

SYSTEM_TEMPLATE = (ROOT / "app" / "prompts" / "system.md").read_text(encoding="utf-8")
FALLBACK_BETA = "server-side-fallback-2026-07-01"

BLOCKED_REPLIES = {
    "rate_limited": "הגעת ל-30 הודעות בשעה האחרונה. אפשר להמשיך בעוד כמה דקות.",
    "cap_reached": "הגענו לתקרת ההוצאה היומית על המודל. נחזור מחר.",
}


@dataclass
class TurnResult:
    reply: str
    status: str
    tools_called: list[str] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def build_system(settings: Settings) -> str:
    return SYSTEM_TEMPLATE.format(today=settings.today.isoformat(), stages=", ".join(STAGES))


def _create(client, settings: Settings, messages: list):
    return client.beta.messages.create(
        model=settings.model,
        max_tokens=4000,
        system=build_system(settings),
        tools=TOOL_DEFINITIONS,
        messages=messages,
        output_config={"effort": settings.effort},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )


def _log_run(conn: sqlite3.Connection, user_name: str, settings: Settings, r: TurnResult) -> None:
    conn.execute(
        "INSERT INTO runs (user_name, model, effort, input_tokens, output_tokens, cost_usd,"
        " tools, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_name, settings.model, settings.effort, r.input_tokens, r.output_tokens,
         r.cost_usd, json.dumps(r.tools_called), r.status),
    )
    conn.commit()


def run_turn(client, settings: Settings, conn: sqlite3.Connection, user_name: str,
             history: list, user_text: str) -> TurnResult:
    """Run one turn. `history` holds earlier turns as plain {role, content: str}
    messages and is updated in place with this turn's text."""
    blocked = limits.check(conn, user_name, settings.hourly_limit, settings.daily_cap_usd)
    if blocked:
        result = TurnResult(reply=BLOCKED_REPLIES[blocked], status=blocked)
        _log_run(conn, user_name, settings, result)
        return result

    messages = list(history[-settings.history_limit:])
    messages.append({"role": "user", "content": user_text})
    result = TurnResult(reply="", status="ok")

    try:
        for _round in range(settings.max_tool_rounds + 1):
            response = _create(client, settings, messages)
            usage = response.usage
            result.input_tokens += usage.input_tokens
            result.output_tokens += usage.output_tokens

            if response.stop_reason == "refusal":
                result.status = "refusal"
                result.reply = "אני לא יכול לעזור בבקשה הזו."
                break

            tool_uses = [b for b in response.content if b.type == "tool_use"]
            if response.stop_reason != "tool_use" or not tool_uses:
                result.reply = "\n".join(b.text for b in response.content if b.type == "text").strip()
                break

            if _round == settings.max_tool_rounds:
                result.status = "max_rounds"
                result.reply = "השאלה דרשה יותר מדי שלבים. נסה לנסח אותה בצורה פשוטה יותר."
                break

            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in tool_uses:
                output = run_tool(block.name, block.input, conn, settings.today, user_name)
                result.tools_called.append(block.name)
                result.tool_calls.append({"name": block.name, "input": dict(block.input),
                                          "output": output})
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(output, ensure_ascii=False),
                    "is_error": "error" in output,
                })
            messages.append({"role": "user", "content": tool_results})
    except Exception as exc:  # network, API or bug: log it, never crash the chat
        result.status = "error"
        result.reply = f"משהו השתבש בפנייה למודל ({type(exc).__name__}). נסה שוב בעוד רגע."

    result.cost_usd = cost_usd(settings.model, result.input_tokens, result.output_tokens)
    _log_run(conn, user_name, settings, result)
    if result.status in ("ok", "max_rounds"):
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": result.reply})
    return result

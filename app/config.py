"""Settings from environment variables, with an optional local .env file.

The .env file is read only if it exists and never overrides a variable that is
already set, so CI and hosting platforms win over a stray local file.
"""
from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    model: str
    effort: str
    daily_cap_usd: float
    hourly_limit: int
    history_limit: int
    max_tool_rounds: int
    db_path: str
    app_password: str
    today: dt.date


def load_settings() -> Settings:
    load_dotenv()
    today_raw = os.environ.get("TODAY", "").strip()
    today = dt.date.fromisoformat(today_raw) if today_raw else dt.date.today()
    return Settings(
        model=os.environ.get("MODEL", "claude-opus-5-5"),
        effort=os.environ.get("MODEL_EFFORT", "medium"),
        daily_cap_usd=float(os.environ.get("DAILY_CAP_USD", "1.00")),
        hourly_limit=int(os.environ.get("HOURLY_LIMIT", "30")),
        history_limit=int(os.environ.get("HISTORY_LIMIT", "20")),
        max_tool_rounds=int(os.environ.get("MAX_TOOL_ROUNDS", "6")),
        db_path=os.environ.get("DB_PATH", str(ROOT / "studio.db")),
        app_password=os.environ.get("APP_PASSWORD", ""),
        today=today,
    )

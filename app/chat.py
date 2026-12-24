"""Terminal chat: python -m app.chat"""
from __future__ import annotations

import getpass
import hmac
import sys

from .agent import run_turn
from .config import load_settings
from .db import connect


def main() -> int:
    settings = load_settings()
    if not settings.app_password:
        print("APP_PASSWORD is not set in .env; refusing to start.", file=sys.stderr)
        return 1
    if not hmac.compare_digest(getpass.getpass("סיסמת צוות: "), settings.app_password):
        print("סיסמה שגויה.")
        return 1
    name = input("שם: ").strip()
    if not 2 <= len(name) <= 40:
        print("שם צריך להיות בין 2 ל-40 תווים.")
        return 1

    import anthropic  # imported here so tests never need the package configured

    client = anthropic.Anthropic()
    conn = connect(settings.db_path)
    history: list = []
    print(f"שלום {name}. מודל: {settings.model} ({settings.effort}). יציאה: Ctrl+C")
    try:
        while True:
            text = input("\n> ").strip()
            if not text:
                continue
            result = run_turn(client, settings, conn, name, history, text)
            if result.tools_called:
                print("  [" + ", ".join(result.tools_called) + "]")
            print(result.reply)
    except (KeyboardInterrupt, EOFError):
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

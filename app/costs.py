"""Cost of one model call from its usage, per million tokens (USD).

Prices as published by Anthropic, checked 2026-12-24. An unknown model costs 0
and prints a warning, so the daily cap never blocks on a typo silently.
"""
from __future__ import annotations

import sys

PRICES_PER_MTOK = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5-6": (4.00, 20.00),  # same as 5.5, per the Console announcement (2026-12-24)
    "claude-sonnet-5-6": (2.00, 10.00),  # same as 5.5, per the Console announcement (2026-12-24)
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    prices = PRICES_PER_MTOK.get(model)
    if prices is None:
        print(f"warning: no price for model '{model}'; counted as 0", file=sys.stderr)
        return 0.0
    price_in, price_out = prices
    return round((input_tokens * price_in + output_tokens * price_out) / 1_000_000, 6)

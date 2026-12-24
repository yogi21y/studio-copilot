"""Shared fixtures: a fresh seeded database and a scripted fake model.

The fake model returns a fixed list of responses in order, so the agent loop is
tested without network, key or cost.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import replace
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.db import connect

TODAY = dt.date(2026, 12, 24)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        model="claude-opus-5-5", effort="medium", daily_cap_usd=1.00, hourly_limit=30,
        history_limit=20, max_tool_rounds=6, db_path=str(tmp_path / "test.db"),
        app_password="test", today=TODAY,
    )


@pytest.fixture
def conn(settings):
    c = connect(settings.db_path)
    yield c
    c.close()


def text(t: str):
    return SimpleNamespace(type="text", text=t)


def tool_use(name: str, args: dict, id_: str = "tu_1"):
    return SimpleNamespace(type="tool_use", name=name, input=args, id=id_)


def response(*blocks, stop_reason=None, input_tokens=1000, output_tokens=100):
    if stop_reason is None:
        stop_reason = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason,
                           usage=SimpleNamespace(input_tokens=input_tokens,
                                                 output_tokens=output_tokens))


class FakeClient:
    """Mimics client.beta.messages.create; records every request it gets."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if not self._responses:
            raise AssertionError("the fake model ran out of scripted responses")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake():
    return FakeClient


@pytest.fixture
def make_settings(settings):
    def _make(**changes):
        return replace(settings, **changes)
    return _make

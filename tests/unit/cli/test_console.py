from __future__ import annotations

from typing import Any

from markdown_gost.cli.__main__ import _safe_console


class _FakeStream:
    def __init__(self, encoding: str) -> None:
        self.encoding = encoding
        self.reconfigured: dict[str, Any] = {}

    def reconfigure(self, **kwargs: Any) -> None:
        self.reconfigured.update(kwargs)


class _BrokenStream(_FakeStream):
    def reconfigure(self, **kwargs: Any) -> None:
        raise OSError("nope")


def test_safe_console_replaces_errors_on_cp1251() -> None:
    stream = _FakeStream("cp1251")
    _safe_console((stream, stream))
    assert stream.reconfigured == {"errors": "replace"}


def test_safe_console_leaves_utf8_alone() -> None:
    stream = _FakeStream("utf-8")
    _safe_console((stream, stream))
    assert stream.reconfigured == {}


def test_safe_console_swallows_reconfigure_failure() -> None:
    stream = _BrokenStream("cp1251")
    _safe_console((stream, stream))
    assert stream.reconfigured == {}

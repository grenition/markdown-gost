from __future__ import annotations

import pytest

from markdown_gost.render import font_lookup
from markdown_gost.render.font_lookup import (
    FontRecord,
    _find_in_records,
    _parse_fc_line,
    _parse_registry_entry,
)

_RECORDS: list[FontRecord] = [
    (r"C:\Windows\Fonts\times.ttf", "Times New Roman", "style=Regular"),
    (r"C:\Windows\Fonts\timesbd.ttf", "Times New Roman", "style=Bold"),
    (r"C:\Windows\Fonts\cour.ttf", "Courier New", "style=Regular"),
]


@pytest.fixture(autouse=True)
def _clear_caches():
    font_lookup.find_font.cache_clear()
    font_lookup._font_records.cache_clear()
    yield
    font_lookup.find_font.cache_clear()
    font_lookup._font_records.cache_clear()


class TestParseFcLine:
    def test_posix_path(self) -> None:
        line = (
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf:"
            " Liberation Serif:style=Regular"
        )
        assert _parse_fc_line(line) == (
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
            " Liberation Serif",
            "style=Regular",
        )

    def test_drive_letter_path_keeps_drive(self) -> None:
        record = _parse_fc_line(r"C:\Windows\Fonts\times.ttf: Times New Roman:style=Bold")
        assert record == (
            r"C:\Windows\Fonts\times.ttf",
            " Times New Roman",
            "style=Bold",
        )

    @pytest.mark.parametrize("line", ["garbage", "a:b:c:d", ""])
    def test_malformed_returns_none(self, line: str) -> None:
        assert _parse_fc_line(line) is None


class TestParseRegistryEntry:
    @pytest.mark.parametrize(
        ("value_name", "expected"),
        [
            ("Times New Roman (TrueType)", ("Times New Roman", "style=Regular")),
            (
                "Times New Roman Bold Italic (TrueType)",
                ("Times New Roman", "style=Bold Italic"),
            ),
            ("Arial Bold (OpenType)", ("Arial", "style=Bold")),
            ("Segoe UI Semibold (TrueType)", ("Segoe UI Semibold", "style=Regular")),
            ("Some Font Oblique (TrueType)", ("Some Font", "style=Italic")),
            ("Some Font Bold Oblique (TrueType)", ("Some Font", "style=Bold Italic")),
        ],
    )
    def test_styles(self, value_name: str, expected: tuple[str, str]) -> None:
        assert _parse_registry_entry(value_name) == expected

    def test_fon_without_suffix_returns_none(self) -> None:
        assert _parse_registry_entry("Courier (All res)") is None


class TestFindInRecords:
    def test_exact_regular_and_bold(self) -> None:
        assert (
            _find_in_records(_RECORDS, "Times New Roman", False, False)
            == r"C:\Windows\Fonts\times.ttf"
        )
        assert (
            _find_in_records(_RECORDS, "Times New Roman", True, False)
            == r"C:\Windows\Fonts\timesbd.ttf"
        )

    def test_unknown_serif_falls_back_to_times(self) -> None:
        assert (
            _find_in_records(_RECORDS, "Liberation Serif", False, False)
            == r"C:\Windows\Fonts\times.ttf"
        )

    def test_mono_hinted_name_falls_back_to_courier(self) -> None:
        assert (
            _find_in_records(_RECORDS, "Consolas", False, False)
            == r"C:\Windows\Fonts\cour.ttf"
        )

    def test_empty_records_raises(self) -> None:
        with pytest.raises(ValueError, match="not found"):
            _find_in_records([], "Times New Roman", False, False)


class TestBackendDispatch:
    def test_fc_list_backend_requires_fc_list(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MARKDOWN_GOST_FONT_BACKEND", "fc-list")
        monkeypatch.setattr(font_lookup.shutil, "which", lambda _: None)
        with pytest.raises(RuntimeError, match="fc-list"):
            font_lookup._font_records()

    def test_windows_backend_requires_windows(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MARKDOWN_GOST_FONT_BACKEND", "windows")
        monkeypatch.setattr(font_lookup, "_IS_WINDOWS", False)
        with pytest.raises(RuntimeError, match="indows"):
            font_lookup._font_records()

    def test_unknown_backend_value(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MARKDOWN_GOST_FONT_BACKEND", "bogus")
        with pytest.raises(RuntimeError, match="MARKDOWN_GOST_FONT_BACKEND"):
            font_lookup._font_records()

    def test_auto_without_fc_list_or_windows(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("MARKDOWN_GOST_FONT_BACKEND", raising=False)
        monkeypatch.setattr(font_lookup.shutil, "which", lambda _: None)
        monkeypatch.setattr(font_lookup, "_IS_WINDOWS", False)
        with pytest.raises(RuntimeError, match="fc-list"):
            font_lookup._font_records()


def test_find_font_empty_name_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Invalid font name"):
        font_lookup.find_font("", False, False)

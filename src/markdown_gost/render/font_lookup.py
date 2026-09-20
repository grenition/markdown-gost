"""Font discovery: fc-list (fontconfig) on POSIX, Windows font registry natively.

Backend is selected via ``MARKDOWN_GOST_FONT_BACKEND`` (auto | fc-list | windows).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from functools import cache

FontRecord = tuple[str, str, str]  # (path, families, styles)

_IS_WINDOWS = sys.platform == "win32"

_FONT_BACKEND_ENV = "MARKDOWN_GOST_FONT_BACKEND"

_FC_LIST_REQUIRED = "fc-list (fontconfig) is required for font lookup but was not found"


@cache
def find_font(name: str, bold: bool, italic: bool) -> str:
    """Return the absolute path to a font matching name/bold/italic.

    Raises :class:`ValueError` if no match is found or the font name is empty.
    """
    if not name:
        raise ValueError("Invalid font name")
    return _find_in_records(_font_records(), name, bold, italic)


@cache
def _font_records() -> list[FontRecord]:
    backend = os.environ.get(_FONT_BACKEND_ENV, "auto")
    if backend == "auto":
        if shutil.which("fc-list") is not None:
            return _fc_font_records()
        if _IS_WINDOWS:
            return _windows_font_records()
        raise RuntimeError(_FC_LIST_REQUIRED)
    if backend == "fc-list":
        return _fc_font_records()
    if backend == "windows":
        if not _IS_WINDOWS:
            raise RuntimeError("font backend 'windows' requires Windows")
        return _windows_font_records()
    raise RuntimeError(
        f"unknown {_FONT_BACKEND_ENV}={backend!r}; valid values: auto, fc-list, windows"
    )


def _fc_font_records() -> list[FontRecord]:
    fc_list = shutil.which("fc-list")
    if fc_list is None:
        raise RuntimeError(_FC_LIST_REQUIRED)
    result = subprocess.run(
        [fc_list],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    records: list[FontRecord] = []
    for line in result.stdout.strip().split("\n"):
        record = _parse_fc_line(line)
        if record is not None:
            records.append(record)
    return records


def _parse_fc_line(line: str) -> FontRecord | None:
    # fc-list format: "<path>: <families>:style=<styles>". A drive-letter
    # path ("C:\...") loses its colon to the split, so re-attach it; real
    # fc-list lines always carry a trailing "style=..." field.
    if len(line) > 1 and line[1] == ":" and line[0].isalpha():
        parts = line[2:].split(":")
        if len(parts) != 3 or not parts[2].startswith("style="):
            return None
        return line[0] + ":" + parts[0], parts[1], parts[2]
    parts = line.split(":")
    if len(parts) != 3:
        return None
    return parts[0], parts[1], parts[2]


def _parse_registry_entry(value_name: str) -> tuple[str, str] | None:
    suffix = next(
        (s for s in (" (TrueType)", " (OpenType)") if value_name.endswith(s)),
        None,
    )
    if suffix is None:
        return None
    remainder = value_name[: -len(suffix)]
    styles = (
        " Bold Italic",
        " Italic Bold",
        " Bold Oblique",
        " Bold",
        " Italic",
        " Oblique",
    )
    style = "Regular"
    for candidate in styles:
        if remainder.endswith(candidate):
            remainder = remainder[: -len(candidate)]
            style = candidate.strip().replace("Oblique", "Italic")
            break
    return remainder, f"style={style}"


def _windows_font_records() -> list[FontRecord]:
    import winreg

    if sys.platform != "win32":  # pragma: no cover — typeshed guards winreg attrs
        raise RuntimeError("font backend 'windows' requires Windows")

    records: list[FontRecord] = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(
                root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
            )
        except OSError:
            continue
        with key:
            index = 0
            while True:
                try:
                    value_name, value_data, _ = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                if not isinstance(value_data, str):
                    continue
                parsed = _parse_registry_entry(value_name)
                if parsed is None:
                    continue
                family, style = parsed
                for file_name in value_data.split(";"):
                    file_name = file_name.strip()
                    if not file_name or file_name.lower().endswith(".fon"):
                        continue
                    if len(file_name) > 1 and file_name[1] == ":":
                        path = file_name
                    else:
                        fonts_dir = os.path.join(
                            os.environ.get("WINDIR", r"C:\Windows"), "Fonts"
                        )
                        path = os.path.join(fonts_dir, file_name)
                    if not os.path.isfile(path):
                        continue
                    records.append((path, family, style))
    return records


def _find_in_records(
    records: list[FontRecord], name: str, bold: bool, italic: bool
) -> str:
    def _style_matches(styles: str, want_bold: bool, want_italic: bool) -> bool:
        # "Oblique" is the upright-slanted form used by several free fonts
        # (DejaVu Sans Mono, Liberation Mono) where MS-fonts would say
        # "Italic". For width/line-height measurement they're interchangeable.
        has_italic = "Italic" in styles or "Oblique" in styles
        return ("Bold" in styles) == bool(want_bold) and has_italic == bool(want_italic)

    for path, names, styles in records:
        if name in names and _style_matches(styles, bold, italic):
            return path

    # Если конкретный font не найден (например, Arial на Linux-контейнере без
    # MS-fonts), fallback на ближайший по характеру:
    #   - моноширинные → DejaVu Sans Mono / Courier;
    #   - sans-serif → Liberation Sans (metrically совпадает с Arial) / DejaVu Sans;
    #   - остальные (serif) → Times New Roman / Liberation Serif / DejaVu Serif.
    # Метрики поплывут на пару процентов, но layout не упадёт; sans/serif-разделение
    # критично для table row-height в Docker, где Arial → DejaVu Serif давал перебор
    # ~7% против реальной высоты, которую LO считает по Liberation Sans.
    fallback_candidates: list[str]
    lname = name.lower()
    monospace_hints = ("mono", "consolas", "courier", "menlo", "fira", "source code")
    sans_hints = ("arial", "helvetica", "verdana", "tahoma", "calibri", "segoe", "sans")
    if any(hint in lname for hint in monospace_hints):
        fallback_candidates = ["DejaVu Sans Mono", "Courier New", "Courier", "Menlo"]
    elif any(hint in lname for hint in sans_hints):
        fallback_candidates = ["Liberation Sans", "DejaVu Sans", "Arial"]
    else:
        fallback_candidates = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]

    for fallback in fallback_candidates:
        if fallback == name:
            continue
        for path, names, styles in records:
            if fallback in names and _style_matches(styles, bold, italic):
                return path

    raise ValueError(f"Font {name!r} (bold={bold}, italic={italic}) not found")

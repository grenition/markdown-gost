"""Apply line-based import transformations.

When the DOCX scan detects monospace paragraphs, wrap them before
folding captions so a listing can retain its adjacent caption.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..listing_detector import ParagraphRange
from . import (
    caption_folder,
    heading_normalizer,
    html_table_converter,
    inline_normalizer,
    listing_wrapper,
    unnumbered_heading_detector,
)


def postprocess(
    markdown: str,
    monospace_ranges: Sequence[ParagraphRange] | None = None,
) -> tuple[str, dict[str, int]]:
    """Run the full transformer chain and return ``(markdown, fallbacks)``."""
    lines = markdown.split("\n")
    fallbacks: dict[str, int] = {}

    lines = heading_normalizer.transform(lines, fallbacks)
    lines = unnumbered_heading_detector.transform(lines, fallbacks)
    if monospace_ranges:
        lines = listing_wrapper.transform(lines, fallbacks, monospace_ranges)
    lines = html_table_converter.transform(lines, fallbacks)
    lines = caption_folder.transform(lines, fallbacks)
    lines = inline_normalizer.transform(lines, fallbacks)

    return "\n".join(lines), fallbacks


__all__ = [
    "caption_folder",
    "heading_normalizer",
    "html_table_converter",
    "inline_normalizer",
    "listing_wrapper",
    "postprocess",
    "unnumbered_heading_detector",
]

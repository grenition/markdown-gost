"""Юнит-тесты build_document: применение конфига к docx-документу."""

from __future__ import annotations

import pytest
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.render.document_factory import build_document


@pytest.fixture
def config():
    return load_config_from_string("preset: gost-7-32-2017\n")


def test_returns_docx_document(config):
    document = build_document(config)
    assert document.sections, "ожидаем хотя бы одну секцию"


_TWIP_TOLERANCE = 1000  # ~1.5 twip — python-docx делает round-trip EMU↔twips.


def test_page_size_a4_portrait(config):
    document = build_document(config)
    section = document.sections[0]
    assert abs(section.page_width - Cm(21)) <= _TWIP_TOLERANCE
    assert abs(section.page_height - Cm(29.7)) <= _TWIP_TOLERANCE


def test_page_margins_match_gost_preset(config):
    document = build_document(config)
    section = document.sections[0]
    assert abs(section.top_margin - Mm(20)) <= _TWIP_TOLERANCE
    assert abs(section.bottom_margin - Mm(20)) <= _TWIP_TOLERANCE
    assert abs(section.left_margin - Mm(30)) <= _TWIP_TOLERANCE
    assert abs(section.right_margin - Mm(15)) <= _TWIP_TOLERANCE


def test_normal_style_font_and_size(config):
    document = build_document(config)
    style = document.styles["Normal"]
    assert style.font.name == "Times New Roman"
    assert style.font.size == Pt(14)


def test_normal_style_alignment_and_indent(config):
    document = build_document(config)
    style = document.styles["Normal"]
    assert style.paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.JUSTIFY
    assert abs(style.paragraph_format.first_line_indent - Cm(1.25)) <= _TWIP_TOLERANCE
    assert style.paragraph_format.space_before == Pt(0)
    assert style.paragraph_format.space_after == Pt(0)


@pytest.mark.parametrize(("level", "letter_space"), [(1, None), (2, "60"), (3, "60")])
def test_gost_heading_spacing(config, level, letter_space):
    style = build_document(config).styles[f"Heading {level}"]
    spacing = style.element.find(f"{qn('w:rPr')}/{qn('w:spacing')}")
    assert (spacing.get(qn("w:val")) if spacing is not None else None) == letter_space
    assert style.paragraph_format.space_after == Pt(24.2)


def test_heading_1_is_bold(config):
    document = build_document(config)
    style = document.styles["Heading 1"]
    assert style.font.bold is True


def test_heading_1_uppercase_caps_marker(config):
    document = build_document(config)
    style = document.styles["Heading 1"]
    rpr = style.element.find(qn("w:rPr"))
    assert rpr is not None
    caps = rpr.find(qn("w:caps"))
    assert caps is not None, "ожидался <w:caps> для Heading 1 при uppercase=true"


def test_heading_uppercase_false_removes_existing_caps_marker():
    cfg = load_config_from_string(
        "preset: gost-7-32-2017\n"
        "overrides:\n"
        "  headings:\n"
        "    levels:\n"
        "      1:\n"
        "        uppercase: false\n"
    )

    document = build_document(cfg)
    style = document.styles["Heading 1"]
    rpr = style.element.find(qn("w:rPr"))

    assert rpr is not None
    assert rpr.find(qn("w:caps")) is None


def test_structural_heading_style_uses_dedicated_formatting(config):
    document = build_document(config)
    style = document.styles["MD2GOST Structural Heading"]

    assert style.paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER
    assert style.paragraph_format.first_line_indent == 0
    assert style.paragraph_format.page_break_before is True
    rpr = style.element.find(qn("w:rPr"))
    assert rpr is not None
    assert rpr.find(qn("w:caps")) is not None
    ppr = style.element.find(qn("w:pPr"))
    assert ppr is None or ppr.find(qn("w:numPr")) is None


def test_body_is_empty(config):
    """Шаблонный body должен быть очищен."""
    document = build_document(config)
    paragraphs = document.paragraphs
    # Допустим один пустой sectPr-параграф или 0 параграфов; главное — нет лишнего текста.
    text = "\n".join(p.text for p in paragraphs).strip()
    assert text == ""

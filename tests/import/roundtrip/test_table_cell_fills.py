from pathlib import Path

import pytest
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import _Cell

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.convert import convert
from markdown_gost.core import ast
from markdown_gost.core.parser import parse, walk
from markdown_gost.import_ import ImportContext, import_docx
from markdown_gost.storage import FilesystemStorage

pytestmark = pytest.mark.requires_pandoc


def _shade(cell: _Cell, **attrs: str) -> None:
    shading = OxmlElement("w:shd")
    for key, value in attrs.items():
        shading.set(qn(f"w:{key}"), value)
    cell._tc.get_or_add_tcPr().append(shading)


def _import(path: Path) -> str:
    ctx = ImportContext(storage=FilesystemStorage(base_dir=path.parent))
    return import_docx(path, ctx).markdown


def test_docx_import_preserves_explicit_cell_colors(tmp_path: Path) -> None:
    doc = Document()
    table = doc.add_table(rows=3, cols=3)
    header = table.cell(0, 0)
    header.paragraphs[0].add_run("Header").bold = True
    _shade(header, val="clear", fill="d9ead3")
    _shade(table.cell(0, 1), val="solid", color="123456", fill="F0F0F0")
    rich = table.cell(0, 2)
    rich.text = "First paragraph"
    rich.add_paragraph().add_run("Second").italic = True
    rich.add_paragraph()
    _shade(rich, val="clear", fill="ABCDEF")
    for cell, text, shading in zip(
        table.rows[1].cells,
        ["Pattern", "Theme", "Automatic"],
        [
            {"val": "pct50", "fill": "FF0000"},
            {"val": "clear", "fill": "FF0000", "themeFill": "accent1"},
            {"val": "clear", "fill": "auto"},
        ],
        strict=True,
    ):
        cell.text = text
        _shade(cell, **shading)
    literal = table.cell(2, 0)
    literal.text = "Literal {back"
    literal.paragraphs[0].add_run("ground=#D9EAD3}")
    table.cell(2, 1).text = r"Backslash \{background=#D9EAD3}"
    path = tmp_path / "word.docx"
    doc.save(path)
    original = path.read_bytes()

    markdown = _import(path)

    assert path.read_bytes() == original
    assert "**Header** {background=#D9EAD3}" in markdown
    assert "| {background=#123456} |" in markdown
    assert "First paragraph / *Second* {background=#ABCDEF}" in markdown
    cells = [node for node in walk(parse(markdown)) if isinstance(node, ast.TableCell)]
    assert [cell.background for cell in cells[:6]] == [
        "#D9EAD3",
        "#123456",
        "#ABCDEF",
        None,
        None,
        None,
    ]
    assert not cells[1].children
    for cell, expected in zip(
        cells[6:8],
        ["Literal {background=#D9EAD3}", r"Backslash \{background=#D9EAD3}"],
        strict=True,
    ):
        assert cell.background is None
        assert (
            "".join(node.text for node in cell.children if isinstance(node, ast.Text)) == expected
        )


def test_markdown_docx_roundtrip_preserves_cell_colors(tmp_path: Path) -> None:
    source = (
        "| A {background=#D9EAD3} | B |\n"
        "| --- | --- |\n"
        "| {background=#123456} | **Rich** {background=#ABCDEF} |\n"
        r"| Literal \{background=#D9EAD3} | Plain |"
        "\n"
    )
    path = tmp_path / "roundtrip.docx"
    path.write_bytes(convert(source, load_config_from_string("preset: gost-7-32-2017")))

    markdown = _import(path)

    assert "**A** {background=#D9EAD3}" in markdown
    assert "{background=#123456}" in markdown
    assert "**Rich** {background=#ABCDEF}" in markdown
    cells = [node for node in walk(parse(markdown)) if isinstance(node, ast.TableCell)]
    assert [cell.background for cell in cells] == [
        "#D9EAD3",
        None,
        "#123456",
        "#ABCDEF",
        None,
        None,
    ]
    assert r"Literal \{background=#D9EAD3}" in markdown


def test_docx_import_preserves_cell_color_without_styles(tmp_path: Path) -> None:
    doc = Document()
    table = doc.add_table(rows=2, cols=1)
    table.cell(0, 0).text = "Header"
    table.cell(1, 0).text = "Shaded"
    _shade(table.cell(1, 0), val="clear", fill="AABBCC")
    styles_id = next(key for key, rel in doc.part.rels.items() if rel.reltype == RT.STYLES)
    doc.part.drop_rel(styles_id)
    path = tmp_path / "without-styles.docx"
    doc.save(path)

    assert "Shaded {background=#AABBCC}" in _import(path)


def test_docx_import_keeps_fill_after_visible_cell_content(tmp_path: Path) -> None:
    doc = Document()
    table = doc.add_table(rows=2, cols=3)
    for cell, label in zip(table.rows[0].cells, ["Break", "Empty", "Control"], strict=True):
        cell.text = label
    manual_break, empty_run, control = table.rows[1].cells
    manual_break.paragraphs[0].add_run("Line").add_break()
    empty_run.text = "Content"
    empty_run.add_paragraph().add_run()
    control.text = "Before"
    final_paragraph = control.add_paragraph("Inside")
    sdt = OxmlElement("w:sdt")
    content = OxmlElement("w:sdtContent")
    sdt.append(content)
    content.append(final_paragraph._p)
    control._tc.append(sdt)
    for cell in table.rows[1].cells:
        _shade(cell, val="clear", fill="AABBCC")
    path = tmp_path / "cell-end.docx"
    doc.save(path)

    markdown = _import(path)

    assert "Line {background=#AABBCC}" in markdown
    assert "Content {background=#AABBCC}" in markdown
    assert "Before / Inside {background=#AABBCC}" in markdown

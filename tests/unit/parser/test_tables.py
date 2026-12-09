from markdown_gost.core import ast
from markdown_gost.core.parser import parse


def test_basic_table():
    src = "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n"
    doc = parse(src)
    table = doc.children[0]
    assert isinstance(table, ast.Table)
    assert len(table.rows) == 3
    assert table.rows[0].header is True
    assert all(c.header for c in table.rows[0].cells)
    assert table.rows[1].header is False
    assert len(table.rows[0].cells) == 2


def test_table_with_caption():
    src = "| A | B |\n|---|---|\n| 1 | 2 |\n\n: Список продуктов\n"
    doc = parse(src)
    types = [type(c).__name__ for c in doc.children]
    assert types == ["Caption", "Table"]
    cap = doc.children[0]
    assert isinstance(cap, ast.Caption)
    assert cap.target == "table"
    assert cap.text == "Список продуктов"


def test_table_alignment():
    src = "| A | B | C |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n"
    doc = parse(src)
    table = doc.children[0]
    aligns = [c.align for c in table.rows[0].cells]
    assert aligns == ["left", "center", "right"]


def test_table_caption_with_widths_attrs():
    src = (
        "| A | B | C |\n|---|---|---|\n| 1 | 2 | 3 |\n"
        '\n: Список продуктов {widths="20%, 30%, 50%"}\n'
    )
    doc = parse(src)
    cap = doc.children[0]
    assert isinstance(cap, ast.Caption)
    assert cap.target == "table"
    assert cap.text == "Список продуктов"
    assert cap.attrs == {"widths": "20%, 30%, 50%"}


def test_table_caption_widths_and_heights():
    src = (
        "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n"
        '\n: Caption {widths="6cm, auto" heights="auto, 1cm, auto"}\n'
    )
    doc = parse(src)
    cap = doc.children[0]
    assert isinstance(cap, ast.Caption)
    assert cap.attrs == {
        "widths": "6cm, auto",
        "heights": "auto, 1cm, auto",
    }


def test_table_caption_no_attrs_keeps_empty_dict():
    src = "| A | B |\n|---|---|\n| 1 | 2 |\n\n: Без атрибутов\n"
    doc = parse(src)
    cap = doc.children[0]
    assert isinstance(cap, ast.Caption)
    assert cap.text == "Без атрибутов"
    assert cap.attrs == {}


def test_table_cell_background_keeps_inline_formatting_and_alignment():
    doc = parse(
        "| Header {background=#a1b2c3} | **Ready** |\n"
        "|:--|--:|\n"
        r"| **Yes** and `a\|b` {background=#D9EAD3} | {background=#fff2cc} |"
        "\n"
    )
    table = doc.children[0]
    assert isinstance(table, ast.Table)
    header, other_header = table.rows[0].cells
    styled, empty = table.rows[1].cells
    assert (header.background, header.align, header.header) == ("#A1B2C3", "left", True)
    assert other_header.background is None
    assert (styled.background, styled.align, styled.header) == ("#D9EAD3", "left", False)
    assert [type(child) for child in styled.children] == [ast.Strong, ast.Text, ast.InlineCode]
    assert styled.children[1].text == " and "
    assert styled.children[2].code == "a|b"
    assert (empty.background, empty.align, empty.children) == ("#FFF2CC", "right", [])


def test_table_cell_background_is_literal_unless_it_is_a_complete_terminal_attribute():
    literals = [
        r"Yes \{background=#D9EAD3}",
        "Yes &#123;background=#D9EAD3}",
        "Yes {background=#123}",
        "Yes {background=#D9EAD3",
        "Yes{background=#D9EAD3}",
        "Yes {background=#D9EAD3} next",
    ]
    doc = parse("| A |\n|---|\n" + "".join(f"| {text} |\n" for text in literals))
    table = doc.children[0]
    assert isinstance(table, ast.Table)
    cells = [row.cells[0] for row in table.rows[1:]]
    assert all(cell.background is None for cell in cells)
    assert ["".join(child.text for child in cell.children) for cell in cells] == [
        "Yes {background=#D9EAD3}",
        *literals[1:],
    ]


def test_table_cell_background_inside_inline_code_is_literal():
    doc = parse("| A |\n|---|\n| `{background=#D9EAD3}` |\n")
    table = doc.children[0]
    assert isinstance(table, ast.Table)
    cell = table.rows[1].cells[0]
    assert cell.background is None
    assert len(cell.children) == 1
    code = cell.children[0]
    assert isinstance(code, ast.InlineCode)
    assert code.code == "{background=#D9EAD3}"

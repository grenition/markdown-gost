"""Expose markdown-gost semantic structures to Pandoc in a temporary DOCX copy.

The exported numbering table is layout, not a data table. Structural headings
use a custom visual style which Pandoc otherwise treats as ordinary paragraphs.
The author's source file is never modified.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from shutil import copyfileobj
from typing import IO
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree

from .limits import ImportLimits, check_limit

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_NS = {"w": _W, "m": _M}
_RGB = r"[0-9A-Fa-f]{6}"
_BACKGROUND_CONTENT = rf"background=#{_RGB}\}}"
_BACKGROUND = rf"\{{{_BACKGROUND_CONTENT}"
_LITERAL_BACKGROUND = re.compile(rf"{_BACKGROUND}\s*\Z")
_BACKGROUND_SUFFIX = re.compile(rf"(?:^|(?<=\s))({_BACKGROUND})\s*\Z")
_PARAGRAPH_CONTAINERS = {
    f"{{{_W}}}{name}" for name in ("sdt", "sdtContent", "customXml", "ins", "moveTo")
}
_VISIBLE_INLINE_TAGS = (
    *(
        f"{{{_W}}}{name}"
        for name in (
            "t",
            "drawing",
            "pict",
            "sym",
            "noBreakHyphen",
            "footnoteReference",
            "endnoteReference",
        )
    ),
    f"{{{_M}}}oMath",
)


def prepare_pandoc_input(
    source: Path, target: Path, limits: ImportLimits
) -> tuple[Path, str | None]:
    literal_brace = None
    with ZipFile(source) as archive:
        names = set(archive.namelist())
        if "word/document.xml" not in names:
            return source, None
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        document = etree.fromstring(archive.read("word/document.xml"), parser)
        rewritten: dict[str, etree._Element] = {}
        if "word/styles.xml" in names:
            styles = etree.fromstring(archive.read("word/styles.xml"), parser)
            for style in styles.findall("w:style", _NS):
                name = style.find("w:name", _NS)
                if name is not None and name.get(f"{{{_W}}}val") == "MD2GOST Structural Heading":
                    name.set(f"{{{_W}}}val", "heading 1")
                    rewritten["word/styles.xml"] = styles
        changed = False
        for table in document.findall(".//w:tbl", _NS):
            if _unwrap_equation_table(table):
                changed = True
                continue
            for cell in table.iterfind("w:tr/w:tc", _NS):
                paragraphs = list(_cell_paragraphs(cell))
                for paragraph in paragraphs:
                    if location := _find_literal_background(paragraph):
                        node, offset = location
                        literal_brace = literal_brace or f"mdgostbrace{uuid4().hex}"
                        text = node.text or ""
                        node.text = text[:offset] + literal_brace + text[offset + 1 :]
                        changed = True
                if background := _cell_background(cell):
                    _append_background(cell, paragraphs, background)
                    changed = True
        if changed:
            rewritten["word/document.xml"] = document
        if not rewritten:
            return source, None
        expanded_bytes = sum(
            member.file_size for member in archive.infolist() if member.filename not in rewritten
        )
        with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=1) as output:
            for member in archive.infolist():
                with output.open(member.filename, "w") as outgoing:
                    xml = rewritten.get(member.filename)
                    if xml is None:
                        with archive.open(member) as incoming:
                            copyfileobj(incoming, outgoing, length=64 * 1024)
                    else:
                        writer = _XmlWriter(outgoing, limits, expanded_bytes)
                        etree.ElementTree(xml).write(writer, xml_declaration=True, encoding="UTF-8")
                        expanded_bytes += writer.size
    return target, literal_brace


def restore_literal_backgrounds(markdown: str, literal_brace: str) -> str:
    # Pandoc doubles literal backslashes, so escape the brace after conversion.
    trailing_cell_text = (
        rf"{re.escape(literal_brace)}(?={_BACKGROUND_CONTENT}[ \t]*(?:{_BACKGROUND}[ \t]*)?\|)"
    )
    return re.sub(trailing_cell_text, lambda _: r"\{", markdown).replace(literal_brace, "{")


def split_cell_background(text: str) -> tuple[str, str]:
    match = _BACKGROUND_SUFFIX.search(text)
    return (text[: match.start()], match[1]) if match is not None else (text, "")


def _cell_paragraphs(block: etree._Element) -> Iterator[etree._Element]:
    for child in block:
        if child.tag == f"{{{_W}}}p":
            yield child
        elif child.tag in _PARAGRAPH_CONTAINERS:
            yield from _cell_paragraphs(child)


def _find_literal_background(paragraph: etree._Element) -> tuple[etree._Element, int] | None:
    text_nodes = paragraph.findall(".//w:t", _NS)
    match = _LITERAL_BACKGROUND.search("".join(node.text or "" for node in text_nodes))
    if match is None:
        return None
    offset = match.start()
    for node in text_nodes:
        size = len(node.text or "")
        if offset < size:
            return node, offset
        offset -= size
    return None


def _unwrap_equation_table(table: etree._Element) -> bool:
    borders = table.find("w:tblPr/w:tblBorders", _NS)
    if borders is None or any(border.get(f"{{{_W}}}val") != "none" for border in borders):
        return False
    rows = table.findall("w:tr", _NS)
    math = table.findall(".//m:oMath", _NS)
    math_rows = [row for row in rows if row.find(".//m:oMath", _NS) is not None]
    if not math or any(len(row.findall("w:tc", _NS)) != 2 for row in math_rows):
        return False
    text = "".join(table.xpath(".//w:t/text()", namespaces=_NS)).strip()
    if not re.fullmatch(r"\(?[\w.]+\)?", text):
        return False
    parent = table.getparent()
    if parent is None:
        return False
    position = parent.index(table)
    for formula in math:
        paragraph = etree.Element(f"{{{_W}}}p")
        display = etree.SubElement(paragraph, f"{{{_M}}}oMathPara")
        display.append(formula)
        parent.insert(position, paragraph)
        position += 1
    parent.remove(table)
    return True


def _cell_background(cell: etree._Element) -> str | None:
    shading = cell.find("w:tcPr/w:shd", _NS)
    if shading is None:
        return None
    pattern = shading.get(f"{{{_W}}}val")
    if pattern == "clear":
        color_attr, theme_attr = "fill", "themeFill"
    elif pattern == "solid":
        color_attr, theme_attr = "color", "themeColor"
    else:
        return None
    if shading.get(f"{{{_W}}}{theme_attr}") is not None:
        return None
    color = shading.get(f"{{{_W}}}{color_attr}", "")
    return f"#{color.upper()}" if re.fullmatch(_RGB, color) else None


def _has_visible_content(paragraph: etree._Element) -> bool:
    return any(
        node.tag != f"{{{_W}}}t" or (node.text or "").strip()
        for node in paragraph.iter(*_VISIBLE_INLINE_TAGS)
    )


def _append_background(
    cell: etree._Element, paragraphs: list[etree._Element], background: str
) -> None:
    if not paragraphs:
        paragraphs = [etree.SubElement(cell, f"{{{_W}}}p")]
    paragraph = next((p for p in reversed(paragraphs) if _has_visible_content(p)), paragraphs[-1])
    run = etree.SubElement(paragraph, f"{{{_W}}}r")
    text = etree.SubElement(run, f"{{{_W}}}t")
    text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    text.text = f" {{background={background}}}"


class _XmlWriter:
    def __init__(self, stream: IO[bytes], limits: ImportLimits, expanded_bytes: int) -> None:
        self.stream = stream
        self.limits = limits
        self.expanded_bytes = expanded_bytes
        self.size = 0

    def write(self, data: bytes) -> None:
        self.size += len(data)
        check_limit("DOCX member bytes", self.size, self.limits.max_member_bytes)
        check_limit(
            "DOCX expanded bytes", self.expanded_bytes + self.size, self.limits.max_expanded_bytes
        )
        self.stream.write(data)

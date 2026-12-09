from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Mm
from PIL import Image

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.convert import _docx_to_bytes, _render_docx_with_index
from markdown_gost.core.ast import nodes as ast
from markdown_gost.storage.fs import FilesystemStorage


def test_page_image_uses_its_own_section_and_embeds_the_uploaded_asset(tmp_path: Path) -> None:
    image = BytesIO()
    Image.new("RGB", (40, 100), "red").save(image, format="PNG", dpi=(100, 200))
    data = image.getvalue()
    storage = FilesystemStorage(tmp_path)
    storage.put("scan.png", data)
    config = load_config_from_string(
        "preset: gost-7-32-2017\noverrides:\n  page:\n"
        "    size: Letter\n    orientation: landscape\n"
    )
    source = ast.Document(children=[
        ast.Paragraph(children=[ast.Text(text="Before")]),
        ast.PageImage(image=ast.Image(src="scan.png", alt="Scan"), orientation="portrait"),
        ast.Heading(level=1, children=[ast.Text(text="After")]),
        ast.Paragraph(children=[ast.Image(src="scan.png", alt="Ordinary figure")]),
    ])

    document, index = _render_docx_with_index(source, config, storage)

    before, scan, after = document.sections
    assert before.page_width == after.page_width == Inches(11)
    assert before.page_height == after.page_height == Inches(8.5)
    assert before.orientation == after.orientation == WD_ORIENT.LANDSCAPE
    assert before.left_margin == after.left_margin
    assert before.top_margin == after.top_margin
    assert scan.orientation == WD_ORIENT.PORTRAIT
    assert scan.page_width == pytest.approx(Mm(210), abs=320)
    assert scan.page_height == pytest.approx(Mm(297), abs=320)
    assert scan.left_margin == scan.right_margin == scan.top_margin == scan.bottom_margin == 0
    assert not scan.footer._element.xpath(".//w:fldSimple")
    assert after.footer._element.xpath(".//w:fldSimple")
    assert index.total_pages == 3
    assert index.headings[0].page == 3
    assert [entry.number for entry in index.numbered_objects["image"]] == [1]
    assert not any(paragraph.text == "Scan" for paragraph in document.paragraphs)

    (anchor,) = document._element.xpath(".//wp:anchor")
    (extent,) = anchor.xpath("./wp:extent")
    assert int(extent.get("cy")) == scan.page_height
    assert int(extent.get("cx")) / int(extent.get("cy")) == pytest.approx(0.4)
    with ZipFile(BytesIO(_docx_to_bytes(document))) as package:
        media = [entry for entry in package.namelist() if entry.startswith("word/media/")]
        assert any(package.read(entry) == data for entry in media)


def test_page_image_embeds_webp_with_transparency(tmp_path: Path) -> None:
    original = Image.new("RGBA", (100, 40), (255, 0, 0, 255))
    original.paste((0, 0, 0, 0), (0, 0, 10, 10))
    original.save(tmp_path / "scan.webp", lossless=True)
    storage = FilesystemStorage(tmp_path)
    config = load_config_from_string("preset: gost-7-32-2017\n")
    source = ast.Document(children=[
        ast.PageImage(image=ast.Image(src="scan.webp"), orientation="landscape"),
    ])

    document, index = _render_docx_with_index(source, config, storage)

    assert index.total_pages == 1
    with ZipFile(BytesIO(_docx_to_bytes(document))) as package:
        (media,) = [entry for entry in package.namelist() if entry.startswith("word/media/")]
        with Image.open(BytesIO(package.read(media))) as embedded:
            assert embedded.format == "PNG"
            assert embedded.size == original.size
            assert embedded.tobytes() == original.tobytes()

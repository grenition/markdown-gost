from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import ExifTags, Image

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.convert import render_pdf_with_index
from markdown_gost.output.pdf_writer import ping_unoserver
from markdown_gost.storage.fs import FilesystemStorage

pytestmark = pytest.mark.requires_unoserver

_BREAK = "::: {.page-break}\n:::\n\n"


@pytest.mark.parametrize(
    ("source", "page_text", "scan_pages"),
    [
        ("{portrait}", ("",), {1: "portrait"}),
        ("{breaks}{portrait}\n\n{breaks}", ("",), {1: "portrait"}),
        ("{portrait}\n\nAfter", ("", "After\n\n2"), {1: "portrait"}),
        ("Before\n\n{landscape}", ("Before\n\n1", ""), {2: "landscape"}),
        ("{portrait}\n\n{portrait}", ("", ""), {1: "portrait", 2: "portrait"}),
        (
            "Before\n\n{breaks}{portrait}\n\n{breaks}{landscape}\n\n{breaks}After",
            ("Before\n\n1", "", "", "After\n\n4"),
            {2: "portrait", 3: "landscape"},
        ),
        (
            '{portrait}\n\n::: {{.template name="titlepage-mirea-coursework"}}\nyear: "2030"\n'
            ':::\n\nAfter',
            ("", "МОСКВА 2030", "After\n\n3"),
            {1: "portrait"},
        ),
        (
            '{portrait}\n\n::: {{.template name="titlepage-mirea-coursework"}}\nyear: "2030"\n:::',
            ("", "МОСКВА 2030"),
            {1: "portrait"},
        ),
        (
            '::: {{.template name="titlepage-mirea-coursework"}}\nyear: "2030"\n:::\n\n'
            '{portrait}\n\n::: {{.template name="content"}}\n:::\n\n'
            '{landscape}\n\n# After',
            ("МОСКВА 2030", "", "СОДЕРЖАНИЕ", "", "AFTER"),
            {2: "portrait", 4: "landscape"},
        ),
    ],
)
def test_pdf_page_images(
    tmp_path: Path, source: str, page_text: tuple[str, ...], scan_pages: dict[int, str]
) -> None:
    if not ping_unoserver():
        pytest.skip("unoserver is not reachable")
    if not all(shutil.which(command) for command in ("pdftotext", "pdftoppm")):
        pytest.skip("Poppler is not installed")

    portrait = Image.new("RGB", (100, 50), "#cc2244")
    portrait.paste("#2233dd", (0, 0, 20, 10))
    exif = portrait.getexif()
    exif[ExifTags.Base.Orientation] = 6
    portrait.save(tmp_path / "portrait.jpg", exif=exif)
    Image.new("RGB", (100, 40), "#cc2244").save(tmp_path / "landscape.webp", lossless=True)
    markdown = source.format(
        portrait="![Portrait](portrait.jpg){page=portrait}",
        landscape="![Landscape](landscape.webp){page=landscape}",
        breaks=_BREAK * 3,
    )
    pdf, index = render_pdf_with_index(
        markdown, load_config_from_string("preset: gost-7-32-2017\n"),
        storage=FilesystemStorage(tmp_path),
    )
    file = tmp_path / "scan.pdf"
    file.write_bytes(pdf)
    text = subprocess.check_output(["pdftotext", str(file), "-"], text=True)
    pages = [page.strip() for page in text.split("\f")[:-1]]
    assert len(pages) == index.total_pages == len(page_text)
    for i, (page, expected) in enumerate(zip(pages, page_text, strict=True), start=1):
        if i not in scan_pages:
            assert expected in page
            if "МОСКВА 2030" in page:
                assert "ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ" in page
                assert not any(line.strip().isdigit() for line in page.splitlines())
            if "СОДЕРЖАНИЕ" in page:
                assert "AFTER" in page and page.splitlines()[-1] == "3"
            continue
        assert page == ""
        orientation = scan_pages[i]
        raster = tmp_path / f"page-{i}"
        subprocess.run(
            ["pdftoppm", "-f", str(i), "-l", str(i), "-singlefile", "-r", "72", "-png",
             str(file), str(raster)],
            check=True,
        )
        with Image.open(raster.with_suffix(".png")) as image:
            width, height = image.size
            assert sorted((width, height)) == pytest.approx((596, 842), abs=2)
            assert (width < height) == (orientation == "portrait")
            mask = image.convert("RGB").split()[1].point(lambda value: value < 60 and 255)
            bounds = mask.getbbox()
            if orientation == "portrait":
                red, _, blue = image.convert("RGB").getpixel((width * 3 // 4, 10))
                assert blue > red
        assert bounds is not None
        left, top, right, bottom = bounds
        assert (left + right) / 2 == pytest.approx(width / 2, abs=1)
        assert (top + bottom) / 2 == pytest.approx(height / 2, abs=1)
        assert (right - left) / (bottom - top) == pytest.approx(
            0.5 if orientation == "portrait" else 2.5, rel=0.01
        )
        assert min(left, top) <= 1

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.config.units import parse_length
from markdown_gost.convert import convert
from markdown_gost.output.pdf_writer import ping_unoserver
from markdown_gost.templates.titlepage_mirea_coursework.layout import LOGO_HEIGHT_PT, LOGO_WIDTH_PT

pytestmark = pytest.mark.requires_unoserver


_SHORT = (
    "Кафедра примеров",
    "Проектирование и тестирование информационной системы",
    "преподаватель",
)
_LONG = (
    "Кафедра комплексного моделирования и экспериментальных компьютерных исследований",
    "Проектирование информационной системы для регистрации, обработки, проверки "
    "и последующего анализа учебных исследовательских заданий",
    "старший преподаватель кафедры комплексных компьютерных исследований",
)


@pytest.mark.parametrize(("department", "topic", "position"), [_SHORT, _LONG])
def test_coursework_cover_and_logo_are_on_the_first_pdf_page(
    tmp_path: Path, department: str, topic: str, position: str
) -> None:
    if not ping_unoserver():
        pytest.skip("unoserver is not reachable")
    if not all(shutil.which(command) for command in ("pdftotext", "pdftoppm")):
        pytest.skip("Poppler is not installed")

    source = f"""::: {{.template name="titlepage-mirea-coursework"}}
institute: Институт тестирования
department: {department}
subject: Проектирование компьютерных систем
topic: {topic}
student_group: ТЕСТ-01-00
student_name: Студент-Примеров-Экспериментальный А.А.
supervisor_name: Руководитель-Проверяющий Б.Б.
supervisor_position: {position}
year: "2030"
:::

Основной текст.
"""
    config = load_config_from_string("preset: gost-7-32-2017\n")
    file = tmp_path / "coursework.pdf"
    file.write_bytes(convert(source, config, format="pdf"))

    text = subprocess.check_output(["pdftotext", str(file), "-"], text=True)
    cover, body, end = text.split("\f")
    assert not end
    assert "ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ" in cover
    assert "допущена к защите" in cover
    assert "МОСКВА 2030" in cover
    assert "Основной текст." in body
    assert not any(line.strip() == "1" for line in cover.splitlines())

    raster = tmp_path / "cover"
    subprocess.run(
        ["pdftoppm", "-f", "1", "-singlefile", "-r", "144", "-png", str(file), str(raster)],
        check=True,
    )
    with Image.open(raster.with_suffix(".png")) as image:
        red, _, blue = image.convert("RGB").split()
        colored = ImageChops.difference(red, blue).point(lambda value: 255 if value > 35 else 0)

    bounds = colored.getbbox()
    assert bounds is not None
    left, top, right, bottom = bounds
    assert right - left == pytest.approx(LOGO_WIDTH_PT * 2, abs=3)
    assert bottom - top == pytest.approx(LOGO_HEIGHT_PT * 2, abs=3)
    assert top == pytest.approx(parse_length(config.page.margins.top).pt * 2, abs=3)
    crown = colored.crop((left, top, right, top + 5)).getbbox()
    assert crown is not None
    crown_left, _, crown_right, _ = crown
    assert crown_right - crown_left < 12
    assert (crown_left + crown_right) / 2 == pytest.approx((right - left) / 2, abs=3)

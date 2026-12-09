from __future__ import annotations

from hashlib import sha256
from io import BytesIO

import pytest
from docx import Document
from lxml import html
from PIL import Image
from pydantic import ValidationError

from markdown_gost.config.loader import load_config_from_string
from markdown_gost.convert import convert
from markdown_gost.preview import build_preview_model, render_preview_html
from markdown_gost.preview_json import asset_url
from markdown_gost.templates import get_template_schema

NAME = "titlepage-mirea-coursework"
SOURCE = f"""::: {{.template name="{NAME}"}}
institute: Институт тестирования
department: Кафедра примеров
subject: Тестирование
topic: Проверка <отчета>
student_group: ТЕСТ-01-00
student_name: Студент А.А.
supervisor_name: Руководитель Б.Б.
supervisor_position: преподаватель
supervisor_signature_name: Руководитель Б.
year: "2030"
:::

Основной текст.
"""


def test_schema_exposes_editable_fields_and_anonymous_defaults() -> None:
    schema = get_template_schema(NAME)
    assert schema is not None
    metadata = schema.model_json_schema()
    assert metadata["title"] == "Титульный лист курсовой работы РТУ МИРЭА"
    assert metadata["x-category"] == "coursework"
    assert set(metadata["properties"]) == {
        "institute",
        "department",
        "subject",
        "topic",
        "student_group",
        "student_name",
        "supervisor_name",
        "supervisor_position",
        "supervisor_signature_name",
        "year",
    }
    assert not metadata.get("required")
    assert not any(schema().model_dump().values())
    for year in (2030, "2030"):
        assert schema.model_validate({"year": year}).model_dump()["year"] == "2030"
    for year in ("invalid", "0", "0000", "02030", 2030.0, False):
        with pytest.raises(ValidationError):
            schema.model_validate({"year": year})


def test_docx_has_fixed_logo_and_complete_cover() -> None:
    from markdown_gost.templates.titlepage_mirea_coursework import LOGO_KEY, LOGO_PATH

    config = load_config_from_string("preset: gost-7-32-2017\n")
    doc = Document(BytesIO(convert(SOURCE, config)))
    cover = "\n".join(p.text for p in doc.paragraphs)
    expected = [
        "МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ",
        "РТУ МИРЭА",
        "Институт тестирования",
        "Кафедра примеров",
        "ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ",
        "Тестирование",
        "Проверка <отчета>",
        "ТЕСТ-01-00",
        "Студент А.А.",
        "Руководитель Б.Б., преподаватель",
        "Работа допущена к защите",
        "Руководитель Б./",
        "Оценка по итогам защиты",
        "принявших защиту",
        "МОСКВА 2030",
        "Основной текст.",
    ]
    assert [cover.index(line) for line in expected] == sorted(
        cover.index(line) for line in expected
    )
    assert doc.sections[0].different_first_page_header_footer
    assert len(doc._element.xpath('.//w:br[@w:type="page"]')) == 1
    (picture,) = doc.inline_shapes
    (rel_id,) = picture._inline.xpath(".//a:blip/@r:embed")
    assert doc.part.related_parts[rel_id].blob == LOGO_PATH.read_bytes()
    assert f"images/{sha256(LOGO_PATH.read_bytes()).hexdigest()[:32]}" == LOGO_KEY
    with Image.open(LOGO_PATH) as logo:
        assert not logo.info


def test_native_preview_resolves_package_asset_and_escapes_text() -> None:
    from markdown_gost.templates.titlepage_mirea_coursework import LOGO_KEY

    config = load_config_from_string("preset: gost-7-32-2017\n")
    model = build_preview_model(SOURCE, config)
    (cover,) = [block for block in model.pages[0].blocks if block.kind == "title_page"]
    (logo,) = cover.inlines
    assert logo.asset_path == LOGO_KEY
    assert logo.src == asset_url(LOGO_KEY)
    assert model.pages[1].blocks[-1].text == "Основной текст."

    def resolve(asset_key: str) -> str:
        assert asset_key == LOGO_KEY
        return "/test/cached-logo.png"

    root = html.fromstring(render_preview_html(model, asset_resolver=resolve))
    (page,) = root.xpath("//section[@id='page-1']")
    assert "md2gost-page--unnumbered" in page.get("class")
    assert page.xpath(".//img/@src") == ["/test/cached-logo.png"]
    assert "Проверка <отчета>" in page.text_content()
    assert "принявших защиту" in page.text_content()
    assert "МОСКВА 2030" in page.text_content()
    assert "Основной текст." not in page.text_content()


def test_empty_cover_has_one_preview_page_and_blank_form() -> None:
    config = load_config_from_string("preset: gost-7-32-2017\n")
    model = build_preview_model(f'::: {{.template name="{NAME}"}}\n:::\n', config)
    assert model.total_pages == 1
    root = html.fromstring(render_preview_html(model))
    text = root.xpath("string(//article)")
    assert "МОСКВА ____" in text
    assert "Руководитель: ____________________________" in text


def test_coursework_form_on_later_pages_keeps_its_page_number() -> None:
    config = load_config_from_string("preset: gost-7-32-2017\n")
    model = build_preview_model(f"Предисловие.\n\n{SOURCE}", config)
    root = html.fromstring(render_preview_html(model))
    (page,) = root.xpath("//section[@id='page-2']")
    assert page.xpath(".//article")
    assert "md2gost-page--unnumbered" not in page.get("class")

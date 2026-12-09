from dataclasses import dataclass, replace
from math import ceil

from docx.shared import Length

from markdown_gost.config.schema import Page
from markdown_gost.config.units import parse_length
from markdown_gost.render.document_factory import _PAGE_SIZES_PORTRAIT
from markdown_gost.render.paragraph_sizer import Font

LOGO_WIDTH_PT = 107.035
LOGO_HEIGHT_PT = 122.5
LOGO_GAP_PT = 16
FONT_FAMILY = "Times New Roman"
DEFAULT_FONT_PT = 14
DEFAULT_LINE_HEIGHT_PT = 17.4
FOOTER_OFFSET_PT = 22

_MIN_GROUP_GAP_PT = 6
_LAYOUT_BUFFER_PT = 9
_TEXT_WRAP_BUFFER_PT = 2
_TAB_GAP_PT = 12


@dataclass(frozen=True)
class Line:
    text: str
    suffix: str = ""
    underlined: str = ""
    tab: str = ""
    align: str = "center"
    size: float = DEFAULT_FONT_PT
    line_height: float = DEFAULT_LINE_HEIGHT_PT
    gap: float = 0
    bold: bool = False


def _cover_lines(params: dict[str, str]) -> list[Line]:
    values = {key: " ".join(value.split()) for key, value in params.items()}
    supervisor = ", ".join(
        values[key] for key in ("supervisor_name", "supervisor_position") if values[key]
    )
    signature_name = values["supervisor_signature_name"] or values["supervisor_name"]

    return [
        Line(
            "МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ",
            size=11,
            line_height=14.3,
        ),
        Line(
            "ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ",
            size=12,
            line_height=15,
            gap=2,
        ),
        Line(
            "\u00abМИРЭА \u2014 Российский технологический университет\u00bb",
            size=13,
            line_height=16.9,
            gap=17,
            bold=True,
        ),
        Line("РТУ МИРЭА", size=16, line_height=20.8, gap=16, bold=True),
        Line(values["institute"] or "Институт ____________________", gap=37),
        Line(values["department"] or "Кафедра ____________________", gap=1.2),
        Line("ОТЧЕТ ПО КУРСОВОЙ РАБОТЕ", size=16, line_height=20.8, gap=65, bold=True),
        Line(f"по дисциплине \u00ab{values['subject'] or '____________________'}\u00bb", gap=4),
        Line(f"на тему: \u00ab{values['topic'] or '____________________'}\u00bb", gap=4.5),
        Line(
            f"Выполнил студент группы {values['student_group'] or '__________'}",
            tab=values["student_name"] or "____________________",
            align="left",
            gap=27,
        ),
        Line(
            "Руководитель: ",
            underlined=supervisor or "____________________________",
            align="left",
            gap=14,
        ),
        Line(
            "Работа допущена к защите___________(дата)_________/",
            underlined=f" {signature_name}" if signature_name else " ______________",
            suffix="/",
            align="left",
            gap=14,
        ),
        Line("(подпись и ф.и.о. рук-ля)", align="right"),
        Line("Оценка по итогам защиты: __________", align="left", gap=14),
        Line("_______________ / ________________________________________ /", align="left"),
        Line("_______________ / ________________________________________ /", align="left"),
        Line(
            "(подписи, дата, ф.и.о., должность, звание, уч. степень двух преподавателей, "
            "принявших защиту)",
            align="left",
        ),
    ]


def cover_footer(params: dict[str, str]) -> str:
    return f"МОСКВА {params['year'].strip() or '____'}"


def page_content_size(page: Page) -> tuple[Length, Length]:
    width, height = _PAGE_SIZES_PORTRAIT[page.size]
    if page.orientation == "landscape":
        width, height = height, width
    margins = page.margins
    return (
        Length(width - parse_length(margins.left) - parse_length(margins.right)),
        Length(height - parse_length(margins.top) - parse_length(margins.bottom)),
    )


def fit_cover_lines(params: dict[str, str], width: Length, height: Length) -> list[Line]:
    fonts: dict[tuple[int, bool], Font] = {}
    available_width = max(1, width.pt - _TEXT_WRAP_BUFFER_PT)
    content_height = 0.0
    lines = []
    for line in _cover_lines(params):
        key = (int(line.size), line.bold)
        if key not in fonts:
            fonts[key] = Font(FONT_FAMILY, line.bold, False, key[0])
        font = fonts[key]
        text = f"{line.text}{line.underlined}{line.suffix}"
        if line.tab:
            tab_width = font.get_text_width(text + line.tab).pt + _TAB_GAP_PT
            if tab_width > available_width:
                lines.append(replace(line, tab=""))
                content_height += _wrapped_lines(text, font, available_width) * line.line_height
                line = replace(line, text=line.tab, tab="", gap=0, align="right")
                text = line.text
        lines.append(line)
        content_height += _wrapped_lines(text, font, available_width) * line.line_height

    minimum_gap = sum(min(line.gap, _MIN_GROUP_GAP_PT) for line in lines)
    flexible_gap = sum(max(0, line.gap - _MIN_GROUP_GAP_PT) for line in lines)
    available_gap = (
        height.pt
        - FOOTER_OFFSET_PT
        - _LAYOUT_BUFFER_PT
        - LOGO_HEIGHT_PT
        - LOGO_GAP_PT
        - content_height
        - minimum_gap
    )
    ratio = max(0.0, min(1.0, available_gap / flexible_gap))
    return [
        replace(
            line,
            gap=min(line.gap, _MIN_GROUP_GAP_PT) + max(0, line.gap - _MIN_GROUP_GAP_PT) * ratio,
        )
        for line in lines
    ]


def _wrapped_lines(text: str, font: Font, max_width: float) -> int:
    lines = 1
    used = 0.0
    space = font.get_text_width(" ").pt
    for word in text.split():
        width = font.get_text_width(word).pt
        if used and used + space + width > max_width:
            lines += 1
            used = 0.0
        if width > max_width:
            extra = ceil(width / max_width) - 1
            lines += extra
            width -= extra * max_width
        used += (space if used else 0) + width
    return lines

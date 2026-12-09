from collections.abc import Generator

from docx.document import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT, WD_TAB_ALIGNMENT
from docx.shared import Length, Pt
from docx.text.paragraph import Paragraph

from markdown_gost.render.layout_tracker import LayoutState
from markdown_gost.renderable._oxml import create_element
from markdown_gost.renderable.base import Renderable, RenderedInfo
from markdown_gost.renderable.page_break import PageBreak
from markdown_gost.templates import TemplateContext

from . import LOGO_PATH
from .layout import (
    FONT_FAMILY,
    FOOTER_OFFSET_PT,
    LOGO_GAP_PT,
    LOGO_HEIGHT_PT,
    LOGO_WIDTH_PT,
    Line,
    cover_footer,
    fit_cover_lines,
)

_ALIGN = {
    "center": WD_PARAGRAPH_ALIGNMENT.CENTER,
    "left": WD_PARAGRAPH_ALIGNMENT.LEFT,
    "right": WD_PARAGRAPH_ALIGNMENT.RIGHT,
}


class CourseworkTitlePage(Renderable):
    def __init__(
        self, document: Document, params: dict[str, str], *, has_following_blocks: bool
    ) -> None:
        self.document = document
        self.params = params
        self.has_following_blocks = has_following_blocks

    def render(
        self,
        previous_rendered: RenderedInfo | None,
        layout_state: LayoutState,
    ) -> Generator[RenderedInfo]:
        if layout_state.current_page_height:
            yield RenderedInfo(
                PageBreak(self.document).docx_paragraph, layout_state.remaining_page_height
            )

        section = self.document.sections[0]
        if (
            layout_state.page == layout_state.first_content_page
            and not layout_state.current_page_height
        ):
            section.different_first_page_header_footer = True

        logo = self._paragraph(Line(""))
        logo.paragraph_format.line_spacing = 1.0
        logo.paragraph_format.space_after = Pt(LOGO_GAP_PT)
        picture = logo.add_run()
        picture.font.size = Pt(1)
        picture.add_picture(
            str(LOGO_PATH),
            width=Pt(LOGO_WIDTH_PT),
            height=Pt(LOGO_HEIGHT_PT),
        )
        yield RenderedInfo(logo, Length(0))

        for line in fit_cover_lines(self.params, layout_state.max_width, layout_state.max_height):
            paragraph = self._paragraph(line)
            if line.tab:
                paragraph.paragraph_format.tab_stops.add_tab_stop(
                    layout_state.max_width,
                    WD_TAB_ALIGNMENT.RIGHT,
                )
            yield RenderedInfo(paragraph, Length(0))

        page_height = section.page_height or Length(0)
        bottom_margin = section.bottom_margin or Length(0)
        footer_y = Length(page_height - bottom_margin - Pt(FOOTER_OFFSET_PT)).twips
        footer = self._paragraph(Line(cover_footer(self.params)))
        footer._p.get_or_add_pPr().append(
            create_element(
                "w:framePr",
                {
                    "w:w": str(layout_state.max_width.twips),
                    "w:vAnchor": "page",
                    "w:hAnchor": "margin",
                    "w:x": "0",
                    "w:y": str(footer_y),
                    "w:wrap": "notBeside",
                },
            )
        )
        yield RenderedInfo(footer, Length(0))
        if self.has_following_blocks:
            yield RenderedInfo(PageBreak(self.document).docx_paragraph, layout_state.max_height)

    def _paragraph(self, line: Line) -> Paragraph:
        paragraph = Paragraph(create_element("w:p"), self.document)
        paragraph.alignment = _ALIGN[line.align]
        fmt = paragraph.paragraph_format
        fmt.first_line_indent = Pt(0)
        fmt.space_before = Pt(line.gap)
        fmt.space_after = Pt(0)
        fmt.line_spacing = Pt(line.line_height)
        fmt.widow_control = False
        for text, underlined in (
            (line.text, False),
            (line.underlined, True),
            (line.suffix, False),
            (f"\t{line.tab}" if line.tab else "", False),
        ):
            if text:
                run = paragraph.add_run(text)
                run.font.name = FONT_FAMILY
                run.font.size = Pt(line.size)
                run.bold = line.bold
                run.underline = underlined
        return paragraph


def render(params: dict[str, str], context: TemplateContext) -> Renderable:
    return CourseworkTitlePage(
        context.document, params, has_following_blocks=context.has_following_blocks
    )

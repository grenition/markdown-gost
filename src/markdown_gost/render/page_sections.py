from __future__ import annotations

from collections.abc import Mapping

from docx.document import Document
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.oxml.ns import qn
from docx.oxml.section import CT_SectPr
from docx.oxml.text.paragraph import CT_P
from docx.section import Section
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from lxml.etree import _Element

from markdown_gost.renderable._oxml import create_element
from markdown_gost.renderable.page_image import PageImage


def apply_page_image_sections(document: Document, page_images: Mapping[CT_P, PageImage]) -> None:
    body = document._element.body
    assert body is not None and body.sectPr is not None
    normal = body.sectPr
    resumed = normal.clone()
    resumed.start_type = WD_SECTION_START.NEW_PAGE
    resumed.titlePg_val = False
    for numbering in resumed.xpath("./w:pgNumType"):
        numbering.attrib.pop(qn("w:start"), None)

    layouts: dict[str, CT_SectPr] = {}
    previous: _Element | None = None
    layout: CT_SectPr | None = None
    normal_started = False
    drawing_id = document.part.next_id
    for child in list(body):
        if child.tag not in {qn("w:p"), qn("w:tbl")}:
            continue
        image = page_images.get(child) if isinstance(child, CT_P) else None
        if image is not None:
            if previous is not None and layout is not None:
                _end_section(document, previous, layout)
            if image.orientation not in layouts:
                layouts[image.orientation] = _scan_layout(document, image)
            layout = layouts[image.orientation]
            for properties in child.xpath("./w:r/w:drawing/wp:anchor/wp:docPr"):
                properties.set("id", str(drawing_id))
                drawing_id += 1
        else:
            if isinstance(previous, CT_P) and previous in page_images:
                assert layout is not None
                _end_section(document, previous, layout)
                layout = resumed.clone()
                if not normal_started:
                    layout.titlePg_val = normal.titlePg_val
            elif layout is None:
                layout = normal
            normal_started = True
        previous = child

    assert layout is not None
    body.remove(normal)
    body.append(layout.clone())


def _end_section(document: Document, previous: _Element, layout: CT_SectPr) -> None:
    if isinstance(previous, CT_P) and not previous.xpath("./w:pPr/w:framePr"):
        paragraph = previous
    else:
        paragraph = create_element("w:p")
        previous.addnext(paragraph)
        fmt = Paragraph(paragraph, document).paragraph_format
        fmt.space_before = fmt.space_after = Pt(0)
        fmt.line_spacing = Pt(1)
    paragraph.get_or_add_pPr().append(layout.clone())


def _scan_layout(document: Document, image: PageImage) -> CT_SectPr:
    properties: CT_SectPr = create_element("w:sectPr")
    section = Section(properties, document.part)
    section.start_type = WD_SECTION_START.NEW_PAGE
    section.orientation = (
        WD_ORIENT.LANDSCAPE if image.orientation == "landscape" else WD_ORIENT.PORTRAIT
    )
    section.page_width = image.width
    section.page_height = image.height
    section.left_margin = section.right_margin = section.gutter = Pt(0)
    section.top_margin = section.bottom_margin = Pt(0)
    section.header_distance = section.footer_distance = Pt(0)
    section.header.is_linked_to_previous = section.footer.is_linked_to_previous = False
    if document.settings.odd_and_even_pages_header_footer:
        section.even_page_header.is_linked_to_previous = False
        section.even_page_footer.is_linked_to_previous = False
    return properties

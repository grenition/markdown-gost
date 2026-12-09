from __future__ import annotations

from collections.abc import Generator

from docx.document import Document
from docx.parts.image import ImagePart
from docx.shape import InlineShape
from docx.shared import Length, Pt, Twips
from docx.text.paragraph import Paragraph

from markdown_gost.core.ast import nodes as ast
from markdown_gost.image_placeholder import placeholder_copy
from markdown_gost.render.document_factory import page_dimensions
from markdown_gost.render.layout_tracker import LayoutState
from markdown_gost.renderable._oxml import create_element
from markdown_gost.renderable.base import Renderable, RenderedInfo
from markdown_gost.renderable.image import load_picture
from markdown_gost.storage.base import Storage


class PageImage(Renderable):
    def __init__(self, document: Document, node: ast.PageImage, storage: Storage) -> None:
        self.orientation = node.orientation
        width, height = page_dimensions("A4", self.orientation)
        self.width, self.height = Twips(width.twips), Twips(height.twips)
        self._document = document
        self._image = node.image
        self._storage = storage

    def render(
        self,
        previous_rendered: RenderedInfo | None,
        layout_state: LayoutState,
    ) -> Generator[RenderedInfo]:
        paragraph = Paragraph(create_element("w:p"), self._document)
        fmt = paragraph.paragraph_format
        fmt.space_before = fmt.space_after = fmt.first_line_indent = Pt(0)
        fmt.line_spacing = Pt(1)
        picture, loaded = load_picture(paragraph, self._storage, self._image.src, for_page=True)
        inline = picture._inline
        image_id = inline.graphic.graphicData.pic.blipFill.blip.embed
        image_part = paragraph.part.related_parts[image_id]
        assert isinstance(image_part, ImagePart)
        image = image_part.image
        scale = min(self.width / image.px_width, self.height / image.px_height)
        picture.width = Length(max(1, int(scale * image.px_width)))
        picture.height = Length(max(1, int(scale * image.px_height)))
        alt = self._image.alt if loaded else placeholder_copy(self._image.alt)
        if alt:
            inline.docPr.set("descr", alt)
        _anchor_to_page(picture)
        yield RenderedInfo(paragraph, Length(0))


def _anchor_to_page(picture: InlineShape) -> None:
    inline = picture._inline
    extent, *drawing_properties = inline
    anchor = create_element(
        "wp:anchor",
        {
            "distT": "0", "distB": "0", "distL": "0", "distR": "0",
            "simplePos": "0", "relativeHeight": "0", "behindDoc": "0",
            "locked": "0", "layoutInCell": "1", "allowOverlap": "1",
        },
        [
            create_element("wp:simplePos", {"x": "0", "y": "0"}),
            *(
                create_element(
                    f"wp:position{axis}", {"relativeFrom": "page"},
                    [create_element("wp:align", "center")],
                )
                for axis in ("H", "V")
            ),
            extent,
            create_element("wp:wrapNone"),
            *drawing_properties,
        ],
    )
    inline.getparent().replace(inline, anchor)

from dataclasses import asdict

from markdown_gost.preview_json import asset_url
from markdown_gost.templates import PreviewTemplateContext

from . import LOGO_KEY
from .layout import (
    LOGO_GAP_PT,
    LOGO_HEIGHT_PT,
    LOGO_WIDTH_PT,
    cover_footer,
    fit_cover_lines,
    page_content_size,
)


def render_preview(params: dict[str, str], context: PreviewTemplateContext) -> None:
    width, height = page_content_size(context.config.page)
    context.add_block(
        "title_page",
        "",
        style={"page_break_before": True},
        inlines=[
            {
                "kind": "image",
                "alt": "Герб РТУ МИРЭА",
                "src": asset_url(LOGO_KEY),
                "asset_path": LOGO_KEY,
                "width": {"value": LOGO_WIDTH_PT, "unit": "pt"},
                "height": {"value": LOGO_HEIGHT_PT, "unit": "pt"},
            }
        ],
        layout={
            "form_lines": [asdict(line) for line in fit_cover_lines(params, width, height)],
            "logo_gap": LOGO_GAP_PT,
            "footer": cover_footer(params),
        },
    )
    if len(context.document_ast.children) > 1:
        context.add_page_break()

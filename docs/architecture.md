# Architecture

The Markdown parser extends Marko to produce an AST shared by the DOCX
renderer and HTML preview builder. The renderers share numbering,
reference resolution, bibliography, and layout calculations. Each
renderer applies those calculations to its own output.

```
Markdown -> Marko parser -> AST
                            |-> renderable factory -> DOCX -> unoserver -> PDF
                            |-> preview builder -> PreviewDocument -> HTML
```

The DOCX renderer writes paragraphs, tables, and other objects with
python-docx. For PDF output, the engine sends DOCX bytes to LibreOffice
via unoserver over XML-RPC. `docker/entrypoint.sh` starts unoserver in the
container. The HTTP conversion service lives in `grenition/docs-platform`.

The preview builder estimates page breaks using the layout tracker and
FreeType glyph metrics. Font lookup uses fontconfig or the native Windows
font registry. The preview mirrors DOCX rendering decisions such as list
markers and caption spacing. See the [README](../README.md#install) for
font requirements.

## Modules

Paths are relative to `src/markdown_gost/`.

| Path | Role |
|---|---|
| `core/parser/` | Marko extensions and conversion into AST nodes |
| `core/ast/` | AST node types |
| `renderable/` | DOCX rendering for each Markdown construct |
| `render/` | Document assembly, layout, font lookup and measurement, numbering, references, bibliography, and LaTeX to OMML |
| `preview/` | Serializes `PreviewDocument` with page geometry and asset references. `render_preview_html()` renders standalone HTML |
| `output/pdf_writer.py` | XML-RPC client for unoserver |
| `import_/` | Runs Pandoc on DOCX, normalizes Markdown, and extracts images into storage. PDF import first converts to DOCX through unoserver |
| `storage/` | `Storage` protocol and filesystem implementation. Integrators can supply an implementation that resolves image references as object keys |
| `config/` | Pydantic schema and built-in YAML presets for layout, numbering, and captions |
| `templates/` | Registry and schemas for template directives such as university title pages and tables of contents |
| `cli/` | Click commands `convert`, `validate`, and `import` |
| `metrics_compat.py` | No-op metrics when `prometheus_client` is unavailable |

## Tests

- `tests/unit/` covers parsing, renderables, config, and preview.
- `tests/integration/` exercises conversion with tools such as unoserver
  and Pandoc. Unoserver-dependent tests can skip if the server is unreachable.
- `tests/import/` covers golden fixtures, round trips, and optional smoke
  inputs. Use `make import-golden-baseline` to regenerate golden files
  after a reviewed import change.
- `tests/screenshot/` checks DOCX structure and compares rasterized PDF
  output with the committed `expected.pdf` for each case. HTML cases render
  in Chromium and compare with the same PDF. Pixel differences are
  diagnostic by default. The separate HTML calibration check compares
  page layout with reviewed reference thresholds.

`make test-in-docker` runs the full suite in the test image. Review
rendered differences before updating any visual baseline.

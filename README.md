# markdown-gost

Converts Markdown to DOCX and PDF using a GOST 7.32-2017 preset and builds a paginated HTML preview.

- [Markdown syntax](skills/markdown-gost/syntax.md)
- [YAML configuration](docs/config-reference.md)
- [Architecture and tests](docs/architecture.md)

## Install

Use Python 3.13 or later.

```bash
pipx install markdown-gost
```

PDF conversion and PDF import require a running [unoserver](https://github.com/unoconv/unoserver)
with LibreOffice. The client connects to `127.0.0.1:2003` by default.
Set `UNOSERVER_HOST` and `UNOSERVER_PORT` to use another address.

Import also requires Pandoc 2.19 or newer. Put it on `PATH` or set `PANDOC_BINARY`.

Pagination uses installed fonts. On Linux and macOS, install fontconfig and
the fonts used by your config or their substitutes. On Debian or Ubuntu,
install `fontconfig fonts-liberation fonts-dejavu`. On macOS, Homebrew
provides `fontconfig`. Windows can use the native font registry for font
discovery. For PDF conversion on Windows, use WSL or Docker.

`MARKDOWN_GOST_FONT_BACKEND` accepts `auto`, `fc-list`, or `windows`. The
default, `auto`, uses `fc-list` if available and otherwise uses the font
registry on Windows.

The Docker image includes LibreOffice, unoserver, Pandoc, and fonts. The
mounted directory must be writable by the container user to write output.

```bash
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work ghcr.io/grenition/markdown-gost:1.4.0 \
  convert paper.md -o paper.docx
```

## Agent skill

Install the skill with `npx skills add grenition/markdown-gost`, or copy
`skills/markdown-gost` into your agent's skills directory.

## Commands

```bash
markdown-gost convert input.md -o out.docx
markdown-gost convert input.md -o out.pdf
markdown-gost convert input.md -o out.docx --config my.yaml
markdown-gost convert input.md -o out.docx --config gost-7-32-2017
markdown-gost validate input.md
markdown-gost import legacy.docx -o imported.md
markdown-gost import legacy.pdf -o imported.md
```

`convert` and `validate` accept a YAML path or a built-in preset name with
`--config`. A YAML file selects its base with `preset` and changes its
values under `overrides`.

## HTML preview API

```python
from markdown_gost.config.loader import load_config_from_string
from markdown_gost.preview import build_preview_model, render_preview_html

config = load_config_from_string("preset: gost-7-32-2017")
document = build_preview_model("# Introduction", config)
html = render_preview_html(document)
```

Pass a custom `Storage` implementation to the conversion or preview API
to read images from an object store.

## Development

Use Python 3.13 and Poetry 2.x.

```bash
poetry install
make test-unit
make lint typecheck
```

Local integration and screenshot tests need external tools. Run the full
suite in the test image with `make test-in-docker`.

## License

[MIT](LICENSE)

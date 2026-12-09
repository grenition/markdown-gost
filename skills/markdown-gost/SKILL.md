---
name: markdown-gost
description: Convert Markdown to GOST 7.32 formatted DOCX/PDF (Russian academic documents) and import DOCX/PDF back to Markdown. Use when the user writes or converts a GOST thesis/report/practice work, asks about markdown-gost CLI commands, or needs the extended Markdown syntax (attributes, captions, templates, bibliography, appendices).
license: MIT
---

# markdown-gost

Use the CLI to convert Markdown to DOCX or PDF and to import either format.
The [syntax reference](syntax.md) covers attributes, captions, containers
and validation errors.

## CLI

```bash
markdown-gost convert input.md -o out.docx
markdown-gost convert input.md -o out.pdf            # needs unoserver
markdown-gost convert input.md -o out.docx --config my.yaml
markdown-gost convert input.md -o out.docx --config gost-7-32-2017
markdown-gost validate input.md
markdown-gost import legacy.docx -o imported.md      # needs pandoc >= 2.19
markdown-gost import legacy.pdf -o imported.md       # needs pandoc + unoserver
```

For custom formatting, pass a YAML file with `preset: gost-7-32-2017` and
an `overrides` mapping. PDF export and import need a running unoserver.
Set `UNOSERVER_HOST` and `UNOSERVER_PORT` to change the default endpoint
`127.0.0.1:2003`.

## Syntax cheat sheet

````markdown
# Heading {#id}
# Heading {.unnumbered}
# Appendix Title {.appendix}

![Caption](img.png){width=80%}

| A | B |
|---|---|
| 1 | 2 |

: Table caption {widths="50%, 50%"}

```python
print("listing")
```

: Listing caption

Inline math $e^{i\pi} + 1 = 0$, block math below:

$$
\sum_{i=1}^{n} i
$$
{#sum}

Citation [@book], auto-reference [](#sum), [labelled](#sum),
underline [text]{.underline}.

::: {.template name="titlepage-university"}
title: Practice report
:::

::: {.template name="content" depth=3}
:::

::: {.bibliography}
- id: book
  text: Author. Title. City, 2026.
:::

::: {.page-break}
:::
````

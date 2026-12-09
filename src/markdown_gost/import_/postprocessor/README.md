# Import postprocessor

`postprocess` rewrites Pandoc's output as a list of Markdown lines. Pandoc
runs with `--wrap=none`, so line-based rules handle top-level constructs
without parsing and serializing the document. Rewrites of nested lists
and block quotes are outside this model. Preserve fenced code when adding
a rule that scans Pandoc output.

The transformers run in this order.

1. `heading_normalizer` strips leading manual numbers from headings.
2. `unnumbered_heading_detector` adds `{.unnumbered}` to recognized H1 headings.
3. `listing_wrapper` wraps matching monospace ranges if the DOCX scan found any.
4. `html_table_converter` flattens top-level HTML tables to pipe tables.
5. `caption_folder` attaches nearby captions to tables, listings and images.
   It runs after both block converters so those blocks can receive captions.
6. `inline_normalizer` keeps `.underline` and strips other span attributes.

Recoverable transform failures preserve the affected input and increment
`md2gost_import_fallback_total{stage}`. `ImportResult.fallbacks` carries
the same counts for the current import.

See the [import mapping](../../../../docs/import-syntax-mapping.md) for
examples and limits, and the [syntax contract](../../../../skills/markdown-gost/syntax.md)
for the Markdown accepted by the exporter.

# Import golden tests

The harness runs `import_file()` on each case's committed `input.docx`
or `input.pdf`. It prefers the PDF if both are present. It compares the
result with `expected.md` and the extracted image names with the filenames
in `expected_files/`, when present.

Markdown must match exactly except for Pandoc-dependent spaces after
top-level bullet markers and padding inside pipe tables, including the
number of dashes in separators. Those differences are accepted only when
the parsed syntax trees also match. See the [syntax contract](../../../skills/markdown-gost/syntax.md).

## Run

```bash
make test-import-golden
```

The tests skip if Pandoc is unavailable. PDF cases also require a running
unoserver.

## Add a case

1. Create a numbered directory under `tests/import/golden/`.
2. Add a deterministic `generate.py` and use it to create the input fixture.
   Follow the existing generators for DOCX, PDF or OMML math.
3. From the repository root, generate the baseline for that case, using its
   directory name in place of `NN-my-case`.

   ```bash
   MARKDOWN_GOST_UPDATE_IMPORT_GOLDEN=1 poetry run pytest tests/import/golden -v -k NN-my-case
   ```

4. Review the generated Markdown and image names against the input before
   committing them with the fixture. The Markdown may include Pandoc's raw
   output, such as `<!-- -->` between sibling lists.

## Update existing baselines

Get explicit user approval before regenerating existing baselines for a
deliberate import change. `make import-golden-baseline` updates all available
cases, including their `expected_files/` directories. Review the result with
`git diff tests/import/golden` and verify that each change is intentional.

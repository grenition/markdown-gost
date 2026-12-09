# markdown-gost contributor guide

## Repository map

- `src/markdown_gost/` contains the installable Python package.
- `renderable/` and `preview/` inside the package implement DOCX rendering and HTML preview. Keep their layout decisions in sync.
- [skills/markdown-gost](skills/markdown-gost) contains the installable agent skill. Its [syntax reference](skills/markdown-gost/syntax.md) doubles as an executable parser corpus.
- `tests/unit/`, `tests/integration/`, `tests/import/` and `tests/screenshot/` cover the parser and engine, external tools, document import and rendered pages.
- `docker/` contains the engine image and the entrypoint that starts unoserver.

## Development

```bash
make install                # install dependencies and the commit-msg hook
make test-unit
make lint typecheck
make test-integration       # requires unoserver and Pandoc for integration cases
make test-screenshot        # compare rendered pages against baselines
make test-html-calibration  # compare HTML preview against the DOCX references
make test-in-docker         # run pytest in the test image
```

## Change rules

1. For a syntax change, update the reference and acceptance tests first. The corpus test parses every fenced `markdown` example in the reference.
2. The screenshot suite gates merges. If it fails, stop and inspect the rendered diff. Set `MARKDOWN_GOST_UPDATE_BASELINES=1` only for deliberate rendering changes after review.
3. Put GOST layout, numbering and caption rules in the YAML configuration and presets under `src/markdown_gost/config/presets/`.
4. Reference images and logos by path, URL or storage key. Do not embed image payloads.
5. Write tests before implementation. Run unit tests, lint and type checking before finishing.
6. When changing rendering or preset layout, update the matching HTML preview in the same commit. Check list markers, indentation, caption and heading spacing, and inline code. Run `make test-html-calibration`. Regenerate its reference only for deliberate, reviewed changes.

Keep docs, comments, code and commit messages concise. Use conventional commits. The commit hook and PR workflow check commit messages.

## Releases

This repository owns the engine. `grenition/docs-platform` owns the converter HTTP service. For changes that require both, link the leaf issues, release the engine first, then update the platform image pin and run its required checks and full-stack E2E suite.

On a push to `main`, python-semantic-release reads the commits and updates `pyproject.toml`, `__version__` and the Git tag. A `feat` triggers a minor release, `fix` or `perf` a patch, and a breaking change a major release, including at 0.x. Leave version bumps and tags to the release workflow.

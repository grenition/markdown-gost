"""Thin :mod:`subprocess` wrapper around the ``pandoc`` CLI.

Flags are fixed by ``docs/import-syntax-mapping.md`` §1. We deliberately do
**not** depend on ``pypandoc`` — calling the binary directly is one fewer
abstraction to debug, and the binary is shipped via the Docker image (see
``Dockerfile``).
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

from .errors import PandocError
from .limits import ImportLimits, check_limit

DEFAULT_PANDOC_BINARY = "pandoc"
DEFAULT_TIMEOUT_SECONDS = 60
_OUTPUT_CHECK_INTERVAL = 0.05

type _Output = tuple[IO[bytes], str, int]

# Order matches docs/import-syntax-mapping.md §1.
_TO_EXTENSIONS = (
    "markdown_strict",
    "pipe_tables",
    "backtick_code_blocks",
    "tex_math_dollars",
    "raw_tex",
    "bracketed_spans",
)


def _wait_for_output(proc: subprocess.Popen[bytes], timeout: int, *outputs: _Output) -> int:
    deadline = time.monotonic() + timeout
    while True:
        for stream, name, limit in outputs:
            check_limit(name, os.fstat(stream.fileno()).st_size, limit)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(proc.args, timeout)
        try:
            return proc.wait(timeout=min(remaining, _OUTPUT_CHECK_INTERVAL))
        except subprocess.TimeoutExpired:
            continue


def _read_output(output: _Output) -> bytes:
    stream, name, limit = output
    stream.seek(0)
    data = stream.read(limit + 1)
    check_limit(name, len(data), limit)
    return data


def _decode_output(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


@dataclass
class PandocRunner:
    """Run ``pandoc`` against a DOCX file and return the produced markdown.

    The runner is cheap to construct; instantiate per call or hold one
    long-lived instance, both work. Configuration via constructor args wins
    over environment variables, which in turn override the defaults.
    """

    binary: str | None = None
    timeout_seconds: int | None = None
    limits: ImportLimits = field(default_factory=ImportLimits)

    def run(self, docx_path: Path, media_dir: Path) -> str:
        """Convert a checked DOCX. Use ``import_docx`` for untrusted files."""
        if not docx_path.is_file():
            raise PandocError(f"input docx not found: {docx_path}")
        media_dir.mkdir(parents=True, exist_ok=True)

        binary = self.binary or os.environ.get("PANDOC_BINARY", DEFAULT_PANDOC_BINARY)
        timeout = self.timeout_seconds
        if timeout is None:
            raw = os.environ.get("PANDOC_TIMEOUT_SECONDS")
            timeout = int(raw) if raw else DEFAULT_TIMEOUT_SECONDS

        cmd = [
            binary,
            str(docx_path),
            "--from=docx",
            "--to=" + "+".join(_TO_EXTENSIONS),
            f"--extract-media={media_dir}",
            "--wrap=none",
        ]

        try:
            # Files keep capture bounded when an exited wrapper leaves inherited handles open.
            with (
                tempfile.TemporaryFile() as stdout,
                tempfile.TemporaryFile() as stderr,
                subprocess.Popen(cmd, stdout=stdout, stderr=stderr) as proc,
            ):
                output = (stdout, "Pandoc stdout bytes", self.limits.max_markdown_bytes)
                diagnostics_output = (
                    stderr, "Pandoc stderr bytes", self.limits.max_diagnostic_bytes
                )
                try:
                    returncode = _wait_for_output(proc, timeout, output, diagnostics_output)
                except BaseException:
                    proc.kill()
                    proc.wait()
                    raise
                markdown = _decode_output(_read_output(output))
                diagnostics = _decode_output(_read_output(diagnostics_output))

        except FileNotFoundError as exc:
            raise PandocError(
                f"pandoc binary not found: {binary!r} "
                "(install pandoc or set PANDOC_BINARY)"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise PandocError(
                f"pandoc timed out after {timeout}s on {docx_path}"
            ) from exc

        if returncode != 0:
            raise PandocError(
                f"pandoc exited with code {returncode}: "
                f"{diagnostics.strip() or markdown.strip() or '<no output>'}"
            )
        return markdown


__all__ = [
    "DEFAULT_PANDOC_BINARY",
    "DEFAULT_TIMEOUT_SECONDS",
    "PandocError",
    "PandocRunner",
]

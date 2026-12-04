"""Unit tests for :class:`markdown_gost.import_.pandoc_runner.PandocRunner`.

The runner is a thin subprocess wrapper. We mock ``subprocess.Popen`` and verify
that we invoke the right binary with the flags fixed by
``docs/import-syntax-mapping.md`` §1 and that errors / timeouts surface as
:class:`PandocError`.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

import pytest

from markdown_gost.import_ import ImportLimitError, ImportLimits
from markdown_gost.import_.pandoc_runner import (
    DEFAULT_PANDOC_BINARY,
    PandocError,
    PandocRunner,
    _wait_for_output,
)


def _process(run: mock.MagicMock, *, stdout: str = "", stderr: str = "", returncode: int = 0):
    process = mock.MagicMock()
    process.__enter__.return_value = process
    process.wait.return_value = returncode

    def start(*args, **kwargs):
        kwargs["stdout"].write(stdout.encode())
        kwargs["stdout"].flush()
        kwargs["stderr"].write(stderr.encode())
        kwargs["stderr"].flush()
        return process

    run.side_effect = start
    return process


def test_run_invokes_configured_binary_with_required_flags(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    media = tmp_path / "media"

    runner = PandocRunner()
    with mock.patch("markdown_gost.import_.pandoc_runner.subprocess.Popen") as run:
        process = _process(run, stdout="# hi\n")
        markdown = runner.run(docx, media)

    assert markdown == "# hi\n"
    run.assert_called_once()
    cmd: list[str] = run.call_args.args[0]
    assert cmd[0] == DEFAULT_PANDOC_BINARY
    assert str(docx) in cmd
    assert "--from=docx" in cmd
    to_flag = next(c for c in cmd if c.startswith("--to="))
    expected_to_bits = {
        "markdown_strict",
        "pipe_tables",
        "backtick_code_blocks",
        "tex_math_dollars",
        "raw_tex",
        "bracketed_spans",
    }
    assert expected_to_bits.issubset(set(to_flag.removeprefix("--to=").split("+")))
    assert f"--extract-media={media}" in cmd
    assert "--wrap=none" in cmd
    process.wait.assert_called_once()
    assert process.wait.call_args.kwargs["timeout"] > 0


def test_run_respects_env_binary_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANDOC_BINARY", "/usr/local/bin/pandoc-3")
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    runner = PandocRunner()
    with mock.patch("markdown_gost.import_.pandoc_runner.subprocess.Popen") as run:
        _process(run)
        runner.run(docx, tmp_path / "media")
    assert run.call_args.args[0][0] == "/usr/local/bin/pandoc-3"


def test_run_respects_env_timeout_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANDOC_TIMEOUT_SECONDS", "5")
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    runner = PandocRunner()
    with (
        mock.patch("markdown_gost.import_.pandoc_runner.subprocess.Popen") as run,
        mock.patch(
            "markdown_gost.import_.pandoc_runner._wait_for_output", wraps=_wait_for_output
        ) as wait,
    ):
        _process(run)
        runner.run(docx, tmp_path / "media")
    assert wait.call_args.args[1] == 5


def test_run_raises_on_nonzero_exit(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    runner = PandocRunner()
    with mock.patch("markdown_gost.import_.pandoc_runner.subprocess.Popen") as run:
        _process(run, stderr="bad zip", returncode=2)
        with pytest.raises(PandocError) as info:
            runner.run(docx, tmp_path / "media")
    assert "bad zip" in str(info.value)


def test_run_raises_on_timeout(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    runner = PandocRunner(timeout_seconds=1)
    real_popen = subprocess.Popen

    def start_python(*args, **kwargs):
        return real_popen([sys.executable, "-c", "import time; time.sleep(5)"], **kwargs)

    with (
        mock.patch(
            "markdown_gost.import_.pandoc_runner.subprocess.Popen", side_effect=start_python
        ),
        pytest.raises(PandocError, match="timed out after 1s"),
    ):
        runner.run(docx, tmp_path / "media")


def test_run_raises_when_input_missing(tmp_path: Path) -> None:
    runner = PandocRunner()
    with pytest.raises(PandocError):
        runner.run(tmp_path / "nope.docx", tmp_path / "media")


def test_run_creates_media_dir_when_missing(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.write_bytes(b"PK\x03\x04")
    media = tmp_path / "deep" / "media"
    runner = PandocRunner()
    with mock.patch("markdown_gost.import_.pandoc_runner.subprocess.Popen") as run:
        _process(run)
        runner.run(docx, media)
    assert media.is_dir()


def test_run_stops_when_markdown_exceeds_limit(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.touch()
    runner = PandocRunner(limits=ImportLimits(max_markdown_bytes=4))
    real_popen = subprocess.Popen

    def start_python(*args, **kwargs):
        return real_popen([sys.executable, "-c", "print('hello')"], **kwargs)

    with (
        mock.patch(
            "markdown_gost.import_.pandoc_runner.subprocess.Popen", side_effect=start_python
        ),
        pytest.raises(ImportLimitError, match="Pandoc stdout bytes"),
    ):
        runner.run(docx, tmp_path / "media")


def test_run_finishes_when_wrapper_exits_with_inherited_output_open(tmp_path: Path) -> None:
    docx = tmp_path / "in.docx"
    docx.touch()
    release = tmp_path / "release"
    runner = PandocRunner(timeout_seconds=1)
    real_popen = subprocess.Popen
    holder = """
from pathlib import Path
from time import sleep
import sys

for _ in range(50):
    if Path(sys.argv[1]).exists():
        break
    sleep(0.1)
"""
    wrapper = """
import subprocess
import sys

subprocess.Popen([sys.executable, '-c', *sys.argv[1:]])
print('done')
"""

    def start_python(*args, **kwargs):
        return real_popen([sys.executable, "-c", wrapper, holder, str(release)], **kwargs)

    started = time.monotonic()
    try:
        with mock.patch(
            "markdown_gost.import_.pandoc_runner.subprocess.Popen", side_effect=start_python
        ):
            assert runner.run(docx, tmp_path / "media") == "done\n"
        assert time.monotonic() - started < 3
    finally:
        release.touch()

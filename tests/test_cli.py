"""End-to-end tests for the vara command-line interface."""

from __future__ import annotations

from pathlib import Path

import pytest

from vara.cli import main


def test_cli_new_run_log_and_book(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log_path = tmp_path / "cli_match.jsonl"

    assert main(["new", str(log_path)]) == 0
    assert "Created chess match" in capsys.readouterr().out

    assert main(["run", str(log_path), "--steps", "3"]) == 0
    run_out = capsys.readouterr().out
    assert "Ran 3 step(s)." in run_out
    assert "step=3 t=25s" in run_out

    assert main(["log", str(log_path)]) == 0
    log_out = capsys.readouterr().out
    assert "Plays 1. e4" in log_out
    assert "Steps into the hallway" in log_out

    assert main(["book", str(log_path)]) == 0
    book_out = capsys.readouterr().out
    assert "pending" in book_out
    assert "marcus" in book_out


def test_cli_new_refuses_overwrite_without_force(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_path = tmp_path / "existing.jsonl"
    assert main(["new", str(log_path)]) == 0
    capsys.readouterr()

    assert main(["new", str(log_path)]) == 1
    assert "already exists" in capsys.readouterr().err

    assert main(["new", str(log_path), "--force"]) == 0
    assert "Created chess match" in capsys.readouterr().out


def test_cli_run_missing_log_returns_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.jsonl"
    assert main(["run", str(missing)]) == 1
    assert "World log not found" in capsys.readouterr().err

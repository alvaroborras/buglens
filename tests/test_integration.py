"""Integration tests for buglens CLI against fixture projects."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from buglens.cli import app

runner = CliRunner()
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def clean_buglens_dirs() -> None:
    """Remove .buglens directories from fixture projects between tests."""
    for project in FIXTURES.iterdir():
        if project.is_dir():
            buglens_dir = project / ".buglens"
            if buglens_dir.exists():
                import shutil

                shutil.rmtree(buglens_dir)


class TestPassingProject:
    """Tests against the passing_project fixture."""

    def test_exit_code_zero(self) -> None:
        result = runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        assert result.exit_code == 0, f"Expected exit 0, got {result.exit_code}: {result.output}"

    def test_writes_dossier_files(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        json_path = FIXTURES / "passing_project" / ".buglens" / "failures" / "latest.json"
        md_path = FIXTURES / "passing_project" / ".buglens" / "failures" / "latest.md"
        assert json_path.is_file(), f"Missing {json_path}"
        assert md_path.is_file(), f"Missing {md_path}"

    def test_dossier_says_all_tests_passed(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        json_path = FIXTURES / "passing_project" / ".buglens" / "failures" / "latest.json"
        data = json.loads(json_path.read_text())
        assert data["status"] == "no_failures"

    def test_markdown_shows_all_passed(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        md_path = FIXTURES / "passing_project" / ".buglens" / "failures" / "latest.md"
        content = md_path.read_text()
        assert "All tests passed" in content


class TestFailingProject:
    """Tests against the failing_project fixture."""

    def test_exit_code_one(self) -> None:
        result = runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        assert result.exit_code == 1, f"Expected exit 1, got {result.exit_code}: {result.output}"

    def test_dossier_contains_failure(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        json_path = FIXTURES / "failing_project" / ".buglens" / "failures" / "latest.json"
        data = json.loads(json_path.read_text())
        assert data["status"] == "has_failures"
        assert data["failure"] is not None
        assert "test_first_number_empty_input" in data["failure"]["nodeid"]

    def test_reproduction_command_present(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        json_path = FIXTURES / "failing_project" / ".buglens" / "failures" / "latest.json"
        data = json.loads(json_path.read_text())
        cmd = data["failure"]["reproduction_command"]
        assert "pytest" in cmd
        assert "test_first_number_empty_input" in cmd

    def test_failure_has_traceback(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        json_path = FIXTURES / "failing_project" / ".buglens" / "failures" / "latest.json"
        data = json.loads(json_path.read_text())
        assert data["failure"]["traceback"]

    def test_markdown_dossier_readable(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        md_path = FIXTURES / "failing_project" / ".buglens" / "failures" / "latest.md"
        content = md_path.read_text()
        assert "BugLens Failure Dossier" in content
        assert "test_first_number_empty_input" in content


class TestInspect:
    """Tests for the inspect command."""

    def test_inspect_json_dossier(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        json_path = FIXTURES / "failing_project" / ".buglens" / "failures" / "latest.json"
        result = runner.invoke(app, ["inspect", str(json_path)])
        assert result.exit_code == 0

    def test_inspect_markdown_dossier(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        md_path = FIXTURES / "passing_project" / ".buglens" / "failures" / "latest.md"
        result = runner.invoke(app, ["inspect", str(md_path)])
        assert result.exit_code == 0

    def test_inspect_nonexistent_file(self) -> None:
        result = runner.invoke(app, ["inspect", "/nonexistent/path.json"])
        assert result.exit_code == 1


class TestDossierLatest:
    """Tests for the dossier --latest command."""

    def test_dossier_latest_json(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "failing_project")],
        )
        # dossier --latest needs to run from within the project
        result = runner.invoke(
            app,
            [
                "dossier",
                "--latest",
                "--format",
                "json",
                "--project-path",
                str(FIXTURES / "failing_project"),
            ],
        )
        assert result.exit_code == 0

    def test_dossier_latest_no_failures(self) -> None:
        runner.invoke(
            app,
            ["test", "--project-path", str(FIXTURES / "passing_project")],
        )
        result = runner.invoke(
            app,
            [
                "dossier",
                "--latest",
                "--project-path",
                str(FIXTURES / "passing_project"),
            ],
        )
        assert result.exit_code == 1  # "No failures found"

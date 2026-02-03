"""Wraps pytest invocation with --json-report output."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


class PytestResult:
    """Result of a pytest run."""

    def __init__(
        self,
        exit_code: int,
        json_path: Path | None = None,
        stdout: str = "",
        stderr: str = "",
        error: str | None = None,
    ) -> None:
        self.exit_code = exit_code
        self.json_path = json_path
        self.stdout = stdout
        self.stderr = stderr
        self.error = error

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and self.error is None


def find_pytest(project_path: Path) -> str | None:
    """Locate pytest in the project environment.

    Tries the project's venv first, then falls back to system pytest.
    """
    candidates = [
        project_path / ".venv" / "bin" / "pytest",
        project_path / "venv" / "bin" / "pytest",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    # Fall back: search PATH
    import shutil

    found = shutil.which("pytest")
    return found


def run_pytest(
    project_path: Path,
    test_path: str | None = None,
    extra_args: list[str] | None = None,
) -> PytestResult:
    """Run pytest with --json-report in the given project directory.

    Args:
        project_path: Root directory of the project to test.
        test_path: Optional sub-path or nodeid to run specific tests.
        extra_args: Additional pytest arguments.

    Returns:
        PytestResult with exit code, path to JSON report, and captured output.
    """
    if not project_path.is_dir():
        return PytestResult(exit_code=2, error=f"Project path not found: {project_path}")

    pytest_bin = find_pytest(project_path)
    if pytest_bin is None:
        return PytestResult(
            exit_code=2, error="pytest not found in project environment"
        )

    with tempfile.NamedTemporaryFile(
        suffix=".json", prefix="pytest_report_", delete=False
    ) as tmp:
        json_path = Path(tmp.name)

    args = [
        sys.executable,
        "-m",
        "pytest",
        "--json-report",
        f"--json-report-file={json_path}",
        "--json-report-indent=2",
    ]

    if test_path:
        args.append(test_path)

    if extra_args:
        args.extend(extra_args)

    try:
        result = subprocess.run(
            args,
            cwd=str(project_path),
            capture_output=True,
            text=True,
            timeout=120,
        )
        return PytestResult(
            exit_code=result.returncode,
            json_path=json_path,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    except subprocess.TimeoutExpired:
        json_path.unlink(missing_ok=True)
        return PytestResult(exit_code=2, error="pytest timed out after 120 seconds")
    except FileNotFoundError:
        json_path.unlink(missing_ok=True)
        return PytestResult(exit_code=2, error="pytest executable not found")
    except Exception as exc:
        json_path.unlink(missing_ok=True)
        return PytestResult(exit_code=2, error=f"pytest execution failed: {exc}")

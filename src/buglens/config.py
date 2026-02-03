"""Configuration loading for buglens."""

from __future__ import annotations

from pathlib import Path

BUGLENS_DIR = ".buglens"
FAILURES_DIR = "failures"
AUDIT_LOG = "audit.log"
OUTPUT_LATEST_JSON = "latest.json"
OUTPUT_LATEST_MD = "latest.md"
DEFAULT_HOST = "127.0.0.1"


def find_project_root(start: Path | None = None) -> Path | None:
    """Find the project root by searching for pyproject.toml.

    Walks up from `start` (defaults to cwd) until a pyproject.toml is found.
    Returns None if no project root can be determined.
    """
    current = (start or Path.cwd()).resolve()
    for _ in range(50):  # Safety limit
        if (current / "pyproject.toml").is_file():
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent
    return None


def ensure_buglens_dir(project_path: Path) -> Path:
    """Ensure the .buglens/failures directory exists and return its path."""
    failures_dir = project_path / BUGLENS_DIR / FAILURES_DIR
    failures_dir.mkdir(parents=True, exist_ok=True)
    return failures_dir

"""Collects git context — recently changed files — for debugging dossiers."""

from __future__ import annotations

from pathlib import Path


def get_changed_files(project_path: Path) -> list[Path]:
    """Return list of files changed in the working tree.

    Uses GitPython when available, falls back to git CLI, then to empty list.
    Returns paths relative to project_path.
    """
    # Try GitPython first
    try:
        import git

        repo = git.Repo(str(project_path), search_parent_directories=True)
        changed: list[Path] = []
        for item in repo.index.diff(None):
            if item.a_path:
                changed.append(Path(item.a_path))
        # Also include untracked files that might be relevant
        for item in repo.untracked_files:
            changed.append(Path(item))
        return changed
    except Exception:
        pass

    # Fall back to git CLI
    import subprocess

    try:
        result = subprocess.run(
            ["git", "diff", "--name-only"],
            cwd=str(project_path),
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return [Path(p) for p in result.stdout.strip().split("\n") if p]
    except Exception:
        pass

    return []

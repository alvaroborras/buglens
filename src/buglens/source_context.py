"""Collects source code snippets around test failures."""

from __future__ import annotations

from pathlib import Path

from buglens.models import SourceSnippet


def collect_snippets(
    failure_file: Path,
    failure_line: int | None,
    project_path: Path,
) -> list[SourceSnippet]:
    """Collect relevant source snippets for a test failure.

    Args:
        failure_file: The file where the failure occurred (relative to project_path).
        failure_line: The line number of the failure.
        project_path: Root of the project.

    Returns:
        List of SourceSnippet objects with context around the failure.
    """
    snippets: list[SourceSnippet] = []

    # 1. Failing line context
    file_path = project_path / failure_file
    if failure_line is not None:
        snippet = _read_snippet(file_path, failure_line, radius=5, reason="failing line")
        if snippet:
            snippets.append(snippet)

    # 2. Test function context
    if failure_file.name.startswith("test_"):
        test_snippet = _read_snippet(
            file_path, failure_line or 1, radius=15, reason="test function"
        )
        if test_snippet:
            snippets.append(test_snippet)

    # 3. Imported modules — find what the test file imports from the project
    imported = _find_imported_modules(file_path, project_path)
    for imp_path, imp_line in imported:
        snippet = _read_snippet(imp_path, imp_line, radius=10, reason="imported function")
        if snippet:
            snippets.append(snippet)

    return snippets


def _read_snippet(
    file_path: Path,
    target_line: int,
    radius: int = 5,
    reason: str = "source context",
) -> SourceSnippet | None:
    """Read a snippet of source code around a target line.

    Handles edge cases: file not found, line out of range, binary files.
    """
    if not file_path.is_file():
        return None

    # Skip binary files
    if _is_binary(file_path):
        return None

    try:
        content = file_path.read_text()
    except (OSError, UnicodeDecodeError):
        return None

    lines = content.split("\n")
    if not lines:
        return None

    # Clamp target_line to valid range
    target_line = max(1, min(target_line, len(lines)))

    start = max(1, target_line - radius)
    end = min(len(lines), target_line + radius)

    snippet_content = "\n".join(lines[start - 1 : end])

    return SourceSnippet(
        path=file_path,
        start_line=start,
        end_line=end,
        content=snippet_content,
        reason=reason,
    )


def _is_binary(file_path: Path) -> bool:
    """Heuristic check for binary files."""
    try:
        chunk = file_path.read_bytes()[:1024]
        return b"\x00" in chunk
    except OSError:
        return True


def _find_imported_modules(
    test_file: Path,
    project_path: Path,
) -> list[tuple[Path, int]]:
    """Find modules imported by the test file that live inside the project.

    Returns list of (file_path, line_number) tuples.
    """
    if not test_file.is_file():
        return []

    try:
        content = test_file.read_text()
    except (OSError, UnicodeDecodeError):
        return []

    imports: list[tuple[Path, int]] = []

    for line_no, line in enumerate(content.split("\n"), start=1):
        line = line.strip()
        if not line.startswith(("from ", "import ")):
            continue

        # Extract module name from import statement
        module = _extract_module_from_import(line)
        if module is None:
            continue

        # Try to find the module file in the project
        module_file = _resolve_module_path(module, project_path)
        if module_file and module_file.is_file():
            imports.append((module_file, line_no))


    return imports

def _extract_module_from_import(line: str) -> str | None:
    """Extract the top-level module name from an import statement."""
    if line.startswith("from "):
        # from foo.bar import baz
        parts = line.split()
        if len(parts) >= 2:
            return parts[1].split(".")[0]
    elif line.startswith("import "):
        # import foo.bar
        parts = line.split()
        if len(parts) >= 2:
            return parts[1].split(".")[0]
    return None


def _resolve_module_path(module_name: str, project_path: Path) -> Path | None:
    """Resolve a module name to a file path within the project.

    Tries: src/module_name/__init__.py and src/module_name.py
    """
    candidates = [
        project_path / "src" / module_name / "__init__.py",
        project_path / "src" / f"{module_name}.py",
        project_path / module_name / "__init__.py",
        project_path / f"{module_name}.py",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None

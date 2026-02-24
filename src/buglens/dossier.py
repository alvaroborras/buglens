"""Builds structured BugDossier reports in JSON and Markdown formats."""

from __future__ import annotations

import json
from pathlib import Path

from buglens.models import BugDossier, TestFailure


from buglens.models import BugDossier, SourceSnippet, TestFailure


def build_dossier(
    failures: list[TestFailure],
    error_message: str | None = None,
    snippets: list[SourceSnippet] | None = None,
    changed_files: list[Path] | None = None,
) -> BugDossier:
    """Build a BugDossier from parsed test failures.

    Args:
        failures: List of test failures from failure_parser.
        error_message: Optional error message if pytest itself failed.
        snippets: Optional source snippets from source_context.
        changed_files: Optional list of changed files from git_context.

    Returns:
        A BugDossier ready for serialization.
    """
    if error_message:
        return BugDossier(status="error", error_message=error_message)

    if not failures:
        return BugDossier(status="no_failures")

    primary = failures[0]
    suggested = [
        primary.reproduction_command,
        f"pytest {primary.file} -q",
        f"buglens trace {primary.nodeid}",
    ]

    return BugDossier(
        failure=primary,
        status="has_failures",
        snippets=snippets or [],
        changed_files=changed_files or [],
        suggested_next_commands=suggested,
    )


def write_dossier(dossier: BugDossier, output_dir: Path) -> tuple[Path, Path]:
    """Write dossier as latest.json and latest.md in the output directory.

    Args:
        dossier: The BugDossier to write.
        output_dir: Directory to write the files to.

    Returns:
        Tuple of (json_path, md_path).
    """
    json_path = output_dir / "latest.json"
    md_path = output_dir / "latest.md"

    json_path.write_text(dossier.model_dump_json(indent=2))

    md_content = _render_markdown(dossier)
    md_path.write_text(md_content)

    return json_path, md_path


def load_dossier(path: Path) -> BugDossier | None:
    """Load a BugDossier from a JSON file.

    Returns None if the file is missing or invalid.
    """
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
        return BugDossier.model_validate(data)
    except (json.JSONDecodeError, ValueError, OSError):
        return None


def _render_markdown(dossier: BugDossier) -> str:
    """Render a BugDossier as Markdown."""
    lines: list[str] = []

    lines.append("# BugLens Failure Dossier")
    lines.append("")

    if dossier.status == "error":
        lines.append("## Error")
        lines.append("")
        lines.append(dossier.error_message or "Unknown error")
        return "\n".join(lines)

    if dossier.status == "no_failures":
        lines.append("## Status")
        lines.append("")
        lines.append("All tests passed.")
        return "\n".join(lines)

    failure = dossier.failure
    if failure is None:
        lines.append("## Status")
        lines.append("")
        lines.append("No failure data available.")
        return "\n".join(lines)

    lines.append("## Failing test")
    lines.append(f"`{failure.nodeid}`")
    lines.append("")

    lines.append("## Reproduction")
    lines.append(f"```bash\n{failure.reproduction_command}\n```")
    lines.append("")

    lines.append("## Error")
    lines.append(f"```\n{failure.message}\n```")
    lines.append("")

    if failure.traceback:
        lines.append("## Traceback")
        lines.append("```")
        # Truncate very long tracebacks
        tb = failure.traceback
        if len(tb) > 5000:
            tb = tb[:5000] + "\n... (truncated)"
        lines.append(tb)
        lines.append("```")
        lines.append("")

    if dossier.snippets:
        lines.append("## Relevant snippets")
        for snippet in dossier.snippets:
            lines.append(
                f"- `{snippet.path}:{snippet.start_line}-{snippet.end_line}` ({snippet.reason})"
            )
        lines.append("")

    if dossier.changed_files:
        lines.append("## Changed files")
        for f in dossier.changed_files:
            lines.append(f"- `{f}`")
        lines.append("")

    if dossier.suggested_next_commands:
        lines.append("## Suggested next commands")
        for cmd in dossier.suggested_next_commands:
            lines.append(f"```bash\n{cmd}\n```")
        lines.append("")

    return "\n".join(lines)

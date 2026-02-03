"""Parses pytest-json-report output into structured failure data."""

from __future__ import annotations

import json
from pathlib import Path

from buglens.models import TestFailure


def parse_failures(json_path: Path, project_path: Path) -> list[TestFailure]:
    """Extract test failures from a pytest-json-report file.

    Args:
        json_path: Path to the JSON report produced by pytest --json-report.
        project_path: Root of the project (used to compute relative paths).

    Returns:
        List of TestFailure objects, one per failed test.
    """
    if not json_path.is_file():
        return []

    try:
        data = json.loads(json_path.read_text())
    except (json.JSONDecodeError, OSError):
        return []

    failures: list[TestFailure] = []
    tests = data.get("tests", [])

    for test in tests:
        outcome = test.get("outcome", "")
        if outcome not in ("failed", "error"):
            continue

        nodeid = test.get("nodeid", "unknown")
        test_file = _extract_test_file(nodeid, project_path)

        call_info = test.get("call", {})
        message = _format_message(test)
        traceback = _format_traceback(call_info)

        # Extract failing line from traceback
        failing_line = _extract_failing_line(traceback)

        reproduction = f"pytest {nodeid} -q"

        failures.append(
            TestFailure(
                nodeid=nodeid,
                file=test_file,
                line=failing_line,
                message=message,
                traceback=traceback,
                reproduction_command=reproduction,
            )
        )

    return failures


def _extract_test_file(nodeid: str, project_path: Path) -> Path:
    """Extract the file path from a pytest nodeid."""
    parts = nodeid.split("::")
    if parts:
        file_path = Path(parts[0])
        try:
            return file_path.relative_to(project_path)
        except ValueError:
            return file_path
    return Path("unknown")


def _format_message(test: dict[str, object]) -> str:
    """Format a human-readable failure message from test report data."""
    call_info = test.get("call", {})
    crash = call_info.get("crash", {})

    if isinstance(crash, dict):
        msg = crash.get("message", "")
        if msg:
            return str(msg)

    longrepr = call_info.get("longrepr", "")
    if longrepr and isinstance(longrepr, str):
        lines = longrepr.strip().split("\n")
        # Look for assertion error line (starts with "E")
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("E   "):
                return stripped[4:]  # Remove "E   " prefix
        # Fall back to first meaningful line
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith(">"):
                return stripped
        return lines[0].strip() if lines else "Test failed"

    return "Test failed"


def _format_traceback(call_info: dict[str, object]) -> str:
    """Format the traceback from call info."""
    crash = call_info.get("crash", {})
    if isinstance(crash, dict) and crash.get("traceback"):
        return str(crash["traceback"])

    longrepr = call_info.get("longrepr", "")
    return str(longrepr) if longrepr else "No traceback available"


def _extract_failing_line(traceback: str) -> int | None:
    """Extract the line number where the failure occurred from traceback text.

    Looks for the last 'File "…", line N' pattern before the error message.
    """
    import re

    matches = list(re.finditer(r'File\s+".*?",\s*line\s+(\d+)', traceback))
    if matches:
        return int(matches[-1].group(1))
    return None


def parse_summary(json_path: Path) -> dict[str, int]:
    """Extract test result summary counts from the JSON report.

    Returns dict with keys: total, passed, failed, error, skipped.
    """
    if not json_path.is_file():
        return {"total": 0, "passed": 0, "failed": 0, "error": 0, "skipped": 0}

    try:
        data = json.loads(json_path.read_text())
    except (json.JSONDecodeError, OSError):
        return {"total": 0, "passed": 0, "failed": 0, "error": 0, "skipped": 0}

    summary = data.get("summary", {})
    return {
        "total": summary.get("total", 0),
        "passed": summary.get("passed", 0),
        "failed": summary.get("failed", 0),
        "error": summary.get("error", 0),
        "skipped": summary.get("skipped", 0),
    }

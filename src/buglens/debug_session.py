"""Debugpy-based trace mode for capturing test failure context."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from buglens.models import DebugTrace
from buglens.security import validate_binding


def run_debug_trace(
    nodeid: str,
    project_path: Path,
    host: str = "127.0.0.1",
    port: int = 5678,
    locals_depth: int = 2,
    allow_remote: bool = False,
    dangerously_allow_remote: bool = False,
) -> DebugTrace:
    """Run a single test under debugpy and capture locals/frames.

    Args:
        nodeid: pytest nodeid of the test to trace.
        project_path: Root of the project.
        host: Binding address for debugpy.
        port: Port for debugpy.
        locals_depth: Max depth for variable expansion.
        allow_remote: Allow non-localhost binding.
        dangerously_allow_remote: Required for remote access.

    Returns:
        DebugTrace with captured frames and locals.
    """
    # Validate binding
    validated_host = validate_binding(
        host,
        allow_remote=allow_remote,
        dangerously_allow_remote=dangerously_allow_remote,
    )

    # Check debugpy is available
    try:
        import debugpy  # noqa: F401
    except ImportError:
        return DebugTrace(
            nodeid=nodeid,
            error="debugpy required for trace mode; install with: pip install debugpy",
        )

    with tempfile.NamedTemporaryFile(
        suffix=".py", prefix="buglens_trace_", delete=False, mode="w"
    ) as script_file:
        script_path = script_file.name
        script_file.write(_generate_trace_script(nodeid, port, validated_host, locals_depth))

    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(project_path),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            return DebugTrace(
                nodeid=nodeid,
                error=f"Trace failed: {result.stderr[:500]}",
            )

        # Parse the JSON output from the trace script
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if line.startswith("BUGLENS_TRACE:"):
                data = json.loads(line[len("BUGLENS_TRACE:"):])
                return DebugTrace.model_validate(data)

        return DebugTrace(
            nodeid=nodeid,
            error="No trace data captured. The test may not have reached a breakpoint.",
        )
    except subprocess.TimeoutExpired:
        return DebugTrace(nodeid=nodeid, error="Trace timed out after 60 seconds")
    finally:
        Path(script_path).unlink(missing_ok=True)


def _generate_trace_script(
    nodeid: str,
    port: int,
    host: str,
    locals_depth: int,
) -> str:
    """Generate a Python script that runs a test under debugpy and captures locals."""
    return f'''"""Auto-generated debug trace script for buglens."""

import json
import sys

import debugpy

debugpy.listen(({host!r}, {port}))

# Parse nodeid into file and test name
parts = {nodeid!r}.split("::")
test_file = parts[0]
test_name = parts[1] if len(parts) > 1 else None

# Wrap pytest execution to capture failures
import pytest

class TracePlugin:
    def __init__(self):
        self.frames = []
        self.locals = {{}}

    def pytest_exception_interact(self, node, call, report):
        import traceback
        tb = call.excinfo.tb
        frames = []
        while tb is not None:
            frame = tb.tb_frame
            frames.append({{
                "file": frame.f_code.co_filename,
                "line": tb.tb_lineno,
                "function": frame.f_code.co_name,
            }})
            tb = tb.tb_next
        
        self.frames = frames
        
        # Capture locals from the innermost frame
        if call.excinfo.tb is not None:
            f = call.excinfo.tb.tb_frame
            depth = 0
            while f is not None and depth < {locals_depth}:
                for key, val in list(f.f_locals.items()):
                    if not key.startswith("_"):
                        try:
                            self.locals[key] = repr(val)
                        except Exception:
                            self.locals[key] = "<unrepresentable>"
                f = f.f_back
                depth += 1

trace_plugin = TracePlugin()

exit_code = pytest.main(
    [test_file + ("::" + test_name if test_name else ""), "-q", "--no-header"],
    plugins=[trace_plugin],
)

result = {{
    "nodeid": {nodeid!r},
    "frames": trace_plugin.frames,
    "locals": trace_plugin.locals,
}}

print(f"BUGLENS_TRACE:{{json.dumps(result)}}")
sys.exit(exit_code)
'''

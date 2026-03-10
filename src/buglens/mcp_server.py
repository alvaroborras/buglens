"""MCP server exposing buglens debugging tools."""

from __future__ import annotations

from pathlib import Path


from buglens.dossier import load_dossier
from buglens.failure_parser import parse_failures
from buglens.git_context import get_changed_files
from buglens.pytest_runner import run_pytest
from buglens.security import validate_binding


def create_mcp_server(
    host: str = "127.0.0.1",
    port: int = 0,
    allow_remote: bool = False,
    dangerously_allow_remote: bool = False,
) -> object:
    """Create and configure an MCP server with buglens tools.

    Args:
        host: Binding address.
        port: Port number (0 = auto).
        allow_remote: Allow non-localhost binding.
        dangerously_allow_remote: Required for remote access.

    Returns:
        Configured FastMCP server instance.
    """
    validated_host = validate_binding(
        host,
        allow_remote=allow_remote,
        dangerously_allow_remote=dangerously_allow_remote,
    )

    from fastmcp import FastMCP

    mcp = FastMCP(
        name="buglens",
        instructions="Debugging tools for Python test failures.",
        host=validated_host,
        port=port,
    )

    @mcp.tool()
    def run_test(project_path: str, nodeid: str | None = None) -> dict:
        """Run pytest and return structured failure report.

        Args:
            project_path: Path to the project root.
            nodeid: Optional specific test nodeid to run.

        Returns:
            Dict with test results, failures, and summary.
        """
        root = Path(project_path)
        result = run_pytest(root, test_path=nodeid)

        if result.error:
            return {"status": "error", "error": result.error}

        if result.json_path is None or not result.json_path.is_file():
            return {"status": "error", "error": "No JSON report produced"}

        failures = parse_failures(result.json_path, root)
        return {
            "status": "has_failures" if failures else "no_failures",
            "failures": [f.model_dump() for f in failures],
            "exit_code": result.exit_code,
        }

    @mcp.tool()
    def get_latest_failure(project_path: str) -> dict:
        """Return the most recent BugDossier as a dict.

        Args:
            project_path: Path to the project root.

        Returns:
            Dict representation of the latest BugDossier, or status message.
        """
        root = Path(project_path)
        dossier_path = root / ".buglens" / "failures" / "latest.json"
        dossier = load_dossier(dossier_path)

        if dossier is None:
            return {"status": "no_dossier", "message": "No dossier found"}

        return dossier.model_dump()

    @mcp.tool()
    def list_suspect_files(project_path: str) -> dict:
        """Return files most likely related to the latest failure.

        Args:
            project_path: Path to the project root.

        Returns:
            Dict with list of suspect file paths.
        """
        root = Path(project_path)
        changed = get_changed_files(root)
        return {"files": [str(f) for f in changed]}

    @mcp.tool()
    def write_dossier(project_path: str, format: str = "markdown") -> dict:  # noqa: A002
        """Write (or overwrite) the latest dossier and return its path.

        Args:
            project_path: Path to the project root.
            format: Output format, "json" or "markdown".

        Returns:
            Dict with path to written dossier.
        """
        root = Path(project_path)
        dossier_path = root / ".buglens" / "failures" / "latest.json"
        dossier = load_dossier(dossier_path)

        if dossier is None:
            return {"status": "no_dossier", "message": "No dossier found"}

        suffix = "json" if format == "json" else "md"
        output_path = root / ".buglens" / "failures" / f"dossier.{suffix}"

        if format == "json":
            output_path.write_text(dossier.model_dump_json(indent=2))
        else:
            from buglens.dossier import _render_markdown

            output_path.write_text(_render_markdown(dossier))

        return {"status": "written", "path": str(output_path)}

    return mcp


def run_mcp_server(
    host: str = "127.0.0.1",
    port: int = 0,
    allow_remote: bool = False,
    dangerously_allow_remote: bool = False,
) -> None:
    """Start the MCP server and block until interrupted.

    Args:
        host: Binding address.
        port: Port number (0 = auto).
        allow_remote: Allow non-localhost binding.
        dangerously_allow_remote: Required for remote access.
    """
    mcp = create_mcp_server(
        host=host,
        port=port,
        allow_remote=allow_remote,
        dangerously_allow_remote=dangerously_allow_remote,
    )
    mcp.run()

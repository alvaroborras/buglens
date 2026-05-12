"""Typer CLI for buglens — test, inspect, dossier commands."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table

from buglens.config import ensure_buglens_dir, find_project_root
from buglens.dossier import build_dossier, load_dossier, write_dossier
from buglens.failure_parser import parse_failures, parse_summary
from buglens.models import BugDossier
from buglens.pytest_runner import run_pytest

app = typer.Typer(
    name="buglens",
    help="Agent-first Python debugging dossiers from failing tests.",
    no_args_is_help=True,
)

console = Console()


@app.command()
def test(
    project_path: Annotated[
        Path | None,
        typer.Option(
            "--project-path",
            "-p",
            help="Path to the project root (auto-detected from cwd if omitted).",
        ),
    ] = None,
    test_path: Annotated[
        str | None,
        typer.Option(
            "--test-path",
            "-t",
            help="Specific test path or nodeid to run.",
        ),
    ] = None,
    json_only: Annotated[
        bool,
        typer.Option(
            "--json-only",
            help="Only write JSON output (skip Markdown).",
        ),
    ] = False,
    markdown_only: Annotated[
        bool,
        typer.Option(
            "--markdown-only",
            help="Only write Markdown output (skip JSON).",
        ),
    ] = False,
) -> None:
    """Run pytest and produce a structured failure dossier."""
    root = project_path or find_project_root()
    if root is None:
        console.print("[red]Error:[/red] Could not find project root (no pyproject.toml).")
        raise typer.Exit(code=2)

    console.print(f"[bold]Running tests in[/bold] {root}")

    result = run_pytest(root, test_path=test_path)

    if result.error:
        console.print(f"[red]Error:[/red] {result.error}")
        # Try to save partial results
        output_dir = ensure_buglens_dir(root)
        dossier = build_dossier([], error_message=result.error)
        write_dossier(dossier, output_dir)
        raise typer.Exit(code=2)

    if result.json_path is None or not result.json_path.is_file():
        console.print("[red]Error:[/red] No JSON report produced by pytest.")
        raise typer.Exit(code=2)

    failures = parse_failures(result.json_path, root)
    summary = parse_summary(result.json_path)

    # Show summary
    _print_summary(summary)

    # Collect source context and git context for failures
    snippets = []
    changed_files = []
    if failures:
        from buglens.git_context import get_changed_files
        from buglens.source_context import collect_snippets

        primary = failures[0]
        snippets = collect_snippets(primary.file, primary.line, root)
        changed_files = get_changed_files(root)

    dossier = build_dossier(failures, snippets=snippets, changed_files=changed_files)

    output_dir = ensure_buglens_dir(root)
    json_path, md_path = write_dossier(dossier, output_dir)

    if not markdown_only:
        console.print(f"[green]JSON dossier:[/green] {json_path}")
    if not json_only:
        console.print(f"[green]Markdown dossier:[/green] {md_path}")

    if failures:
        raise typer.Exit(code=1)
    raise typer.Exit(code=0)


@app.command()
def inspect(
    path: Annotated[
        Path,
        typer.Argument(help="Path to a .json or .md dossier file."),
    ],
) -> None:
    """Pretty-print a buglens dossier."""
    file_path = path.resolve()

    if not file_path.is_file():
        console.print(f"[red]Error:[/red] File not found: {file_path}")
        raise typer.Exit(code=1)

    if file_path.suffix == ".json":
        dossier = load_dossier(file_path)
        if dossier is None:
            console.print(f"[red]Error:[/red] Invalid dossier file: {file_path}")
            raise typer.Exit(code=1)
        _print_json_dossier(dossier)
    elif file_path.suffix == ".md":
        content = file_path.read_text()
        console.print(Syntax(content, "markdown", theme="monokai"))
    else:
        ext = file_path.suffix
        console.print(
            f"[yellow]Warning:[/yellow] Unknown file format (expected .json or .md, got {ext})"
        )
        raise typer.Exit(code=1)
@app.command()
def dossier(
    latest: Annotated[
        bool,
        typer.Option(
            "--latest",
            help="Use the latest dossier in .buglens/failures/.",
        ),
    ] = False,
    project_path: Annotated[
        Path | None,
        typer.Option(
            "--project-path",
            "-p",
            help="Path to the project root (auto-detected from cwd if omitted).",
        ),
    ] = None,
    format: Annotated[
        str,
        typer.Option(
            "--format",
            "-f",
            help="Output format: json or markdown.",
        ),
    ] = "markdown",
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write output to file instead of stdout.",
        ),
    ] = None,
) -> None:
    """Print or write the latest failure dossier."""
    if not latest:
        console.print("[yellow]Use --latest to print the latest dossier.[/yellow]")
        raise typer.Exit(code=0)

    root = project_path or find_project_root()
    if root is None:
        console.print("[red]Error:[/red] Could not find project root.")
        raise typer.Exit(code=1)

    dossier_path = root / ".buglens" / "failures" / "latest.json"
    dossier_obj = load_dossier(dossier_path)

    if dossier_obj is None:
        console.print("[yellow]No failures found.[/yellow]")
        raise typer.Exit(code=1)

    if dossier_obj.status == "no_failures":
        console.print("[yellow]No failures found.[/yellow]")
        raise typer.Exit(code=1)
    if format == "json":
        content = dossier_obj.model_dump_json(indent=2)
    else:
        from buglens.dossier import _render_markdown

        content = _render_markdown(dossier_obj)

    if output:
        output.write_text(content)
        console.print(f"[green]Dossier written to[/green] {output}")
    else:
        if format == "json":
            console.print(Syntax(content, "json", theme="monokai"))
        else:
            console.print(content)


def _print_summary(summary: dict[str, int]) -> None:
    """Print a rich table of test result summary."""
    table = Table(title="Test Results")
    table.add_column("Status", style="bold")
    table.add_column("Count", justify="right")

    status_styles = {
        "passed": "green",
        "failed": "red",
        "error": "red",
        "skipped": "yellow",
    }

    for key, style in status_styles.items():
        if summary.get(key, 0) > 0:
            table.add_row(key.capitalize(), str(summary[key]), style=style)

    if summary.get("total", 0) > 0:
        table.add_section()
        table.add_row("Total", str(summary["total"]), style="bold")

    console.print(table)




@app.command()
def trace(
    nodeid: Annotated[
        str,
        typer.Argument(help="pytest nodeid of the test to trace."),
    ],
    locals_depth: Annotated[
        int,
        typer.Option(
            "--locals-depth",
            "-d",
            help="Maximum depth for variable expansion.",
        ),
    ] = 2,
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write trace output to file instead of stdout.",
        ),
    ] = None,
    remote: Annotated[
        bool,
        typer.Option(
            "--remote",
            help="Allow remote debugger access (requires --dangerously-allow-remote).",
        ),
    ] = False,
    dangerously_allow_remote: Annotated[
        bool,
        typer.Option(
            "--dangerously-allow-remote",
            hidden=True,
            help="Required for remote debugger access.",
        ),
    ] = False,
) -> None:
    """Run a single test under debugpy and capture locals/frames."""
    root = find_project_root()
    if root is None:
        console.print("[red]Error:[/red] Could not find project root.")
        raise typer.Exit(code=2)

    from buglens.debug_session import run_debug_trace
    from buglens.security import write_audit_log

    console.print(f"[bold]Tracing[/bold] {nodeid}")

    trace_result = run_debug_trace(
        nodeid=nodeid,
        project_path=root,
        locals_depth=locals_depth,
        allow_remote=remote,
        dangerously_allow_remote=dangerously_allow_remote,
    )

    # Write audit log
    write_audit_log(
        str(root / ".buglens"),
        command=f"trace {nodeid}",
        target=nodeid,
        binding="127.0.0.1" if not remote else "0.0.0.0",
    )

    if trace_result.error:
        console.print(f"[red]Error:[/red] {trace_result.error}")
        raise typer.Exit(code=1)

    content = trace_result.model_dump_json(indent=2)
    if output:
        output.write_text(content)
        console.print(f"[green]Trace written to[/green] {output}")
    else:
        console.print(Syntax(content, "json", theme="monokai"))


@app.command()
def mcp(
    port: Annotated[
        int,
        typer.Option(
            "--port",
            "-p",
            help="Port for the MCP server (0 = auto).",
        ),
    ] = 0,
    remote: Annotated[
        bool,
        typer.Option(
            "--remote",
            help="Allow remote access (requires --dangerously-allow-remote).",
        ),
    ] = False,
    dangerously_allow_remote: Annotated[
        bool,
        typer.Option(
            "--dangerously-allow-remote",
            hidden=True,
            help="Required for remote MCP access.",
        ),
    ] = False,
) -> None:
    """Start an MCP server exposing buglens debugging tools."""
    from buglens.mcp_server import run_mcp_server

    host = "0.0.0.0" if dangerously_allow_remote else "127.0.0.1"

    if remote and not dangerously_allow_remote:
        msg = (
            "[red]Error:[/red] Remote access requires --dangerously-allow-remote. "
            "This is a security measure."
        )
        console.print(msg)
        raise typer.Exit(code=1)

    console.print(f"[green]Starting buglens MCP server on {host}:{port or 'auto'}[/green]")
    run_mcp_server(
        host=host,
        port=port,
        dangerously_allow_remote=dangerously_allow_remote,
    )


def _print_json_dossier(dossier: BugDossier) -> None:
    """Pretty-print a BugDossier as JSON with syntax highlighting."""
    content = dossier.model_dump_json(indent=2)
    console.print(Syntax(content, "json", theme="monokai"))


if __name__ == "__main__":
    app()

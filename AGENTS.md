# Agent Instructions — buglens

## Project overview

`buglens` is a CLI + optional MCP server that turns failing Python tests into structured, agent-readable debugging dossiers. It runs pytest, parses failures, collects source context, and produces machine-readable reports that coding agents can consume.

**Tech stack:** Python 3.12+, uv, Typer, Rich, Pydantic, pytest, pytest-json-report, debugpy, GitPython, FastMCP.

## Common commands

- Install dependencies: `uv sync`
- Run tests: `uv run pytest`
- Run linting: `uv run ruff check .`
- Run formatting: `uv run ruff format .`
- Run type checking: `uv run mypy src`
- Run buglens CLI locally: `uv run buglens --help`
- Run buglens against fixture project: `uv run buglens test --project-path tests/fixtures/failing_project`

## Development rules

- Keep changes small and test-driven. Add or update tests for behavior changes.
- Data models live in `src/buglens/models.py`. CLI commands in `src/buglens/cli.py`.
- `pytest_runner.py` wraps pytest invocation; `failure_parser.py` extracts structured data from JSON reports.
- `dossier.py` builds the Markdown/JSON report; `source_context.py` collects relevant code snippets.
- `security.py` enforces local-only debugger binding (127.0.0.1).
- Do not read `.env`, `.env.*`, `secrets/`, or credential files.
- Prefer editing existing modules over introducing new abstractions.

## Repository map

- `src/buglens/` — package source
  - `cli.py` — Typer CLI (`test`, `inspect`, `trace`, `dossier`, `mcp`)
  - `config.py` — configuration loading
  - `models.py` — Pydantic data models (`TestFailure`, `SourceSnippet`, `BugDossier`)
  - `pytest_runner.py` — invokes pytest with `--json-report`
  - `failure_parser.py` — parses `pytest-json-report` output
  - `dossier.py` — builds `latest.json` and `latest.md`
  - `source_context.py` — collects code snippets around failures
  - `debug_session.py` — `debugpy`-based trace mode
  - `git_context.py` — recent git diff / changed files
  - `mcp_server.py` — optional MCP server
  - `security.py` — local-only binding enforcement
- `tests/` — pytest suite
  - `fixtures/` — passing and failing test projects for integration tests
- `.buglens/` — output directory (gitignored)

# buglens — Product Specification

## 1. Product Overview

`buglens` is a CLI and optional MCP server that converts failing Python test output into structured, agent-readable debugging dossiers. It extracts failure context, source snippets, reproduction commands, and environment metadata so that coding agents (Claude Code, Codex CLI, Copilot, Cursor) can debug more effectively.

**Target users:** Python developers using AI coding agents; CI/CD pipelines that want structured failure artifacts; teams debugging test failures at scale.

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     buglens CLI                              │
│  test │ inspect │ trace │ dossier │ mcp                     │
├─────────────────────────────────────────────────────────────┤
│  pytest_runner  │ failure_parser │ dossier │ source_context │
├─────────────────────────────────────────────────────────────┤
│  debug_session  │ git_context    │ security                 │
├─────────────────────────────────────────────────────────────┤
│                  Models (Pydantic)                            │
│  TestFailure │ SourceSnippet │ BugDossier                   │
└─────────────────────────────────────────────────────────────┘
```

### Design principles

- **Deterministic first run**: `buglens test` always produces the same output for the same input.
- **Agent-first output**: every artifact is designed to be consumed by LLMs, not just humans.
- **Security by default**: debugger binds to 127.0.0.1 only; remote access requires explicit opt-in with a warning.
- **No side effects**: test runner does not modify source files, environment, or git state.

## 3. Data Models

```python
from pathlib import Path
from pydantic import BaseModel


class TestFailure(BaseModel):
    nodeid: str
    file: Path
    line: int | None = None
    message: str
    traceback: str
    reproduction_command: str


class SourceSnippet(BaseModel):
    path: Path
    start_line: int
    end_line: int
    content: str
    reason: str  # e.g. "failing line", "imported function", "test function"


class BugDossier(BaseModel):
    failure: TestFailure
    snippets: list[SourceSnippet]
    changed_files: list[Path]
    environment: dict[str, str]
    suggested_next_commands: list[str]
```

## 4. CLI Contract

### `buglens test`

Runs pytest with `--json-report` and writes `.buglens/failures/latest.json` and `.buglens/failures/latest.md`.

- **Input**: none (reads project root via `pyproject.toml` detection)
- **Options**: `--project-path PATH`, `--test-path PATH`, `--json-only`, `--markdown-only`
- **Exit code**: 0 if all tests pass, 1 if any tests fail, 2 if pytest cannot run
- **Output**: structured failure artifacts in `.buglens/failures/`

### `buglens inspect PATH`

Reads and pretty-prints a buglens failure artifact.

- **Input**: path to a `.json` or `.md` dossier
- **Exit code**: 0 on success, 1 on missing/invalid file

### `buglens trace NODEID`

Runs a single test under `debugpy`, pauses near the failure, captures selected locals/frames into JSON.

- **Input**: pytest nodeid (e.g., `tests/test_parser.py::test_handles_empty_input`)
- **Options**: `--locals-depth N` (default 2), `--output PATH`
- **Exit code**: 0 on success, 1 on failure
- **Security**: binds debugpy to 127.0.0.1 unless `--remote` is explicitly passed

### `buglens dossier --latest`

Prints the latest failure dossier in the specified format.

- **Options**: `--latest`, `--format json|markdown` (default markdown), `--output PATH`
- **Exit code**: 0 on success, 1 if no dossier exists

### `buglens mcp`

Starts an MCP server exposing debugging tools.

- **Options**: `--port N` (default from MCP SDK), `--remote` (opt-in, prints security warning)
- **Exit code**: runs until interrupted (SIGINT/SIGTERM)
- **Security**: by default binds to 127.0.0.1; `--remote` requires `--dangerously-allow-remote`

## 5. MCP Tool Signatures (Appendix)

```python
# run_test(project_path: str, nodeid: str | None = None) -> dict
#   Runs pytest and returns structured failure report.

# get_latest_failure(project_path: str) -> dict
#   Returns the most recent BugDossier as a dict.

# read_frame_locals(session_id: str, frame_index: int) -> dict
#   Returns local variables from a debug session frame.

# list_suspect_files(project_path: str) -> list[str]
#   Returns files most likely related to the latest failure.

# write_dossier(project_path: str, format: str = "markdown") -> str
#   Writes (or overwrites) the latest dossier and returns its path.
```

## 6. Security Model

| Access level | Binding | Trigger | Warning |
|-------------|---------|---------|---------|
| Local (default) | 127.0.0.1 | Always | None |
| Remote | 0.0.0.0 | `--remote --dangerously-allow-remote` | Printed to stderr on startup |
| Audit log | N/A | Every debug session | Written to `.buglens/audit.log` |

The audit log records: timestamp, command, debug target, binding address, user. This allows post-hoc review of debugger usage.

**Rationale**: Microsoft's `debugpy` docs warn that listening on a public interface can allow arbitrary code execution in the debugged process. `buglens` must never make remote access easy or accidental.

## 7. Error Handling

| Scenario | Behavior |
|----------|----------|
| No pytest found | Exit code 2, message "pytest not found in project environment" |
| All tests pass | Exit code 0, dossier contains "All tests passed" summary |
| pytest crashes mid-run | Exit code 2, partial results saved if available |
| Invalid nodeid for trace | Exit code 1, message with suggested valid nodeids |
| debugpy not installed | Exit code 2, message "debugpy required for trace mode; install with: pip install debugpy" |
| No failures in latest run | `dossier --latest` reports "No failures found" |
| MCP port already in use | Exit code 1, message with the conflicting port |
| Remote access without opt-in | Refuses to start, prints security warning |

## 8. Integration Test Strategy

Fixture projects live in `tests/fixtures/`:

- `passing_project/` — a minimal Python package where all tests pass
- `failing_project/` — a minimal Python package with one passing test and one failing test (assertion error)
- `import_error_project/` — a project where the test file imports a non-existent module
- `syntax_error_project/` — a project with a syntax error in source code

Each integration test:
1. Runs `buglens test --project-path tests/fixtures/<project>`
2. Asserts correct exit code
3. Asserts `.buglens/failures/latest.json` exists and validates against `BugDossier` model
4. For failing projects, asserts `reproduction_command` runs successfully
5. For passing projects, asserts dossier says "All tests passed"

## 9. Acceptance Criteria

### Phase 1: test and dossier

- [ ] `buglens test` runs pytest with JSON reporting
- [ ] `buglens test` writes `.buglens/failures/latest.json` (valid `BugDossier`)
- [ ] `buglens test` writes `.buglens/failures/latest.md` (human-readable)
- [ ] `buglens dossier --latest` prints the dossier to stdout
- [ ] `buglens inspect .buglens/failures/latest.json` pretty-prints the dossier
- [ ] Passing tests produce a dossier with "All tests passed"
- [ ] Failing tests produce a dossier with `reproduction_command`, `traceback`, `nodeid`, `file`, `line`

### Phase 2: source context and git

- [ ] Dossier includes source snippets for: failing line, test function, imported function
- [ ] Dossier includes `changed_files` from `git diff --name-only`
- [ ] `source_context.py` handles edge cases: file not found, line out of range, binary files

### Phase 3: trace and MCP

- [ ] `buglens trace NODEID` launches debugpy and captures locals
- [ ] `buglens mcp` starts an MCP server with all 5 tools
- [ ] MCP server binds to 127.0.0.1 by default
- [ ] `--remote --dangerously-allow-remote` enables remote binding with warning
- [ ] Audit log is written for every debug session

## 10. Phased Task Breakdown

| Phase | Tasks | Deliverable |
|-------|-------|-------------|
| 1 | `models.py`, `pytest_runner.py`, `failure_parser.py`, `dossier.py`, `cli.py` (`test`, `dossier`, `inspect`), fixture projects, integration tests | `buglens test` + `buglens dossier --latest` work end-to-end |
| 2 | `source_context.py`, `git_context.py`, fixture projects updated, unit tests | Snippets and changed files in dossier |
| 3 | `debug_session.py`, `security.py`, `mcp_server.py`, `cli.py` (`trace`, `mcp`), audit log | Debug trace and MCP server |

## 11. Example Dossier Output

```markdown
# BugLens Failure Dossier

## Failing test
tests/test_parser.py::test_handles_empty_input

## Reproduction
pytest tests/test_parser.py::test_handles_empty_input -q

## Error
AssertionError: expected [], got None

## Relevant snippets
- tests/test_parser.py:10-25 (test function)
- src/my_package/parser.py:40-75 (imported function — failing line 52)

## Changed files
- src/my_package/parser.py

## Suggested next commands
pytest tests/test_parser.py::test_handles_empty_input -q
pytest tests/test_parser.py -q
buglens trace tests/test_parser.py::test_handles_empty_input
```

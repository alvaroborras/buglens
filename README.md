# buglens

Agent-first Python debugging dossiers from failing tests.

`buglens` turns failing pytest output into structured, agent-readable debugging dossiers. It extracts failure context, source snippets, reproduction commands, and environment metadata so that coding agents (Claude Code, Codex CLI, Copilot, Cursor) can debug more effectively.

## Installation

```bash
pip install buglens
```

Or with uv:

```bash
uv add buglens
```

## Quick Start

```bash
# Run tests and produce a failure dossier
buglens test

# View the latest failure dossier
buglens dossier --latest

# Pretty-print a dossier file
buglens inspect .buglens/failures/latest.json

# Debug-trace a specific test
buglens trace tests/test_parser.py::test_handles_empty_input

# Start the MCP server for agent integration
buglens mcp
```

## Commands

### `buglens test`

Runs pytest with JSON reporting and writes structured failure artifacts.

```bash
buglens test                          # Auto-detect project root
buglens test --project-path ./myproj  # Specify project path
buglens test --test-path tests/test_foo.py  # Run specific tests
buglens test --json-only              # Skip Markdown output
buglens test --markdown-only          # Skip JSON output
```

**Output:** `.buglens/failures/latest.json` and `.buglens/failures/latest.md`

**Exit codes:**
- `0` — all tests pass
- `1` — one or more tests fail
- `2` — pytest cannot run (not found, timed out, etc.)

### `buglens inspect PATH`

Pretty-prints a buglens dossier file.

```bash
buglens inspect .buglens/failures/latest.json
buglens inspect .buglens/failures/latest.md
```

### `buglens dossier --latest`

Prints the latest failure dossier in the specified format.

```bash
buglens dossier --latest                  # Markdown (default)
buglens dossier --latest --format json    # JSON
buglens dossier --latest --output report.md  # Write to file
```

### `buglens trace NODEID`

Runs a single test under `debugpy`, pauses near the failure, and captures selected locals and stack frames as JSON.

```bash
buglens trace tests/test_parser.py::test_handles_empty_input
buglens trace tests/test_parser.py::test_handles_empty_input --locals-depth 3
buglens trace tests/test_parser.py::test_handles_empty_input --output trace.json
```

**Security:** Debugger binds to `127.0.0.1` by default. Remote access requires `--remote --dangerously-allow-remote`.

### `buglens mcp`

Starts an MCP server exposing debugging tools for AI coding agents.

```bash
buglens mcp                   # Local only (127.0.0.1)
buglens mcp --port 9000       # Specific port
buglens mcp --remote --dangerously-allow-remote  # Remote access (with warning)
```

## Dossier Format

### JSON (`latest.json`)

```json
{
  "failure": {
    "nodeid": "tests/test_parser.py::test_handles_empty_input",
    "file": "tests/test_parser.py",
    "line": 15,
    "message": "assert None == []",
    "traceback": "def test_first_number_empty_input():...",
    "reproduction_command": "pytest tests/test_parser.py::test_handles_empty_input -q"
  },
  "status": "has_failures",
  "snippets": [
    {
      "path": "tests/test_parser.py",
      "start_line": 10,
      "end_line": 20,
      "content": "...",
      "reason": "test function"
    }
  ],
  "changed_files": ["src/mypackage/parser.py"],
  "environment": {},
  "suggested_next_commands": [
    "pytest tests/test_parser.py::test_handles_empty_input -q",
    "pytest tests/test_parser.py -q",
    "buglens trace tests/test_parser.py::test_handles_empty_input"
  ]
}
```

### Markdown (`latest.md`)

```markdown
# BugLens Failure Dossier

## Failing test
`tests/test_parser.py::test_first_number_empty_input`

## Reproduction
```bash
pytest tests/test_parser.py::test_first_number_empty_input -q
```

## Error
```
assert None == []
```

## Traceback
```
...
```

## Relevant snippets
- `tests/test_parser.py:10-20` (test function)
- `src/mypackage/__init__.py:1-21` (imported function)

## Changed files
- `src/mypackage/__init__.py`

## Suggested next commands
...
```

## Security Model

| Access level | Binding  | Trigger                              | Warning        |
|-------------|----------|--------------------------------------|----------------|
| Local       | 127.0.0.1 | Always                               | None           |
| Remote      | 0.0.0.0  | `--remote --dangerously-allow-remote` | Printed to stderr |

Every debug session writes an audit entry to `.buglens/audit.log` with timestamp, command, target, binding address, and user.

## MCP Tools

When running `buglens mcp`, the following tools are exposed:

- **`run_test`** — Run pytest and return structured failure report
- **`get_latest_failure`** — Return the most recent BugDossier
- **`list_suspect_files`** — Return files most likely related to the latest failure
- **`write_dossier`** — Write the latest dossier to disk

## Development

```bash
# Install dependencies
uv sync

# Run tests
uv run pytest

# Lint
uv run ruff check .

# Format
uv run ruff format .

# Type check
uv run mypy src
```

## License

MIT

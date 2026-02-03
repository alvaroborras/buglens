"""Pydantic data models for buglens."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class TestFailure(BaseModel):
    """Structured representation of a single test failure."""

    nodeid: str
    file: Path
    line: int | None = None
    message: str
    traceback: str
    reproduction_command: str


class SourceSnippet(BaseModel):
    """A snippet of source code with context metadata."""

    path: Path
    start_line: int
    end_line: int
    content: str
    reason: str  # e.g. "failing line", "imported function", "test function"


class BugDossier(BaseModel):
    """Complete debugging dossier for a test failure."""

    failure: TestFailure | None = None
    status: str = "no_failures"  # "has_failures" | "no_failures" | "error"
    snippets: list[SourceSnippet] = Field(default_factory=list)
    changed_files: list[Path] = Field(default_factory=list)
    environment: dict[str, str] = Field(default_factory=dict)
    suggested_next_commands: list[str] = Field(default_factory=list)
    error_message: str | None = None


class DebugTrace(BaseModel):
    """Result of a debugpy trace session."""

    nodeid: str
    frames: list[dict[str, Any]] = Field(default_factory=list)
    locals: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

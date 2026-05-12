"""Security enforcement for buglens debugger binding."""

from __future__ import annotations

import sys
from datetime import UTC

SECURITY_WARNING = (
    "WARNING: Remote debugger access enabled. This allows arbitrary code execution in the debugged process. Only use on trusted networks."  # noqa: E501
)


class SecurityError(Exception):
    """Raised when a security policy is violated."""


def validate_binding(
    host: str,
    allow_remote: bool = False,
    dangerously_allow_remote: bool = False,
) -> str:
    """Validate and normalize the debugger binding address.

    Args:
        host: Requested binding address.
        allow_remote: If True, allows non-localhost binding.
        dangerously_allow_remote: Must be True to enable remote access.

    Returns:
        Normalized binding address.

    Raises:
        SecurityError: If remote access is requested without proper opt-in.
    """
    if host in ("127.0.0.1", "localhost", "::1"):
        return host

    if host in ("0.0.0.0", "::", "") or not host.startswith("127."):
        if not dangerously_allow_remote:
            raise SecurityError(
                "Remote debugger access requires --remote --dangerously-allow-remote. This is a security measure to prevent arbitrary code execution."  # noqa: E501
            )
        print(SECURITY_WARNING, file=sys.stderr)
        return host
    return host


def write_audit_log(
    log_dir: str,
    command: str,
    target: str,
    binding: str,
    user: str | None = None,
) -> None:
    """Write an audit log entry for a debug session.

    Args:
        log_dir: Path to .buglens directory.
        command: The CLI command that triggered the debug session.
        target: The debug target (e.g., nodeid).
        binding: The binding address used.
        user: Optional user identifier.
    """
    import os
    from datetime import datetime
    from pathlib import Path

    log_path = Path(log_dir) / "audit.log"
    timestamp = datetime.now(tz=UTC).isoformat()
    user_info = user or os.environ.get("USER", "unknown")

    entry = f"[{timestamp}] command={command} target={target} binding={binding} user={user_info}\n"

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a") as f:
        f.write(entry)

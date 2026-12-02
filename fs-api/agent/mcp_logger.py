"""Structured Audit Logging for MCP Agent and Tool Calling.

Records every tool interaction, approval lifecycle event, step count, and execution outcome
with correlation IDs and timestamps. Never logs sensitive credentials, passwords, or tokens.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import threading
from typing import Any


@dataclass
class MCPLogEntry:
    """Audit log entry capturing a single agent or tool event."""
    timestamp: str
    correlation_id: str
    user_id: int | None
    event_type: str  # "tool_call", "approval_requested", "approval_granted", "approval_rejected", "step_limit_reached", "error"
    tool_name: str | None = None
    duration_ms: float | None = None
    status: str = "success"  # "success", "interrupted", "error", "rejected"
    details: dict[str, Any] | None = None


# Thread-safe in-memory log buffer (stores last 500 entries)
_log_buffer: list[MCPLogEntry] = []
_buffer_lock = threading.Lock()
MAX_LOG_ENTRIES = 500


def log_event(
    correlation_id: str,
    event_type: str,
    user_id: int | None = None,
    tool_name: str | None = None,
    duration_ms: float | None = None,
    status: str = "success",
    details: dict[str, Any] | None = None,
) -> MCPLogEntry:
    """Record an audit event into the structured log buffer."""
    now_iso = datetime.now(timezone.utc).isoformat()
    # Sanitize details: strip any accidentally passed secrets
    clean_details: dict[str, Any] = {}
    if details:
        for k, v in details.items():
            k_lower = k.lower()
            if any(s in k_lower for s in ("password", "token", "secret", "authorization", "api_key")):
                clean_details[k] = "[REDACTED]"
            else:
                clean_details[k] = v

    entry = MCPLogEntry(
        timestamp=now_iso,
        correlation_id=correlation_id,
        user_id=user_id,
        event_type=event_type,
        tool_name=tool_name,
        duration_ms=duration_ms,
        status=status,
        details=clean_details if clean_details else None,
    )

    with _buffer_lock:
        _log_buffer.append(entry)
        if len(_log_buffer) > MAX_LOG_ENTRIES:
            _log_buffer.pop(0)

    return entry


def get_recent_logs(
    correlation_id: str | None = None,
    user_id: int | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Retrieve filtered log entries as dictionaries."""
    with _buffer_lock:
        entries = list(_log_buffer)

    if correlation_id:
        entries = [e for e in entries if e.correlation_id == correlation_id]
    if user_id is not None:
        entries = [e for e in entries if e.user_id == user_id]

    entries.reverse()
    return [asdict(e) for e in entries[:limit]]


def clear_logs() -> None:
    """Clear all audit logs (used for test isolation)."""
    with _buffer_lock:
        _log_buffer.clear()

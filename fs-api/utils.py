from datetime import datetime, timedelta, timezone
from typing import Any

# Fixed SLA policies (continuous calendar hours including weekends)
SLA_DURATIONS_HOURS: dict[str, int] = {
    "high": 4,
    "medium": 24,
    "low": 72,
}


def build_welcome_message(app_title: str) -> str:
    """Return the application welcome message."""
    return f"Hello! Welcome to the {app_title} project."


def _normalize_enum_value(value: Any) -> str:
    """Normalize an enum value or string using the existing behavior."""
    return value.value if hasattr(value, "value") else str(value).lower()


def _ensure_utc(dt: datetime) -> datetime:
    """Attach UTC timezone information only when a datetime is naive."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def calculate_sla_deadline(created_at: datetime, priority: Any) -> datetime:
    """Calculate the SLA deadline in UTC given a creation timestamp and priority.

    SLA Durations:
    - High: 4 hours
    - Medium: 24 hours
    - Low: 72 hours (fallback default)
    """
    priority_str = _normalize_enum_value(priority)
    hours = SLA_DURATIONS_HOURS.get(priority_str, 72)
    return created_at + timedelta(hours=hours)


def is_ticket_overdue(
    sla_deadline: datetime,
    status: Any,
    current_time: datetime | None = None,
) -> bool:
    """Dynamically evaluate whether an active ticket has reached or exceeded its SLA deadline.

    Resolved and closed tickets are never classified as actively overdue.
    """
    status_str = _normalize_enum_value(status)
    if status_str in ("resolved", "closed"):
        return False

    now = current_time or datetime.now(timezone.utc)
    deadline = _ensure_utc(sla_deadline)
    return now >= deadline

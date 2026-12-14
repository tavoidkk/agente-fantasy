"""Shared, server-side time formatting for every live counter in the dashboard.

All counters are derived from an ISO timestamp supplied by the server. The
browser only subtracts a server/client offset; it never trusts its own clock.
"""

from __future__ import annotations

from datetime import datetime, timezone


def _parse(value: str | datetime | None) -> datetime | None:
    if isinstance(value, datetime):
        result = value
    else:
        try:
            result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
    return result.replace(tzinfo=timezone.utc) if result.tzinfo is None else result


def seconds_until(target: str | datetime | None,
                  now: str | datetime | None = None) -> int | None:
    """Return whole seconds between ``now`` and ``target`` (UTC), or None."""
    end = _parse(target)
    if end is None:
        return None
    start = _parse(now) if now is not None else datetime.now(timezone.utc)
    if start is None:
        start = datetime.now(timezone.utc)
    return int((end - start).total_seconds())


def format_duration(seconds: int | float | None) -> str:
    """Format a positive duration as ``hh:mm:ss`` or ``X d hh:mm:ss``.

    Negative and missing values never render a fake clock: callers use the
    explicit ``expired``/``invalid`` labels in :func:`format_countdown`.
    """
    if seconds is None:
        return "--:--:--"
    total = max(0, int(seconds))
    days, remainder = divmod(total, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    clock = f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{days} d {clock}" if days >= 1 else clock


def format_countdown(target: str | datetime | None,
                     now: str | datetime | None = None,
                     expired: str = "Disponible",
                     invalid: str = "Sin dato") -> str:
    """Human-readable countdown anchored on server time."""
    seconds = seconds_until(target, now)
    if seconds is None:
        return invalid
    if seconds <= 0:
        return expired
    return format_duration(seconds)

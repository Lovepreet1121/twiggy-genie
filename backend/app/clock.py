"""One place for 'what time is it now'. Tests replace now() to jump forward in time."""
from datetime import datetime, timezone


def now() -> datetime:
    """Current time in UTC, without timezone info (simple and works with every database)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    return None if dt is None else dt.isoformat(timespec="seconds") + "Z"

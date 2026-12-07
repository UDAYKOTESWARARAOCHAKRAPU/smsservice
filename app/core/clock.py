"""All timestamps are naive UTC. Use these helpers instead of datetime.now()."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    # MongoDB stores milliseconds, so drop the rest to keep values round-trip equal.
    now = datetime.now(UTC).replace(tzinfo=None)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(UTC).replace(tzinfo=None)

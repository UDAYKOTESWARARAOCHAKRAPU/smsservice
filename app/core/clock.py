"""All timestamps are naive UTC. Use these helpers instead of datetime.now()."""

import threading
import time
from datetime import UTC, datetime

_seq_lock = threading.Lock()
_last_seq = 0


def next_seq() -> int:
    """A strictly increasing number, used to order records created in the same millisecond."""
    global _last_seq
    with _seq_lock:
        _last_seq = max(time.time_ns(), _last_seq + 1)
        return _last_seq


def utcnow() -> datetime:
    # MongoDB stores milliseconds, so drop the rest to keep values round-trip equal.
    now = datetime.now(UTC).replace(tzinfo=None)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(UTC).replace(tzinfo=None)

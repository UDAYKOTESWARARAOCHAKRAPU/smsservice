from datetime import UTC, datetime, timedelta, timezone

from app.core.clock import next_seq, to_naive_utc, utcnow


def test_next_seq_strictly_increases():
    values = [next_seq() for _ in range(1000)]
    assert values == sorted(values) and len(set(values)) == 1000


def test_utcnow_is_naive_and_millisecond():
    now = utcnow()
    assert now.tzinfo is None and now.microsecond % 1000 == 0


def test_to_naive_utc():
    ist = timezone(timedelta(hours=5, minutes=30))
    assert to_naive_utc(datetime(2026, 12, 7, 10, 0, tzinfo=ist)) == datetime(2026, 12, 7, 4, 30)
    assert to_naive_utc(datetime(2026, 12, 7, 4, 30, tzinfo=UTC)) == datetime(2026, 12, 7, 4, 30)
    assert to_naive_utc(datetime(2026, 12, 7, 4, 30)) == datetime(2026, 12, 7, 4, 30)

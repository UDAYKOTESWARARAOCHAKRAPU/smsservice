from app.core.rate_limit import RateLimiter


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_denies():
    limiter = RateLimiter(3, 60, clock=FakeClock())
    assert [limiter.hit("k") for _ in range(4)] == [True, True, True, False]


def test_window_slides():
    clock = FakeClock()
    limiter = RateLimiter(3, 60, clock=clock)
    for _ in range(3):
        limiter.hit("k")
    clock.now = 59.9
    assert not limiter.hit("k")
    clock.now = 60.0
    assert limiter.hit("k")


def test_keys_are_independent():
    limiter = RateLimiter(1, 60, clock=FakeClock())
    assert limiter.hit("a") and limiter.hit("b")
    assert not limiter.hit("a")

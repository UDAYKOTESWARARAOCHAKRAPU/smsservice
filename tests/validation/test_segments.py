from app.validation.segments import count_segments, is_gsm7


def test_segments_gsm():
    assert count_segments("a" * 160) == 1
    assert count_segments("a" * 161) == 2
    assert count_segments("a" * 306) == 2
    assert count_segments("a" * 307) == 3


def test_segments_gsm_extension_chars_count_double():
    assert count_segments("{" * 80) == 1
    assert count_segments("{" * 81) == 2


def test_segments_unicode():
    assert count_segments("न" * 70) == 1
    assert count_segments("న" * 71) == 2
    assert count_segments("न" * 134) == 2
    assert count_segments("न" * 135) == 3


def test_empty_is_one_segment():
    assert count_segments("") == 1


def test_is_gsm7():
    assert is_gsm7("Your OTP is 4821. Valid {5} min €")
    assert not is_gsm7("आपका OTP")

import pytest

from app.validation.errors import ValidationFailure
from app.validation.phone import normalize_indian_mobile


@pytest.mark.parametrize(
    "raw",
    [
        "9876543210",
        "919876543210",
        "+919876543210",
        "98765 43210",
        "98765-43210",
        "09876543210",
        "+91 98765 43210",
    ],
)
def test_normalizes(raw):
    assert normalize_indian_mobile(raw) == "+919876543210"


@pytest.mark.parametrize(
    "raw",
    ["5876543210", "987654321", "98765432101", "abcdefghij", "", "+449876543210", "0919876543210"],
)
def test_rejects(raw):
    with pytest.raises(ValidationFailure) as e:
        normalize_indian_mobile(raw)
    assert e.value.code == "invalid_number"


def test_rejects_non_ascii_digits():
    with pytest.raises(ValidationFailure):
        normalize_indian_mobile("9८७६५४३२१०")

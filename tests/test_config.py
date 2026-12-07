import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_short_jwt_secret_is_refused():
    with pytest.raises(ValidationError):
        Settings(jwt_secret="too-short")


def test_32_char_secret_is_accepted():
    assert Settings(jwt_secret="x" * 32).jwt_secret == "x" * 32


def test_example_placeholder_secret_is_refused():
    with pytest.raises(ValidationError):
        Settings(jwt_secret="change-me-this-placeholder-is-not-secret-at-all")

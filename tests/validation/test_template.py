import pytest

from app.validation.errors import ValidationFailure
from app.validation.template import count_variables, match, render

T = "Your OTP is {#var#}. Valid for {#var#} min."


def test_count_variables():
    assert count_variables(T) == 2
    assert count_variables("Hello") == 0


def test_render():
    assert render(T, ["4821", "5"]) == "Your OTP is 4821. Valid for 5 min."


@pytest.mark.parametrize(
    "vars_, code",
    [
        (["4821"], "variable_count_mismatch"),
        (["", "5"], "variable_empty"),
        (["x" * 31, "5"], "variable_too_long"),
    ],
)
def test_render_errors(vars_, code):
    with pytest.raises(ValidationFailure) as e:
        render(T, vars_)
    assert e.value.code == code


def test_render_allows_30_chars():
    assert render("Hi {#var#}", ["x" * 30]) == "Hi " + "x" * 30


def test_render_inserts_values_literally():
    assert render("Hi {#var#}", ["{#var#} $1 \\1"]) == "Hi {#var#} $1 \\1"


def test_match_returns_values():
    assert match(T, "Your OTP is 4821. Valid for 5 min.") == ["4821", "5"]


@pytest.mark.parametrize(
    "msg",
    [
        "Your OTP is 4821. Valid for 5 mins.",
        "your OTP is 4821. Valid for 5 min.",
        "Your OTP is 4821. Valid for 5 min. ",
        "Your OTP is . Valid for 5 min.",
    ],
)
def test_match_mismatch(msg):
    with pytest.raises(ValidationFailure) as e:
        match(T, msg)
    assert e.value.code == "content_mismatch"


def test_match_variable_too_long():
    with pytest.raises(ValidationFailure) as e:
        match(T, f"Your OTP is {'1' * 31}. Valid for 5 min.")
    assert e.value.code == "variable_too_long"


def test_match_regex_chars_in_template_are_literal():
    t = "Pay Rs.{#var#} (due {#var#})? Reply *YES*+"
    assert match(t, "Pay Rs.500 (due today)? Reply *YES*+") == ["500", "today"]
    with pytest.raises(ValidationFailure):
        match(t, "Pay RsX500 (due today)? Reply *YES*+")


def test_match_value_with_special_chars():
    assert match("Code {#var#} end", "Code a.*(b)$ end") == ["a.*(b)$"]


def test_match_unicode():
    assert match("आपका OTP {#var#} है", "आपका OTP 4821 है") == ["4821"]


def test_template_without_variables():
    assert render("Hello", []) == "Hello" and match("Hello", "Hello") == []


def test_match_finds_a_split_within_the_length_limit():
    msg = "Dear Ram " + "x y " * 10
    values = match("Dear {#var#} {#var#}", msg)
    assert all(1 <= len(v) <= 30 for v in values)
    assert render("Dear {#var#} {#var#}", values) == msg
    assert match("{#var#}{#var#}", "a" * 40) in (["a" * 30, "a" * 10], ["a" * 10, "a" * 30],
                                                   ["a" * 20, "a" * 20])
    assert len("".join(match("{#var#}{#var#}", "a" * 40))) == 40


@pytest.mark.parametrize(
    "content, message",
    [
        ("{#var#} " * 10 + "end", "a " * 150 + "nope"),
        ("{#var#}" * 10 + "!", "a" * 299 + "?"),
        ("{#var#}." * 8 + "x", "a." * 40 + "y"),
    ],
)
def test_match_is_fast_on_hard_inputs(content, message):
    """Matching must not backtrack exponentially: one request must not hang the server."""
    import subprocess
    import sys

    code = (
        "from app.validation.template import match\n"
        "from app.validation.errors import ValidationFailure\n"
        f"try: match({content!r}, {message!r})\n"
        "except ValidationFailure: pass\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=5)

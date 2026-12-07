import pytest

from app.validation.dlt import check_category, check_content, check_dlt_id, check_header
from app.validation.errors import ValidationFailure


def _code(fn, *args):
    with pytest.raises(ValidationFailure) as e:
        fn(*args)
    return e.value.code


def test_header_letters_uppercased():
    assert check_header("transactional", "abcdef") == "ABCDEF"


def test_promotional_header_digits():
    assert check_header("promotional", "123456") == "123456"


@pytest.mark.parametrize(
    "category, header",
    [
        ("transactional", "123456"),
        ("promotional", "ABCDEF"),
        ("transactional", "ABCDE"),
        ("service_implicit", "ABCDEFG"),
    ],
)
def test_bad_headers(category, header):
    assert _code(check_header, category, header) == "invalid_header"


def test_dlt_id_ok():
    assert check_dlt_id("1107160000000000001", "template_id") == "1107160000000000001"


@pytest.mark.parametrize("value", ["123456789", "1" * 31, "12345abcde"])
def test_bad_template_id(value):
    assert _code(check_dlt_id, value, "template_id") == "invalid_template_id"


def test_bad_pe_id():
    assert _code(check_dlt_id, "abc", "pe_id") == "invalid_pe_id"


def test_categories():
    for c in ("transactional", "service_implicit", "service_explicit", "promotional"):
        assert check_category(c) == c
    assert _code(check_category, "marketing") == "invalid_category"


def test_content():
    assert check_content("Hi {#var#}") == "Hi {#var#}"
    assert _code(check_content, "   ") == "invalid_content"


def test_ids_and_headers_need_ascii_digits():
    assert _code(check_dlt_id, "११०७१६००००", "template_id") == "invalid_template_id"
    assert _code(check_header, "promotional", "१२३४५६") == "invalid_header"

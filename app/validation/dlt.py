"""DLT field format rules.

These rules come from general knowledge of India's DLT system and have NOT been
checked against current TRAI or operator documents. Passing them is not DLT
approval. Keep every such rule in this module so it is easy to correct.
"""

import re

from app.validation.errors import ValidationFailure

CATEGORIES = ("transactional", "service_implicit", "service_explicit", "promotional")

# [0-9], not \d: \d also matches non-ASCII digits such as Devanagari.
_ID = re.compile(r"[0-9]{10,30}")
_LETTER_HEADER = re.compile(r"[A-Za-z]{6}")
_DIGIT_HEADER = re.compile(r"[0-9]{6}")


def check_category(value: str) -> str:
    if value not in CATEGORIES:
        raise ValidationFailure(
            "invalid_category", f"Category must be one of: {', '.join(CATEGORIES)}."
        )
    return value


def check_header(category: str, header: str) -> str:
    if category == "promotional":
        if not _DIGIT_HEADER.fullmatch(header):
            raise ValidationFailure(
                "invalid_header", "Promotional headers must be exactly 6 digits."
            )
        return header
    if not _LETTER_HEADER.fullmatch(header):
        raise ValidationFailure(
            "invalid_header", "Headers for this category must be exactly 6 letters."
        )
    return header.upper()


def check_dlt_id(value: str, field: str) -> str:
    if not _ID.fullmatch(value):
        code = "invalid_pe_id" if field == "pe_id" else "invalid_template_id"
        label = "PE ID" if field == "pe_id" else "DLT template ID"
        raise ValidationFailure(code, f"The {label} must be 10 to 30 digits.")
    return value


def check_content(content: str) -> str:
    if not content.strip():
        raise ValidationFailure("invalid_content", "Template content cannot be empty.")
    return content

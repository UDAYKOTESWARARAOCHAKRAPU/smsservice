import re

from app.validation.errors import ValidationFailure

_MOBILE = re.compile(r"[6-9][0-9]{9}")  # not \d, which matches non-ASCII digits


def normalize_indian_mobile(raw: str) -> str:
    """Return the number as +91XXXXXXXXXX.

    Accepts 10 digits, or 10 digits prefixed with +91, 91 or a single 0.
    Spaces and hyphens are ignored.
    """
    s = re.sub(r"[ \-]", "", raw or "")
    if s.startswith("+91"):
        s = s[3:]
    elif len(s) == 12 and s.startswith("91"):
        s = s[2:]
    elif len(s) == 11 and s.startswith("0"):
        s = s[1:]

    if not _MOBILE.fullmatch(s):
        raise ValidationFailure(
            "invalid_number",
            "Expected an Indian mobile number: 10 digits starting with 6-9, "
            "optionally prefixed with +91, 91 or 0.",
        )
    return "+91" + s

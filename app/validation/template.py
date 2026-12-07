"""DLT template rendering and matching.

Variables are written {#var#}. Each holds 1 to 30 characters. All other text
must match exactly, including spaces and case.
"""

import re

from app.validation.errors import ValidationFailure

VARIABLE_TOKEN = "{#var#}"
MAX_VARIABLE_LENGTH = 30


def count_variables(content: str) -> int:
    return content.count(VARIABLE_TOKEN)


def _too_long(index: int) -> ValidationFailure:
    return ValidationFailure(
        "variable_too_long",
        f"Variable {index + 1} is longer than {MAX_VARIABLE_LENGTH} characters.",
    )


def render(content: str, variables: list[str]) -> str:
    parts = content.split(VARIABLE_TOKEN)
    expected = len(parts) - 1
    if len(variables) != expected:
        raise ValidationFailure(
            "variable_count_mismatch",
            f"The template has {expected} variable(s) but {len(variables)} value(s) were given.",
        )
    for i, value in enumerate(variables):
        if value == "":
            raise ValidationFailure("variable_empty", f"Variable {i + 1} is empty.")
        if len(value) > MAX_VARIABLE_LENGTH:
            raise _too_long(i)

    out = [parts[0]]
    for value, literal in zip(variables, parts[1:]):
        out.append(value)
        out.append(literal)
    return "".join(out)


def match(content: str, message: str) -> list[str]:
    parts = content.split(VARIABLE_TOKEN)
    pattern = "(.+?)".join(re.escape(p) for p in parts)
    m = re.fullmatch(pattern, message, re.DOTALL)
    if m is None:
        raise ValidationFailure(
            "content_mismatch",
            "The message does not match the template. Fixed text must match exactly, "
            "including spaces, punctuation and case.",
        )
    values = list(m.groups())
    for i, value in enumerate(values):
        if len(value) > MAX_VARIABLE_LENGTH:
            raise _too_long(i)
    return values

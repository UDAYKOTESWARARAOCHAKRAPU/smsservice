"""DLT template rendering and matching.

Variables are written {#var#}. Each holds 1 to 30 characters. All other text
must match exactly, including spaces and case.
"""

import bisect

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


def _occurrences(text: str, literal: str) -> list[int]:
    if not literal:
        return list(range(len(text) + 1))
    found, start = [], text.find(literal)
    while start != -1:
        found.append(start)
        start = text.find(literal, start + 1)
    return found


def _split(literals: list[str], message: str, max_len: int) -> list[str] | None:
    """Find variable values so that literals[0] + v1 + literals[1] + ... == message.

    Each value is 1..max_len characters. Works position by position instead of
    with a regex, so the time grows with the message length, not exponentially
    with the number of variables.
    """
    if not message.startswith(literals[0]):
        return None
    if len(literals) == 1:
        return [] if message == literals[0] else None

    # reachable[i] maps a position just after literal i to the (start, end) span of variable i.
    reachable: list[dict[int, tuple[int, int] | None]] = [{len(literals[0]): None}]
    for i, literal in enumerate(literals[1:], start=1):
        starts = sorted(reachable[-1])
        is_last = i == len(literals) - 1
        step: dict[int, tuple[int, int] | None] = {}
        for end in _occurrences(message, literal):
            if is_last and end + len(literal) != len(message):
                continue
            # Latest reachable start that leaves the value 1..max_len characters long.
            k = bisect.bisect_right(starts, end - 1) - 1
            if k >= 0 and end - starts[k] <= max_len:
                step.setdefault(end + len(literal), (starts[k], end))
        if not step:
            return None
        reachable.append(step)

    if len(message) not in reachable[-1]:
        return None
    values, pos = [], len(message)
    for i in range(len(literals) - 1, 0, -1):
        start, end = reachable[i][pos]
        values.append(message[start:end])
        pos = start
    return values[::-1]


def match(content: str, message: str) -> list[str]:
    literals = content.split(VARIABLE_TOKEN)
    values = _split(literals, message, MAX_VARIABLE_LENGTH)
    if values is not None:
        return values

    # No valid split. Tell apart "a value is too long" from "the fixed text differs".
    loose = _split(literals, message, len(message))
    if loose is not None:
        for i, value in enumerate(loose):
            if len(value) > MAX_VARIABLE_LENGTH:
                raise _too_long(i)
    raise ValidationFailure(
        "content_mismatch",
        "The message does not match the template. Fixed text must match exactly, "
        "including spaces, punctuation and case.",
    )

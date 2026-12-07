"""How many SMS parts a message takes (GSM 03.38 7-bit or UCS-2)."""

GSM7_BASIC = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM7_EXTENSION = "^{}\\[~]|€\f"

_BASIC = frozenset(GSM7_BASIC)
_EXTENSION = frozenset(GSM7_EXTENSION)


def is_gsm7(text: str) -> bool:
    return all(c in _BASIC or c in _EXTENSION for c in text)


def _parts(units: int, single: int, multi: int) -> int:
    if units <= single:
        return 1
    return -(-units // multi)


def count_segments(text: str) -> int:
    if is_gsm7(text):
        septets = sum(2 if c in _EXTENSION else 1 for c in text)
        return _parts(septets, 160, 153)
    # UCS-2: characters outside the Basic Multilingual Plane take two units.
    units = sum(2 if ord(c) > 0xFFFF else 1 for c in text)
    return _parts(units, 70, 67)

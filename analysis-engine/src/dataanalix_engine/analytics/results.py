"""Turns backend values into plain, stable JSON."""

import math

EXACT = 2**53  # beyond this a float no longer holds every whole number
DIGITS = 12
MAX_TEXT = 200


def clean(value):
    """Numbers to 12 significant digits (so 0.1 + 0.2 reads 0.3), whole ones as integers,
    and nothing that JSON or the database cannot hold."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [clean(item) for item in value]
    if isinstance(value, str):
        value = value.replace("\x00", "")
        return value if len(value) <= MAX_TEXT else value[:MAX_TEXT] + "…"
    if hasattr(value, "item"):  # a NumPy scalar
        value = value.item()
    if isinstance(value, int):
        return value
    number = float(value)
    if not math.isfinite(number):
        return None
    number = float(f"{number:.{DIGITS}g}")
    return int(number) if number.is_integer() and abs(number) < EXACT else number


def percent(part, whole) -> float | None:
    if part is None or not whole:
        return None
    return round(100 * float(part) / float(whole), 4)

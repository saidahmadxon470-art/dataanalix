"""The rules for changing one cell. Pure and deterministic; storage applies them to whole tables.

A rule never guesses: a value it cannot read in exactly one way is reported as not convertible,
and what happens to it then is the user's choice.
"""

import math
import re
from collections.abc import Iterable
from decimal import Decimal

from dataanalix_engine import values
from dataanalix_engine.profiling import PLACEHOLDERS

VERSION = "4"

CASES = ("lower", "upper", "title")
TARGETS = ("integer", "decimal", "date", "boolean")
# A filled-in mean has at most this many decimal places.
MEAN_PLACES = 6

_SPACED = re.compile(r"[+-]?\d{1,3}([   ]\d{3})+([.,]\d+)?")  # 1 200 000,5
_GROUPED = re.compile(r"[+-]?\d{1,3}(,\d{3})+\.\d+")  # 1,200.50: the dot settles it
_COMMA = re.compile(r"[+-]?(0|[1-9]\d*),\d+")
_PLAIN = re.compile(r"[+-]?((0|[1-9]\d*)(\.\d+)?|\.\d+)([eE][+-]?\d{1,3})?")
_WORD = re.compile(r"\S+")
_BOOLEANS = {
    **dict.fromkeys(["true", "yes", "ha", "1"], "true"),
    **dict.fromkeys(["false", "no", "yo'q", "yoʻq", "yoq", "0"], "false"),
}


def is_blank(value: str | None) -> bool:
    """Missing: no cell, an empty field or only spaces. The same rule as profiling."""
    return value is None or not value.strip()


_NUMBER_LIKE = re.compile(r"[+-]?[\d\s.,]*%?")


def looks_like_formula(value: str | None) -> bool:
    """Whether a spreadsheet opening a CSV file might run this text as a formula."""
    if value is None or len(value) < 2 or value[0] not in "=+-@":
        return False
    if value[0] in "+-":  # signed numbers, phone numbers and dashes are not
        return not (_NUMBER_LIKE.fullmatch(value) or set(value) <= set("+- "))
    return True


def is_placeholder(value: str | None) -> bool:
    return value is not None and value.strip().lower() in PLACEHOLDERS


def trim(value: str, collapse: bool = False) -> str:
    return " ".join(value.split()) if collapse else value.strip()


def change_case(value: str, mode: str) -> str:
    if mode == "lower":
        return value.lower()
    if mode == "upper":
        return value.upper()
    # Only the first letter of each word, so that "o'zbek" does not become "O'Zbek".
    return _WORD.sub(lambda word: word[0][:1].upper() + word[0][1:].lower(), value)


def _number(value: str, comma: bool) -> Decimal | None:
    text = value.strip()
    if _SPACED.fullmatch(text):
        text = re.sub(r"[   ]", "", text)
    if _GROUPED.fullmatch(text) and not comma:
        text = text.replace(",", "")
    elif _COMMA.fullmatch(text):
        # "1,200" is twelve hundred to one reader and one and a fifth to another.
        if not comma and len(text.partition(",")[2]) == 3:
            return None
        text = text.replace(",", ".")
    if not _PLAIN.fullmatch(text):  # "007" is a code and keeps its zeros
        return None
    number = Decimal(text)
    return number if math.isfinite(float(number)) and abs(number.adjusted()) <= 300 else None


def write_number(number: Decimal, comma: bool) -> str:
    text = format(number, "f")
    return text.replace(".", ",") if comma else text


def convert(value: str, target: str, *, comma: bool = False) -> str | None:
    """`value` written the standard way for `target`, or None if it cannot be read as one."""
    text = value.strip()
    if target == "boolean":
        return _BOOLEANS.get(text.lower())
    if target == "date":
        key = values.date_key(text)
        if key is None:
            return None
        if len(text) <= 10:
            return key[:10]
        return key.replace("T", " ")
    number = _number(text, comma)
    if number is None:
        return None
    if target == "integer":
        if number != number.to_integral_value():
            return None
        return str(int(number))
    return write_number(number, comma)


def mean(numbers: Iterable[tuple[float, int]], *, comma: bool = False) -> str | None:
    """Of (number, how many) pairs."""
    pairs = list(numbers)
    total = sum(count for _, count in pairs)
    if not total:
        return None
    return _rounded(math.fsum(number * count for number, count in pairs) / total, comma)


def median(numbers: Iterable[tuple[float, int]], *, comma: bool = False) -> str | None:
    pairs = sorted(numbers)
    total = sum(count for _, count in pairs)
    if not total:
        return None

    def at(rank: int) -> float:
        for number, count in pairs:
            if rank < count:
                return number
            rank -= count
        return pairs[-1][0]

    return _rounded((at((total - 1) // 2) + at(total // 2)) / 2, comma)


def written(number: float, comma: bool = False) -> str:
    """A calculated number as a cell has it."""
    return _rounded(number, comma)


def _rounded(number: float, comma: bool) -> str:
    exact = Decimal(repr(round(number, MEAN_PLACES)))
    if exact == exact.to_integral_value():
        return str(int(exact))
    return write_number(exact.normalize(), comma)

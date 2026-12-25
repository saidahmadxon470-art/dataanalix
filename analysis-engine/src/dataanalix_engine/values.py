"""What kind of values a column holds, decided from every value in it.

Deliberately strict: a column has a type only if all of its filled cells agree. Anything
ambiguous stays text, because a wrong guess reorders or misreads the user's data.
"""

import datetime as dt
import re

_INTEGER = re.compile(r"[+-]?(0|[1-9]\d{0,17})")  # "007" is a code, not the number 7
_DECIMAL = re.compile(r"[+-]?((0|[1-9]\d*)(\.\d+)?|\.\d+)([eE][+-]?\d{1,3})?")
_COMMA_DECIMAL = re.compile(r"[+-]?(0|[1-9]\d*),\d+")
_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})([ T](\d{2}):(\d{2})(:(\d{2})(\.\d+)?)?)?")
# Day.month.year, as written in Uzbekistan. Slashes are left alone: 03/04 means two things.
_DOTTED = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})( (\d{2}):(\d{2})(:(\d{2}))?)?")
_BOOLEANS = {"true": 1, "false": 0}
# Distinct values a Detector remembers per column: dates, categories and quantities repeat.
REMEMBERED = 1024


def number_key(value: str | None, comma: bool = False) -> int | float | None:
    if not value:
        return None
    text = value.strip()
    if _INTEGER.fullmatch(text):
        return int(text)
    if comma and _COMMA_DECIMAL.fullmatch(text):
        return float(text.replace(",", "."))
    if _DECIMAL.fullmatch(text):
        return float(text)
    return None


def date_key(value: str | None) -> str | None:
    """A form that sorts in time order, or None if this is not a real date."""
    if not value:
        return None
    text = value.strip()
    try:
        if match := _ISO.fullmatch(text):
            year, month, day = (int(match[i]) for i in (1, 2, 3))
            moment = dt.datetime(
                year, month, day, int(match[5] or 0), int(match[6] or 0), int(match[8] or 0)
            )
        elif match := _DOTTED.fullmatch(text):
            day, month, year = (int(match[i]) for i in (1, 2, 3))
            moment = dt.datetime(
                year, month, day, int(match[5] or 0), int(match[6] or 0), int(match[8] or 0)
            )
        else:
            return None
    except ValueError:  # 31 February
        return None
    return moment.isoformat()


def boolean_key(value: str | None) -> int | None:
    return _BOOLEANS.get(value.strip().lower()) if value else None


def text_key(value: str | None) -> str | None:
    return value.casefold() if value else None


class Detector:
    """Fed one column's values; `result` is the narrowest type that fits them all."""

    def __init__(self, comma: bool):
        self._comma = comma
        self._possible = {"boolean", "integer", "decimal", "date", "datetime"}
        self._seen = False
        self._known: set[str] = set()

    def add(self, value: str | None) -> None:
        possible = self._possible
        # A value met again cannot change the answer, and neither can anything once it is "text".
        if (self._seen and not possible) or value in self._known:
            return
        if value is None or not value.strip():
            return
        self._seen = True
        if not possible:
            return
        if len(self._known) < REMEMBERED:
            self._known.add(value)
        if "boolean" in possible and boolean_key(value) is None:
            possible.discard("boolean")
        if "integer" in possible and not _INTEGER.fullmatch(value.strip()):
            possible.discard("integer")
        if "decimal" in possible and number_key(value, self._comma) is None:
            possible.discard("decimal")
        if possible & {"date", "datetime"}:
            key = date_key(value)
            if key is None:
                possible.difference_update({"date", "datetime"})
            elif len(value.strip()) > 10:  # it has a time
                possible.discard("date")

    @property
    def possible(self) -> set[str]:
        """The types that fit every filled cell so far. None of them left means text."""
        return self._possible

    @property
    def result(self) -> str:
        if not self._seen:
            return "empty"
        for kind in ("boolean", "integer", "decimal", "date", "datetime"):
            if kind in self._possible:
                return kind
        return "text"

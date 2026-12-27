"""How a column is written, judged from its cells, and the same cells in the standard form.

People and programs write 52 000, 52.000, 52,000.00, 52 000 so'm, 24/12/2026 or 24 dekabr 2026.
One cell can mean two things ("52.000" is fifty-two, or fifty-two thousand); a whole column seldom
does. So a column is read in one way for all of its cells, or left as it is. The standard form is
what `values` understands: 52000 and 24.12.2026 14:35. Nothing is rounded or filled in. A moment
written with its time zone, 2026-12-24T09:35:00Z, is told by the clocks of `HOME`.
"""

from __future__ import annotations

import copy
import datetime as dt
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import NamedTuple

from dataanalix_engine import values
from dataanalix_engine.letters import fold
from dataanalix_engine.names import CODE, MEASURE, MEASURED, MONEY, PRICE, QUANTITY, month

# A column is read in a loose form when at least this share of its filled cells allows it.
USUAL = 0.9
# A column with this many different texts, most of its cells neither numbers nor dates, is text.
ENOUGH = 50
# A dash among numbers or dates is a cell without a value: Excel's accounting format writes a
# zero so. Words such as "n/a" are left alone.
DASHES = frozenset(["-", "--", "–", "—"])
# Uzbekistan, where the clocks are never changed: a sale at one in the morning on the first of
# November is written 2026-10-31T20:00:00Z by a web shop, and belongs to November.
HOME = dt.timezone(dt.timedelta(hours=5))

_GAPS = " \u00a0\u2009\u202f'’"  # what separates thousands besides a dot or a comma
_BARE = re.compile(rf"(-?)(\d[\d.,{_GAPS}]*)")
_AROUND = re.compile(rf"(\D{{0,8}}?)(\d(?:[\d.,{_GAPS}]*\d)?)(\D{{0,12}})")
_ONE_GAP = str.maketrans(dict.fromkeys(_GAPS, " "))
_NO_MARKS = str.maketrans("", "", " .,")
_SPACED = re.compile(r"[1-9]\d{0,2}(?: \d{3})+([.,]\d+)?")
_ONE_MARK = re.compile(r"(0|[1-9]\d*)([.,])(\d+)")
_GROUPED = {
    ".": re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+(,\d+)?"),
    ",": re.compile(r"[1-9]\d{0,2}(?:,\d{3})+(\.\d+)?"),
}
_THOUSANDTHS = re.compile(r"-?[1-9]\d{0,2}\.\d{3}")
SOM = "uzs"
_CURRENCIES = {"": None} | {
    sign: currency
    for currency, signs in {
        SOM: "som sum uzs",
        "usd": "$ usd dollar",
        "eur": "€ eur evro yevro euro",
        "rub": "₽ rub r rubl",
    }.items()
    for sign in signs.split()
}

# What goods are counted or weighed in, as `fold` spells it: "2 ta", "1,5 кг", "3 шт.". Grams are
# not here: beside kilograms their numbers would be a thousand times too large.
_UNITS = frozenset(
    "ta dona sht shtuk shtuki pcs pc piece pieces item items kg kilo l litr litre liter m metr qop"
    " quti qadoq pochka korobka karobka pachka upak upakovka meshok blok juft para rulon".split()
)
_COUNTED = re.compile(r"(.*\d)\s*([^\W\d_]{1,9})\.?")

_ZONE = r"(?: ?(Z|UTC|GMT|[+\-]\d{2}(?::?\d{2})?))?"
_TIME = (
    r"(?:,?[ T]+(\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?: ?([AaPp])\.?[Mm]\.?)?" + _ZONE + ")?"
)
_YEAR = r"(?:[ \-]*(?:yili|yil|y|йили|йил|й|года|год|г)\.?)?"
_WORD = r"([^\W\d_]{3,})\.?"
_DIGITS = re.compile(rf"(\d{{1,4}})([./\-])(\d{{1,2}})\2(\d{{1,4}}){_TIME}")
_DAY_MONTH = re.compile(rf"(\d{{1,2}})[ .\-]*{_WORD}[ ,.\-]*(\d{{4}}|\d{{2}}){_YEAR}{_TIME}")
_MONTH_DAY = re.compile(rf"{_WORD}[ \-]*(\d{{1,2}})(?:, *| +)(\d{{4}}){_TIME}")
_YEAR_DAY = re.compile(rf"(\d{{4}}){_YEAR}[ ,.\-]*(\d{{1,2}})[ .\-]*{_WORD}{_TIME}")


_EMPTY, _NUMBER, _DATE, _OTHER = range(4)


class Stored(str):
    """A cell that the file itself keeps as a number, a date or yes/no, as a workbook does. It is
    certain, and says nothing about how people wrote the other cells of its column."""

    __slots__ = ()


@dataclass(frozen=True)
class Reading:
    """One way of reading a whole column. `standard` gives the usual form of one of its cells."""

    # "number", "date", "moment" for dates whose time zone was used, or "unclear": left as it is,
    # because it means two things.
    kind: str
    written: str  # a cell as it is in the file
    sure: bool  # False when the file allows another reading too
    standard: Callable[[str], str]


class Judge:
    """Fed one column's cells; says its type, and how to read it when it is loosely written.

    `kind` is what the column's name says of its numbers (`names.number_kind`). It decides only
    when the cells themselves can be read in two ways. `counted`: they may be pieces all the same.
    """

    def __init__(self, comma: bool = False, kind: str | None = None, counted: bool = False):
        self._comma, self._kind = comma, kind
        self._units = counted or kind in (QUANTITY, MEASURE)
        self._strict = values.Detector(comma)
        self._known: dict[str, int] = {}  # what the first different texts were taken for
        self._cells = [0, 0, 0, 0]  # how many are empty, a number, a date or something else
        self._texts = 0  # how many different ones were neither
        self._is_text = False  # clear: there is nothing more to learn
        # Of the numbers: without a currency, with spaces inside, 1000 or more without a mark, and
        # from 100 to 999.
        self._bare = self._gaps = self._big = self._hundreds = 0
        self._currencies: set[str] = set()
        self._groups: set[str] = set()  # marks shown to separate thousands by some cell
        self._decimals: set[str] = set()  # and those shown to begin a fraction
        # "52.000": how many cells, how many end in 00 and how many in 0.
        self._either = {".": [0, 0, 0], ",": [0, 0, 0]}
        self._stored_thousandths = False
        self._day_first = self._month_first = 0
        self._example: dict[str, str] = {}

    @property
    def type(self) -> str:
        return self._strict.result

    @property
    def is_number(self) -> bool:
        """Whether the column holds numbers, but for a few words among them."""
        return self._kind != CODE and self._mostly(_NUMBER)

    @property
    def words(self) -> tuple[str, int] | None:
        """The first text that is neither a number nor a date, and how many cells hold such."""
        others = self._cells[_OTHER]
        return (self._example["other"], others) if others else None

    def add(self, cells: Iterable[str | None]) -> None:
        """Some more cells of the column. Counted first: most columns repeat their values."""
        if self._is_text:
            return
        for value, count in Counter(cells).items():
            if value is None:
                continue
            taken_for = self._known.get(value)
            if taken_for is None:
                taken_for = self._take(value)
                if len(self._known) < values.REMEMBERED:
                    self._known[value] = taken_for
            self._cells[taken_for] += count
        others = self._cells[_OTHER]
        self._is_text = self._texts >= ENOUGH and others > sum(self._cells[_NUMBER:_OTHER])

    def having_seen(self, cells: Iterable[str | None]) -> Judge:
        """The same judge, had it seen the numbers among some more cells too."""
        other = copy.deepcopy(self)
        other.add(cell for cell in cells if cell and _parts(cell.strip() or "-"))
        return other

    def _take(self, value: str) -> int:
        """Learns from a text that was not seen before, and says what it is."""
        self._strict.add(value)
        if type(value) is not str:
            return self._take_stored(value)
        if value.isdecimal():  # most cells of most number columns
            self._bare += 1
            self._big += len(value) > 3
            self._hundreds += len(value) == 3
            return _NUMBER
        possible = self._strict.possible
        if possible and self._decimals and "decimal" in possible:
            self._bare += 1  # an ordinary column of decimals so far
            return _NUMBER
        if possible and "decimal" not in possible and "datetime" in possible:
            return _DATE  # and one of ordinary dates
        text = value.strip()
        if not text:
            return _EMPTY
        if text in DASHES:
            self._example.setdefault("dash", text)
            return _EMPTY
        if self._number(text):
            return _NUMBER
        if self._date(text):
            return _DATE
        self._example.setdefault("other", text)
        self._texts += 1
        return _OTHER

    def _take_stored(self, value: str) -> int:
        if len(value) >= 10 and value[4] == "-":
            return _DATE
        if value[:1].isalpha():  # TRUE or FALSE
            self._example.setdefault("other", value)
            return _OTHER
        if not self._stored_thousandths and _THOUSANDTHS.fullmatch(value):
            self._stored_thousandths = True
        return _NUMBER

    def _mostly(self, kind: int) -> bool:
        cells = self._cells[kind]
        return not self._is_text and cells > 0 and cells >= USUAL * sum(self._cells[_NUMBER:])

    def reading(self) -> Reading | None:
        """None when the cells are already in the standard form, or are not numbers or dates."""
        if self._kind == CODE:
            return None
        if self._mostly(_NUMBER):
            return self._number_reading()
        return self._date_reading() if self._mostly(_DATE) else None

    # --- numbers ---------------------------------------------------------------------------

    def _number(self, text: str) -> bool:
        parts = _parts(without_unit(text) if self._units else text)
        if parts is None:
            return False
        _, body, currency = parts
        if " " in body:
            if not (found := _SPACED.fullmatch(body)):
                return False
            self._gaps += 1
            if found[1]:
                self._decimals.add(found[1][0])
            example = "gaps"
        elif found := _ONE_MARK.fullmatch(body):
            mark = found[2]
            if len(found[3]) == 3 and len(found[1]) <= 3 and found[1] != "0":
                either = self._either[mark]
                either[0] += 1
                either[1] += found[3].endswith("00")
                either[2] += found[3].endswith("0")
                example = mark
            else:
                self._decimals.add(mark)
                example = "decimals" + mark
        elif found := _GROUPED["."].fullmatch(body) or _GROUPED[","].fullmatch(body):
            self._groups.add("." if found.re is _GROUPED["."] else ",")
            if found[1]:
                self._decimals.add(found[1][0])
            example = "groups"
        elif body.isdecimal() and (body == "0" or body[0] != "0"):
            self._big += len(body) > 3
            self._hundreds += len(body) == 3
            example = "plain"
        else:
            return False
        if currency:
            self._currencies.add(currency)
            example = "currency"
        else:
            self._bare += 1
            if self._units and not text[-1].isdecimal():
                self._example.setdefault("unit", text)
        self._example.setdefault(example, text)
        return True

    def _number_reading(self) -> Reading | None:
        if len(self._currencies) > 1 or (self._currencies - {SOM} and self._bare):
            return None  # two currencies must not be added up
        groups, decimals, sure = set(self._groups), set(self._decimals), True
        shown = self._example
        if groups & decimals:
            return _unclear(shown.get("groups") or shown.get("gaps") or shown["currency"])
        if not (groups or decimals) and all(cells for cells, *_ in self._either.values()):
            return _unclear(shown["."])  # 1.234 beside 5,678
        money = self._kind in MONEY or bool(self._currencies)
        for mark, (cells, hundreds, tens) in self._either.items():
            if not cells or mark in groups or mark in decimals:
                continue
            other = "," if mark == "." else "."
            # Sums of thousands end in zeros; a third decimal place is seldom one. And 850 beside
            # 2,617 is a price without a mark, because it has no thousands.
            round_ones = hundreds * 2 >= cells or tens >= USUAL * cells
            below = not self._big and self._hundreds * 10 >= cells
            written = shown.get(mark) or shown["currency"]
            if other in groups:
                decimals.add(mark)  # 1,234,567 beside 1.234
            elif other in decimals:
                groups.add(mark)  # 1.234 beside 12,50
            elif mark == "." and self._stored_thousandths:
                return _unclear(written)
            elif self._kind in MEASURED or not (
                round_ones or below or (money and self._kind != PRICE)
            ):
                if mark == "," and not self._comma:
                    return _unclear(written)
                decimals.add(mark)  # 1.250 kg, or 1.459 for a litre
                sure = sure and self._kind in MEASURED
            else:
                groups.add(mark)
                mixed = self._gaps or self._big * 10 >= cells  # 52000 beside 13.500
                sure = sure and money and round_ones and not mixed
        foreign = "," in decimals and not self._comma
        loose = self._gaps or self._currencies or groups or foreign
        if not loose and sure and not shown.keys() & {"dash", "unit"}:
            return None
        order = ("currency", "gaps", "groups", *sorted(groups), *sorted(decimals), "unit",
                 "decimals,")  # fmt: skip
        written = next((shown[key] for key in (*order, "dash") if key in shown), "")
        mark = "," if self._comma else "."
        standard = _number_standard(groups, decimals, mark, self._units)
        return Reading("number", written, sure, standard)

    # --- dates -----------------------------------------------------------------------------

    def _date(self, text: str) -> bool:
        either = _either(text)
        day_first = _moment(text, True)
        month_first = _moment(text, False) if either else None
        read = day_first or month_first
        if read is None:
            return False
        if either:
            self._day_first += day_first is not None
            self._month_first += month_first is not None
        if values.date_key(text) is None:
            self._example.setdefault("date", text)
            if read.zoned:
                self._example.setdefault("moment", text)
        return True

    def _date_reading(self) -> Reading | None:
        shown = self._example
        written = shown.get("moment") or shown.get("date") or shown.get("dash")
        if written is None:
            return None
        day_first = self._day_first >= self._month_first
        sure = self._day_first != self._month_first or not self._day_first
        kind = "moment" if "moment" in shown and sure else "date"  # the doubt matters more

        @lru_cache(maxsize=values.REMEMBERED * 64)
        def standard(cell: str) -> str:
            text = cell.strip()
            if text in DASHES:
                return ""
            if values.date_key(text) is not None:
                return cell
            read = _moment(text, day_first)
            return read.standard if read else cell

        return Reading(kind, written, sure, standard)


def is_value(text: str) -> bool:
    """Whether a cell holds a number or a date rather than words."""
    text = text.strip()
    if values.number_key(text, True) is not None or _parts(text) is not None:
        return True
    return _moment(text, True) is not None or _moment(text, False) is not None


def is_number(text: str) -> bool:
    """Whether a cell holds a number, perhaps with what is counted: "2 ta"."""
    text = without_unit(text.strip())
    return bool(text) and (values.number_key(text, True) is not None or _parts(text) is not None)


def day(text: str, day_first: bool = True) -> dt.date | None:
    """The day a text names, if it names a whole one with its year and no time."""
    text = text.strip()
    key = values.date_key(text)
    if key is None:
        read = _moment(text, day_first)
        key = values.date_key(read.standard) if read else None
    return dt.date.fromisoformat(key[:10]) if key and key.endswith("T00:00:00") else None


def without_unit(text: str) -> str:
    """The number of "2 ta" or "1,5 kg"; any other text as it is."""
    found = _COUNTED.fullmatch(text)
    return found[1] if found and fold(found[2]) in _UNITS else text


def _unclear(written: str) -> Reading:
    return Reading("unclear", written, False, lambda cell: cell)


def _parts(text: str) -> tuple[str, str, str | None] | None:
    """Sign, digits with their marks (any space as " ") and currency; None if it is no number."""
    if (found := _BARE.fullmatch(text)) and text[-1].isdecimal():
        return found[1], found[2].translate(_ONE_GAP), None
    negative = text[0] == "(" and text[-1] == ")"  # how accounting writes it
    found = _AROUND.fullmatch(text[1:-1].strip() if negative else text)
    if not found:
        return None
    before, body, after = found[1].strip(), found[2], found[3].strip(" .\u00a0\u202f")
    if before[:1] == "-" or before[-1:] == "-":
        negative = True
    before = before.strip("+- \u00a0\u202f")
    if before and after:
        return None
    currency = fold(before or after)
    if currency not in _CURRENCIES:
        return None
    return "-" if negative else "", body.translate(_ONE_GAP), _CURRENCIES[currency]


def _number_standard(
    groups: set[str], decimals: set[str], mark: str, units: bool
) -> Callable[[str], str]:
    between = re.escape("".join(sorted(groups)) + " ")
    fraction = f"(?:[{re.escape(''.join(sorted(decimals)))}](\\d+))?" if decimals else "()"
    pattern = re.compile(rf"([1-9]\d{{0,2}}(?:[{between}]\d{{3}})+|0|[1-9]\d*){fraction}")

    @lru_cache(maxsize=values.REMEMBERED * 64)
    def standard(cell: str) -> str:
        text = cell.strip()
        if not text:
            return cell
        if text in DASHES:
            return ""
        parts = _parts(without_unit(text) if units else text)
        found = parts and pattern.fullmatch(parts[1])
        if not found:
            return cell
        rest = found[2] if found[2] and found[2].strip("0") else ""
        return parts[0] + found[1].translate(_NO_MARKS) + (mark + rest if rest else "")

    return standard


def _either(text: str) -> bool:
    """Whether the order of day and month matters: 03/04/2026, but not 03.04.2026."""
    found = _DIGITS.fullmatch(text)
    return bool(found) and len(found[1]) < 3 and found[2] != "."


class _Moment(NamedTuple):
    standard: str
    zoned: bool  # its time zone was needed to say when it was


def _moment(text: str, day_first: bool) -> _Moment | None:
    """A date written in a common way, or None. Midnight is just the day, also where the time has
    a zone: programs write a day without a time as 2026-12-24T00:00:00Z."""
    if found := _DIGITS.fullmatch(text):
        first, mark, second, last = found[1], found[2], found[3], found[4]
        time = found.groups()[4:]
        if len(first) == 4 and len(last) <= 2:
            written_year, months, day = first, int(second), int(last)
        elif len(first) <= 2 and len(last) in (2, 4):
            written_year, months, day = last, int(second), int(first)
            if not day_first:
                if mark == ".":
                    return None
                months, day = day, months
        else:
            return None
    else:
        if found := _DAY_MONTH.fullmatch(text):
            written_year, word, day = found[3], found[2], found[1]
        elif found := _MONTH_DAY.fullmatch(text):
            written_year, word, day = found[3], found[1], found[2]
        elif found := _YEAR_DAY.fullmatch(text):
            written_year, word, day = found[1], found[3], found[2]
        else:
            return None
        months, day, time = month(fold(word)) or 0, int(day), found.groups()[3:]
    year = int(written_year)
    if len(written_year) == 2:  # not the year 1, which some programs write for "no date"
        year += 2000 if year < 70 else 1900
    hour, minute, second, half, zone = time
    hours = int(hour or 0)
    if half:
        hours = hours % 12 + 12 * (half in "Pp")
    try:
        moment = dt.datetime(year, months, day, hours, int(minute or 0), int(second or 0))
        clock = _zone(zone, bool(second)) if zone else None
        zoned = clock is not None and moment.time() != dt.time()
        if zoned:
            moment = moment.replace(tzinfo=clock).astimezone(HOME)
    except (ValueError, OverflowError):  # 31 February, or a word that is not a month
        return None
    standard = moment.strftime("%d.%m.") + f"{moment.year:04d}"
    if moment.time() != dt.time():
        standard += moment.strftime(" %H:%M:%S" if second else " %H:%M")
    return _Moment(standard, zoned)


def _zone(written: str, exact: bool) -> dt.timezone:
    """The zone at the end of a time, which is `exact` when it has seconds. ValueError if it is
    not a zone: "09:00-12:00" is from nine to twelve."""
    if written[0] not in "+-":
        return dt.UTC
    hours, minutes = int(written[1:3]), int(written[3:].strip(":") or 0)
    behind = written[0] == "-"
    if minutes > 59 or hours > (12 if behind else 14) or (behind and not exact):
        raise ValueError(written)
    ahead = dt.timedelta(hours=hours, minutes=minutes)
    return dt.timezone(-ahead if behind else ahead)

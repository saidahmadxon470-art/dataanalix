"""A table whose days stand side by side, a column for each, as on a wall calendar.

    Tovar | Narx  | 01.12.2026 | 02.12.2026 | 03.12.2026 | Jami
    Non   | 4 000 |         12 |            |         15 |   27

Everything that counts sales goes by rows. So such a sheet is also written out by rows, one for each
number under a day, and here are the rules for it: which columns are the days (or the months), when
they were, what the numbers under them are, and which rows only repeat others in money.

"12" under a day may be loaves or thousands of so'm. What the file itself shows is certain; the
size of the numbers makes it likely; and where neither tells, the numbers get a name that promises
nothing. No figure is better than a wrong one.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from dataanalix_engine import reading
from dataanalix_engine.letters import fold, has, words
from dataanalix_engine.names import AMOUNT, QUANTITY, month

Cells = Sequence[str | None]

# What one column stands for.
DAY, WEEKDAY, WEEK, MONTH, QUARTER, YEAR = "day", "weekday", "week", "month", "quarter", "year"

# The ways to read a name that is a day: with its year, without it, or only its number.
_DAY_FIRST, _MONTH_FIRST, _NO_YEAR, _NUMBER = "day first", "month first", "no year", "number"
_DATED = (_DAY_FIRST, _MONTH_FIRST, _NO_YEAR)
# So many columns in a row are no accident. "1, 2, 3" may be anything; "1, 2, ... 7" are days.
_LEAST = {_DAY_FIRST: 1, _MONTH_FIRST: 3, _NO_YEAR: 2, _NUMBER: 7}
_LEAST |= {WEEKDAY: 5, WEEK: 2, MONTH: 2, QUARTER: 2, YEAR: 2}
_FEW = 3
_LONG = 30  # no name of a period has more letters
_YEARS = range(1990, 2101)

_PART = re.compile(r"\d+|[a-z]+")
# "01.12.2026" and "2026-12-01", and "12.2026" and "2026-12", wherever they stand in a title.
_WHOLE_DATE = re.compile(
    r"(?<!\d)(?:\d{1,2}[./_-](\d{1,2})[./_-](\d{4})|(\d{4})[./_-](\d{1,2})[./_-]\d{1,2})(?!\d)"
)
_MONTH_OF = re.compile(r"(?<!\d)(?:(\d{1,2})[./_-](\d{4})|(\d{4})[./_-](\d{1,2}))(?!\d)")
_BESIDE = frozenset(
    "kun kuni kunlari chislo den day sana oy oyi oyida mes mesyats month yil yili yilda y g god"
    " goda year".split()
)
_PARTS_OF = {
    word: each
    for each, names in {
        WEEK: "hafta haftasi nedelya week",
        QUARTER: "chorak choragi kvartal quarter q",
    }.items()
    for word in names.split()
}
_WEEKDAYS = {
    word: number
    for number, names in enumerate(
        (
            "dushanba dush du ponedelnik pon pn monday mon",
            "seshanba sesh se vtornik vt tuesday tue",
            "chorshanba chor cho ch sreda sr wednesday wed",
            "payshanba pay pa chetverg chet cht thursday thu",
            "juma jum ju pyatnitsa pyat pt friday fri",
            "shanba shan sha sh subbota sub sb saturday sat",
            "yakshanba yaksh yak ya voskresene voskr vs sunday sun",
        ),
        start=1,
    )
    for word in names.split()
}

# What a title or the name of a total says of the numbers.
_MONEY = frozenset("summ sum som uzs pul tushum viruchk vyruchk oborot revenue amount".split())
_PIECES = frozenset(
    "son soni dona miqdor qty quantity pcs sht shtuk kol kolich kolvo kg kilogram litr".split()
)

# The share of the numbers that must agree with a rule.
MOST = 0.9
NEAR = 0.02  # sums made by hand are rounded
# In so'm a sale is thousands, and ends in zeros; a day's pieces of one good are fewer.
THOUSAND = 1000
# "12" is six times "2" by accident every second time, and three times "4 000" never: numbers that
# are all so many times their price are money when that is less likely than this.
CHANCE = 1e-3
LATE = 7  # days for which a notebook may not have been filled in yet
LONGEST = 20_000  # rows of a table kept by hand; a longer one has no second part in money


@dataclass(frozen=True)
class Run:
    """The columns that stand for periods, the earliest first, and when each was."""

    columns: tuple[int, ...]
    how: str  # how their names were read
    places: tuple[tuple[int, ...], ...]  # year (0: not written), month, day, as far as known
    twice: bool = False  # the same periods stand there once more

    @property
    def each(self) -> str:
        """What one column stands for. Excel keeps "Dec 2026" as the first of December."""
        if self.how in _DATED:
            return MONTH if len(self.places) > 1 and _same_day(self.places) else DAY
        return DAY if self.how == _NUMBER else self.how


# --- which columns -----------------------------------------------------------------------------


def find(names: Cells) -> Run | None:
    """The longest row of periods among the names of a table's columns."""
    ways: dict[str, list[tuple[int, tuple[int, ...]]]] = {}
    for at, name in enumerate(names):
        for how, place in _meanings(name).items() if name and len(name) <= _LONG else ():
            ways.setdefault(how, []).append((at, place))
    runs = []
    for how, found in ways.items():
        parts = _forward(how, found)
        longest = max(parts, key=len)
        if len(longest) < _LEAST[how] or not _close(how, longest):
            continue
        others = [part for part in parts if part is not longest and len(part) * 2 >= len(longest)]
        runs.append(
            Run(tuple(at for at, _ in longest), how, tuple(p for _, p in longest), bool(others))
        )
    # "03/01, 03/02, 03/03" are three days of March rather than the third of three months.
    return max(runs, key=lambda run: (len(run.columns), -_length(run)), default=None)


def _meanings(name: str) -> dict[str, tuple[int, ...]]:
    """Every period that a name can stand for."""
    found = {}
    for how, day_first in ((_DAY_FIRST, True), (_MONTH_FIRST, False)):
        if day := reading.day(name, day_first):
            found[how] = (day.year, day.month, day.day)
    if found:
        return found
    parts = _PART.findall(fold(name))
    said = [part for part in parts if not part.isdecimal()]
    numbers = [int(part) for part in parts if part.isdecimal()]
    months = {number for word in said if (number := month(word))}
    days = {_WEEKDAYS[word] for word in said if word in _WEEKDAYS and not month(word)}
    if len(said) == len(numbers) == 1 and (each := _PARTS_OF.get(said[0])):
        return {each: (numbers[0],)} if 1 <= numbers[0] <= 53 else {}
    if any(not month(w) and w not in _WEEKDAYS and w not in _BESIDE for w in said):
        return {}  # "Un 50 kg", "1-dokon"
    if len(numbers) > 2 or len(months) > 1 or any(len(p) > 4 for p in parts if p.isdecimal()):
        return {}
    if months:
        return _with_month(months.pop(), numbers)
    if len(numbers) == 2:
        first, second = numbers
        if second in _YEARS and 1 <= first <= 12:
            return {MONTH: (second, first)}
        if first in _YEARS and 1 <= second <= 12:
            return {MONTH: (first, second)}
        return {_NO_YEAR: (0, second, first)} if _is_day(first, second) else {}
    if len(numbers) == 1:
        [number] = numbers
        if number in _YEARS:
            return {YEAR: (number,)}
        return {_NUMBER: (0, 0, number)} if 1 <= number <= 31 else {}
    return {WEEKDAY: (days.pop(),)} if len(days) == 1 else {}


def _with_month(number: int, numbers: list[int]) -> dict[str, tuple[int, ...]]:
    if not numbers:
        return {MONTH: (0, number)}
    if len(numbers) > 1:
        return {}
    [other] = numbers
    if other in _YEARS:
        return {MONTH: (other, number)}
    found: dict[str, tuple[int, ...]] = {}
    if _is_day(other, number):
        found[_NO_YEAR] = (0, number, other)
    if 20 <= other <= 99:  # "dek.26", as Excel writes a month
        found[MONTH] = (2000 + other, number)
    return found


def _is_day(day: int, of: int) -> bool:
    return 1 <= of <= 12 and 1 <= day <= (29 if of == 2 else 30 if of in (4, 6, 9, 11) else 31)


def _forward(how: str, found: list[tuple[int, tuple[int, ...]]]) -> list[list]:
    """The columns split where time does not go forward. From December to January it does."""
    parts: list[list] = []
    for at, place in found:
        if parts and _later(how, place, parts[-1][-1][1]):
            parts[-1].append((at, place))
        else:
            parts.append([(at, place)])
    return parts


def _later(how: str, place: tuple[int, ...], before: tuple[int, ...]) -> bool:
    if how == WEEKDAY:
        return place[0] == before[0] % 7 + 1
    wraps = how in (_NO_YEAR, MONTH) and not place[0] and place[1] == 1 and before[1] == 12
    return place > before or wraps


def _close(how: str, run: list[tuple[int, tuple[int, ...]]]) -> bool:
    """Whether the periods follow one another as those of a notebook do. Two dates a month apart
    are two countings of what is left in the shop, and "20, 22, 24" are sizes."""
    if len(run) == 1:
        return True
    steps = [_step(how, a, b) for (_, a), (_, b) in zip(run, run[1:], strict=False)]
    if how in (_NUMBER, WEEK, QUARTER, YEAR):
        return steps.count(1) >= 0.8 * len(steps)
    if len(run) < _FEW:
        return steps[0] <= (1 if how == MONTH else 3)
    return True


def _step(how: str, before: tuple[int, ...], place: tuple[int, ...]) -> int:
    """How many days, months or whatever the columns are, from one to the next."""
    if how == WEEKDAY:
        return (place[0] - before[0]) % 7
    if how == MONTH:
        months = place[1] - before[1]
        return months + 12 * (place[0] - before[0]) if place[0] else months % 12
    if how not in _DATED:
        return place[-1] - before[-1]
    if place[0]:
        return (dt.date(*place) - dt.date(*before)).days
    later = 2004 if place < before else 2000
    return (dt.date(later, *place[1:]) - dt.date(2000, *before[1:])).days % 366


def _length(run: Run) -> int:
    pairs = zip(run.places, run.places[1:], strict=False)
    return sum(_step(run.how, a, b) for a, b in pairs) * (28 if run.how == MONTH else 1)


def _same_day(places: tuple[tuple[int, ...], ...]) -> bool:
    return len({place[2] for place in places}) == 1


# --- the header --------------------------------------------------------------------------------


def header_at(rows: Sequence[Cells]) -> int | None:
    """The row that names the periods among the first rows of a sheet: numbers stand under it. The
    dates of an ordinary table have more dates under them, a row that numbers the columns ("1, 2,
    3, ...") has words, and a row of its numbers has the names of the columns above it."""
    runs = [find(row) for row in rows]
    best: tuple[bool, int] | None = None
    for at, run in enumerate(runs):
        if run is None or len(run.columns) < _FEW:
            continue
        above = sum(
            not _blank(rows[row][column])
            for row in range(at)
            for column in run.columns
            if column < len(rows[row]) and not _is_weekdays(runs[row])
        )
        under = [
            cell
            for row in range(at + 1, len(rows))
            for column in run.columns
            if column < len(rows[row])
            and not _blank(cell := rows[row][column])
            and not _is_weekdays(runs[row])
        ]
        numbers = sum(reading.is_number(cell) for cell in under)
        if not numbers or numbers < MOST * len(under) or above * 3 > len(run.columns):
            continue
        found = _is_weekdays(run), at  # above "1, 2, 3" they may stand too
        best = min(best, found) if best else found
    return best[1] if best else None


def _is_weekdays(run: Run | None) -> bool:
    return run is not None and run.how == WEEKDAY


def is_weekdays(row: Cells) -> bool:
    """Whether a row under the header says once more what days they are: "Mon, Tue, Wed"."""
    return _is_weekdays(find(row))


def names_at(rows: Sequence[Cells], at: int) -> tuple[list[str | None], int]:
    """The names of the columns where the header takes two rows: the days in the lower one, and
    "Tovar" and "Narx" beside them in the upper one. Also how many rows above were not used."""
    header = list(rows[at])
    above = at - 1
    if above < 0 or sum(not _blank(cell) for cell in rows[above]) < 2:
        return header, at  # a title is one cell, and names no column
    header += [None] * (len(rows[above]) - len(header))
    used = False
    for column, cell in enumerate(rows[above]):
        if _blank(header[column]) and not _blank(cell):
            header[column] = cell
            used = True
    return header, above if used else at


def _blank(cell: str | None) -> bool:
    return not cell or cell.isspace()


# --- when --------------------------------------------------------------------------------------


def dates(
    run: Run, about: Iterable[str], filled: Sequence[bool], today: dt.date | None
) -> tuple[list[dt.date | None] | None, bool]:
    """The first day of each period, or None where the file does not tell, and whether that is
    certain. `about` are the texts around the table: its sheet's name and its title. `filled` says
    which columns have a number. A year that is not written is the last one in which none of those
    was still to come by `today`, when the file was sent."""
    if run.how not in (*_DATED, _NUMBER, MONTH):
        return None, True
    year, of, sure = _said(about)
    places = [(place + (1,))[:3] for place in run.places]  # a month begins on its first day
    if run.how == _NUMBER:
        if of is None:
            last = max(place[2] for place, some in zip(places, filled, strict=True) if some)
            of, sure = _month_until(last, today), False
        if of is None:
            return None, True
        places = [(0, of, day) for _, _, day in places]
    if places[0][0]:
        sure = True  # each name has its year
    else:
        turned = [sum(b < a for a, b in zip(places[: i + 1], places[1 : i + 1], strict=False))
                  for i in range(len(places))]  # fmt: skip
        if year is None:
            if today is None:
                return None, True
            end = max((at for at, some in enumerate(filled) if some), default=0)
            _, last, day = places[end]
            year = today.year - turned[end] - ((last, day) > (today.month, today.day))
            sure = False
        places = [(year + later, *place[1:]) for later, place in zip(turned, places, strict=True)]
    found: list[dt.date | None] = []
    for place, some in zip(places, filled, strict=True):
        try:
            found.append(dt.date(*place))
        except ValueError:  # the column "31" of November, which has to be empty
            if some:
                return None, True
            found.append(None)
    return found, sure


def _month_until(day: int, today: dt.date | None) -> int | None:
    """The month of a table that has numbers until this day of it, if it was sent soon after: it
    is kept day by day, or was finished with the month."""
    if today is None:
        return None
    if 0 <= today.day - day <= LATE:
        return today.month
    before = today.replace(day=1) - dt.timedelta(days=1)
    return before.month if 0 <= before.day - day <= LATE else None


def _said(about: Iterable[str]) -> tuple[int | None, int | None, bool]:
    """The year and the month that the texts around a table name, if they name one, and whether
    that is certain. "December 2026" is; so is a period, "01.12.2026 - 31.12.2026"; a date alone
    may as well be the day on which the sheet was printed."""
    texts = list(about)
    whole = [(int(y or z), int(m or n)) for t in texts for m, y, z, n in _WHOLE_DATE.findall(t)]
    years: set[int] = set()
    months: set[int] = set()
    for text in texts:
        rest = _WHOLE_DATE.sub(" ", text)
        parts = _PART.findall(fold(rest))
        years |= {int(part) for part in parts if part.isdecimal() and int(part) in _YEARS}
        months |= {number for part in parts if not part.isdecimal() and (number := month(part))}
        months |= {
            int(m or n)
            for m, y, z, n in _MONTH_OF.findall(rest)
            if int(y or z) in _YEARS and 1 <= int(m or n) <= 12
        }
    sure = len(whole) != 1 or bool(years and months)
    if not years:
        years = {year for year, _ in whole if year in _YEARS}
    if not months:
        months = {number for _, number in whole if 1 <= number <= 12}
    return (
        years.pop() if len(years) == 1 else None,
        months.pop() if len(months) == 1 else None,
        sure,
    )


def without_date(name: str) -> str:
    """The name of a file but for a whole date in it: the day it was saved says nothing of the
    days inside."""
    return _WHOLE_DATE.sub(" ", name)


# --- what the numbers are ----------------------------------------------------------------------


@dataclass(frozen=True)
class Line:
    """One row of the table."""

    n: int
    name: str
    price: float | None
    numbers: tuple[float, ...]  # one for each period, 0 where there is none
    sums: tuple[float, ...] = ()  # the other numbers of the row, which may add up those


@dataclass(frozen=True)
class Meaning:
    kind: str | None  # QUANTITY, AMOUNT, or None where it cannot be told
    sure: bool
    # Rows that are another row in money, and which one: {row: the row that it repeats}.
    money_of: dict[int, int] = field(default_factory=dict)


def understand(
    lines: Sequence[Line],
    sums: Sequence[str] = (),
    totals: Sequence[Sequence[float]] = (),
    about: Iterable[str] = (),
) -> Meaning:
    """What the numbers under the periods are. `sums` are the names of `Line.sums`, `totals` the
    rows of the file that add others up, and `about` the texts around the table."""
    if money_of := _in_money(lines):
        return Meaning(QUANTITY, True, money_of)
    cells = [(line.price, number) for line in lines for number in line.numbers if number]
    if not cells:
        return Meaning(None, False)
    priced = [(price, abs(number)) for price, number in cells if price]
    if priced and (_adds_money(lines, len(sums)) or any(_is_money(lines, row) for row in totals)):
        return Meaning(QUANTITY, True)
    if len(priced) * 2 >= len(cells):
        times = [(n / p, p) for p, n in priced]
        whole = [(t, p) for t, p in times if t >= 1 and abs(t - round(t)) < 1e-6]
        chance = -sum(math.log(max(p, 1)) for _, p in whole)
        if len(whole) >= MOST * len(times) and chance <= math.log(CHANCE):
            # Always the price itself: one piece at a time, or the prices of other days.
            return Meaning(AMOUNT, len(times) >= _FEW and max(whole)[0] > 1)
        # Numbers that are mostly near the price are prices themselves, and thousands of pieces
        # are likelier money that was rounded.
        near = sum(0.5 < t < 2 for t, _ in times)
        few = sorted(number for _, number in priced)[len(priced) // 2] < THOUSAND
        return Meaning(QUANTITY if few and near * 2 <= len(times) else None, False)
    for at, name in enumerate(sums):  # "Jami soni" of the row, "Jami summa" of the row
        if (kind := _kind_of(words(name))) and _adds(lines, at):
            return Meaning(kind, True)
    if kind := _kind_of([word for text in about for word in words(text)]):
        return Meaning(kind, False)
    sizes = sorted(abs(number) for _, number in cells)
    if sizes[len(sizes) // 2] < THOUSAND:
        return Meaning(QUANTITY, False)
    whole = sum(size % 100 == 0 for size in sizes)
    if sizes[len(sizes) // 10] >= THOUSAND and whole >= 0.8 * len(sizes):
        return Meaning(AMOUNT, False)
    return Meaning(None, False)


def _kind_of(said: list[str]) -> str | None:
    money, pieces = has(said, _MONEY), has(said, _PIECES)
    return None if money == pieces else AMOUNT if money else QUANTITY


def _in_money(lines: Sequence[Line]) -> dict[int, int]:
    """Many a table is written twice: the pieces of each good above, and the same in money below.
    Counted together they are neither. A row repeats another of its name when each of its numbers
    is that one's times its price. Where no price is written, the whole lower half must be such."""
    if len(lines) > LONGEST:
        return {}
    seen: dict[str, list[Line]] = {}
    found: dict[int, int] = {}
    priced = True
    for line in lines:
        if not any(line.numbers):
            continue
        of = seen.setdefault(line.name, [])
        twin = next((other for other in of[:50] if _is_times(line, other)), None)
        if twin is None:
            of.append(line)
        else:
            found[line.n] = twin.n
            priced = priced and bool(twin.price)
    if not priced and len(set(found.values())) < sum(map(len, seen.values())):
        return {}
    return found


def _is_times(line: Line, other: Line) -> bool:
    price = other.price
    if not price:
        price = next((n / o for n, o in zip(line.numbers, other.numbers, strict=True) if o), 0)
        if price < 10 or sum(map(bool, other.numbers)) < 2:
            return False
    if price == 1 or not any(other.numbers):
        return False
    pairs = zip(line.numbers, other.numbers, strict=True)
    return all(_near(number, one * price) for number, one in pairs)


def _adds_money(lines: Sequence[Line], width: int) -> bool:
    """Whether some number of each row is its price times all of its pieces."""
    for at in range(width):
        rows = [
            (line.sums[at], line.price * sum(line.numbers))
            for line in lines
            if line.price and line.price != 1 and line.sums[at] and sum(line.numbers)
        ]
        if len(rows) > 1 and sum(_near(a, b) for a, b in rows) >= MOST * len(rows):
            return True
    return False


def _adds(lines: Sequence[Line], at: int) -> bool:
    rows = [(line.sums[at], sum(line.numbers)) for line in lines if any(line.numbers)]
    return len(rows) > 1 and sum(_near(a, b) for a, b in rows) >= MOST * len(rows)


def _is_money(lines: Sequence[Line], total: Sequence[float]) -> bool:
    """Whether a row under the table is what each day's pieces came to."""
    days = [
        (number, sum(line.price * line.numbers[at] for line in lines if line.price))
        for at, number in enumerate(total)
    ]
    sold = [pair for pair in days if any(pair)]
    return len(sold) > 1 and all(_near(a, b) for a, b in sold)


def adds_up(lines: Sequence[Line], total: Sequence[float]) -> bool:
    """Whether a row under the table is the sum of the numbers above it, or of their money."""
    counted = (sum(line.numbers[at] for line in lines) for at in range(len(total)))
    return _is_money(lines, total) or all(map(_near, total, counted))


def _near(written: float, counted: float) -> bool:
    return abs(written - counted) <= max(NEAR * abs(counted), 0.01)


# --- what the new columns are called -----------------------------------------------------------

_OWN = {
    "uz": {
        "date": "Sana", QUANTITY: "Soni", AMOUNT: "Summa", None: "Ko'rsatkich", "other": "Natija",
        DAY: ("Kun", "kunma-kun"), WEEKDAY: ("Hafta kuni", "kunma-kun"),
        WEEK: ("Hafta", "haftama-hafta"), MONTH: ("Oy", "oyma-oy"),
        QUARTER: ("Chorak", "chorakma-chorak"), YEAR: ("Yil", "yilma-yil"),
    },
    "uz-cyrl": {
        "date": "Сана", QUANTITY: "Сони", AMOUNT: "Сумма", None: "Кўрсаткич", "other": "Натижа",
        DAY: ("Кун", "кунма-кун"), WEEKDAY: ("Ҳафта куни", "кунма-кун"),
        WEEK: ("Ҳафта", "ҳафтама-ҳафта"), MONTH: ("Ой", "ойма-ой"),
        QUARTER: ("Чорак", "чоракма-чорак"), YEAR: ("Йил", "йилма-йил"),
    },
    "ru": {
        "date": "Дата", QUANTITY: "Количество", AMOUNT: "Сумма", None: "Показатель",
        "other": "Значение",
        DAY: ("День", "по дням"), WEEKDAY: ("День недели", "по дням"),
        WEEK: ("Неделя", "по неделям"), MONTH: ("Месяц", "по месяцам"),
        QUARTER: ("Квартал", "по кварталам"), YEAR: ("Год", "по годам"),
    },
    "en": {
        "date": "Date", QUANTITY: "Quantity", AMOUNT: "Amount", None: "Figure", "other": "Result",
        DAY: ("Day", "by day"), WEEKDAY: ("Weekday", "by day"),
        WEEK: ("Week", "by week"), MONTH: ("Month", "by month"),
        QUARTER: ("Quarter", "by quarter"), YEAR: ("Year", "by year"),
    },
}  # fmt: skip
_ENGLISH = frozenset("product item name price date goods quantity category cost shop store".split())
_UZBEK = frozenset("mahsulot maxsulot narx tovar nomi soni sana mol turi dokon jami".split())
_UZBEK_CYRILLIC = frozenset("narx narxi mahsulot maxsulot soni sana jami nomi turi dokon".split())


@dataclass(frozen=True)
class Called:
    """What the new columns are called, in the language of the table's own."""

    when: str  # the column of dates, or of the periods as they were written
    number: str
    sheet: str  # what is added to the sheet's name: "by day"


def called(names: Sequence[str], each: str, dated: bool, kind: str | None) -> Called:
    """`names` are those of the columns beside the periods."""
    text = " ".join(names)
    said = words(text)
    if re.search("[а-яё]", text, re.IGNORECASE):
        uzbek = re.search("[ўқғҳ]", text, re.IGNORECASE) or has(said, _UZBEK_CYRILLIC)
        own = _OWN["uz-cyrl" if uzbek else "ru"]
    else:
        own = _OWN["en" if has(said, _ENGLISH) and not has(said, _UZBEK) else "uz"]
    period, by = own[each]
    taken = {name.strip().casefold() for name in names}  # "Ko'rsatkich" may name the rows
    number = own["other"] if own[kind].casefold() in taken else own[kind]
    return Called(own["date"] if dated else period, number, by)

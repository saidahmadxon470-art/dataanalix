"""Numbers and dates as a reader of each language expects them."""

import datetime as dt
import math
import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

TASHKENT = dt.timezone(dt.timedelta(hours=5))
SPACE = "\u00a0"  # between thousands: a number is never broken over two lines

_MONTHS = {
    "en": ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"),
    "uz": ("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust",
           "sentabr", "oktabr", "noyabr", "dekabr"),
    "ru": ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
           "сентября", "октября", "ноября", "декабря"),
}  # fmt: skip
# Russian has another form for a month that stands alone.
_ALONE = _MONTHS | {
    "ru": ("январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август",
           "сентябрь", "октябрь", "ноябрь", "декабрь"),
}  # fmt: skip
_SHORT = {
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "uz": ("yan", "fev", "mar", "apr", "may", "iyn", "iyl", "avg", "sen", "okt", "noy", "dek"),
    "ru": ("янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"),
}


def number(value, language: str = "en", digits: int = 2) -> str:
    """12345.678 -> '12,345.68' (English) or '12 345,68' (Uzbek, Russian). None -> a dash."""
    if value is None:
        return "-"
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "-"
    text = f"{_rounded(value, digits):,f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text == "-0":
        text = "0"
    if language in ("uz", "ru"):
        return text.replace(",", SPACE).replace(".", ",")
    return text


def _rounded(value: float, digits: int) -> Decimal:
    """A half goes up, as browsers round: the page and the files then show the same number."""
    if abs(value) >= 1e15:  # no room for cents
        return Decimal(int(value))
    return Decimal(repr(value)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)


def amount(value, language: str = "en") -> str:
    """Money in a sentence: cents matter only in small sums."""
    large = isinstance(value, float) and abs(value) >= 1000
    return number(value, language, 0 if large else 2)


def short(value: float, language: str, units: tuple[str, str, str]) -> str:
    """For places without room: "12.4 mln". `units`: a thousand, a million, a billion."""
    size = abs(value)
    for by, unit in ((1e9, units[2]), (1e6, units[1]), (1e3, units[0])):
        if size >= by and size >= 10_000:
            text = number(value / by, language, 0 if size / by >= 100 else 1)
            return f"{text}{'' if language == 'en' else SPACE}{unit}"
    return number(value, language, 0 if size >= 100 else 1)


# "534380000", "534 380 000" and "48.7", but no part of a date, a time, a code or a number with
# marks of its own.
_BARE = (
    r"(?<![\w.,/:])(?<![\w.,/:-]-)(?P<bare>[1-9]\d{0,2}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?"
    r"|[1-9]\d{4,}|\d+\.\d+)(?![\w/:-]|[.,]\d)"
)
# "2026-10-31", "2026-10", "2026-W44", "2026-Q4", with the Uzbek ending that may follow.
_CODE = r"\d{4}-(?:(?:0[1-9]|1[0-2])(?:-\d{2})?|W\d{2}|Q[1-4])"
_WHEN = (
    rf"(?<![\w.,/:-])(?P<when>{_CODE})"
    r"(?:[ -]?(?P<end>dan|gacha|dagi|da|ga|ning|ni)(?!\w)|(?![\w:-]|[.,/]\d))"
)


# A word begun in one alphabet and ended in the other, as models sometimes write: "ойidagi".
_MIXED = re.compile(r"[^\W\d_]*(?:[A-Za-z][\u0400-\u04ff]|[\u0400-\u04ff][A-Za-z])[^\W\d_]*")
_LATIN = dict(zip("абвгдезийклмнопрстуфхэқҳ", "abvgdeziyklmnoprstufxeqh", strict=True)) | {
    "ё": "yo", "ж": "j", "ц": "ts", "ч": "ch", "ш": "sh", "ъ": "'", "ы": "i", "ь": "",
    "ю": "yu", "я": "ya", "ў": "o'", "ғ": "g'",
}  # fmt: skip
_LATIN = str.maketrans(
    _LATIN | {letter.upper(): own.capitalize() for letter, own in _LATIN.items()}
)


def _one_alphabet(text: str, names: Iterable[str]) -> str:
    """Latin words without Cyrillic letters among theirs. A name of the table that has them stays,
    also with an ending: "Шакарning"."""

    def written(match: re.Match) -> str:
        own = {part for name in names for part in re.findall(r"[^\W\d_]*[\u0400-\u04ff]\w*", name)}
        return match[0] if match[0].startswith(tuple(own)) else match[0].translate(_LATIN)

    return _MIXED.sub(written, text)


def sentence(text: str, language: str, names: Iterable[str] = (), latin: bool = True) -> str:
    """A model's sentence with its bare numbers, days, weeks and months written as they are
    elsewhere. The `names` in it stay as they are: a good may be called "Cola 1.5 l". Uzbek in
    Cyrillic is not `latin`: its dates stay, for the names of months here are in Latin letters."""
    names = set(names)
    if latin and language != "ru":
        text = _one_alphabet(text, names)
    kept = {name for name in names if re.search(r"\d", name) and not re.fullmatch(_CODE, name)}
    longest = sorted(kept, key=len, reverse=True)[:500]
    pattern = "|".join([*map(re.escape, longest), _WHEN, _BARE])

    def written(match: re.Match) -> str:
        if code := match["when"]:
            if not latin:
                return match[0]
            kind = {"W": "week", "Q": "quarter"}.get(code[5], "day" if code[7:] else "month")
            return period(code, kind, language) + (match["end"] or "")
        if (bare := match["bare"]) is None:
            return match[0]
        bare = re.sub(r"\s", "", bare).replace(",", ".")
        value = float(bare) if "." in bare else int(bare)
        if value < 1:  # a share or a rate: each of its digits counts
            return bare if language == "en" else bare.replace(".", ",")
        return amount(value, language)

    return re.sub(pattern, written, text)


def percent(value, language: str = "en", signed: bool = False) -> str:
    if value is None:
        return "-"
    sign = "+" if signed and _rounded(value, 1) > 0 else ""
    return sign + number(value, language, 1) + (f"{SPACE}%" if language == "ru" else "%")


# --- dates -------------------------------------------------------------------------------------


def day(date: dt.date, language: str = "en", year: bool = True) -> str:
    month = _MONTHS[language][date.month - 1]
    if language == "en":
        return f"{month} {date.day}, {date.year}" if year else f"{month} {date.day}"
    if language == "uz":
        return f"{date.year}-yil {date.day}-{month}" if year else f"{date.day}-{month}"
    return f"{date.day} {month} {date.year}" if year else f"{date.day} {month}"


def month(year: int, number: int, language: str = "en") -> str:
    name = _ALONE[language][number - 1]
    return f"{year}-yil {name}" if language == "uz" else f"{name} {year}"


def span(first: dt.date, last: dt.date, language: str = "en") -> str:
    """Two days as one stretch of time, without saying anything twice."""
    if first == last:
        return day(first, language)
    if first.year != last.year:
        return f"{day(first, language)} – {day(last, language)}"
    if first.month != last.month:
        if language == "uz":
            return f"{day(first, language)} – {day(last, language, year=False)}"
        return f"{day(first, language, year=False)} – {day(last, language)}"
    if first.day == 1 and (last + dt.timedelta(days=1)).day == 1:
        return month(first.year, first.month, language)
    name = _MONTHS[language][first.month - 1]
    if language == "en":
        return f"{name} {first.day}–{last.day}, {first.year}"
    if language == "uz":
        return f"{first.year}-yil {first.day}–{last.day}-{name}"
    return f"{first.day}–{last.day} {name} {first.year}"


def days(found: dict | None, language: str, whole: str) -> str | None:
    """The days a report is about, from its stored content."""
    if not found:
        return None
    first, last = (dt.date.fromisoformat(found[key]) for key in ("first", "last"))
    text = span(first, last, language)
    return f"{text} ({whole})" if found.get("whole") else text


def period(label: str | None, kind: str | None, language: str = "en", short: bool = False) -> str:
    """A period of the engine ("2026-W48") as people say it. `short` is for the axis of a chart."""
    if not label or not kind:
        return label or "-"
    try:
        if kind == "day":
            date = dt.date.fromisoformat(label[:10])
            return _short(date, language) if short else day(date, language)
        if kind == "week":
            monday = dt.date.fromisocalendar(int(label[:4]), int(label[-2:]), 1)
            if short:
                return _short(monday, language)
            return span(monday, monday + dt.timedelta(days=6), language)
        if kind == "month":
            year, number = int(label[:4]), int(label[5:7])
            if short:
                return f"{_SHORT[language][number - 1]} {year}"
            return month(year, number, language)
        if kind == "quarter":
            year, quarter = label[:4], label[-1]
            return {
                "en": f"Q{quarter} {year}" if short else f"quarter {quarter} of {year}",
                "uz": f"{quarter}-chorak {year}" if short else f"{year}-yil {quarter}-chorak",
                "ru": f"{quarter} кв. {year}" if short else f"{quarter} квартал {year}",
            }[language]
    except ValueError:
        pass
    return label


def _short(date: dt.date, language: str) -> str:
    return f"{date.day} {_SHORT[language][date.month - 1]}"


def moment(iso: str, language: str = "en") -> str:
    """When something was done, by the clock in Tashkent."""
    at = dt.datetime.fromisoformat(iso).astimezone(TASHKENT)
    return f"{day(at.date(), language)}, {at:%H:%M}"

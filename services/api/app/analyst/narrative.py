"""Compact results for the model, and a check that its explanation invents no numbers."""

import json
import re
from calendar import monthrange
from collections.abc import Iterator
from typing import Any

MAX_ROWS = 25
MAX_CHARS = 8000
# A number as people and models write it: 76163, 76,163, 76.163.000, 76 163.5 (the space may be one
# that does not break the line), 48,5. A mark or a space belongs to the number only before three
# digits, so "100, 200" is two numbers.
_NUMBER = re.compile(
    r"(?<![\w.])[-\u2212]?"
    r"(?:\d{1,3}(?:([., \u00a0\u202f\u2009])\d{3})(?:\1\d{3})*(?!\d)|\d+)"
    r"(?:[.,]\d+)?(?:e[+-]?\d+)?",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"\s?(?:%|(?:foiz|фоиз|процент|percent)\w*)", re.IGNORECASE)
# "8 mln", "48,2 mingta", "3 млн. 250 тысяч", "12k": the number is read together with the word.
_UNIT = re.compile(
    r"[\s-]?(?:(ming|минг|тыс|thousand|(?<=\d)k\b)|(mln|million|млн|миллион|(?<=\d)(?-i:M)\b)"
    r"|(mlrd|milliard|млрд|миллиард|billion|(?<=\d)bn\b))[^\W\d_]*\.?",
    re.IGNORECASE,
)
_REST = re.compile(r"\d{1,3}")  # "42 ming 500"
# What says that a table is kept in thousands or millions: "Summa (ming so'm)", "Сумма, тыс.", and
# in a name "Sales ($K)" and "Revenue, '000" too.
_KEPT_IN = re.compile(
    r"(?<![^\W\d_])(?:ming|минг|тыс|thousand|mln|million|млн|миллион|mlrd|milliard|млрд|миллиард"
    r"|billion|bn\b)",
    re.IGNORECASE,
)
_KEPT_IN_SHORT = re.compile(r"(?<![^\W_])[kmкм](?![^\W_])|(?<!\d)(?:1\s?)?000", re.IGNORECASE)
# 24.12.2026, 24.12, 12.2026: a date that the results have as 2026-12-24, or in the same way when
# it is a cell of the table.
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})(?:-(\d{2}))?(?!\d)")
_DOTTED = re.compile(r"(?<![\w.,])(?:(\d{1,2})[./])?(\d{1,2})[./](\d{4}|\d{2})(?!\d|[.,/]\d|\s?%)")
_SMALL = 20  # "top 3", "two periods": counting words are not statistics


def compact(value: Any, rows: int = MAX_ROWS) -> Any:
    """The same result with long lists cut, so the prompt stays bounded."""
    if isinstance(value, list):
        cut = [compact(item, rows) for item in value[:rows]]
        return cut + [{"omitted": len(value) - rows}] if len(value) > rows else cut
    if isinstance(value, dict):
        return {key: compact(item, rows) for key, item in value.items()}
    if isinstance(value, str):
        return value[:120]
    return value


def _loss(value: Any) -> bool:
    return isinstance(value, int | float) and value < 0


def without_parts_of_a_loss(data: Any) -> Any:
    """The same result without percentages where one of the groups is below zero: "its share of the
    profit is -0.7%" tells nothing. The page leaves them out as well."""
    if not isinstance(data, dict):
        return data
    groups, sides = data.get("groups") or [], ("top", "bottom")
    if groups and "shares" in groups[0]:
        lost = [
            any(map(_loss, found)) for found in zip(*(g["values"] for g in groups), strict=True)
        ]
        told = [
            g | {"shares": [None if at else s for s, at in zip(g["shares"], lost, strict=True)]}
            for g in groups
        ]
        return data | {"groups": told}
    if any(_loss(item["result"]) for side in sides for item in data.get(side) or []):
        return data | {side: [item | {"share": None} for item in data[side]] for side in sides}
    return data


def for_model(results: list[dict]) -> str:
    rows = MAX_ROWS
    while True:
        text = json.dumps(compact(results, rows), default=str, ensure_ascii=False)
        if len(text) <= MAX_CHARS or rows <= 3:
            return text[:MAX_CHARS]
        rows //= 2


def _written(match: re.Match) -> tuple[int, int, int] | None:
    """The year, the month and the day, or 0 for the day, of 24.12.2026, 24.12.26 and 12.2026.
    None for 24.12, which may be just a number, and for what is no date."""
    day, month, year = int(match[1] or 0), int(match[2]), int(match[3])
    if len(match[3]) == 2:
        year += 2000
        if not day:
            return None
    return (year, month, day) if 1 <= month <= 12 else None


def _iso(match: re.Match) -> str:
    if not (date := _written(match)):
        return match[0]
    return "-".join(f"{part:02d}" for part in date if part)


def _parts(value: Any) -> Iterator[int | float | str]:
    """Every number and every text there."""
    if isinstance(value, list | dict):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _parts(item)
    elif isinstance(value, int | float | str) and not isinstance(value, bool):
        yield value


def texts(value: Any) -> set[str]:
    return {part for part in _parts(value) if isinstance(part, str)}


def _numbers(value: Any) -> set[float]:
    found: set[float] = set()
    for part in _parts(value):
        if not isinstance(part, str):
            found.add(float(part))
            continue
        text, at = _DOTTED.sub(_iso, part), 0  # so that 24 of 24.12.2026 is known by itself
        while token := _NUMBER.search(text, at):
            ways = _ways(text, token)
            found |= {number for _, readings, _ in ways for number, _ in readings}
            at = ways[0][0]
    return found


def _readings(token: str) -> set[tuple[float, float]]:
    """What a written number may mean, with what its last digit counts: "1,234" is 1234 in English
    and 1.234 in Uzbek."""
    plain = re.sub(r"\s", "", token).replace("\u2212", "-")
    texts = [plain.replace(",", ".")]
    for mark, point in (",.", ".,"):
        if re.fullmatch(rf"-?[1-9]\d{{0,2}}(\{mark}\d{{3}})+(\{point}\d+)?", plain):
            texts.append(plain.replace(mark, "").replace(point, "."))
    found = set()
    for text in texts:
        try:
            found.add((float(text), 10.0 ** -len(text.partition(".")[2])))
        except ValueError:
            pass
    return found


# Where a number ends, its readings, and what it is: "plain", "percent" or "units".
Way = tuple[int, set[tuple[float, float]], str]


def _ways(text: str, token: re.Match) -> list[Way]:
    """How far a number goes, the longest way first: "8 mln 42 ming 500" is one number, and
    "8 mln 12" in "8 mln 12 ta savdodan" may be two."""
    total, size, end, number = {(0.0, 0.0)}, float("inf"), token.end(), token
    while number and (unit := _UNIT.match(text, number.end())):
        scale = 1000.0**unit.lastindex
        if scale >= size:
            break
        parts = _readings(number[0])
        total = {(have + n * scale, last * scale) for have, _ in total for n, last in parts}
        size, end = scale, unit.end()
        gap = re.compile(r"\s*").match(text, end)
        number = _NUMBER.match(text, gap.end())
    if size == float("inf"):
        percent = _PERCENT.match(text, end)
        kind = "percent" if percent else "plain"
        return [(percent.end() if percent else end, _readings(token[0]), kind)]
    ways: list[Way] = [(end, total, "units")]
    if number and _REST.fullmatch(number[0]) and not _PERCENT.match(text, number.end()):
        ways.insert(0, (number.end(), {(n + int(number[0]), 1.0) for n, _ in total}, "units"))
    return ways


def _close(number: float, last: float, kind: str, known: set[float]) -> bool:
    for value in known:
        # The text may round to what a reader needs: 12.3457 -> 12.35, 0.1234 -> 12.34%.
        for shown in (value, value * 100) if kind == "percent" else (value,):
            # "Fell by 12.4%" is said of -12.4. A minus that is written has to be in the results.
            if number >= 0:
                shown = abs(shown)
            slack = max(abs(shown) * 0.005, 0.0051)
            if kind == "percent":  # 12% is said of 12.34
                slack = max(slack, last / 2)
            elif kind == "units":  # "8 mln" is said of 8 042 500, and never of 7 600 000
                slack = max(slack, min(last / 2, abs(shown) * 0.025))
            if abs(number - shown) <= slack:
                return True
    return False


def _harmless(token: str, number: float) -> bool:
    """A counting word, or a year."""
    return token.lstrip("-\u2212").isdigit() and (abs(number) <= _SMALL or 1900 <= number <= 2100)


def _dates(value: Any) -> set[tuple]:
    """Every (year, month, day), (year, month) and (month, day) there."""
    found: set[tuple] = set()
    for part in _parts(value):
        for year, month, day in _ISO.findall(_DOTTED.sub(_iso, str(part))):
            found |= {(int(year), int(month))}
            if day:
                found |= {(int(year), int(month), int(day)), (int(month), int(day))}
    return found


def _without_dates(text: str, dates: set[tuple]) -> tuple[str, list[str]]:
    """The text without its dates (24.12.2026), and those that are not known."""
    unknown = []

    def read(match: re.Match) -> str:
        if not (date := _written(match)):  # 24.12 is a day if the results have it, or a number
            day_month = (int(match[3]), int(match[2]))
            return " " if not match[1] and day_month in dates else match[0]
        year, month, day = date
        ends = (1, monthrange(year, month)[1]) if (year, month) in dates else ()
        if (date if day else (year, month)) not in dates and day not in ends:
            unknown.append(match[0])
        return " "

    return _DOTTED.sub(read, text), unknown


def _named(value: Any) -> re.Pattern | None:
    """Finds the names there that end in digits, with other digits behind them: a good called
    "Choy 95" brought 100 000, and "Choy 95 100 000" holds no 95 100 000."""
    names = {name for name in texts(value) if re.search(r"[^\W\d_].*\d$", name)}
    if not names:
        return None
    longest = "|".join(map(re.escape, sorted(names, key=len, reverse=True)[:500]))
    return re.compile(rf"(?<!\w)(?:{longest})(?=\s[1-9])")


def unverified(texts: list[str], results: list[Any], question: str) -> list[str]:
    """Numbers in the model's text that are in neither the results nor the question."""
    known, dates = _numbers([results, question]), _dates([results, question])
    named = _named(results)
    bad = []
    for text in texts:
        if named:
            text = named.sub(" ", text)
        text, unknown = _without_dates(text, dates)
        bad += unknown
        at = 0
        while token := _NUMBER.search(text, at):
            ways = _ways(text, token)
            at = next(
                (
                    end
                    for end, readings, kind in ways
                    if any(
                        (kind == "plain" and _harmless(token[0], number))
                        or _close(number, last, kind, known)
                        for number, last in readings
                    )
                ),
                0,
            )
            if not at:
                at = ways[-1][0]
                bad.append(text[token.start() : at].rstrip(" ."))
    return bad


def _kept_in_units(told: list[dict], question: str) -> bool:
    names = [question]
    for part in told:  # the table and its results
        names += [str(part.get("name")), str(part.get("sheet")), *map(str, part.get("columns", []))]
    return any(_KEPT_IN_SHORT.search(name) for name in names) or any(
        _KEPT_IN.search(str(part)) for part in _parts([told, question])
    )


def in_full(texts: list[str], told: list[dict], question: str) -> list[str]:
    """The texts without a word for thousand or million that does not belong there: a real model
    wrote "6 660 000 ming so'm" of a result of 6 660 000. It is left out behind a number that is a
    result as it stands and is known in no other way, and nowhere if the table may be kept in
    thousands: a number without the word would be wrong there, so that text is withheld."""
    if _kept_in_units(told, question):
        return texts
    known = _numbers([told, question])
    results = {float(part) for part in _parts(told) if not isinstance(part, str)}
    return [_in_full(text, known, results) for text in texts]


def _in_full(text: str, known: set[float], results: set[float]) -> str:
    kept, at = "", 0
    for token in _NUMBER.finditer(text):
        unit = _UNIT.match(text, token.end())
        if not unit or re.match(r"\s*\d", text[unit.end() :]):  # "8 mln 42 ming"
            continue
        ways = [(n, last, kind) for _, found, kind in _ways(text, token) for n, last in found]
        if any(_close(*way, known) for way in ways) or not any(
            abs(n) >= 1000 and abs(n - (value if n < 0 else abs(value))) <= max(last / 2, 0.0051)
            for n, last in _readings(token[0])
            for value in results
        ):
            continue
        word, after = unit[unit.lastindex].lower(), text[unit.end() :].lstrip()
        ending = text[unit.end(unit.lastindex) : unit.end()]
        kept += text[at : token.end()]
        if word in ("ming", "минг") and ending.rstrip("."):  # "mingta", "мингни"
            kept += " " + ending.rstrip(".")
        if ending.endswith(".") and (not after or after[0].isupper()):  # not that of "тыс."
            kept += "."
        at = unit.end()
    return kept + text[at:]

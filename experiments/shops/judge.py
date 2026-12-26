"""Whether the owner of a shop got an answer: the right number, in words, in the language and the
letters of the question.

Only what a person sees is judged, never how the model planned it: any plan that leads to the right
number will do. The rules are tried in `services/api/tests/test_shop_exam.py` with a made-up model
that answers rightly and with others that go wrong on purpose.
"""

import math
import re
from collections.abc import Iterable
from difflib import SequenceMatcher

from app.analyst import matching
from app.evaluation import runner

WAYS = {"uz": "Uzbek", "uzc": "Uzbek, Cyrillic", "ru": "Russian"}
TOGETHER = " / "  # between the names of a group that has several
Shown = list[tuple[str, float]]  # what a number belongs to ("" for a total), and the number


# --- numbers -------------------------------------------------------------------------------------


def shown(steps: list[dict]) -> Shown:
    """Every number that the results put before the person, with its name."""
    out: list[tuple] = []
    for step in steps:
        if step["status"] != "succeeded" or step["verification"]["status"] == "failed":
            continue
        data = step["data"]
        match step["operation"]:
            case "aggregate":  # the page shows the totals above the groups
                out += [("", value) for value in data["totals"]]
                for group in data["groups"]:
                    name = TOGETHER.join(str(part) for part in group["key"])
                    out += [(name, value) for value in group["values"]]
                out += _averages(data)
            case "ranking":
                out += [(i["value"], i["result"]) for i in [*data["top"], *data["bottom"]]]
            case "frequency":
                out += [(i["value"], i["count"]) for i in data["values"]]
            case "compare":
                out += [(side["value"], side["result"]) for side in (data["first"], data["second"])]
                out += [("", data["difference"])]
            case "trend":
                out += [(point["period"], point["result"]) for point in data["series"]]
                out += _averages(data)
            case "summary":
                out += [("", v) for column in data["columns"] for v in column.values()]
            case "distribution":
                out += [("", data[k]) for k in ("count", "min", "max", "mean")]
    return [
        (str(name), number)
        for name, number in out
        if isinstance(number, int | float) and not isinstance(number, bool)
    ]


def _averages(data: dict) -> list[tuple]:
    """What an average day or month comes to. Results of an engine before the fourth have none."""
    return [
        (TOGETHER.join(str(part) for part in item.get("key", [])), item["average"])
        for item in data.get("averages", [])
    ]


def same(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)


_UNITS = {
    1e3: r"ming|минг|тыс\w*|thousand",
    1e6: r"mln\w*|million\w*|млн\w*|миллион\w*",
    1e9: r"mlrd\w*|milliard\w*|млрд\w*|миллиард\w*|billion\w*",
}
_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:([ .,'\u00a0\u202f\u2009])\d{3})(?:\2\d{3})*|\d+)([.,]\d+)?(?!\d)"
    r"(?:\s*(" + "|".join(_UNITS.values()) + r")(?!\w))?",
    re.IGNORECASE,
)


def numbers(text: str) -> set[float]:
    """The numbers in a text in each way they may be read: "12 345", "12.345", "12,3 mln" and
    "48 million 250 ming"."""
    found: set[float] = set()
    before: tuple[int, float, float] | None = None  # where the last one ended, it, and its unit
    for match in _NUMBER.finditer(text):
        whole, mark, rest, word = match[1], match[2], match[3] or "", match[4]
        unit = next(
            (u for u, words in _UNITS.items() if word and re.fullmatch(words, word, re.I)), 1.0
        )
        readings = {float(re.sub(r"\D", "", whole) + rest.replace(",", "."))}
        if mark in (".", ",") and not rest and len(re.findall(r"\d+", whole)) == 2:
            readings.add(float(whole.replace(",", ".")))
        readings = {reading * unit for reading in readings}
        if before and unit < before[2] and not text[before[0] : match.start()].strip():
            readings |= {before[1] + reading for reading in readings}
        found |= readings
        before = (match.end(), max(readings), unit) if unit > 1 else None
    return found


def said(number: float, text: str) -> bool:
    """A text may round to what a person needs."""
    return any(abs(abs(number) - n) <= max(abs(number) * 0.006, 0.006) for n in numbers(text))


# --- names ---------------------------------------------------------------------------------------

_MONTHS = {"10": "okt|окт|oct", "11": "noya|ноя|nov", "12": "dek|дек|dec"}
_ISO = re.compile(r"\d{4}-(\d\d)-(\d\d)")
SPELLED = 0.75  # "Chilonzor" for "Чиланзар"


def _day(text: str, name: str, month: str, number: int) -> int | None:
    """2026-12-04, 04.12.2026, "4-dekabr", "4 декабря", "December 4"."""
    found = re.search(
        rf"{name}|(?<!\d)0?{number}[./-]{month}(?!\d)"
        rf"|(?<!\d)0?{number}\W{{0,3}}(?:{_MONTHS[month]})"
        rf"|(?:{_MONTHS[month]})\w*\W{{1,3}}0?{number}(?!\d)",
        text,
        re.IGNORECASE,
    )
    return found.start() if found else None


def place(text: str, name: str, others: Iterable[str]) -> int | None:
    """Where a text first says a name, in any letters. The end of a name may be left out ("Рис
    Лазер" without "1кг") as long as no other name begins the same, and it may be spelled as the
    language of the text spells it."""
    if day := _ISO.fullmatch(name):
        return _day(text, name, day[1], int(day[2]))
    words, plain = matching.key(name).split(), matching.key(text)
    rivals = [matching.key(other).split() for other in others if other != name]
    for size in range(len(words), 0, -1):
        part = " ".join(words[:size])
        if any(" ".join(rival[:size]) == part for rival in rivals):
            break
        end = r"(?!\w)" if len(part) < 3 else ""  # "M" is a size, and not the start of a word
        if found := re.search(rf"(?<!\w){re.escape(part)}{end}", plain):
            return found.start()
    said_so = [(m.start(), m[0]) for m in re.finditer(r"\w[^\s,.:;!?()]*", plain)]
    for at in range(len(said_so) - len(words) + 1):
        window = " ".join(word for _, word in said_so[at : at + len(words)])
        likeness = _likeness(window, " ".join(words))
        if likeness >= SPELLED and all(likeness > _likeness(window, " ".join(r)) for r in rivals):
            return said_so[at][0]
    return None


def _likeness(window: str, name: str) -> float:
    """The endings of Uzbek words are left out. "Samsung A55" is nothing like "Samsung A54"."""
    if len(name) < 5 or re.findall(r"\d+", window) != re.findall(r"\d+", name):
        return 0.0
    return SequenceMatcher(None, window[: len(name)], name).ratio()


def pick(question: dict, choice: dict, look: matching.Look, others: matching.Others) -> int | None:
    """What the person who asked would press: the option that stands for just the names they mean.
    None when it is not among them."""
    meant = next(
        (
            set(thing["values"])
            for thing in question.get("means", [])
            if thing["column"] == choice["column"]
            and re.search(thing["word"], choice["written"], re.IGNORECASE)
        ),
        None,
    )
    for position in range(len(choice["options"])):
        names = matching.picked([choice], [position], look, others)
        if names and {v for named in names.values() for v in named.values} == meant:
            return position
    return None


# --- the language and the letters ----------------------------------------------------------------

_RUSSIAN = frozenset(
    "и в на по за не что это для был была было были из от к с у о как или но а же больше меньше"
    " всего самый самая самое все всех если только этот эта эти какой какая какие вас вам".split()
)
_UZBEK = frozenset(
    "ва бу шу учун билан бўйича эса энг ҳар бир жами сўм та ҳам ёки эмас йўқ қайси қанча нечта"
    " қандай бўлди бўлган экан керак ой ойида кун асосида умумий".split()
)
_UZBEK_END = re.compile(r"\w{2}(?:нинг|лар|лари|ларни|даги|ган|ади|япти|ида|дан|ни|ди|миз|сиз)$")


def written_in(text: str, names: Iterable[str]) -> str | None:
    """The way of writing: "uz", "uzc", "ru" or "en". None when a text is too short to tell. The
    names of the table are left out first: they stay in their own letters in every language."""
    for name in sorted(map(str, names), key=len, reverse=True):
        if len(name) > 1:
            text = re.sub(re.escape(name), " ", text, flags=re.IGNORECASE)
    cyrillic, latin = (len(re.findall(p, text, re.I)) for p in (r"[а-яёўқғҳ]", r"[a-z]"))
    if latin >= cyrillic:
        return runner.written_in(text)
    words = re.findall(r"[а-яёўқғҳ]+", text.casefold())
    uzbek = sum(w in _UZBEK or bool(re.search("[ўқғҳ]", w) or _UZBEK_END.search(w)) for w in words)
    russian = sum(w in _RUSSIAN or bool(re.search("[ыщ]", w)) for w in words)
    return None if uzbek == russian else "uzc" if uzbek > russian else "ru"


# --- the judgement -------------------------------------------------------------------------------


def _numbers_right(right: dict, results: Shown) -> bool:
    if "named" in right:
        return all(
            any(name in at.split(TOGETHER) and same(number, value) for at, value in results)
            for name, number in right["named"]
        )
    return all(any(same(number, value) for _, value in results) for number in right["values"])


def _words_right(right: dict, results: Shown, text: str) -> bool:
    if "named" in right:
        names = dict.fromkeys(part for at, _ in results for part in at.split(TOGETHER) if part)
        places = {name: place(text, name, names) for name in names}
        told = [places[name] for name, _ in right["named"] if places[name] is not None]
        if len(told) < right["say"]:
            return False
        first = min(at for at in places.values() if at is not None)
        return not right.get("first") or told[0] == first
    told = sum(said(number, text) for number in [*right["values"], *right.get("also", [])])
    return told >= right["say"] and not any(said(number, text) for number in right.get("wrong", []))


def judged(question: dict, seen: dict, names: Iterable[str]) -> dict:
    """`seen` is what the person gets: `status` of the plan, `message` (what is asked back or
    refused), `results` and, if it was written, `text`. `names`: of the columns and in the cells."""
    numbers_ok = words_ok = False
    text = seen["text"] if seen["status"] == "ready" else seen["message"]
    for right in question["right"]:
        if right.get("refuse"):
            this = seen["status"] in ("needs_clarification", "unsupported")
            told = bool(text)
        else:
            this = seen["status"] == "ready" and _numbers_right(right, seen["results"])
            told = this and bool(text) and _words_right(right, seen["results"], text)
        numbers_ok, words_ok = numbers_ok or this, words_ok or (this and told)
    way = written_in(text or "", names)
    letters_ok = way in (None, question["way"])
    return {
        "passed": numbers_ok and words_ok and letters_ok,
        "numbers": numbers_ok,
        "words": words_ok,
        "letters": letters_ok,
        "written_in": way,
    }

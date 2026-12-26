"""The names in a question, looked for among the names in the table.

The model plans without being shown what a text column holds, so it writes a name as the question
does: "Onlayn" where the table says "online". Here, on our own server, each name is looked for in
its column. Capital letters, apostrophes, hyphens and alphabets make no difference. The model also
says what else the same thing is called ("guruch" is "рис" and "rice"), and all of those that the
table has are taken. The step says what was read as what. A name that is not there is never
guessed: the plan waits, and the person picks one of the names that are.
"""

import re
from collections import Counter
from collections.abc import Callable, Iterable
from difflib import get_close_matches
from functools import cache, cached_property
from itertools import chain
from typing import Any, NamedTuple

from dataanalix_engine.analytics import Source
from dataanalix_engine.letters import fold

from app.analyst.context import clean

MOST = 20_000  # a column with more different values holds codes or sentences, not names
LONGEST = 120  # characters in a name
SHOWN = 10  # names offered in place of one that is not there
LISTED = 3  # names written out when a word was read as several; the rest are counted
WORDS = 100  # ways of writing one word, or names, that a filter can take, as in the engine
OTHERS = 8  # other words for one thing
THINGS = 20  # things that one plan can have other words for
MAX_CHOICES = 8  # names that one plan can ask about
BATCH = 10_000
_GAP = r"\s\-\u2010-\u2015_\"«»“”„"
_BETWEEN = re.compile(f"[{_GAP}]+")
_WORD = re.compile(rf"[^{_GAP}()\[\],;:/+&]+")
_C = re.compile("c(?!h)")
# How a word ends in a dictionary and in a table, in the letters of `key`: "краска" and "краски",
# "наушник" and "наушники", "белый" and "белая", "носок" and "носки", "kitob" and "kitoblar".
_ENDING = re.compile(r"(?<=\w{3})(?:lar|[aeioy])+$")
_FLEETING = re.compile(r"(?<=\w{2})[eo](?=(?:[klnr]|ts)$)")


def key(name: str) -> str:
    """The same for every way of writing a name: "Do'kon", "ДЎКОН" and "dokon", "Aliyev" and
    "Алиев", "Coca-Cola" and "Кока-Кола"."""
    return _BETWEEN.sub(" ", _C.sub("k", fold(name).replace("ye", "e"))).strip()


def _alike(plain: str, names: Iterable[str], cutoff: float) -> str | None:
    """The name that looks most like this one. "Samsung A55" never stands for "Samsung A54"."""
    digits = re.findall(r"\d+", plain)
    near = get_close_matches(plain, names, n=SHOWN, cutoff=cutoff)
    return next((name for name in near if re.findall(r"\d+", name) == digits), None)


def _stem(word: str) -> str:
    """The same for the forms of one word. Only for words that name a kind of thing: "Aziz" and
    "Aziza" are two people."""
    return _FLEETING.sub("", _ENDING.sub("", word))


def _meaning(text: str) -> frozenset[str]:
    return frozenset(_stem(word) for word in _WORD.findall(key(text)))


def _whole(part: str) -> re.Pattern:
    """These words, and not a part of a longer one: "Наличные" is not in "Безналичные", nor
    "choy" in "Choynak". Between a letter and a digit a word ends as well: "Samsung A" is in
    "Samsung A54"."""
    before, after = (r"\d" if end.isdigit() else r"[^\W\d_]" for end in (part[0], part[-1]))
    return re.compile(rf"(?<!{before}){re.escape(part)}(?!{after})")


def synonyms(said: Iterable[Any]) -> list[list[str]]:
    """All the words for each thing, from the model's list of `{"written", "also"}`. Entries that
    make no sense are left out: without them a name is looked for as it is written."""
    out = []
    for item in said:
        if not isinstance(item, dict) or not isinstance(item.get("also"), list):
            continue
        texts = [clean(w, LONGEST) for w in (item.get("written"), *item["also"]) if w]
        if len(group := {plain: text for text in texts if (plain := key(text))}) > 1:
            out.append([*group.values()][: OTHERS + 1])
    return out[:THINGS]


# What else a name is called, by its key.
Others = dict[str, list[str]]


def others_of(groups: Iterable[list[str]]) -> Others:
    """A model may write any word of a group in a filter."""
    out: Others = {}
    for group in groups:
        for word in group:
            others = out.setdefault(key(word), [])
            others += [other for other in group if other != word and other not in others]
    return out


def _piece(name: str, part: str) -> str | None:
    """The words of a name that read so, as they stand there: "Кока-Кола" for "koka kola"."""
    spans = [word.span() for word in _WORD.finditer(name)]
    for (start, _), (_, end) in zip(spans, spans[len(part.split()) - 1 :], strict=False):
        if part in key(name[start:end]):
            return name[start:end]
    return None


def _meant(name: str, meaning: frozenset[str]) -> str:
    """The words of a name that mean so, as they stand there."""
    return " ".join(w for w in _WORD.findall(name) if _stem(key(w)) in meaning)


def _each(lists: Iterable[Iterable[str]]) -> list[str]:
    return list(dict.fromkeys(chain.from_iterable(lists)))


class Named(NamedTuple):
    """What a word in the question stands for in the table."""

    values: list[str]  # names, as the table writes them; empty: it is not there, or not known
    inside: tuple[str, ...] = ()  # set for all the names with a word in them: that word
    names: int = 1
    exact: bool = True  # whether the engine finds just these names by that word
    loose: bool = False  # whether it is only a part of a longer word in some of them

    @property
    def words(self) -> tuple[str, ...]:
        """What a filter can look for inside the names."""
        return self.inside if self.exact else ()


class Table:
    """The names in one column, the most frequent first. Ways of writing one name are together."""

    def __init__(self, values: list[str]):
        self.whole = all(len(value) <= LONGEST for value in values)
        self.names: dict[str, list[str]] = {}
        for value in values:
            if len(value) <= LONGEST and (plain := key(value)):
                self.names.setdefault(plain, []).append(value)

    @cached_property
    def _meanings(self) -> dict[str, frozenset[str]]:
        return {name: _meaning(name) for name in self.names}

    def called(self, words: Iterable[str]) -> list[str]:
        """Every value that is one of these words, in any form, and nothing more."""
        wanted = {meaning for word in words if (meaning := _meaning(word))}
        return [
            v for n, values in self.names.items() if self._meanings[n] in wanted for v in values
        ]

    def having(self, part: str, others: Iterable[str] = ()) -> dict[str, str]:
        """The values with this word in them, or with one of these other words for the same thing,
        each with that word as it stands there. What has other words is a kind of thing, so the
        forms of a word count as well: "Ahmad choyi" for "choy"."""
        whole, words = _whole(part), frozenset(part.split())
        wanted = [m for word in (part, *others) if (m := _meaning(word))] if others else []
        found: dict[str, str] = {}
        for name, values in self.names.items():
            if whole.search(name) or words <= frozenset(name.split()):
                found |= {value: _piece(value, part) or value for value in values}
            elif m := next((m for m in wanted if m <= self._meanings[name]), None):
                found |= {value: _meant(value, m) for value in values}
        return found

    def alike(self, part: str, found: Iterable[str]) -> list[str]:
        """The names with this word in another form, if they are not among those found."""
        meaning, found = _meaning(part), set(found)
        return [
            values[0]
            for name, values in self.names.items()
            if meaning and meaning <= self._meanings[name] and found.isdisjoint(values)
        ]

    def seen(self, words: Iterable[str]) -> list[str]:
        """The values that the engine finds by these words."""
        low = [word.casefold() for word in words]
        return [
            value
            for value in chain.from_iterable(self.names.values())
            if any(word in value.casefold() for word in low)
        ]

    def every(self, part: str, others: Iterable[str] = (), *, partly: bool = False) -> Named | None:
        """All the names with this word in them, or one that means the same, and the word in each
        way the table writes it. `partly`: if no name has it, those where it is a part of a word.
        None when there are none, or it is written in more ways than a filter can take."""
        found = self.having(part, others)
        if not found and partly:
            found = {
                value: _piece(value, part) or value
                for name, values in self.names.items()
                if part in name
                for value in values
            }
        pieces = {piece.casefold(): piece for piece in found.values()}
        inside = tuple(
            piece
            for low, piece in pieces.items()
            if not any(other in low for other in pieces if other != low)
        )
        if not 0 < len(inside) <= WORDS:
            return None
        exact = self.seen(inside) == list(found)
        named = Named(list(found), inside, len({key(value) for value in found}), exact)
        return named if exact or len(found) <= WORDS else self.loose(named)

    def loose(self, named: Named) -> Named:
        """Whatever has the word in it, for when there are too many names to list."""
        inside = named.inside or tuple(named.values)
        values = self.seen(inside)
        return Named(values, inside, len({key(value) for value in values}), loose=True)

    def _part(self, plain: str) -> str:
        """The words in the names that look most like these: "chay" for "choy"."""
        if any(plain in name for name in self.names):
            return plain
        size = len(plain.split())
        parts = {
            " ".join(words[at : at + size])
            for words in map(str.split, self.names)
            for at in range(len(words) - size + 1)
        }
        return _alike(plain, parts, 0.7) or plain

    def offer(self, plain: str, several: bool, others: Iterable[str] = ()) -> dict:
        """What to show in place of a name that is not here: the names with this word in them, or
        one that means the same, together and one by one, then those that look like it. The most
        frequent ones only where no name has the word, or where they all fit: phones say nothing
        to who asks about tea."""
        others = list(others)
        part = plain if self.having(plain, others) else self._part(plain)
        within = [name for name in self.names if part in name]
        within.sort(key=lambda name: f" {part}" not in f" {name}")  # first where a word starts so
        inside = _each([map(key, self.having(part, others)), within])
        near = get_close_matches(plain, self.names, n=SHOWN, cutoff=0.4)
        rest = [] if inside and len(self.names) > SHOWN else self.names
        shown = _each([inside, near, rest])[:SHOWN]
        options = [
            {"key": name, "label": clean(self.names[name][0], LONGEST), "count": 1, "every": False}
            for name in shown
        ]
        every = self.every(part, others, partly=True) if several and len(inside) > 1 else None
        if every and every.names > 1:
            label = clean(", ".join(every.inside[:LISTED]), LONGEST)
            options.insert(0, {"key": part, "label": label, "count": every.names, "every": True})
        return {"options": options, "more": len(self.names) - len(shown)}


# The names in a column by its position; None for a column that this does not concern.
Look = Callable[[int], Table | None]
# What a person picked, by the column and the key of the word in the question.
Picks = dict[tuple[int, str], Named]


def reader(source: Source) -> Look:
    """Reads the names in a column when they are asked for, once."""

    @cache
    def look(column: int) -> Table | None:
        if source.columns[column].type not in ("text", "boolean"):
            return None
        counted: Counter[str] = Counter()
        for batch in source.batches([column], BATCH):
            # One character more than a name may have, to tell a long text from a name.
            counted.update(cell[: LONGEST + 1] for _, cell in batch if cell and not cell.isspace())
            if len(counted) > MOST:
                return None
        table = Table([value for value, _ in counted.most_common()])
        return table if table.names else None

    return look


class Settled:
    """One step with its names written as the table has them.

    `read` says what was read as what. `missing` holds the names that are not in the table: they
    stay as they are, and the step cannot run before the person has picked.
    """

    def __init__(self, spec, look: Look | None, picks: Picks, others: Others):
        self.look, self.picks, self.others = look, picks, others
        self.read: list[dict] = []
        self.missing: list[dict] = []
        filters: list = []
        for item in spec.filters:
            item.values = self._once(item.values)
            new = [item]
            if item.values and item.op == "contains":
                new = [self._containing(item)]
            elif item.values and item.op in ("eq", "ne", "in"):
                new = self._equal(item)
            filters += [one for one in new if one not in filters]
        spec.filters = filters
        if spec.kind == "compare" and spec.period is None and spec.column is not None:
            spec.first = self._side(spec.column, spec.first)
            spec.second = self._side(spec.column, spec.second)

    def _once(self, words: list[str]) -> list[str]:
        """A model may write the other words for a name beside it. They are one name."""
        kept, known = [], set()
        for word in words:
            others = self.others.get(key(word), [])
            if not others or key(word) not in known:
                kept.append(word)
            known |= {key(other) for other in others}
        return kept

    def _table(self, column: int, word: str) -> Table | None:
        return self.look(column) if self.look and key(word) else None

    def _find(self, column: int, word: str) -> Named | None:
        """What a name stands for, with no values if it is not there; None: leave it alone."""
        if picked := self.picks.get((column, key(word))):
            return picked
        table = self._table(column, word)
        if table is None:
            return None
        plain = key(word)
        others = self.others.get(plain, [])
        in_other_words = table.called([word, *others]) if others else []
        return Named(_each([table.names.get(plain, []), in_other_words]))

    def _equal(self, item) -> list:
        """The filter for one name or any of several, or a filter for each one that is left out.
        A model may write several under "eq": they are any of these too."""
        found = {word: self._find(item.column, word) or Named([word]) for word in item.values}
        for word in [word for word, named in found.items() if not named.values]:
            found[word] = self._twin(item.column, word, found)
            if not found[word].values:
                self._ask(item.column, word, several=item.op != "ne")
        if all(named.words for named in found.values()):
            op, values = "contains", _each(named.words for named in found.values())
        else:
            values = _each(named.values or [word] for word, named in found.items())
            op = "eq" if len(values) == 1 else "in"
            if set(values) == set(found) and op in ("eq", item.op):
                return [item]
        for word, named in found.items():
            if named.values:
                self._note(item.column, word, named)
        if item.op == "ne":
            return [item.model_copy(update={"values": [value]}) for value in values]
        return [item.model_copy(update={"op": op, "values": values})]

    def _twin(self, column: int, word: str, found: dict[str, Named]) -> Named:
        """A model that is not told how the table writes a name may list both ways it knows,
        "Toshkent" and "Tashkent". One of them is enough."""
        plain, names = key(word), self.look(column).names
        twin = _alike(plain, [key(other) for other, named in found.items() if named.values], 0.8)
        return Named(names[twin] if twin and twin == _alike(plain, names, 0.8) else [])

    def _containing(self, item):
        """The filter for the names with any of these words in them."""
        table = self.look(item.column) if self.look else None
        found = {word: self._within(item.column, word) for word in item.values}
        # Just these names, and no longer ones. What the person is asked about is not known yet.
        op, values = "in", _each(named.values or [word] for word, named in found.items())
        if table and len(values) > WORDS:
            found = {w: named if named.words else table.loose(named) for w, named in found.items()}
        if all(named.words for named in found.values()):
            op, values = "contains", _each(named.words for named in found.values())
        elif len(values) == 1:
            op = "eq"
        for word, named in found.items():
            picked = (item.column, key(word)) in self.picks
            if named.values:
                left_out = [] if picked else table.alike(key(word), named.values)
                self._note(item.column, word, named, left_out)
        return item.model_copy(update={"op": op, "values": values})

    def _within(self, column: int, word: str) -> Named:
        """The word as the table writes it. The engine looks for it as it is written here, which
        is enough unless the table has it in other letters, in another language or inside a word
        that means something else."""
        if picked := self.picks.get((column, key(word))):
            return picked
        table = self._table(column, word)
        if table is None or not table.whole:
            return Named([], (word,))
        named = table.every(key(word), self.others.get(key(word), []))
        if named is None:
            self._ask(column, word, several=True)
            return Named([], (word,))
        as_it_is = table.seen([word]) == named.values
        return Named(named.values, (word,), named.names) if as_it_is else named

    def _side(self, column: int, word: str | None) -> str | None:
        """A side of a comparison is one value. Other ways of writing it stay out, and are told."""
        named = self._find(column, word) if word else None
        if named is None:
            return word
        if not named.values:
            self._ask(column, word, several=False)
            return word
        taken = word if word in named.values else named.values[0]
        self._note(column, word, Named([taken]), [v for v in named.values if v != taken])
        return taken

    def _ask(self, column: int, word: str, *, several: bool) -> None:
        self.missing.append({"at": column, "key": key(word), "written": word, "several": several})

    def _note(self, column: int, word: str, named: Named, left_out: Iterable[str] = ()) -> None:
        found = list(named.inside or named.values)
        if found == [word] and not left_out and not named.loose:
            return
        self.read.append(
            {
                "at": column,
                "written": clean(word, LONGEST),
                "found": [clean(value, LONGEST) for value in found[:LISTED]],
                "count": named.names if named.inside else len(found),
                "every": bool(named.inside),
                "picked": (column, key(word)) in self.picks,
                "left_out": [clean(value, LONGEST) for value in [*left_out][:LISTED]],
            }
        )


def choices(missing: list[dict], names: list[str], look: Look, others: Others) -> list[dict]:
    """One question for each name that is not in the table, however many steps have it."""
    together: dict[tuple[int, str], dict] = {}
    for item in missing:
        first = together.setdefault((item["at"], item["key"]), dict(item))
        first["several"] = first["several"] and item["several"]
    return [
        {
            "at": at,
            "key": plain,
            "column": names[at],
            "written": clean(item["written"], LONGEST),
            **look(at).offer(plain, item["several"], others.get(plain, [])),
        }
        for (at, plain), item in together.items()
    ]


def picked(asked: list[dict], picks: list[int], look: Look, others: Others) -> Picks | None:
    """What the picked options stand for, one for each question. None when the table does not
    have them (any more)."""
    out: Picks = {}
    for choice, position in zip(asked, picks, strict=True):
        option, table = choice["options"][position], look(choice["at"])
        if table is None:
            return None
        name = option["key"]
        named = (
            table.every(name, others.get(choice["key"], []), partly=True)
            if option["every"]
            else Named(table.names.get(name, []))
        )
        if named is None or not named.values:
            return None
        out[choice["at"], choice["key"]] = named
    return out

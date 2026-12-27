"""A sheet with the profit of every row beside its own columns, when the file tells what the goods
cost the shop.

The two columns are calculated while the rows are read: nothing is written to the file or to its
index. The engine and its independent verifier read the same source, so what is added up from them
is checked like any other number.
"""

import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from dataanalix_engine import amounts, values
from dataanalix_engine.analytics import Column
from dataanalix_engine.letters import has, words
from dataanalix_engine.names import COST, OTHER_MONEY, QUANTITY, number_kind

from app.analysis.source import IndexSource
from app.analyst import language

_PROFIT = frozenset("foyda pribil pribyl profit marja marzh margin".split())
_WHOLE = frozenset("jami summ sum total itog vsego umumiy obsh".split())
SAMPLE = 500
_NAMES = {"uz": "Foyda", "uzc": "Фойда", "ru": "Прибыль", "en": "Profit"}
_ENGLISH = frozenset("cost purchase expense".split())
MAX_NAME = 80  # as much as the model and the pages show of a name


def cost_column(columns: list[dict], amount: int | None = None) -> int | None:
    """The one column that says what the goods cost the shop. Two of them: not clear which.
    `amount` holds the money of the sales."""
    kinds = amounts.kinds(columns)
    found = [at for at, kind in kinds.items() if kind == COST]
    if not found and amount is not None:
        found = [at for at in kinds if at != amount and amounts.called_cost(columns[at]["name"])]
    return found[0] if len(found) == 1 else None


def profit_column(columns: list[dict]) -> int | None:
    """A column that already holds the profit in money ("Foyda", but not "Foyda, %")."""
    found = [
        at
        for at, kind in amounts.kinds(columns).items()
        if kind == OTHER_MONEY and has(words(columns[at]["name"]), _PROFIT)
    ]
    return found[0] if len(found) == 1 else None


def with_profit(path: Path, sheet: int, info: dict, roles: dict) -> tuple[IndexSource, int | None]:
    """The sheet, and the position of its profit: a column of the file, or one worked out here."""
    plain, columns = IndexSource(path, sheet, info), info["columns"]
    if roles["profit"] is not None:
        return plain, roles["profit"]
    if roles["cost"] is None or roles["amount"] is None:
        return plain, None
    each = per_item(plain, columns, roles)
    if each is None:
        return plain, None
    of = {"amount": roles["amount"], "cost": roles["cost"]}
    of["quantity"] = roles["quantity"] if each else None
    made = ProfitSource(path, sheet, info, **of, name=_named(columns, **of))
    return made, made.profit


def _named(columns: list[dict], amount: int, cost: int, quantity: int | None) -> str:
    """ "Foyda (Summa − Tannarxi × Soni)": what it is and how it is worked out, in the language of
    the file."""
    names = [column["name"].strip() for column in columns]
    spoken = language.of(" ".join(names))
    if spoken is None and re.search("[а-яё]", names[cost].casefold()):
        spoken = "ru"
    word = _NAMES[spoken or ("en" if has(words(names[cost]), _ENGLISH) else "uz")]
    times = "" if quantity is None else f" × {names[quantity]}"
    full = f"{word} ({names[amount]} − {names[cost]}{times})"
    return full if len(full) <= MAX_NAME else word


class ProfitSource(IndexSource):
    """`amount` less what was paid for the goods, as one more column named `name`."""

    def __init__(
        self, path: Path, sheet: int, info: dict, *, amount: int, cost: int, quantity: int | None,
        name: str,
    ):  # fmt: skip
        super().__init__(path, sheet, info)
        self._amount, self._cost, self._quantity = amount, cost, quantity
        self.profit = len(self.columns)
        self.columns.append(Column(name, "decimal"))

    def batches(self, columns: Sequence[int], size: int) -> Iterator[list[tuple]]:
        if self.profit not in columns:
            yield from super().batches(columns, size)
            return
        own = [at for at in columns if at != self.profit]
        needed = [at for at in (self._amount, self._cost, self._quantity) if at is not None]
        read = list(dict.fromkeys([*own, *needed]))
        at = {column: i + 1 for i, column in enumerate(read)}
        for batch in super().batches(read, size):
            out = []
            for row in batch:
                made = self._made(*(row[at[column]] for column in needed))
                out.append((row[0], *(made if c == self.profit else row[at[c]] for c in columns)))
            yield out

    def _made(self, amount: str | None, cost: str | None, quantity: str | None = "1") -> str | None:
        """None where the money or the cost is not known: such a sale tells nothing of profit."""
        paid = amounts.product(cost, quantity, False) if cost and quantity else None
        got, spent = (values.number_key(cell, self.comma) for cell in (amount or "", paid or ""))
        if got is None or spent is None:
            return None
        text = f"{float(got) - float(spent):.4f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") if self.comma else text


def per_item(source: IndexSource, columns: list[dict], roles: dict) -> bool | None:
    """Whether the cost is that of one item, so that it has to be multiplied by the quantity. None
    when it cannot be the cost of these sales at all."""
    amount, cost, quantity = roles["amount"], roles["cost"], roles["quantity"]
    wanted = [at for at in (amount, cost, quantity) if at is not None]
    whole, each = [], []
    for batch in source.batches(wanted, SAMPLE):
        for row in batch:
            found = [values.number_key(cell or "", source.comma) for cell in row[1:]]
            if any(n is None for n in found) or not all(float(n) > 0 for n in found):
                continue
            numbers = [float(n) for n in found]
            count = numbers[2] if quantity is not None else 1.0
            if count == 1 and quantity is not None:
                continue  # one item: both ways give the same
            whole.append(numbers[1] / numbers[0])
            each.append(numbers[1] * count / numbers[0])
        break  # the first rows are enough to tell
    if quantity is None or number_kind(columns[quantity]["name"]) != QUANTITY:
        return False if quantity is None else _likely(each) and not _likely(whole)
    if not whole:  # one item in every sale
        return False
    if _likely(each) != _likely(whole):
        return _likely(each)
    if not _likely(each):
        return None
    if has(words(columns[cost]["name"]), _WHOLE):
        return False
    return _spread(each) <= _spread(whole)


def _likely(ratios: list[float]) -> bool:
    """Goods cost a shop a good part of what they are sold for, now and then a little more."""
    middle = sorted(ratios)[len(ratios) // 2] if ratios else 0
    return 0.15 <= middle <= 1.3


def _spread(ratios: list[float]) -> float:
    ordered = sorted(ratios)
    low, middle, high = (ordered[int(len(ordered) * q)] for q in (0.1, 0.5, 0.9))
    return (high - low) / middle if middle else float("inf")

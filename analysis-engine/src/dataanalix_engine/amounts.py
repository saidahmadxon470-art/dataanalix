"""Which columns hold the money of a sale, as the numbers themselves show it.

In most tables the money of a row is its price times its quantity, perhaps less a discount. A
column that is exactly that on nearly every row holds it, whatever its name. Where there is a price
and a quantity but no such column, the money can be calculated.
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from dataanalix_engine.letters import has, words
from dataanalix_engine.names import (
    AMOUNT,
    CODE,
    DISCOUNT,
    FIGURE,
    MEASURE,
    PAID,
    PRICE,
    QUANTITY,
    SHARE,
    TAX,
    WORTH,
    amount_rank,
    number_kind,
)

NUMBER_TYPES = ("integer", "decimal")
# This many rows are enough to tell.
SAMPLE = 500
# Shops round: a kilogram and a quarter at 13 990 is sold for 17 500.
NEAR = 0.02
MOST = 0.9
_SALE = frozenset("savdo sotuv prodaj sale sell chakana rozn retail".split())
_COST = frozenset(["cost"])

Row = dict[int, float]


def kinds(columns: list[dict]) -> dict[int, str | None]:
    """What each number column holds, by its name. `columns`: name and type."""
    return {
        at: number_kind(column["name"])
        for at, column in enumerate(columns)
        if column["type"] in NUMBER_TYPES
    }


def called_cost(name: str) -> bool:
    """ "Cost" may be what a sale came to. Beside a price, or beside another column with the money
    of the sales, it is what the shop itself paid."""
    return number_kind(name) == WORTH and has(words(name), _COST)


def price_and_quantity(columns: list[dict]) -> tuple[int, int] | None:
    """The two columns whose product is the money, when it is clear which they are."""
    known = kinds(columns)
    prices = [at for at, kind in known.items() if kind == PRICE]
    if len(prices) > 1:
        prices = [at for at in prices if has(words(columns[at]["name"]), _SALE)]
    quantities = [at for at, kind in known.items() if kind == QUANTITY]
    quantities = quantities or [at for at, kind in known.items() if kind == MEASURE]
    if len(prices) == 1 and len(quantities) == 1:
        return prices[0], quantities[0]
    return None


def proven(columns: list[dict], rows: list[Row]) -> list[int]:
    """The columns shown to be the money, the one with everything counted in first. `rows` are
    the numbers of some rows by column."""
    known = kinds(columns)

    def of(*wanted: str) -> list[int]:
        return [at for at, kind in known.items() if kind in wanted]

    free = [at for at, kind in known.items() if kind not in (CODE, FIGURE, PRICE)]
    errors: dict[int, float] = {}
    for price in of(PRICE)[:4]:
        for quantity in (of(QUANTITY) or of(MEASURE))[:4]:
            for at in free:
                if at != quantity:
                    given = price, quantity
                    error = _error(rows, given, at, lambda p, q: p * q, lambda p, q: q != 1)
                    if error is not None:
                        errors[at] = min(error, errors.get(at, error))
    simple = sorted(errors, key=lambda at: (errors[at], known[at] != AMOUNT, at))

    # With a discount taken off or a tax added, the last of the columns is what was really paid.
    final: list[int] = []
    bases = list(dict.fromkeys(simple + of(AMOUNT)))
    for base in bases:
        for change in of(DISCOUNT, TAX, SHARE):
            for at in free:
                if at in (base, change) or at in final:
                    continue
                for rule in _changes(known[change], columns[change]["name"]):
                    if _error(rows, (base, change), at, rule, lambda b, c: c != 0) is not None:
                        final.insert(0, at)
                        break
    return final + [at for at in simple if at not in final]


@dataclass(frozen=True)
class Choice:
    """The column to take for the money of a sale."""

    at: int | None
    sure: bool  # False when it is only the likeliest one


def choose(
    columns: list[dict],
    money: Sequence[int] = (),
    made: int | None = None,
    unread: Collection[int] = (),
) -> Choice:
    """`money` are the columns `proven` found, `made` the calculated one, and `unread` those that
    seem to hold numbers which could not be read: then nothing weaker takes their place."""
    if money:
        return Choice(money[0], True)
    known = kinds(columns)
    named = [at for at, kind in known.items() if kind == AMOUNT and at != made]
    if named:
        rank = {at: amount_rank(columns[at]["name"]) for at in named}
        return Choice(min(named, key=rank.get), sum(r < 2 for r in rank.values()) == 1)
    if made is not None:
        return Choice(made, False)
    lost = {number_kind(columns[at]["name"]) for at in unread}

    def of(wanted: str) -> list[int]:
        return [at for at, kind in known.items() if kind == wanted]

    # No number is better than a wrong one: "Naqd" and "Karta" are two parts of the money, and
    # prices beside a quantity do not add up to it.
    if AMOUNT in lost:
        return Choice(None, False)
    if paid := of(PAID):
        return Choice(paid[0] if len(paid) == 1 else None, False)
    if lost & {PAID, PRICE, WORTH}:
        return Choice(None, False)
    prices = of(PRICE)
    worth = [at for at in of(WORTH) if not (prices and called_cost(columns[at]["name"]))]
    if worth:
        return Choice(worth[0], False)
    if prices and not of(QUANTITY):
        return Choice(prices[0], False)  # each row is then taken for one item
    return Choice(None, False)


def _changes(kind: str | None, name: str) -> list[Callable[[float, float], float]]:
    if kind == TAX:
        return [lambda base, tax: base + tax]
    if kind == DISCOUNT:
        return [lambda base, off: base - abs(off), lambda base, off: base * (1 - off / 100)]
    if has(words(name), frozenset(["chegirma", "skidk", "discount"])):
        return [lambda base, off: base * (1 - off / 100), lambda base, off: base * (1 - off)]
    return []


def _error(rows: list[Row], given: tuple[int, int], at: int, rule, tells) -> float | None:
    """How far `rule` of two columns is from a third, on average; None when it does not give that
    column on nearly every row, or on no row where it could have been otherwise: a quantity of
    one, or no discount, shows nothing."""
    seen = right = telling = 0
    off = 0.0
    for row in rows:
        if given[0] not in row or given[1] not in row or at not in row:
            continue
        first, second, result = row[given[0]], row[given[1]], row[at]
        if not first or not result:
            continue
        seen += 1
        error = abs(rule(first, second) - result)
        if error <= max(NEAR * abs(result), 0.01):
            right += 1
            telling += bool(tells(first, second))
            off += error / abs(result)
    if telling < min(3, max(1, seen // 3)) or right < MOST * seen:
        return None
    return round(off / right, 6)


def product(price: str | None, quantity: str | None, comma: bool) -> str | None:
    """Price times quantity, to the last digit, as text. None where one of them is missing."""
    if not price or not quantity:
        return None
    try:
        exact = Decimal(price.strip().replace(",", ".")) * Decimal(
            quantity.strip().replace(",", ".")
        )
    except InvalidOperation:
        return None
    text = format(exact, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",") if comma else text

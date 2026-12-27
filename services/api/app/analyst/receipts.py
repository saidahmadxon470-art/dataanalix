"""Questions about the average receipt.

"How did my average receipt change?" was planned as the mean of the column "Chek", which holds the
numbers of the receipts: the answer said that it grew from 1 008 to 1 998. The mean of the sales is
not it either where a receipt has several goods, each in a row of its own. The average receipt is
what was sold divided by the number of receipts, as on the desk.
"""

import re

from dataanalix_engine.letters import words

from app.analyst.average import AVERAGE

# What the model is told of the column with the numbers of the receipts.
ABOUT = (
    "The number of a receipt, which names one purchase: rows with the same number belong together."
    ' How many purchases there were is its "unique". The numbers are never added up or averaged.'
    ' For the average receipt give the "mean" of the money of the sales: it is worked out by'
    " receipts."
)
# As `letters` spells them: "чек" is "chek", "заказ" is "zakaz".
_RECEIPT = re.compile(
    r"\b(che(k|que)|receipt|basket|savat|korzin|order|buyurtma(?!chi)|zakaz(?!chi)|invoice"
    r"|nakladn|faktur|tranza|transact|(average|avg|per|each|every|a) checks?\b)"
)
_PURCHASE = re.compile(r"\b(xarid(?!or)|pokupk|purchase|sdelk)")
_PEOPLE = re.compile(r"\b(mijoz|xaridor|klient|pokupatel|customer|client|buyer|odam|kishi)")
# How many goods there are on a receipt, or how many receipts in a day: not how much money.
_HOW_MANY = re.compile(
    r"\b(nechta|how many|number of|kolichestv\w+|skolko \w+(ov|ok|ey|iy)\b|soni)"
)


def asked(question: str) -> bool:
    text = " ".join(words(question))
    if not AVERAGE.search(text):
        return False
    return bool(_RECEIPT.search(text) or _PURCHASE.search(text) and not _PEOPLE.search(text))


def of_money(question: str) -> bool:
    return not _HOW_MANY.search(" ".join(words(question)))


def put_in(spec, receipt: int, sold: set[int], sales: int | None) -> None:
    """The sum by the number of receipts, where a step has the mean of a row or of the numbers of
    the receipts, or both parts one beside the other. `sold` are the columns that add up to what
    was sold, `sales` the money of it, which the mean of the numbers must have meant."""
    measures = [(m.fn, m.column) for m in spec.measures]
    groups = [g.model_dump() for g in spec.group_by]
    filters = [f.model_dump() for f in spec.filters]
    if spec.kind == "summary":
        measures = [("mean", at) for at in spec.columns]
    elif spec.kind == "ranking":
        groups = [{"column": spec.column, "period": None}]
    elif spec.kind == "trend":
        groups = [{"column": spec.column, "period": spec.period or "month"}]
    elif spec.kind == "compare":
        groups = [{"column": spec.column, "period": spec.period}]
        if not spec.period and spec.first and spec.second and len(filters) < 10:
            sides = [spec.first, spec.second]
            filters.append({"column": spec.column, "op": "in", "values": sides})
    elif spec.kind != "aggregate":
        return
    others = [g for g in groups if g["column"] != receipt]
    # A row for each receipt, or their number beside the money, leaves the division to the reader.
    parts = len(others) < len(groups) or {("unique", receipt), ("count", receipt)} & set(measures)
    of = None
    for fn, at in measures:
        if of is None and (fn == "mean" or fn == "sum" and parts):
            of = at if at in sold else sales if at == receipt else None
    if of is None or any(g["column"] is None for g in others):
        return
    dated = any(g["period"] for g in others)
    mended = spec.model_dump() | {
        "kind": "aggregate",
        "measures": [{"fn": "sum", "column": of}],
        "per": receipt,
        "group_by": others,
        "columns": [],
        "column": None,
        "period": None,
        "first": None,
        "second": None,
        "filters": filters,
        # In the order of time, or the best first; and a year has more days than are told usually.
        "order": spec.order or ("desc" if others and not dated else None),
        "limit": spec.limit or (1000 if dated else None),
    }
    mended = type(spec).model_validate(mended)
    for name in type(spec).model_fields:
        setattr(spec, name, getattr(mended, name))


def for_model(data: dict) -> dict:
    """A result with its parts named for the model that puts it into words."""

    def named(part: dict) -> dict:
        told = {"per_receipt": part["ratio"], "sum": part["numerator"]}
        key = {"key": part["key"]} if "key" in part else {}
        return key | told | {"receipts": part["denominator"]}

    return data | {
        "overall": named(data["overall"]),
        "groups": [named(group) for group in data["groups"]],
    }

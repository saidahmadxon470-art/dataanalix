"""Finds the columns of a sales table by their names and types, so a small shop can upload a
file as it is and get a report without describing it.

It is a guess and is always shown to the user ("columns used"), who can choose others. Nothing
here reads cell values.
"""

import re

ROLES = ("date", "amount", "product", "category", "location", "quantity")

NUMBER_TYPES = ("integer", "decimal")
DATE_TYPES = ("date", "datetime")

# Words that name a role, in English, Uzbek (Latin) and Russian (Latin letters of the file).
_KEYWORDS: dict[str, tuple[tuple[str, ...], ...]] = {
    # Tiers: the first tier that matches wins. A price is a fallback for an amount.
    "amount": (
        (
            "revenue",
            "sales",
            "turnover",
            "total",
            "amount",
            "summa",
            "jami",
            "daromad",
            "tushum",
            "savdo",
            "sotuv",
            "vyruchka",
            "itog",
            "выручка",
            "сумма",
            "итого",
        ),
        ("price", "narx", "cost", "qiymat", "stoimost", "цена", "стоимость"),
    ),
    "date": (("date", "sana", "data", "day", "kun", "time", "vaqt", "дата", "день"),),
    "product": (
        (
            "product",
            "item",
            "sku",
            "mahsulot",
            "maxsulot",
            "tovar",
            "nomi",
            "name",
            "title",
            "товар",
            "продукт",
            "наименование",
        ),
    ),
    "category": (
        (
            "category",
            "kategoriya",
            "kategori",
            "type",
            "turi",
            "guruh",
            "group",
            "bolim",
            "department",
            "brand",
            "категория",
            "группа",
        ),
    ),
    "location": (
        (
            "city",
            "shahar",
            "store",
            "shop",
            "branch",
            "filial",
            "dokon",
            "region",
            "viloyat",
            "location",
            "magazin",
            "outlet",
            "tuman",
            "город",
            "магазин",
        ),
    ),
    "quantity": (
        ("quantity", "qty", "miqdor", "soni", "dona", "units", "count", "pieces", "кол", "штук"),
    ),
}
# Columns that look like an amount but are not one.
_NOT_AMOUNT = ("id", "discount", "chegirma", "tax", "soliq", "qty", "quantity", "miqdor", "dona")
_APOSTROPHES = re.compile("[ʻʼ‘’'`´]")


def _norm(name: str) -> str:
    return re.sub(r"[^0-9a-zа-яё]+", "", _APOSTROPHES.sub("", str(name).lower()))


def _matches(name: str, words: tuple[str, ...]) -> bool:
    text = _norm(name)
    return any(word in text for word in words)


def _is_id(name: str) -> bool:
    """`id`, `order_id`, `OrderID`: a key, never an amount or a name."""
    text = str(name)
    return bool(
        re.search(r"(^|[^a-z0-9])id($|[^a-z0-9])", text.lower()) or re.search(r"[a-z]ID$", text)
    )


def _first(columns: list[dict], used: set[int], kinds: tuple[str, ...], words, avoid=()):
    for index, column in enumerate(columns):
        if index in used or column["type"] not in kinds:
            continue
        if _is_id(column["name"]) or (avoid and _matches(column["name"], avoid)):
            continue
        if _matches(column["name"], words):
            return index
    return None


def detect(columns: list[dict]) -> dict:
    """`{role: column position or None}`, plus `amount_is_price`. `columns`: name and type."""
    found: dict[str, int | None] = dict.fromkeys(ROLES)
    used: set[int] = set()
    amount_is_price = False

    for position, tier in enumerate(_KEYWORDS["amount"]):
        found["amount"] = _first(columns, used, NUMBER_TYPES, tier, avoid=_NOT_AMOUNT)
        if found["amount"] is not None:
            amount_is_price = position == 1
            break
    if found["amount"] is not None:
        used.add(found["amount"])

    # A date column by name first, then any date-typed column.
    found["date"] = _first(columns, used, DATE_TYPES, _KEYWORDS["date"][0])
    if found["date"] is None:
        for index, column in enumerate(columns):
            if index not in used and column["type"] in DATE_TYPES:
                found["date"] = index
                break
    if found["date"] is not None:
        used.add(found["date"])

    found["quantity"] = _first(columns, used, NUMBER_TYPES, _KEYWORDS["quantity"][0])
    if found["quantity"] is not None:
        used.add(found["quantity"])

    for role in ("product", "category", "location"):
        # Text columns only; a product name that is a number is a code, not a name.
        found[role] = _first(columns, used, ("text",), _KEYWORDS[role][0])
        if found[role] is not None:
            used.add(found[role])
    found["amount_is_price"] = amount_is_price
    return found


def check(columns: list[dict], chosen: dict[str, int | None]) -> str | None:
    """Why a choice of columns cannot be used, or None. Types are what the engine needs."""
    for role, position in chosen.items():
        if position is None:
            continue
        if not 0 <= position < len(columns):
            return role
        kind = columns[position]["type"]
        if role in ("amount", "quantity") and kind not in NUMBER_TYPES:
            return role
        if role == "date" and kind not in DATE_TYPES:
            return role
    if chosen.get("amount") is None:
        return "amount"
    return None

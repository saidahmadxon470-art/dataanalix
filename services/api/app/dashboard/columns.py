"""Which columns the desk of a file is made from: those of a sales report, and what else an owner or
an analyst asks by. Names and types only; the user sees what was taken and can choose otherwise."""

from dataanalix_engine.letters import has, words
from dataanalix_engine.names import AMOUNT, CODE, FIGURE, SHARE, STOCK, number_kind

from app.dashboard import source
from app.preview import index
from app.reports import detect

# Everything a desk can be made from. The first six are the roles of a sales report.
ROLES = (*detect.ROLES, "profit", "cost", "receipt", "payment", "seller", "customer")
NUMBERS = ("amount", "quantity", "profit", "cost")
MOST_OTHERS = 4


def _stems(text: str) -> frozenset[str]:
    return frozenset(text.split())


_SELLER = _stems(
    "sotuvchi kassir prodavets xodim seller cashier employee menejer manager operator hodim"
)
_WHO_ORDERS = _stems("buyurtmachi zakazchik")
_CUSTOMER = _WHO_ORDERS | _stems(
    "mijoz xaridor klient pokupat kontragent customer client buyer haridor"
)
_RECEIPT = _stems("chek check receipt order buyurtma zakaz nakladn faktura invoice tranzaksiya"
                  " transaction")  # fmt: skip
# One of them, as these words are written. "Orders" and "Buyurtmalar" in a list of customers say how
# many each has made.
_ONE_RECEIPT = _stems("chek check receipt order buyurtma zakaz nakladnaya faktura invoice"
                      " tranzaksiya tranzaktsiya transaction")  # fmt: skip
# "Kassa cheki" and "Hisob-faktura" are one too, "Order status" and "Check in" are not.
_BESIDE = _stems("kassa kassov kkm savdo sotuv prodaj sale fiskal hisob schet schyot rasxod")


def names_receipt(name: str) -> bool:
    """Whether a column of this name has the numbers of the receipts or of the orders."""
    found = words(name)
    if has(found, _WHO_ORDERS) or not has(found, _RECEIPT):
        return False
    if number_kind(name) == CODE:
        return True
    named = [word for word in found if not has([word], _BESIDE)]
    return len(named) == 1 and (named[0] in _ONE_RECEIPT or named[0] == "cheki" != found[0])


def find(info: dict, given: dict | None = None) -> tuple[dict, list[str]]:
    """The column of each role or None, and the roles whose column is only the likeliest one."""
    columns, given = info["columns"], given or {}
    found = detect.detect(info)
    roles = {role: found[role] for role in detect.ROLES}
    if found["amount_is_price"] and roles["quantity"] is not None:
        roles["amount"] = None  # prices beside quantities do not add up to what was sold
    used = {at for at in roles.values() if at is not None}
    roles["profit"] = source.profit_column(columns)
    amount = given.get("amount", roles["amount"])
    roles["cost"] = None if roles["profit"] is not None else source.cost_column(columns, amount)

    def text(wanted: frozenset[str], unwanted: frozenset[str]) -> int | None:
        for at, column in enumerate(columns):
            name = words(column["name"])
            if at in used or column["type"] != "text":
                continue
            if has(name, wanted) and not has(name, unwanted):
                used.add(at)
                return at
        return None

    aside = detect.ABOUT_SOMEONE | detect.CODE_WORDS
    roles["payment"] = text(detect.WAY_OF_PAYING, detect.PEOPLE | detect.CODE_WORDS)
    roles["seller"] = text(_SELLER, aside)
    roles["customer"] = text(_CUSTOMER, aside)
    roles["receipt"] = next(
        (
            at
            for at, column in enumerate(columns)
            if at not in used
            and column["type"] in ("text", "integer")
            and names_receipt(column["name"])
        ),
        None,
    )
    unsure = [role for role in found["unsure"] if role not in given]
    if "each" in info and "amount" not in given and roles["amount"] is roles["quantity"] is None:
        unsure.append("amount")  # numbers under the days that only the user can name
    taken = {at for at in given.values() if at is not None}
    for role, at in roles.items():
        if role in given:
            roles[role] = given[role]
        elif at in taken:
            roles[role] = None  # the user said what this column is
    return roles, unsure


def bad(columns: list[dict], roles: dict) -> str | None:
    """The first role whose column cannot be used for it."""
    for role, at in roles.items():
        if at is None:
            continue
        if not 0 <= at < len(columns):
            return role
        kind = columns[at]["type"]
        if role in NUMBERS and kind not in detect.NUMBER_TYPES:
            return role
        if role == "date" and kind not in detect.DATE_TYPES:
            return role
    return None


def others(info: dict, roles: dict) -> list[int]:
    """Text columns that no role took and that may still sort the rows into kinds: for files that
    are not about sales. Never what tells about a person, nor numbers with words among them."""
    skipped = {at for at in roles.values() if at is not None} | index.odd_numbers(info)
    return [
        at
        for at, column in enumerate(info["columns"])
        if at not in skipped
        and column["type"] in ("text", "boolean")
        and not has(words(column["name"]), detect.ABOUT_SOMEONE | detect.CODE_WORDS)
    ]


def figures(columns: list[dict], roles: dict) -> list[int]:
    """Number columns to tell something about when there is no money of a sale: not codes."""
    used = {at for at in roles.values() if at is not None}
    skipped = (CODE, SHARE, FIGURE)
    found = [
        at
        for at, column in enumerate(columns)
        if at not in used
        and column["type"] in detect.NUMBER_TYPES
        and number_kind(column["name"]) not in skipped
    ]
    order = {AMOUNT: 0, STOCK: 2}
    return sorted(found, key=lambda at: order.get(number_kind(columns[at]["name"]), 1))

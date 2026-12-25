"""Finds the sheet and the columns of a sales table, so a small shop can upload a file as it is
and get a report without describing it.

It goes by what the numbers themselves showed when the file was read (`money`, `made`), then by
names and types. Nothing here reads cells. It is a guess, always shown to the user ("columns
used"), who can choose others, and it says how sure it is.
"""

from dataanalix_engine import amounts
from dataanalix_engine.letters import has, words
from dataanalix_engine.names import MEASURE, PRICE, QUANTITY, number_kind, sheet_kind

from app.preview import index

ROLES = ("date", "amount", "product", "category", "location", "quantity")

NUMBER_TYPES = amounts.NUMBER_TYPES
DATE_TYPES = ("date", "datetime")


def _stems(text: str) -> frozenset[str]:
    return frozenset(text.split())


# Words in Uzbek (any alphabet), Russian and English, as `letters.words` spells them.
_PEOPLE = _stems(
    "mijoz xaridor klient pokupat kontragent customer client buyer sotuvchi kassir prodavets xodim"
    " seller cashier employee firma kompaniya company postavshik supplier taminotchi"
)
_CATEGORY = _stems(
    "kategori categor tur turi type toifa tip vid guruh gruppa group bolim otdel department"
    " brand brend klass class"
)
_CODE = _stems("id kod kodi code nomer number raqam shtrix barcode")
_PAYMENT = _stems("tolov oplat payment")
_LOCATION = _stems(
    "city shahar gorod store shop dokon magazin branch filial podrazdelen outlet nuqta tochka"
    " bozor sklad ombor warehouse region viloyat hudud tuman rayon location"
)
_NAME = _stems("nom nomi nomlar name naimenovan nazvan title")
# For each role, what its name says and what it must not say, the clearest first.
_TEXTS = {
    "product": (
        (
            _stems("mahsulot maxsulot tovar mol mollar product produkt item nomenklatur"),
            _CATEGORY | _CODE | _PEOPLE,
        ),
        (_NAME, _CATEGORY | _PEOPLE | _LOCATION | _stems("fayl file hujjat dokument")),
        (_stems("sku artikul"), frozenset()),
    ),
    "category": ((_CATEGORY, _PAYMENT | _PEOPLE),),
    "location": ((_LOCATION, _PEOPLE | _CODE | _stems("ichki")),),
}
_DATE = _stems("date sana data day kun den time vaqt vremya")
_SALE_DATE = _stems("savdo sotuv sotilgan prodaj sale sold order buyurtma zakaz chek")
# Dates of something else: a sale by its goods' expiry date makes no sense.
_OTHER_DATE = _stems("yaroq muddat srok goden godnost expir expiry birth tugil rojden")


def _text(columns: list[dict], used: set[int], role: str) -> int | None:
    for wanted, unwanted in _TEXTS[role]:
        for at, column in enumerate(columns):
            # Text columns only; a product name that is a number is a code, not a name.
            if at in used or column["type"] != "text":
                continue
            found = words(column["name"])
            if has(found, wanted) and not has(found, unwanted):
                return at
    return None


def _date(columns: list[dict]) -> tuple[int | None, bool]:
    """A date column, by its name if it can be, and whether no other one is as likely."""

    def rank(found: list[str]) -> int:
        if has(found, _SALE_DATE):
            return 0
        if not has(found, _DATE):
            return 3
        return 1 if len(found) == 1 else 2  # "Sana" before "Yetkazish sanasi"

    ranks = {
        at: rank(found)
        for at, column in enumerate(columns)
        if column["type"] in DATE_TYPES and not has(found := words(column["name"]), _OTHER_DATE)
    }
    if not ranks:
        return None, True
    best = min(ranks.values())
    likeliest = [at for at in ranks if ranks[at] == best]
    return likeliest[0], len(likeliest) == 1


def is_price(info: dict, at: int | None) -> bool:
    """Whether a column is the price of one item: summed up, it is not what was sold."""
    if at is None or at == info.get("made") or at in info.get("money", ()):
        return False
    return number_kind(info["columns"][at]["name"]) == PRICE


def detect(info: dict) -> dict:
    """`{role: column position or None}` for one sheet, plus `amount_is_price`, and `unsure`: the
    roles whose column is only the likeliest one.

    `info` is what the index says of the sheet: at least its `columns`, with names and types.
    """
    columns = info["columns"]
    choice = index.money(info)
    kinds = amounts.kinds(columns)
    counts = [
        [at for at in kinds if kinds[at] == kind and at != choice.at]
        for kind in (QUANTITY, MEASURE)
    ]
    counted = next(filter(None, counts), [])
    date, date_sure = _date(columns)
    found: dict = {"date": date, "amount": choice.at}
    used: set[int] = set()
    for role in ("product", "category", "location"):
        found[role] = _text(columns, used, role)
        used.add(found[role])
    found["quantity"] = counted[0] if counted else None
    sure = {"amount": choice.sure, "date": date_sure, "quantity": len(counted) < 2}
    unsure = [role for role, clear in sure.items() if not clear and found[role] is not None]
    return found | {"amount_is_price": is_price(info, choice.at), "unsure": unsure}


def best_sheet(sheets: list[dict]) -> tuple[int, bool]:
    """The sheet a report is about unless another is chosen, and whether that is clear: the one
    that joins the periods, else the first that has the money of sales, by its name if it can."""
    filled = [at for at, info in enumerate(sheets) if info["rows"] and "sheets" not in info]
    selling = []
    for at in filled:
        found = detect(sheets[at])
        if found["amount"] is not None and not found["amount_is_price"]:
            selling.append(at)
    kinds = {at: sheet_kind(sheets[at]["name"]) for at in filled}
    likely = (
        [at for at in selling if kinds[at] == "sales"]
        or [at for at in selling if kinds[at] is None]
        or selling
    )
    joined = next((at for at, info in enumerate(sheets) if info.get("periods")), None)
    if joined is not None:
        return joined, set(likely) <= set(sheets[joined]["sheets"])
    return (likely or filled or [0])[0], len(likely or filled) <= 1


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

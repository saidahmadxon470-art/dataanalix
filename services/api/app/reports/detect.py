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
PEOPLE = _stems(
    "mijoz xaridor klient pokupat kontragent customer client buyer sotuvchi kassir prodavets xodim"
    " seller cashier employee firma kompaniya company postavshik supplier taminotchi buyurtmachi"
    " zakazchik"
)
_CATEGORY = _stems(
    "kategori categor tur turi type toifa tip vid guruh gruppa group bolim otdel department"
    " brand brend klass class"
)
CODE_WORDS = _stems("id kod kodi code nomer number raqam shtrix barcode")
_PAYMENT = _stems("tolov oplat payment")
_LOCATION = _stems(
    "city shahar gorod store shop dokon magazin branch filial podrazdelen outlet nuqta tochka"
    " bozor sklad ombor warehouse region viloyat hudud tuman rayon location"
)
# The shop, not what it sells: "dorixona" begins like "dori".
_PHARMACY = _stems("apteka dorixona pharmacy")
_NAME = _stems("nom nomi nomlar name naimenovan nazvan title")
# For each role, what its name says and what it must not say, the clearest first.
_TEXTS = {
    "product": (
        (
            _stems(
                "mahsulot maxsulot tovar mol mollar product produkt item nomenklatur"
                " dori dorilar lekarstv drug medicine"
            ),
            _CATEGORY | CODE_WORDS | PEOPLE | _PHARMACY,
        ),
        (_NAME, _CATEGORY | PEOPLE | _LOCATION | _PHARMACY | _stems("fayl file hujjat dokument")),
        (_stems("sku artikul"), frozenset()),
    ),
    "category": ((_CATEGORY, _PAYMENT | PEOPLE),),
    "location": ((_LOCATION, PEOPLE | CODE_WORDS | _stems("ichki")),),
}
_DATE = _stems("date sana data day kun den time vaqt vremya")
_SALE_DATE = _stems("savdo sotuv sotilgan prodaj sale sold order buyurtma zakaz chek")
# Dates of something else: a sale by its goods' expiry date makes no sense.
_OTHER_DATE = _stems("yaroq muddat srok goden godnost expir expiry birth tugil rojden")
# What else people ask by. "Mijoz telefoni" tells about someone, and nobody asks for sales by it.
WAY_OF_PAYING = _PAYMENT | _stems("raschet raschyot")
_CURRENCY = _stems("valyuta valuta currency")
_STATE = _stems("holat status sostoyan operatsi operation")
_NOT_GOODS = (
    WAY_OF_PAYING | _CURRENCY | _STATE | PEOPLE | _LOCATION | CODE_WORDS | _stems("hujjat dokument")
)
ABOUT_SOMEONE = _stems(
    "telefon tel phone manzil adres address inn stir pasport passport email pochta"
)
_PERIOD = _stems("oy oyi month mesyats chorak quarter kvartal yil yili year god hafta week nedel")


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


def asked_by(columns: list[dict]) -> list[list[int]]:
    """The columns by which a question about sales picks its rows, as far as their names tell, those
    that are asked about most first: the goods, the time, the sheet, the place, the way of paying,
    the currency, whether it was a sale or a return, and each kind of people. Columns of one matter
    are together, the one that says most first: to ask for a kind of goods is to ask for goods."""
    names = {at: words(c["name"]) for at, c in enumerate(columns) if c["type"] == "text"}
    sheet = [at for at in names if columns[at]["name"] == index.SHEET_COLUMN]

    def take(wanted: frozenset[str], unwanted: frozenset[str]) -> list[int]:
        found = [at for at, name in names.items() if has(name, wanted) and not has(name, unwanted)]
        for at in found:
            del names[at]
        return found

    product = _text(columns, set(), "product")
    names.pop(product, None)
    goods = [] if product is None else [product]
    goods += take(_CATEGORY, _NOT_GOODS)
    place = take(_LOCATION, PEOPLE | CODE_WORDS | _stems("ichki"))
    paying = take(WAY_OF_PAYING, PEOPLE | CODE_WORDS)
    currency = take(_CURRENCY, CODE_WORDS)
    state = take(_STATE, PEOPLE | CODE_WORDS)
    people = take(PEOPLE, ABOUT_SOMEONE | CODE_WORDS)
    date, _ = _date(columns)
    time = [] if date is None else [date]
    for at, column in enumerate(columns):
        name = words(column["name"]) if column["type"] in ("text", "integer") else []
        # "Oy" and "Savdo oyi", but not the year that a car was made in.
        if has(name, _PERIOD) and all(has([w], _PERIOD | _DATE | _SALE_DATE) for w in name):
            time.append(at)
    each = [[at] for at in people]
    return list(filter(None, (goods, time, sheet, place, paying, currency, state, *each)))


def is_price(info: dict, at: int | None) -> bool:
    """Whether a column is the price of one item: summed up, it is not what was sold."""
    if at is None or at in info.get("money", ()):
        return False
    if at == info.get("made"):
        if len(of := info.get("made_of", ())) != 1:
            return False
        at = of[0]  # its numbers, without the words among them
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
    if "each" in info and not any(found[role] is not None for role in _TEXTS):
        found["product"] = _first_name(columns)
    found["quantity"] = counted[0] if counted else None
    sure = {"amount": choice.sure, "date": date_sure, "quantity": len(counted) < 2}
    unsure = [role for role, clear in sure.items() if not clear and found[role] is not None]
    return found | {"amount_is_price": is_price(info, choice.at), "unsure": unsure}


def _first_name(columns: list[dict]) -> int | None:
    """Where the days stand side by side, a row is about what its first words name, and in many a
    notebook nothing is written above them."""
    return next(
        (
            at
            for at, column in enumerate(columns[1:], start=1)  # after the day
            if column["type"] == "text"
            and not has(words(column["name"]), PEOPLE | ABOUT_SOMEONE | CODE_WORDS | WAY_OF_PAYING)
        ),
        None,
    )


def shown(sheets: list[dict], chosen: int | None = None) -> list[int]:
    """The sheets to choose among: those with rows. One whose days stand side by side is there by
    its other form, where they are one under another."""
    return [
        at
        for at, info in enumerate(sheets)
        if at == chosen or (info["rows"] and info.get("across") is None)
    ]


def best_sheet(sheets: list[dict]) -> tuple[int, bool]:
    """The sheet a report is about unless another is chosen, and whether that is clear: the one
    that joins the periods, else the first that has the money of sales, by its name if it can."""
    filled = [at for at in shown(sheets) if "sheets" not in sheets[at]]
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

"""What the names in a file say: what a column of numbers counts, whether sheets are periods, and
whether a cell is the label of a total.

In Uzbek (any alphabet), Russian and English. A name is only a hint: what is concluded from it is
shown to the user, who can choose otherwise.
"""

import re
from functools import lru_cache
from typing import NamedTuple

from dataanalix_engine.letters import has, words


def _stems(text: str) -> frozenset[str]:
    return frozenset(text.split())


# What a column of numbers holds.
AMOUNT = "amount"  # the money of a sale
WORTH = "worth"  # money, but it may be anything's: "Qiymati", "Cost", "so'm"
PAID = "paid"  # a payment, which may be only a part of the sale
PRICE = "price"  # of one item
COST = "cost"  # what the shop itself paid
DISCOUNT = "discount"
TAX = "tax"
OTHER_MONEY = "other_money"  # profit, debt, returns, salaries
QUANTITY = "quantity"
MEASURE = "measure"  # weight, volume, length
SHARE = "share"  # percent
STOCK = "stock"  # what is left
FIGURE = "figure"  # an average or a plan: never to be added up
CODE = "code"  # a number that is a name

MONEY = frozenset([AMOUNT, WORTH, PAID, PRICE, COST, DISCOUNT, TAX, OTHER_MONEY])
MEASURED = frozenset([QUANTITY, MEASURE, SHARE])

_CODE = _stems(
    "id kod kodi code nomer number raqam no inn stir telefon tel phone shtrix artikul sku indeks"
)
_FIGURE = _stems("ortacha sredn average avg mean median plan reja target prognoz forecast")
_STOCK = _stems("qoldiq qoldig ostat stock balance balans ombor zapas")
_SHARE = _stems("% foiz protsent percent pct ulush dolya")
_OTHER_MONEY = _stems(
    "qaytar qaytim vozvrat return refund qarz nasiya dolg debt kredit credit foyda pribil pribyl"
    " profit marja marj margin ustama natsenk markup bonus keshbek cashback komissiy commission"
    " maosh zarplat salary yetkaz dostavk delivery shipping"
)
_DISCOUNT = _stems("chegirma skidk discount")
_TAX = _stems("soliq qqs nds nalog tax vat aksiz")
# "Summa so skidkoy", "QQS bilan": the money with the discount or the tax already counted in.
_COUNTED = _stems("s so bilan keyin uchetom vklyuch with after net incl including bez siz without")
_COST = _stems(
    "tannarx tan asl kelish kirim xarid olish olingan zakup prixod postuplenie sebestoimost"
    " purchase xarajat rasxod expense"
)
_AGREED = ("kelishil", "kelishuv")  # "Kelishilgan narx" is agreed upon, not paid by the shop
_SUM = _stems("summ amount tushum viruchk vyruchk revenue turnover oborot aylanma")
_TOTAL = _stems("jami total itog vsego umumiy obsh hammasi barchasi")
_SALE = _stems("savdo sotuv sales sale prodaj realizats daromad doxod dohod income")
# Of a whole receipt, which is repeated on each of its lines.
_RECEIPT = _stems("chek check receipt order buyurtma zakaz nakladn faktura invoice hujjat dokument")
_PRICE = _stems("narx price tsen cena ceny bahosi")
_PAID = _stems("tolov tolan oplat oplach paid payment naqd nalich cash plastik karta card terminal")
_QUANTITY = _stems(
    "son soni nechta miqdor dona qty quantity count units pieces pcs kol kolvo kolich sht shtuk"
)
_MEASURE = _stems("kg kilogram gram litr metr vazn ogirlik ves weight hajm obem obyom volume")
_WORTH = _stems("qiymat stoimost value cost som uzs usd $ eur rub")


def number_kind(name: str) -> str | None:
    """What a column of numbers with this name holds. A name often has several of the words:
    "Jami soni" is a quantity, "Savdo raqami" a code, "Kelish summasi" a cost, "Jami narx" an
    amount. So the order here matters."""
    found = [word for word in words(name) if not word.startswith(_AGREED)]
    if has(found, _CODE) and not has(found, _SUM | _PRICE) and "of" not in found:
        return CODE  # but not "Telefon narxi" or "Number of items"
    for kind, stems in (
        (FIGURE, _FIGURE),
        (STOCK, _STOCK),
        (SHARE, _SHARE),
        (OTHER_MONEY, _OTHER_MONEY),
    ):
        if has(found, stems):
            return kind
    for kind, stems in ((DISCOUNT, _DISCOUNT), (TAX, _TAX)):
        if has(found, stems) and not (has(found, _COUNTED) and has(found, _SUM | _TOTAL | _SALE)):
            return kind
    if has(found, _COST) or ("unit" in found and "cost" in found):
        return COST
    total = has(found, _TOTAL)
    if has(found, _PAID):
        return AMOUNT if total else PAID
    if has(found, _SUM):
        return AMOUNT
    if has(found, _PRICE):
        return AMOUNT if total else PRICE
    if has(found, _QUANTITY) or "number" in found:
        return QUANTITY
    if has(found, _MEASURE):
        return MEASURE
    # "sum" comes last: it is also how the currency is written, as in "Narx, sum".
    if total or has(found, _SALE) or "sum" in found:
        return AMOUNT
    return WORTH if has(found, _WORTH) else None


def is_receipt(name: str) -> bool:
    """Whether a column numbers receipts or orders: its lines were written at one time and place.
    "Chek summasi" is money, not such a number."""
    return has(words(name), _RECEIPT) and number_kind(name) in (None, CODE)


def amount_rank(name: str) -> int:
    """Among columns that all hold an amount, the lowest is the likeliest to be the sale's."""
    found = words(name)
    if has(found, _RECEIPT):
        return 2
    return 0 if has(found, _TOTAL) and (has(found, _SUM) or "sum" in found) else 1


# --- sheets -----------------------------------------------------------------------------------

_NOT_SALES = _COST | _STOCK | _TOTAL
_NOT_SALES |= _stems("narxnoma prays price sklad qarz dolg mijoz klient spravochnik svod grafik")


def sheet_kind(name: str) -> str | None:
    """ "sales" or "other" when a sheet's name says so: "Sotuv", but "Kirim" and "Qoldiq"."""
    found = words(name)
    if has(found, _SALE | _SUM):
        return "sales"
    return "other" if has(found, _NOT_SALES) else None


# --- periods ----------------------------------------------------------------------------------

_MONTHS = tuple(
    names.split()
    for names in (
        "yanvar yanvarya january",
        "fevral fevralya february",
        "mart marta march",
        "aprel aprelya april",
        "may maya",
        "iyun iyunya june",
        "iyul iyulya july",
        "avgust avgusta august",
        "sentabr sentyabr sentyabrya september",
        "oktabr oktyabr oktyabrya october",
        "noyabr noyabrya november",
        "dekabr dekabrya december",
    )
)
_CUT = {"yanv": 1}
_UNITS = {
    word: unit
    for unit, words_of in {
        "day": "kun den day",
        "week": "hafta nedelya week",
        "month": "oy mesyats month",
        "quarter": "chorak kvartal quarter q1 q2 q3 q4 i ii iii iv",
        "year": "yil yili god goda year",
    }.items()
    for word in words_of.split()
}
_COPY = re.compile(r"(.*\S)\s*\(\d+\)")  # how Excel names the copy of a sheet


def month(word: str) -> int | None:
    """The month a folded word names, in full or cut to three letters or more: "dek", "sent"."""
    if len(word) < 3:
        return None
    if word in _CUT:
        return _CUT[word]
    found = [
        number
        for number, names in enumerate(_MONTHS, start=1)
        if any(name.startswith(word) for name in names)
    ]
    return found[0] if len(found) == 1 else None  # "iyu" is June or July


def _unit(word: str) -> str | None:
    return "month" if month(word) else _UNITS.get(word)


def are_periods(sheets: list[str]) -> bool:
    """Whether sheets are named by time: "Oktabr, Noyabr" or "Savdo 10.2026, Savdo 11.2026"."""
    found = [words(name) for name in sheets]
    shared = set.intersection(*map(set, found))
    units = set()
    for name in found:
        numbers = [word for word in name if word.isdecimal()]
        said = [word for word in name if _unit(word)]
        own = [word for word in name if word not in shared]
        if not own or not set(own) <= {*numbers, *said}:
            return False
        if not said and len(numbers) < 2 and not any(1990 <= int(n) <= 2100 for n in numbers):
            return False  # "Sheet 1" and "Sheet 2" may be anything
        units.add(frozenset(map(_unit, said)) or len(numbers))
    return len(units) == 1  # "Oktabr", "Noyabr" and "2026" would count some sales twice


def repeats(sheet: str, others: list[str]) -> bool:
    """Whether a sheet holds again what others do: "Jami", or "Oktabr (2)" beside "Oktabr"."""
    copy = _COPY.fullmatch(sheet)
    return total_label(sheet) is not None or bool(copy and copy[1] in others)


# --- rows that only add others up -------------------------------------------------------------

_STRONG = _stems("jami jamisi itog itogo vsego subtotal")
# These are met in the names of goods too: "Colgate Total", the magazine "Итоги".
_WEAK = _stems("total totals itogi umumiy umumiysi hammasi barchasi yakun yakuni yakuniy")
_TOTALS = _STRONG | _WEAK
AVERAGES = _stems("ortacha ortachasi srednee sredniy srednyaya average avg")
_BESIDE = _stems(
    "summa sum savdo sotuv tushum soni miqdor narx boyicha uchun grand general obshiy obshaya"
    " obshee po za ta dona som oy kun yil hafta davr period mahsulot tovar qiymat"
)


class Label(NamedTuple):
    exact: bool  # it says nothing else, as "Jami" and "Итого:" do
    rest: str  # what is left without that word: "un" for "Un jami"
    weak: bool  # its word may be a part of a product's name


@lru_cache(maxsize=1024)
def total_label(text: str) -> Label | None:
    """None when a cell is no label of a total."""
    found = words(text)
    rest = [word for word in found if word not in _TOTALS and word not in AVERAGES]
    if len(rest) == len(found):
        return None
    exact = all(word.isdecimal() or has([word], _BESIDE) for word in rest)
    return Label(exact, " ".join(rest), _STRONG.isdisjoint(found))


def is_average(text: str) -> bool:
    return not AVERAGES.isdisjoint(words(text))

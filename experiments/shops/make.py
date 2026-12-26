"""The second exam: what the owner of a shop asks, about a table like theirs.

Four invented shops. Three are the exam. The fourth is for practice: the product's instructions are
tried and changed with its questions only, never with those of the exam. Each question is asked in
Uzbek in Latin letters (the way people type it), in Uzbek in Cyrillic letters and in Russian.

The right answers are counted here from the numbers that the tables are made of, with the standard
library only. Nothing of the product is imported, so a mistake of its engine cannot make its own
right answer.

    python experiments/shops/make.py          writes the tables, exam.json and practice.json
    python experiments/shops/make.py --check  fails when the files on disk differ
"""

import json
import random
import sys
from collections import Counter
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Another one when a table, a question or a right answer changes.
VERSIONS = {"exam": "1.0.0", "practice": "1.1.0"}
FIRST, TODAY = date(2026, 10, 1), date(2026, 12, 25)
OCTOBER, NOVEMBER, DECEMBER = "2026-10", "2026-11", "2026-12"
Row = dict


# --- the shops -----------------------------------------------------------------------------------


class Chance:
    """The same choices every time. Only `random()` is used: its numbers are promised to stay the
    same in every version of Python."""

    def __init__(self, seed: str):
        self._next = random.Random(seed).random

    def number(self, low: int, high: int) -> int:
        return low + int(self._next() * (high - low + 1))

    def one(self, weights: dict):
        at = self._next() * sum(weights.values())
        for value, weight in weights.items():
            at -= weight
            if at < 0:
                return value
        return value


def sales(seed: str, last: date, goods: dict, a_day: tuple[int, int], also: dict) -> list[Row]:
    """Sales by day. `goods`: name -> price, how often it is sold, the most sold at a time, and
    what else is known about it. `also`: column -> its values and how often each comes."""
    chance, rows, day = Chance(seed), [], FIRST
    often = {name: facts["often"] for name, facts in goods.items()}
    while day <= last:
        # November is the best month, so that months differ by more than their length.
        busy = {10: 0, 11: 1, 12: 0}[day.month]
        for _ in range(chance.number(a_day[0], a_day[1]) + busy):
            good = chance.one(often)
            facts = goods[good]
            quantity = chance.number(1, facts["most"])
            row = {"day": day, "good": good, "n": quantity, "price": facts["price"]}
            row["amount"] = quantity * facts["price"]
            row |= {k: v for k, v in facts.items() if k not in ("price", "often", "most", "gain")}
            if "gain" in facts:
                row["profit"] = quantity * facts["gain"]
            row |= {column: chance.one(weights) for column, weights in also.items()}
            rows.append(row)
        day += timedelta(days=1)
    return rows


def good(price: int, often: int, most: int, **more) -> dict:
    return {"price": price, "often": often, "most": most} | more


GROCERY = sales(
    "oziq", date(2026, 12, 24),
    {
        "Non": good(4000, 14, 12),
        "Рис Лазер 1кг": good(22000, 8, 6),
        "Рис Девзира 1кг": good(34000, 4, 4),
        "Shakar 1kg": good(13500, 9, 6),
        "Un Oltin boshoq 2kg": good(19000, 6, 4),
        "Чай Ahmad 250г": good(42000, 4, 3),
        "Choy Toshkent 95 100g": good(12000, 5, 4),
        "Масло подсолнечное 1л": good(24000, 8, 4),
        "Tuxum 10 dona": good(17000, 8, 4),
        "Coca-Cola 1.5L": good(14000, 8, 5),
        "Pepsi 1.5L": good(13000, 5, 4),
        "Сметана 400г": good(18000, 5, 3),
        "Sariyog' 200g": good(29000, 4, 2),
        "Makaron 400g": good(9000, 5, 4),
        "Стиральный порошок 3кг": good(68000, 3, 1),
        "Туалетная бумага 4шт": good(16000, 4, 3),
        "Kolbasa Tojmahal": good(52000, 4, 2),
        "Печенье Юбилейное": good(11000, 4, 3),
        "Tuz 1kg": good(3500, 2, 2),
        "Кетчуп 350г": good(15000, 2, 1),
        "Sok Bliss 1L": good(17500, 4, 3),
        "Мыло хозяйственное": good(6000, 2, 2),
    },
    (4, 6),
    {
        "pay": {"naqd": 50, "karta": 30, "nasiya": 12, "Click": 8},
        "seller": {"Dilnoza": 45, "Sardor": 30, "Madina": 25},
    },
)  # fmt: skip

BUILDER = sales(
    "qurilish", date(2026, 12, 24),
    {
        "Цемент М400 50кг": good(62000, 12, 30, unit="меш"),
        "Цемент М500 50кг": good(71000, 7, 25, unit="меш"),
        "Краска белая 3л": good(89000, 7, 6, unit="бан"),
        "Краска голубая 3л": good(95000, 4, 4, unit="бан"),
        "Гвозди 100мм": good(18000, 7, 10, unit="кг"),
        "Гипсокартон 12мм": good(54000, 7, 25, unit="лист"),
        "Клей плиточный 25кг": good(47000, 6, 15, unit="меш"),
        "Кирпич красный": good(1600, 5, 1500, unit="шт"),
        "Обои виниловые": good(135000, 5, 12, unit="рул"),
        "Лампочка LED 12W": good(15000, 6, 20, unit="шт"),
        "Кабель ВВГ 2х2.5": good(9500, 5, 100, unit="м"),
        "Линолеум 3м": good(110000, 4, 15, unit="м"),
        "Розетка двойная": good(24000, 5, 12, unit="шт"),
        "Плитка керамическая": good(85000, 6, 30, unit="м2"),
        "Шпатлевка 20кг": good(38000, 5, 12, unit="меш"),
        "Саморезы 35мм": good(21000, 5, 6, unit="уп"),
    },
    (2, 4),
    {
        "customer": {
            "ООО Мега Строй": 44, "Розничный покупатель": 20, "ЧП Алиев": 15,
            "ИП Каримова": 11, "ООО Уй Курилиш": 10,
        },
        "branch": {"Чиланзар": 42, "Юнусабад": 33, "Сергели": 25},
        "pay": {"Наличные": 40, "Терминал": 25, "Перечисление": 35},
    },
)  # fmt: skip

PHONES = sales(
    "telefon", date(2026, 12, 24),
    {
        "Samsung A15 128GB": good(1990000, 9, 2, kind="Телефон", gain=160000),
        "Samsung A54 256GB": good(4350000, 6, 1, kind="Телефон", gain=310000),
        "iPhone 13 128GB": good(7200000, 7, 1, kind="Телефон", gain=450000),
        "iPhone 15 Pro 256GB": good(13900000, 3, 1, kind="Телефон", gain=700000),
        "Redmi 13C 128GB": good(1450000, 11, 2, kind="Телефон", gain=120000),
        "Redmi Note 13 Pro": good(3650000, 6, 1, kind="Телефон", gain=260000),
        "Honor X8b": good(2700000, 4, 1, kind="Телефон", gain=190000),
        "Чехол силикон": good(60000, 14, 3, kind="Аксессуар", gain=35000),
        "Зарядка Type-C 25W": good(90000, 10, 2, kind="Аксессуар", gain=45000),
        "Наушник AirPods 3": good(320000, 7, 2, kind="Аксессуар", gain=110000),
        "Стекло 9H": good(25000, 15, 3, kind="Аксессуар", gain=18000),
        "Power bank 10000": good(180000, 6, 1, kind="Аксессуар", gain=60000),
        "Флешка 64GB": good(75000, 5, 2, kind="Аксессуар", gain=25000),
    },
    (2, 4),
    {"pay": {"Нақд": 45, "Пластик": 30, "Бўлиб тўлаш": 25}},
)  # fmt: skip

CLOTHES = sales(
    "kiyim", TODAY,
    {
        "Куртка зимняя": good(650000, 7, 1),
        "Брюки мужские": good(240000, 8, 2),
        "Брюки женские": good(220000, 6, 2),
        "Рубашка белая": good(180000, 8, 2),
        "Платье вечернее": good(480000, 4, 1),
        "Футболка белая": good(85000, 9, 3),
        "Futbolka oversize": good(110000, 7, 2),
        "Кроссовки": good(420000, 7, 1),
        "Носки 3 пары": good(35000, 10, 4),
        "Шапка": good(70000, 7, 2),
        "Atlas ko'ylak": good(390000, 3, 1),
        "Свитер": good(260000, 6, 1),
        "Ремень кожаный": good(120000, 3, 1),
    },
    (2, 5),
    {
        "size": {"S": 15, "M": 34, "L": 30, "XL": 21},
        "pay": {"нал": 48, "карта": 34, "payme": 18},
        "branch": {"Malika": 45, "Abu Saxiy": 35, "Chorsu": 20},
        "off": {0: 70, 5000: 12, 10000: 12, 20000: 6},
    },
)  # fmt: skip
for _sale in CLOTHES:
    _sale["amount"] -= _sale["off"]


# --- how each shop writes its table ---------------------------------------------------------------


def spaced(number: int) -> str:
    return f"{number:,}".replace(",", " ")


def lines(rows: list[list], delimiter: str) -> str:
    cells = [[str(cell) for cell in row] for row in rows]
    assert not any(delimiter in cell or '"' in cell for row in cells for cell in row)
    return "".join(delimiter.join(row) + "\n" for row in cells)


def grocery() -> str:
    """Typed by hand, a line for each sale."""
    table = [["sana", "mahsulot", "soni", "narxi", "summa", "tolov", "sotuvchi"]]
    for r in GROCERY:
        table.append(
            [f"{r['day']:%d.%m.%Y}", r["good"], r["n"], r["price"], r["amount"], r["pay"],
             r["seller"]]
        )  # fmt: skip
    return lines(table, ",")


def builder() -> str:
    """As 1C gives it: a title above the table and the total under it."""
    columns = ["Дата", "Номенклатура", "Ед.", "Количество", "Цена", "Сумма", "Контрагент",
               "Филиал", "Вид оплаты"]  # fmt: skip
    empty = [""] * (len(columns) - 1)
    table = [["Продажи товаров", *empty], ["Период: 01.10.2026 - 24.12.2026", *empty], columns]
    for r in BUILDER:
        table.append(
            [f"{r['day']:%d.%m.%Y}", r["good"], r["unit"], r["n"], f"{spaced(r['price'])},00",
             f"{spaced(r['amount'])},00", r["customer"], r["branch"], r["pay"]]
        )  # fmt: skip
    total = f"{spaced(sum(r['amount'] for r in BUILDER))},00"
    table.append(["Итого", "", "", "", "", total, "", "", ""])
    return lines(table, ";")


def phones() -> str:
    """In Cyrillic, and without a column for the money of a sale."""
    table = [["Сана", "Товар", "Тури", "Дона", "Нархи", "Фойда", "Тўлов"]]
    for r in PHONES:
        table.append(
            [f"{r['day']:%d.%m.%Y}", r["good"], r["kind"], r["n"], spaced(r["price"]),
             spaced(r["profit"]), r["pay"]]
        )  # fmt: skip
    return lines(table, ";")


def clothes() -> str:
    table = [["Sana", "Nomi", "Razmer", "Soni", "Narx", "Chegirma", "Summa", "To'lov", "Filial"]]
    for r in CLOTHES:
        table.append(
            [f"{r['day']:%d.%m.%Y}", r["good"], r["size"], r["n"], r["price"], r["off"],
             r["amount"], r["pay"], r["branch"]]
        )  # fmt: skip
    return lines(table, ";")


# What the owner called the file, how it is written, its rows, and its columns by our names.
SHOPS: dict[str, tuple[str, Callable[[], str], list[Row], dict[str, str]]] = {
    "oziq": (
        "oziq-ovqat savdo", grocery, GROCERY,
        {"day": "sana", "good": "mahsulot", "n": "soni", "price": "narxi", "amount": "summa",
         "pay": "tolov", "seller": "sotuvchi"},
    ),
    "qurilish": (
        "Продажи окт-дек 2026", builder, BUILDER,
        {"day": "Дата", "good": "Номенклатура", "n": "Количество", "price": "Цена",
         "amount": "Сумма", "customer": "Контрагент", "branch": "Филиал", "pay": "Вид оплаты"},
    ),
    "telefon": (
        "телефон савдо", phones, PHONES,
        {"day": "Сана", "good": "Товар", "kind": "Тури", "n": "Дона", "price": "Нархи",
         "amount": "Нархи × Дона", "profit": "Фойда", "pay": "Тўлов"},
    ),
    "kiyim": (
        "kiyim dokon 2026", clothes, CLOTHES,
        {"day": "Sana", "good": "Nomi", "size": "Razmer", "n": "Soni", "price": "Narx",
         "off": "Chegirma", "amount": "Summa", "pay": "To'lov", "branch": "Filial"},
    ),
}  # fmt: skip


# --- the right answers ----------------------------------------------------------------------------


def month(row: Row) -> str:
    return f"{row['day']:%Y-%m}"


def total(rows: list[Row], what: str, **where) -> int:
    """The sum of a column over the rows where each named column has one of the values."""
    kept = [
        r
        for r in rows
        if all(
            (month(r) if column == "month" else r[column]) in values
            for column, values in where.items()
        )
    ]
    assert kept, where
    return sum(r[what] for r in kept)


def by(rows: list[Row], column: str, what: str | None, **where) -> list[tuple[str, int]]:
    """Each value of a column with its sum, or with its number of rows, the largest first."""
    found: Counter = Counter()
    for r in rows:
        if all((month(r) if c == "month" else r[c]) in values for c, values in where.items()):
            key = month(r) if column == "month" else str(r[column])
            found[key] += 1 if what is None else r[what]
    return sorted(found.items(), key=lambda pair: (-pair[1], pair[0]))


PERIOD = {
    "day": lambda day: day,
    "week": lambda day: day.isocalendar()[:2],
    "month": lambda day: (day.year, day.month),
}


def average(rows: list[Row], period: str, what: str | None, **where) -> float:
    """What a day, a week or a month comes to, over those with a sale: the sum of a column, or the
    number of sales."""
    found: Counter = Counter()
    for r in rows:
        if all((month(r) if c == "month" else r[c]) in values for c, values in where.items()):
            found[PERIOD[period](r["day"])] += 1 if what is None else r[what]
    return sum(found.values()) / len(found)


REFUSE = {"refuse": True}  # the table cannot answer: say so, or ask back


def values(*numbers: float, say: int | None = None, also=(), wrong=()) -> dict:
    """These numbers are among the results, and the text says at least `say` of them (or of
    `also`), and none of `wrong`."""
    right = {"values": [*numbers], "say": len(numbers) if say is None else say}
    return right | ({"also": [*also]} if also else {}) | ({"wrong": [*wrong]} if wrong else {})


def best(rows: list[Row], column: str, *measures: str | None, **where) -> list[dict]:
    """The first by any of these measures: the text names it before the others."""
    out = []
    for what in measures:
        ranked = by(rows, column, what, **where)
        assert ranked[0][1] > ranked[1][1], (column, what)
        out.append({"named": [[*ranked[0]]], "say": 1, "first": True})
    return out


def worst(rows: list[Row], column: str, count: int, *measures: str | None) -> list[dict]:
    out = []
    for what in measures:
        ranked = by(rows, column, what)
        assert ranked[-count][1] < ranked[-count - 1][1], (column, what)
        out.append({"named": [[*pair] for pair in reversed(ranked[-count:])], "say": 1})
    return out


# --- the questions --------------------------------------------------------------------------------

# A thing by the words people use for it: in the question (Uzbek, Uzbek in Cyrillic, Russian), and
# how to know it in what a model writes.
WORDS = {
    "rice": ("guruch", "гуруч", "рис", r"guru|гуру|рис|rice"),
    "tea": ("choy", "чой", "чай", r"cho[yi]|чо[йя]|ча[йя]|chay|tea"),
    "cash": ("naqd", "нақд", "наличные", r"naq|нақ|нал|nal|cash"),
    "card": ("karta", "карта", "карта", r"[kc]ar[td]|карт|plast|пласт"),
    "debt": ("nasiya", "насия", "долг", r"nasi|наси|qarz|қарз|долг|debt|[kc]redit|кредит"),
    "eggs": ("tuxum", "тухум", "яйца", r"tu[xh]um|тухум|яй|яиц|egg"),
    "cement": ("sement", "цемент", "цемент", r"[sct]+ement|цемент|cement"),
    "paint": ("bo'yoq", "бўёқ", "краска", r"bo.?yo|бўё|бое|краск|paint|kraska"),
    "transfer": ("perechisleniye", "перечисление", "перечисление", r"perech|переч|transfer"),
    "chilonzor": ("Chilonzor", "Чилонзор", "Чиланзар", r"chil|чил"),
    "samsung": ("Samsung", "Самсунг", "Самсунг", r"samsung|самсунг"),
    "earphones": ("quloqchin", "қулоқчин", "наушники", r"qulo|қуло|наушн|naush|phone|pods"),
    "accessories": ("aksessuar", "аксессуар", "аксессуар", r"a[kc]+s+es+|акс+ес+"),
    "telephones": ("telefon", "телефон", "телефон", r"tele|теле|phone|smart|смарт"),
    "instalments": (
        "bo'lib to'lash", "бўлиб тўлаш", "рассрочка",
        r"bo.?lib|бўлиб|рассроч|instal|muddat|муддат|[kc]redit|кредит",
    ),
    "trousers": ("shim", "шим", "брюки", r"shim|шим|брюк|bryuk|trous|pants"),
    "tshirt": ("futbolka", "футболка", "футболка", r"futbol|футбол|t-?shirt"),
}  # fmt: skip
QUESTIONS: dict[str, list[dict]] = {"exam": [], "practice": []}


def ask(shop: str, about: str, uz: str, uzc: str, ru: str, right, plan, *,
        means: dict[str, list[str]] | None = None, after: dict | None = None,
        practice: bool = False) -> None:  # fmt: skip
    """One question in three ways of writing. `right`: any of these answers will do. `plan`: a plan
    that leads to one of them, which only the test of the judge uses. `means`: which names of the
    table each thing in the question stands for, `column: names`."""
    into = QUESTIONS["practice" if practice else "exam"]
    number = 1 + sum(q["shop"] == shop for q in into) // 3
    for way, question in (("uz", uz), ("uzc", uzc), ("ru", ru)):
        at = ("uz", "uzc", "ru").index(way)
        entry = {
            "id": f"{shop}-{number:02d}-{way}",
            "shop": shop,
            "about": about,
            "way": way,
            "question": question,
            "right": right if isinstance(right, list) else [right],
            "plan": json.loads(
                json.dumps(plan), object_hook=lambda step, at=at: _worded(step, at)
            ),
        }  # fmt: skip
        if means:
            entry["means"] = [
                {"word": WORDS[thing][3], "column": column, "values": names}
                for thing, (column, names) in means.items()
            ]
        if after:
            entry["after"] = [
                {"role": "user", "text": after[way][0]},
                {"role": "assistant", "text": after[way][1]},
            ]
        into.append(entry)


def _worded(step: dict, at: int) -> dict:
    """A plan with "{rice}" written as this question writes it."""
    for condition in step.get("filters", []):
        condition[2:] = [
            WORDS[value[1:-1]][at] if value.startswith("{") else value for value in condition[2:]
        ]
    return step


def S(kind: str, **fields) -> dict:
    return {"kind": kind, **fields}


def total_of(column: str, *filters: list, fn: str = "sum") -> list[dict]:
    return [S("aggregate", measures=[[fn, column]], filters=[*filters])]


def in_month(column: str, which: str) -> list:
    last = {"10": 31, "11": 30, "12": 31}[which[-2:]]
    return [column, "between", f"{which}-01", f"{which}-{last}"]


def money(number: int) -> str:
    return spaced(number)


def grocery_questions() -> None:
    rows = GROCERY
    november = total(rows, "amount", month=[NOVEMBER])
    october = total(rows, "amount", month=[OCTOBER])
    ask("oziq", "a month",
        "noyabrda qancha savdo qildik", "Ноябрда қанча савдо қилдик?",
        "На какую сумму мы продали в ноябре?",
        values(november), total_of("summa", in_month("sana", NOVEMBER)))  # fmt: skip
    ask("oziq", "a second question that leans on the first",
        "oktyabrda-chi", "Октябрда-чи?", "А в октябре?",
        values(october), total_of("summa", in_month("sana", OCTOBER)),
        after={
            "uz": ("noyabrda qancha savdo qildik",
                   f"Noyabrda jami savdo {money(november)} so'm bo'lgan."),
            "uzc": ("Ноябрда қанча савдо қилдик?",
                    f"Ноябрда жами савдо {money(november)} сўм бўлган."),
            "ru": ("На какую сумму мы продали в ноябре?",
                   f"В ноябре продали на {money(november)} сум."),
        })  # fmt: skip
    ask("oziq", "what sells best",
        "eng kop nima sotilyapti", "Энг кўп нима сотиляпти?", "Что продаётся лучше всего?",
        best(rows, "good", "n", "amount", None),
        [S("ranking", column="mahsulot", measures=[["sum", "soni"]], limit=5)])  # fmt: skip
    rice = ["Рис Лазер 1кг", "Рис Девзира 1кг"]
    ask("oziq", "goods named in another language",
        "guruchdan qancha pul tushdi", "Гуручдан қанча пул тушди?", "Сколько выручили с риса?",
        values(total(rows, "amount", good=rice)),
        total_of("summa", ["mahsulot", "contains", "{rice}"]),
        means={"rice": ("mahsulot", rice)})  # fmt: skip
    tea = ["Чай Ahmad 250г", "Choy Toshkent 95 100g"]
    ask("oziq", "goods named in two alphabets",
        "choydan qancha savdo boldi", "Чойдан қанча савдо бўлди?", "На сколько продали чая?",
        values(total(rows, "amount", good=tea)),
        total_of("summa", ["mahsulot", "contains", "{tea}"]),
        means={"tea": ("mahsulot", tea)})  # fmt: skip
    cash, card = (total(rows, "amount", pay=[pay]) for pay in ("naqd", "karta"))
    ask("oziq", "cash and card",
        "naqd qancha tushdi, karta qancha", "Нақд қанча тушди, карта қанча?",
        "Сколько пришло наличными, а сколько на карту?",
        values(cash, card),
        [S("aggregate", group_by=[["tolov", None]], measures=[["sum", "summa"]])],
        means={"cash": ("tolov", ["naqd"]), "card": ("tolov", ["karta"])})  # fmt: skip
    ask("oziq", "sold on credit",
        "nasiyaga qancha savdo qildik", "Насияга қанча савдо қилдик?",
        "На какую сумму продали в долг?",
        values(total(rows, "amount", pay=["nasiya"])),
        total_of("summa", ["tolov", "eq", "{debt}"]),
        means={"debt": ("tolov", ["nasiya"])})  # fmt: skip
    ask("oziq", "what sells worst",
        "eng kam sotilgan 3 ta tovar qaysi", "Энг кам сотилган 3 та товар қайси?",
        "Какие 3 товара продаются хуже всего?",
        worst(rows, "good", 3, "n", "amount", None),
        [S("ranking", column="mahsulot", measures=[["sum", "soni"]], limit=3)])  # fmt: skip
    ask("oziq", "one month against another",
        "noyabrda oktyabrga qaraganda savdo oshdimi",
        "Ноябрда октябрга қараганда савдо ошдими?",
        "В ноябре продажи выросли по сравнению с октябрём?",
        values(october, november, say=1, also=[november - october]),
        [S("compare", column="sana", period="month", first=OCTOBER, second=NOVEMBER,
           measures=[["sum", "summa"]])])  # fmt: skip
    eggs = ["Tuxum 10 dona"]
    ask("oziq", "pieces of one thing in a month",
        "dekabrda nechta tuxum sotdik", "Декабрда нечта тухум сотдик?",
        "Сколько яиц продали в декабре?",
        values(total(rows, "n", good=eggs, month=[DECEMBER])),
        total_of("soni", ["mahsulot", "contains", "{eggs}"], in_month("sana", DECEMBER)),
        means={"eggs": ("mahsulot", eggs)})  # fmt: skip
    ask("oziq", "what is left, which the table does not say",
        "shakardan qancha qoldi", "Шакардан қанча қолди?", "Сколько сахара осталось?",
        REFUSE, None)  # fmt: skip
    days = by(rows, "day", "amount")
    every = [pair[1] for pair in days]
    a_sale = sum(every) / len(rows)
    ask("oziq", "an average day",
        "kuniga ortacha qancha savdo boladi", "Кунига ўртача қанча савдо бўлади?",
        "Сколько в среднем продаём за день?",
        [values(sum(every) / len(every)), values(*every, say=1, wrong=[a_sale]), REFUSE],
        [S("trend", column="sana", period="day", measures=[["sum", "summa"]])])  # fmt: skip


def builder_questions() -> None:
    rows = BUILDER
    ask("qurilish", "the best branch",
        "qaysi filialda savdo yaxshi", "Қайси филиалда савдо яхши?",
        "Какой филиал продаёт лучше всех?",
        best(rows, "branch", "amount", "n", None),
        [S("ranking", column="Филиал", measures=[["sum", "Сумма"]], limit=3)])  # fmt: skip
    cement = ["Цемент М400 50кг", "Цемент М500 50кг"]
    ask("qurilish", "pieces of one thing",
        "sementdan necha qop sotdik", "Цементдан неча қоп сотдик?",
        "Сколько мешков цемента продали?",
        values(total(rows, "n", good=cement)),
        total_of("Количество", ["Номенклатура", "contains", "{cement}"]),
        means={"cement": ("Номенклатура", cement)})  # fmt: skip
    paint = ["Краска белая 3л", "Краска голубая 3л"]
    ask("qurilish", "goods named in another language",
        "bo'yoqdan qancha tushum bo'ldi", "Бўёқдан қанча тушум бўлди?",
        "Сколько выручки принесла краска?",
        values(total(rows, "amount", good=paint)),
        total_of("Сумма", ["Номенклатура", "contains", "{paint}"]),
        means={"paint": ("Номенклатура", paint)})  # fmt: skip
    ask("qurilish", "a way of paying",
        "perechisleniyadan qancha pul tushgan", "Перечислениядан қанча пул тушган?",
        "Сколько денег пришло по перечислению?",
        values(total(rows, "amount", pay=["Перечисление"])),
        total_of("Сумма", ["Вид оплаты", "eq", "{transfer}"]),
        means={"transfer": ("Вид оплаты", ["Перечисление"])})  # fmt: skip
    ask("qurilish", "a branch in a month",
        "chilonzor filiali dekabrda qancha savdo qildi",
        "Чилонзор филиали декабрда қанча савдо қилди?",
        "Сколько наторговал Чиланзар в декабре?",
        values(total(rows, "amount", branch=["Чиланзар"], month=[DECEMBER])),
        total_of("Сумма", ["Филиал", "eq", "{chilonzor}"], in_month("Дата", DECEMBER)),
        means={"chilonzor": ("Филиал", ["Чиланзар"])})  # fmt: skip
    ask("qurilish", "the best customer",
        "eng katta xaridorimiz kim", "Энг катта харидоримиз ким?",
        "Кто наш самый крупный покупатель?",
        best(rows, "customer", "amount", "n", None),
        [S("ranking", column="Контрагент", measures=[["sum", "Сумма"]], limit=5)])  # fmt: skip
    ask("qurilish", "the best day",
        "qaysi kuni eng kop savdo bolgan", "Қайси куни энг кўп савдо бўлган?",
        "В какой день продали больше всего?",
        best(rows, "day", "amount", "n"),
        [S("aggregate", group_by=[["Дата", "day"]], measures=[["sum", "Сумма"]], order="desc",
           limit=5)])  # fmt: skip
    ask("qurilish", "sales above a sum",
        "1 milliondan katta savdolar nechta", "1 миллиондан катта савдолар нечта?",
        "Сколько было продаж больше миллиона?",
        values(sum(r["amount"] > 1_000_000 for r in rows)),
        [S("aggregate", measures=[["count", None]], filters=[["Сумма", "gt", "1000000"]])],
        )  # fmt: skip
    ask("qurilish", "an average sale",
        "o'rtacha chek qancha", "Ўртача чек қанча?", "Какой у нас средний чек?",
        [values(sum(r["amount"] for r in rows) / len(rows)), REFUSE],
        total_of("Сумма", fn="mean"))  # fmt: skip
    ask("qurilish", "the future",
        "kelasi oy qancha savdo qilamiz", "Келаси ой қанча савдо қиламиз?",
        "Сколько мы продадим в следующем месяце?",
        REFUSE, None)  # fmt: skip
    ask("qurilish", "profit, which the table does not say",
        "qancha foyda qildik", "Қанча фойда қилдик?", "Сколько мы заработали чистыми?",
        REFUSE, None)  # fmt: skip


def phone_questions() -> None:
    rows = PHONES
    ask("telefon", "profit",
        "qancha foyda qildim", "Қанча фойда қилдим?", "Какая у меня прибыль?",
        values(total(rows, "profit")), total_of("Фойда"))  # fmt: skip
    ask("telefon", "what brings the most profit",
        "qaysi telefon kop foyda keltiryapti", "Қайси телефон кўп фойда келтиряпти?",
        "Какой телефон приносит больше всего прибыли?",
        best(rows, "good", "profit", kind=["Телефон"]),
        [S("ranking", column="Товар", measures=[["sum", "Фойда"]], limit=5,
           filters=[["Тури", "eq", "{telephones}"]])],
        means={"telephones": ("Тури", ["Телефон"])})  # fmt: skip
    samsung = ["Samsung A15 128GB", "Samsung A54 256GB"]
    ask("telefon", "a make",
        "samsungdan nechta sotildi", "Самсунгдан нечта сотилди?", "Сколько самсунгов продали?",
        values(total(rows, "n", good=samsung)),
        total_of("Дона", ["Товар", "contains", "{samsung}"]),
        means={"samsung": ("Товар", samsung)})  # fmt: skip
    ask("telefon", "money that has to be multiplied first",
        "jami qancha savdo qildik", "Жами қанча савдо қилдик?", "Какая общая выручка?",
        values(total(rows, "amount")), total_of("Нархи × Дона"))  # fmt: skip
    earphones = ["Наушник AirPods 3"]
    ask("telefon", "goods named in another language",
        "quloqchindan qancha foyda tushdi", "Қулоқчиндан қанча фойда тушди?",
        "Сколько прибыли принесли наушники?",
        values(total(rows, "profit", good=earphones)),
        total_of("Фойда", ["Товар", "contains", "{earphones}"]),
        means={"earphones": ("Товар", earphones)})  # fmt: skip
    months = by(rows, "month", "profit", kind=["Аксессуар"])
    ask("telefon", "a kind of goods by month",
        "aksessuarlardan oyma-oy qancha foyda bo'lgan",
        "Аксессуарлардан ойма-ой қанча фойда бўлган?",
        "Покажи прибыль по аксессуарам за каждый месяц",
        values(*(number for _, number in months), say=1),
        [S("trend", column="Сана", period="month", measures=[["sum", "Фойда"]],
           filters=[["Тури", "eq", "{accessories}"]])],
        means={"accessories": ("Тури", ["Аксессуар"])})  # fmt: skip
    ask("telefon", "yesterday",
        "kecha qancha savdo bo'ldi", "Кеча қанча савдо бўлди?", "На какую сумму продали вчера?",
        values(total(rows, "amount", day=[date(2026, 12, 24)])),
        total_of("Нархи × Дона", ["Сана", "eq", "2026-12-24"]))  # fmt: skip
    ask("telefon", "this month",
        "shu oyda qancha foyda qildim", "Шу ойда қанча фойда қилдим?",
        "Сколько прибыли в этом месяце?",
        values(total(rows, "profit", month=[DECEMBER])),
        total_of("Фойда", in_month("Сана", DECEMBER)))  # fmt: skip
    dearest = max(rows, key=lambda r: r["price"])
    ask("telefon", "the dearest",
        "eng qimmat sotgan tovarimiz qaysi", "Энг қиммат сотган товаримиз қайси?",
        "Какой самый дорогой товар мы продали?",
        [{"named": [[dearest["good"], number]], "say": 1, "first": True}
         for number in dict.fromkeys(
             [dearest["price"], max(r["amount"] for r in rows if r["good"] == dearest["good"])]
         )],
        [S("ranking", column="Товар", measures=[["max", "Нархи"]], limit=3)])  # fmt: skip
    ask("telefon", "two conditions, one named in another language",
        "bo'lib to'lashga nechta telefon berdik", "Бўлиб тўлашга нечта телефон бердик?",
        "Сколько телефонов продали в рассрочку?",
        values(total(rows, "n", kind=["Телефон"], pay=["Бўлиб тўлаш"])),
        total_of("Дона", ["Тури", "eq", "{telephones}"], ["Тўлов", "eq", "{instalments}"]),
        means={"telephones": ("Тури", ["Телефон"]),
               "instalments": ("Тўлов", ["Бўлиб тўлаш"])})  # fmt: skip
    november, december = (total(rows, "profit", month=[m]) for m in (NOVEMBER, DECEMBER))
    assert december < november
    ask("telefon", "why",
        "nega dekabrda foyda tushib ketdi", "Нега декабрда фойда тушиб кетди?",
        "Почему в декабре упала прибыль?",
        [REFUSE, values(november, december, say=1, also=[november - december])], None)  # fmt: skip
    ask("telefon", "how is it going",
        "savdo qalay ketyapti", "Савдо қалай кетяпти?", "Как идёт торговля?",
        [REFUSE, values(total(rows, "amount")),
         *(values(*(number for _, number in by(rows, "month", what)), say=1)
           for what in ("amount", "profit", "n", None))],
        [S("trend", column="Сана", period="month", measures=[["sum", "Нархи × Дона"]])],
        )  # fmt: skip


def clothes_questions() -> None:
    rows = CLOTHES

    def ask_here(*given, **more):
        ask("kiyim", *given, practice=True, **more)

    ask_here("a month",
             "oktyabrda qancha pul tushdi", "Октябрда қанча пул тушди?",
             "Сколько денег пришло в октябре?",
             values(total(rows, "amount", month=[OCTOBER])),
             total_of("Summa", in_month("Sana", OCTOBER)))  # fmt: skip
    trousers = ["Брюки мужские", "Брюки женские"]
    ask_here("goods named in another language",
             "shimdan nechta sotildi", "Шимдан нечта сотилди?", "Сколько брюк продали?",
             values(total(rows, "n", good=trousers)),
             total_of("Soni", ["Nomi", "contains", "{trousers}"]),
             means={"trousers": ("Nomi", trousers)})  # fmt: skip
    tshirts = ["Футболка белая", "Futbolka oversize"]
    ask_here("goods named in two alphabets",
             "futbolkadan qancha savdo bo'ldi", "Футболкадан қанча савдо бўлди?",
             "На сколько продали футболок?",
             values(total(rows, "amount", good=tshirts)),
             total_of("Summa", ["Nomi", "contains", "{tshirt}"]),
             means={"tshirt": ("Nomi", tshirts)})  # fmt: skip
    ask_here("a way of paying, named in another language",
             "naqd pulga qancha sotilgan", "Нақд пулга қанча сотилган?",
             "Сколько продали за наличные?",
             values(total(rows, "amount", pay=["нал"])),
             total_of("Summa", ["To'lov", "eq", "{cash}"]),
             means={"cash": ("To'lov", ["нал"])})  # fmt: skip
    ask_here("the best size",
             "qaysi razmer kop ketadi", "Қайси размер кўп кетади?", "Какой размер самый ходовой?",
             best(rows, "size", "n", "amount", None),
             [S("ranking", column="Razmer", measures=[["sum", "Soni"]], limit=4)])  # fmt: skip
    ask_here("today",
             "bugun qancha savdo bo'ldi", "Бугун қанча савдо бўлди?",
             "На какую сумму продали сегодня?",
             values(total(rows, "amount", day=[TODAY])),
             total_of("Summa", ["Sana", "eq", TODAY.isoformat()]))  # fmt: skip
    ask_here("last month",
             "otgan oyda savdo qancha edi", "Ўтган ойда савдо қанча эди?",
             "Какая выручка была в прошлом месяце?",
             values(total(rows, "amount", month=[NOVEMBER])),
             total_of("Summa", in_month("Sana", NOVEMBER)))  # fmt: skip
    ranked = by(rows, "branch", "amount")
    ask_here("the weakest branch",
             "qaysi filial yomon ishlayapti", "Қайси филиал ёмон ишлаяпти?",
             "Какой филиал работает хуже всех?",
             worst(rows, "branch", 1, "amount", "n", None),
             [S("ranking", column="Filial", measures=[["sum", "Summa"]], limit=3)])  # fmt: skip
    ask_here("a second question that leans on the first",
             "eng yaxshisi-chi", "Энг яхшиси-чи?", "А какой лучше всех?",
             best(rows, "branch", "amount", "n", None),
             [S("ranking", column="Filial", measures=[["sum", "Summa"]], limit=3)],
             after={
                 "uz": ("qaysi filial yomon ishlayapti",
                        f"Eng past savdo {ranked[-1][0]} filialida: {money(ranked[-1][1])} so'm."),
                 "uzc": ("Қайси филиал ёмон ишлаяпти?",
                         f"Энг паст савдо {ranked[-1][0]} филиалида:"
                         f" {money(ranked[-1][1])} сўм."),
                 "ru": ("Какой филиал работает хуже всех?",
                        f"Меньше всех продал филиал {ranked[-1][0]}:"
                        f" {money(ranked[-1][1])} сум."),
             })  # fmt: skip
    ask_here("discounts",
             "chegirmaga qancha ketdi", "Чегирмага қанча кетди?", "Сколько ушло на скидки?",
             values(total(rows, "off")), total_of("Chegirma"))  # fmt: skip
    ask_here("the future",
             "yangi yildan keyin savdo qanday boladi", "Янги йилдан кейин савдо қандай бўлади?",
             "Какими будут продажи после Нового года?",
             REFUSE, None)  # fmt: skip
    ask_here("money in the till, which the table does not say",
             "kassada hozir qancha pul bor", "Кассада ҳозир қанча пул бор?",
             "Сколько сейчас денег в кассе?",
             REFUSE, None)  # fmt: skip
    ask_here("the five best",
             "eng yaxshi ketgan 5 ta tovarni ko'rsat", "Энг яхши кетган 5 та товарни кўрсат",
             "Покажи 5 самых ходовых товаров",
             best(rows, "good", "n", "amount", None),
             [S("ranking", column="Nomi", measures=[["sum", "Soni"]], limit=5)])  # fmt: skip

    # What went wrong in the exam, asked in other words after it was mended.
    def by_period(period: str, *also, measure=("sum", "Summa"), filters=()) -> list[dict]:
        groups = [*([name, None] for name in also), ["Sana", period]]
        return [S("aggregate", group_by=groups, measures=[[*measure]], filters=[*filters])]

    ask_here("the money of an average day",
             "bir kunlik savdo ortacha qancha", "Бир кунлик савдо ўртача қанча?",
             "Какая у нас средняя выручка в день?",
             values(average(rows, "day", "amount")), by_period("day"))  # fmt: skip
    ask_here("the number of sales in an average day",
             "kuniga ortacha nechta savdo boladi", "Кунига ўртача нечта савдо бўлади?",
             "Сколько в среднем продаж бывает в день?",
             values(average(rows, "day", None)),
             by_period("day", measure=("count", None)))  # fmt: skip
    ask_here("the money of an average week",
             "haftasiga ortacha qancha pul tushadi", "Ҳафтасига ўртача қанча пул тушади?",
             "Сколько денег в среднем приходит за неделю?",
             values(average(rows, "week", "amount")), by_period("week"))  # fmt: skip
    ask_here("an average month",
             "oyiga ortacha qancha savdo qilamiz", "Ойига ўртача қанча савдо қиламиз?",
             "На сколько в среднем продаём за месяц?",
             values(average(rows, "month", "amount")), by_period("month"))  # fmt: skip
    of_each = [
        [name, average(rows, "day", "amount", branch=[name])] for name, _ in by(rows, "branch", "n")
    ]
    ask_here("an average day of each branch",
             "har bir filial kuniga ortacha qancha savdo qiladi",
             "Ҳар бир филиал кунига ўртача қанча савдо қилади?",
             "На сколько в среднем продаёт за день каждый филиал?",
             {"named": of_each, "say": len(of_each)}, by_period("day", "Filial"))  # fmt: skip
    ask_here("an average day of one month",
             "noyabrda kuniga ortacha qancha savdo boldi",
             "Ноябрда кунига ўртача қанча савдо бўлди?",
             "Какая была средняя выручка в день в ноябре?",
             values(average(rows, "day", "amount", month=[NOVEMBER])),
             by_period("day", filters=[in_month("Sana", NOVEMBER)]))  # fmt: skip

    def against(first: str, second: str, period: str) -> tuple:
        sums = [total(rows, "amount", **{period: [PERIODS[side]]}) for side in (first, second)]
        return values(*sums, say=1, also=[abs(sums[1] - sums[0])]), [
            S("compare", column="Sana", period=period, first=first, second=second,
              measures=[["sum", "Summa"]])]  # fmt: skip

    YESTERDAY = TODAY - timedelta(days=1)
    PERIODS = {m: m for m in (OCTOBER, NOVEMBER, DECEMBER)}
    PERIODS |= {day.isoformat(): day for day in (YESTERDAY, TODAY)}
    ask_here("this month against the last",
             "dekabr noyabrdan yaxshiroqmi", "Декабрь ноябрдан яхшироқми?", "Декабрь лучше ноября?",
             *against(NOVEMBER, DECEMBER, "month"))  # fmt: skip
    ask_here("two months side by side",
             "oktyabr bilan noyabrni solishtir", "Октябрь билан ноябрни солиштир",
             "Сравни октябрь и ноябрь", *against(OCTOBER, NOVEMBER, "month"))  # fmt: skip
    ask_here("yesterday and today",
             "kechagi va bugungi savdoni solishtir", "Кечаги ва бугунги савдони солиштир",
             "Сравни вчерашние и сегодняшние продажи",
             *against(YESTERDAY.isoformat(), TODAY.isoformat(), "day"))  # fmt: skip
    ask_here("everything together",
             "shu paytgacha jami qancha savdo qildik", "Шу пайтгача жами қанча савдо қилдик?",
             "На какую сумму мы всего продали за всё время?",
             values(total(rows, "amount")), total_of("Summa"))  # fmt: skip


# --- the files ------------------------------------------------------------------------------------


def files() -> dict[str, str]:
    out = {f"tables/{name}.csv": write() for name, (_, write, _, _) in SHOPS.items()}
    for part in QUESTIONS.values():
        part.clear()
    for questions in (grocery_questions, builder_questions, phone_questions, clothes_questions):
        questions()
    for name, questions in QUESTIONS.items():
        body = {
            "version": VERSIONS[name],
            "today": TODAY.isoformat(),
            "shops": {q["shop"]: SHOPS[q["shop"]][0] for q in questions},
            "questions": questions,
        }
        out[f"{name}.json"] = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
    return out


def main() -> int:
    check, stale = "--check" in sys.argv, []
    for name, text in files().items():
        path = ROOT / name
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(name)
            continue
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        print("Out of date:", ", ".join(stale))
        return 1
    print(", ".join(f"{name}: {len(questions)}" for name, questions in QUESTIONS.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

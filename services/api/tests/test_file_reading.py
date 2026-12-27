"""Files as shops really save them, from their bytes to the money a report finds in them.

The same sales are written in many ways. Each must lead to the same total, counted here in plain
Python, or to none at all: never to another number.
"""

import csv
import datetime as dt
import io

import pytest
from dataanalix_engine import analytics, values, verification
from openpyxl import Workbook

from app.analysis import service as analysis
from app.analysis.source import IndexSource
from app.cleaning import engine as cleaning
from app.preview import index
from app.reports import detect
from app.uploads import validation

GOODS = [("Un 50 kg", 310000), ("Yog' 1 l", 19500), ("Shakar", 13500), ("Kola 1,5 l", 13000)]
SALES = [
    (dt.date(2026, 10, 3) + dt.timedelta(days=2 * i), *GOODS[i % 4], 1 + i % 3) for i in range(40)
]
TOTAL = sum(price * count for _, _, price, count in SALES)
NAMES = ["Sana", "Mahsulot", "Narx", "Soni", "Summa"]


def day(date: dt.date) -> str:
    return date.strftime("%d.%m.%Y")


def table(date=day, money=str) -> list[list]:
    return [
        [date(on), name, money(price), count, money(price * count)]
        for on, name, price, count in SALES
    ]


def csv_file(rows, delimiter=";", encoding="utf-8-sig") -> tuple[str, bytes]:
    text = io.StringIO(newline="")
    csv.writer(text, delimiter=delimiter).writerows(
        ["" if cell is None else cell for cell in row] for row in rows
    )
    return "csv", text.getvalue().encode(encoding)


def book(**sheets) -> tuple[str, bytes]:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in sheets.items():
        worksheet = workbook.create_sheet(name)
        for row in rows:
            worksheet.append(list(row))
    content = io.BytesIO()
    workbook.save(content)
    return "xlsx", content.getvalue()


class Read:
    """A file taken the whole way: checked, read, and its sheet and columns chosen."""

    def __init__(self, folder, file: tuple[str, bytes], *, standard=False):
        kind, content = file
        source = folder / "source"
        source.write_bytes(content)
        validation.check(source, kind)
        self.path = folder / "index.sqlite"
        self.path.unlink(missing_ok=True)
        self.sheets = index.build(source, kind, self.path, standard=standard)["sheets"]
        self.number, self.clear = detect.best_sheet(self.sheets)
        self.info = self.sheets[self.number]
        self.found = detect.detect(self.info)

    @property
    def names(self) -> list[str]:
        return [column["name"] for column in self.info["columns"]]

    @property
    def amount(self) -> str | None:
        """The name of the column taken for the money."""
        return None if self.found["amount"] is None else self.names[self.found["amount"]]

    @property
    def total(self):
        if self.found["amount"] is None:
            return None
        result = analysis.execute(
            self.path, self.number, "summary", {"columns": [self.found["amount"]]}, [],
            analytics.Limits(),
        )  # fmt: skip
        return result["data"]["columns"][0]["sum"]

    def note(self, code: str) -> dict | None:
        return next((note for note in self.info.get("notes", []) if note["code"] == code), None)

    def column(self, name: str) -> list[str | None]:
        rows, _ = index.read_page(
            self.path, self.number, self.info, offset=0, limit=500, search="", sort=None,
            descending=False, max_cell=100,
        )  # fmt: skip
        return [row["values"][self.names.index(name)] for row in rows]


@pytest.fixture
def read(tmp_path):
    return lambda file, **options: Read(tmp_path, file, **options)


def spaced(value: int) -> str:
    return f"{value:,}".replace(",", " ")


# --- one table, written in many ways -----------------------------------------------------------


@pytest.mark.parametrize(
    "money",
    [
        str,
        spaced,
        lambda v: f"{v:,}".replace(",", "\u00a0") + ",00",
        lambda v: f"{v:,}",
        lambda v: f"{v:,}".replace(",", "."),
        lambda v: f"{v:,}".replace(",", ".") + ",00",
        lambda v: spaced(v) + " so'm",
        lambda v: f"{spaced(v)} сўм",
        lambda v: f"${v}",
    ],
    ids=["52000", "52 000", "52 000,00", "52,000", "52.000", "52.000,00", "so'm", "сўм", "$"],
)
def test_money_is_read_however_it_is_written(read, money):
    file = read(csv_file([NAMES, *table(money=money)]))
    assert file.total == TOTAL and file.amount == "Summa" and "amount" not in file.found["unsure"]


@pytest.mark.parametrize(
    "date",
    [
        lambda d: d.isoformat(),
        lambda d: d.strftime("%d/%m/%Y"),
        lambda d: f"{d.day}.{d.month}.{d.year}",
        lambda d: d.strftime("%d.%m.%y"),
        lambda d: day(d) + " 14:35",
        lambda d: f"{d.day} {({10: 'oktabr', 11: 'noyabr', 12: 'dekabr'})[d.month]} {d.year}",
        lambda d: f"{d.day} {({10: 'октября', 11: 'ноября', 12: 'декабря'})[d.month]} {d.year} г.",
        lambda d: f"{d}T08:40:05Z",
        lambda d: f"{d - dt.timedelta(days=1)}T21:40:05.123Z",
        lambda d: f"{d} 23:40:05 +0500",
        lambda d: f"{d}T00:00:00.000Z",
    ],
    ids=["iso", "24/12/2026", "4.12.2026", "24.12.26", "14:35", "oktabr", "октября", "Z",
         "Z of the day before", "+0500", "midnight Z"],
)  # fmt: skip
def test_dates_are_read_however_they_are_written(read, date):
    file = read(csv_file([NAMES, *table(date=date)]))
    assert file.total == TOTAL and file.found["date"] == 0
    # Each of them is the day that was meant.
    result = analysis.execute(
        file.path, 0, "summary", {"columns": [0]}, [], analytics.Limits()
    )["data"]["columns"][0]  # fmt: skip
    first, last = SALES[0][0], SALES[-1][0]
    assert result["min"][:10] == first.isoformat() and result["max"][:10] == last.isoformat()


@pytest.mark.parametrize(
    "make", [csv_file, lambda rows: book(Buyurtmalar=rows)], ids=["csv", "xlsx"]
)
def test_a_sale_at_night_belongs_to_its_day_in_tashkent(read, make):
    """As a web shop saves its orders: in the time of Greenwich, five hours behind."""
    rows = [
        ["2026-10-31T10:00:00Z", 1000],
        ["2026-10-31T18:59:59Z", 200],  # one second before midnight
        ["2026-10-31T19:00:00Z", 30],
        ["2026-10-31T23:15:00Z", 4],
    ]
    file = read(make([["created_at", "Summa"], *rows]))
    assert file.found["date"] == 0 and file.info["columns"][0]["type"] == "datetime"
    note = file.note("moment")
    assert note["sure"] and (note["written"], note["read"]) == (rows[0][0], "31.10.2026 15:00:00")

    source = IndexSource(file.path, 0, file.info)
    asked = {"column": 0, "period": "month", "measure": {"column": 1, "fn": "sum"}}
    found = analytics.run(source, "trend", asked)
    months = [(month["period"], month["result"]) for month in found["data"]["series"]]
    assert months == [("2026-10", 1200), ("2026-11", 34)]
    assert verification.verify(source, "trend", asked, [], found)["status"] == "verified"


@pytest.mark.parametrize(
    "names",
    [
        ["Сана", "Маҳсулот", "Нарх", "Миқдор", "Сумма"],
        ["Дата", "Номенклатура", "Цена", "Количество", "Сумма"],
        ["Date", "Product", "Unit price", "Qty", "Total"],
        ["Sana", "Tovar", "Sotuv narxi", "Dona", "Jami"],
        ["Sana", "Mahsulot nomi", "Narx, so'm", "Kol-vo", "Tushum"],
        ["Sana", "Tovar", "Narx", "Soni", "Yozuv"],  # the numbers show it, not the name
    ],
)
def test_columns_are_found_in_each_language(read, names):
    file = read(book(Sheet1=[names, *table(money=int)]))
    assert file.total == TOTAL and file.amount == names[4]
    assert file.found["date"] == 0 and file.found["product"] == 1 and file.found["quantity"] == 3


def test_an_ordinary_csv_of_excel_in_russian(read):
    names = ["Дата", "Номенклатура", "Цена", "Количество", "Сумма"]
    rows = [[*row[:1], "Мука", *row[2:]] for row in table(money=lambda v: spaced(v) + ",00")]
    file = read(csv_file([names, *rows], encoding="cp1251"))
    assert file.total == TOTAL and file.column("Номенклатура")[0] == "Мука"


def test_the_line_that_names_the_separator_is_not_the_header(read):
    kind, content = csv_file([NAMES, *table()])
    file = read((kind, b"sep=;\r\n" + content.removeprefix(b"\xef\xbb\xbf")))
    assert file.names == NAMES and file.total == TOTAL


# --- what is around the table ------------------------------------------------------------------


def test_titles_above_and_totals_below_are_not_sales(read):
    total = ["Jami", None, None, sum(count for *_, count in SALES), TOTAL]
    rows = [["Savdo hisoboti"], ["Davr: oktabr-dekabr"], [], NAMES, *table(money=int), total]
    file = read(book(Hisobot=rows))
    assert file.names == NAMES and file.info["rows"] == len(SALES) and file.total == TOTAL
    title, totals = file.note("title"), file.note("totals")
    assert (title["count"], title["written"], title["sure"]) == (2, "Savdo hisoboti", True)
    assert (totals["count"], totals["written"], totals["agrees"]) == (1, "Jami", True)
    assert totals["sure"]


def test_a_total_that_does_not_fit_its_rows_is_left_out_and_told(read):
    file = read(csv_file([NAMES, *table(), ["Итого", "", "", "", TOTAL + 5000]]))
    assert file.total == TOTAL
    assert file.note("totals")["agrees"] is False and not file.note("totals")["sure"]


def test_subtotals_and_payments_are_not_sales(read):
    rows, per_day = [NAMES], {}
    for sale in table(money=int):
        rows.append(sale)
        per_day[sale[0]] = sale[4]
        rows.append([f"Jami {sale[0]}", None, None, None, sale[4]])
    rows += [["Umumiy jami", None, None, None, TOTAL], ["To'landi", None, None, None, TOTAL - 9000],
             ["Qarz", None, None, None, 9000], [None, "Direktor: A. Aliyev"]]  # fmt: skip
    file = read(book(Kassa=rows))
    assert file.total == TOTAL and file.info["rows"] == len(SALES)
    assert file.note("totals")["count"] == len(SALES) + 4


def test_goods_called_total_are_sales(read):
    rows = table(money=int)
    for at in range(0, len(rows), 3):
        rows[at][1] = ["Colgate Total", "Total Quartz 5W-40", "Umumiy daftar"][at % 9 // 3]
    file = read(csv_file([NAMES, *rows]))
    assert file.total == TOTAL and file.info["rows"] == len(SALES) and not file.note("totals")


def test_a_header_repeated_on_each_page_is_not_a_sale(read):
    rows = table(money=int)
    file = read(book(Sheet1=[NAMES, *rows[:15], NAMES, *rows[15:]]))
    assert file.total == TOTAL and file.info["rows"] == len(SALES)


def test_a_table_may_begin_further_right(read):
    rows = [[None, None, *row] for row in [NAMES, *table(money=int)]]
    file = read(book(Sheet1=rows))
    assert file.total == TOTAL and file.amount == "Summa"


def test_many_rows_that_look_like_totals_are_not_all_kept_in_memory(read, monkeypatch):
    monkeypatch.setattr(index, "MAX_HELD", 3)
    monkeypatch.setattr(index, "BATCH", 5)
    rows = table(money=int)
    for row in rows:
        row[1] = "Colgate Total"
    file = read(csv_file([NAMES, *rows]))
    assert file.total == TOTAL and file.info["rows"] == len(SALES)


# --- books kept by hand ------------------------------------------------------------------------


def with_words(at: int, *others: str) -> list[list]:
    """The sales, with every twentieth or so cell of a column holding a word instead."""
    rows = table()
    for place, word in zip((7, 21), others, strict=False):
        rows[place][at] = word
    return rows


def counted(rows, *without: int) -> int:
    return sum(price * count for i, (*_, price, count) in enumerate(SALES) if i not in without)


def test_a_few_words_among_the_prices_leave_out_only_their_rows(read):
    rows = [row[:4] for row in with_words(2, "kelishilgan", "bepul")]
    file = read(csv_file([NAMES[:4], *rows]))
    assert file.amount == "Narx × Soni" and file.total == counted(rows, 7, 21)
    told = file.note("not_number")
    assert (told["written"], told["count"], told["sure"]) == ("kelishilgan", 2, False)
    assert file.column("Narx")[7] == "kelishilgan"  # the file is shown as it is


def test_a_few_words_in_the_sum_leave_out_only_their_rows(read):
    rows = with_words(4, "qarz")
    file = read(csv_file([NAMES, *rows]))
    assert file.amount == "Summa (123)" and file.total == counted(rows, 7)
    assert file.found["unsure"] == [] and not file.found["amount_is_price"]
    # Alone it could be anything's price, so the user is asked, as with numbers only.
    prices = [[row[1], row[2]] for row in with_words(2, "qarz")]
    file = read(csv_file([["Mahsulot", "Narx"], *prices]))
    assert file.amount == "Narx (123)" and file.found["amount_is_price"]


def test_as_many_words_as_numbers_are_no_money(read):
    rows = [[name, price if i % 3 else "qarz"] for i, (_, name, price, _) in enumerate(SALES)]
    file = read(csv_file([["Mahsulot", "Summa"], *rows]))
    assert file.amount is None and file.note("not_number") is None


def test_a_quantity_may_say_what_is_counted(read):
    rows = [[*row[:3], f"{row[3]} ta"] for row in table()]
    file = read(csv_file([NAMES[:4], *rows]))
    assert file.total == TOTAL and file.column("Soni")[:3] == ["1", "2", "3"]


@pytest.mark.parametrize("make", [csv_file, lambda rows: book(Kassa=rows)])
def test_a_date_written_once_a_day_is_the_date_of_every_sale_of_it(read, make):
    rows, wanted = [], []
    for i, row in enumerate(table()):
        on = day(dt.date(2026, 11, 1 + i // 4))
        rows.append([on if i % 4 == 0 else None, *row[1:]])
        wanted.append(on)
    file = read(make([NAMES, *rows]))
    assert file.total == TOTAL
    assert [values.date_key(cell) for cell in file.column("Sana")] == [
        values.date_key(on) for on in wanted
    ]
    assert (file.note("carried")["count"], file.note("carried")["sure"]) == (30, False)
    # Beside the day of the order, an empty day of payment means that nobody has paid.
    rows = [[on, *row] for on, row in zip(wanted, rows, strict=True)]
    file = read(make([["Sana", "To'langan sana", *NAMES[1:]], *rows]))
    assert file.note("carried") is None and file.column("To'langan sana")[1] in (None, "")


def test_one_name_written_in_several_ways_is_counted_once(read):
    ways = ["Non", "non ", "Non", "NON", "Choy", "choy", "Choy", "Sut"]
    rows = [[way, 1000 * (i + 1), "Aa" if i % 2 else "aA"] for i, way in enumerate(ways)]
    file = read(csv_file([["Mahsulot", "Summa", "Kod"], *rows]))
    source = IndexSource(file.path, 0, file.info)

    def ask(operation, parameters, filters=()):
        found = analytics.run(source, operation, parameters, list(filters))
        checked = verification.verify(source, operation, parameters, list(filters), found)
        assert checked["status"] == "verified"
        return found["data"]

    goods = ask("aggregate", {"group_by": [0], "measures": [{"fn": "sum", "column": 1}]})
    assert {g["key"][0]: g["values"][0] for g in goods["groups"]} == {
        "Non": 10000, "Choy": 18000, "Sut": 8000,
    }  # fmt: skip
    for asked in ("Non", "non ", "NON"):
        only = [{"column": 0, "op": "eq", "value": asked}]
        assert ask("summary", {"columns": [1]}, only)["columns"][0]["sum"] == 10000
    assert file.column("Mahsulot") == ways  # the file is shown as it is
    told = file.note("spelling")
    assert (told["count"], told["written"], told["read"]) == (3, "non", "Non")
    codes = ask("aggregate", {"group_by": [2], "measures": [{"fn": "count"}]})
    assert codes["group_count"] == 2  # a code is not a name


# --- which column, and which sheet -------------------------------------------------------------


def test_the_money_is_calculated_when_the_file_has_only_a_price_and_a_quantity(read):
    file = read(book(Sheet1=[NAMES[:4], *(row[:4] for row in table(money=int))]))
    assert file.total == TOTAL and file.amount == "Narx × Soni"
    assert file.info["made"] == 4 and file.info["made_of"] == [2, 3]
    assert file.note("multiplied")["names"] == ["Narx", "Soni"]
    assert file.found["unsure"] == ["amount"] and not file.found["amount_is_price"]


def test_a_price_beside_what_it_cost_is_the_one_that_is_multiplied(read):
    rows = [[on, name, int(price) // 2, price, count] for on, name, price, count, _ in table()]
    file = read(csv_file([["Sana", "Mahsulot", "Kelish narxi", "Sotuv narxi", "Soni"], *rows]))
    assert file.total == TOTAL and file.amount == "Sotuv narxi × Soni"


def test_a_sum_that_can_be_read_in_two_ways_gives_no_total(read):
    # Fifty-two, or fifty-two thousand: "5,678" beside "1.234" fits neither for all.
    cells = ["1.234", "5,678"] * 5
    file = read(csv_file([["Mahsulot", "Summa"], *(["Un", cell] for cell in cells)]))
    assert file.amount is None and file.total is None
    assert file.note("unclear")["written"] == "1.234"
    assert file.info["columns"][1]["type"] == "text"


def test_two_currencies_give_no_total(read):
    cells = ["$100", "52 000 so'm"] * 5
    file = read(csv_file([["Mahsulot", "Summa"], *(["Un", cell] for cell in cells)]))
    assert file.total is None


def test_numbers_that_the_workbook_stores_are_never_reinterpreted(read):
    weights = [1.25, 2.115, 0.345, 12.5]
    rows = [["Go'sht", weight, 90000, round(weight * 90000)] for weight in weights]
    file = read(book(Sheet1=[["Mahsulot", "Kg", "Narx", "Summa"], *rows]))
    assert file.column("Kg") == ["1.25", "2.115", "0.345", "12.5"]
    assert file.total == sum(row[3] for row in rows)


def by_month() -> dict[str, list]:
    months: dict[str, list] = {"Oktabr": [NAMES], "Noyabr": [NAMES], "Dekabr": [NAMES]}
    names = {10: "Oktabr", 11: "Noyabr", 12: "Dekabr"}
    for sale, row in zip(SALES, table(money=int), strict=True):
        months[names[sale[0].month]].append(row)
    return months


def test_a_sheet_for_each_month_is_one_report(read):
    file = read(book(**by_month()))
    assert file.total == TOTAL and file.clear and file.number == 3
    assert file.info["name"] == "Oktabr + Noyabr + Dekabr"
    assert file.names == [*NAMES, index.SHEET_COLUMN]
    assert file.note("joined")["names"] == ["Oktabr", "Noyabr", "Dekabr"]
    assert set(file.column(index.SHEET_COLUMN)) == {"Oktabr", "Noyabr", "Dekabr"}


def test_a_sheet_of_totals_and_a_copy_are_not_counted_again(read):
    months = by_month()
    everything = [NAMES, *table(money=int)]
    file = read(book(**months, Jami=everything, **{"Dekabr (2)": months["Dekabr"]}))
    assert file.total == TOTAL and file.info["sheets"] == [0, 1, 2]


def test_the_sheet_of_sales_is_taken_among_others(read):
    stock = [["Mahsulot", "Soni", "Summa"], ["Un", 5, 1550000], ["Choy", 9, 90000]]
    file = read(book(Kirim=stock, Sotuv=[NAMES, *table(money=int)], Qoldiq=stock[:2]))
    assert file.sheets[file.number]["name"] == "Sotuv" and file.clear and file.total == TOTAL
    # Two shops may be two reports: one is offered, and that it is a guess is told.
    two = read(book(Chilonzor=[NAMES, *table(money=int)], Sergeli=[["Nom", "Summa"], ["Un", 5]]))
    assert two.number == 0 and not two.clear


# --- days that stand side by side --------------------------------------------------------------

DAYS = [on for on, *_ in SALES]
PRICES = dict(GOODS)
SOLD = {(name, on): count for on, name, _, count in SALES}
PIECES = sum(SOLD.values())


def notebook(header=day, days=None, cell=lambda count, price: count) -> list[list]:
    """The same sales as many people keep them: a row for each good and a column for each day."""
    days = days or DAYS
    rows = [["Tovar", "Narx", *map(header, days)]]
    for name, price in GOODS:
        sold = [SOLD.get((name, on)) for on in days]
        rows.append([name, price, *(count and cell(count, price) for count in sold)])
    return rows


def in_money(count: int, price: int) -> int:
    return count * price


def of_each_day(cell) -> list[int]:
    return [cell(count, price) for _, _, price, count in SALES]


@pytest.mark.parametrize("header", [day, dt.date.isoformat, lambda on: on])
def test_days_side_by_side_are_read_one_under_another(read, header):
    file = read(book(Savdo=notebook(header)))
    assert file.total == TOTAL and file.clear
    assert file.names == ["Sana", "Tovar", "Narx", "Soni", "Narx × Soni"]
    assert file.info["name"] == "Savdo (kunma-kun)" and file.info["rows"] == len(SALES)
    assert [values.date_key(cell)[:10] for cell in file.column("Sana")] == [
        on.isoformat() for on in DAYS
    ]
    told = file.note("unfolded")
    assert (told["count"], told["written"], told["read"], told["sure"]) == (
        40, day(DAYS[0]), day(DAYS[-1]), True,
    )  # fmt: skip
    # Nobody wrote that they are pieces, and both guesses are told.
    assert not file.note("taken_as")["sure"] and file.found["unsure"] == ["amount"]
    # The sheet is still there as it is in the file, but not to choose from.
    assert len(file.sheets[0]["columns"]) == 42 and detect.shown(file.sheets) == [1]


@pytest.mark.parametrize("cell", [in_money, lambda count, price: count])
def test_a_total_below_the_days_is_not_a_sale(read, cell):
    rows = [*notebook(), ["Jami", None, *of_each_day(cell)]]
    file = read(book(Savdo=rows))
    assert file.total == TOTAL and file.note("totals")["agrees"]
    proven = cell is in_money  # a total of money says what the numbers above it are
    assert (file.note("taken_as") is None) == proven
    assert file.found["unsure"] == ([] if proven else ["amount"])


def test_the_same_goods_in_money_below_are_not_counted_again(read):
    _, *money = notebook(cell=in_money)
    rows = [*notebook(), ["Jami pulda"], *([name, None, *days] for name, _, *days in money)]
    file = read(book(Savdo=[*rows, ["Jami", None, *of_each_day(in_money)]]))
    assert file.total == TOTAL and file.names[-2:] == ["Soni", "Summa"]
    assert file.info["rows"] == len(SALES) and file.found["unsure"] == []
    assert file.note("repeated")["count"] == 4 and file.note("taken_as") is None


def test_the_sums_beside_the_days_are_not_counted_with_them(read):
    rows = notebook()
    for row in rows[1:]:
        sold = sum(filter(None, row[2:]))
        row += [sold, sold * row[1]]
    file = read(book(Savdo=[[*rows[0], "Jami soni", "Jami summa"], *rows[1:]]))
    assert file.total == TOTAL and file.names[-1] == "Narx × Soni"
    assert file.found["unsure"] == [] and file.note("taken_as") is None  # the last column says so


def test_days_already_in_money(read):
    file = read(book(Savdo=notebook(cell=in_money)))
    assert file.total == TOTAL and file.amount == "Summa" and file.note("taken_as") is None


def test_words_under_the_days_are_told_and_what_is_counted_may_be_written(read):
    """Four goods: one word in a day is a quarter of its column."""
    rows = notebook(cell=lambda count, _: f"{count} ta")
    sold_out = rows[1].index(None)
    rows[1][sold_out] = "yo'q"
    file = read(book(Savdo=rows))
    assert file.total == TOTAL and file.info["rows"] == len(SALES)
    assert (file.note("skipped")["count"], file.note("skipped")["written"]) == (1, "yo'q")
    assert file.note("number")["read"] == file.note("number")["written"].removesuffix(" ta")
    assert len([n for n in file.sheets[0]["notes"] if n["code"] == "number"]) == 1  # not 40


def test_a_notebook_saved_as_text(read):
    rows = [["Dekabr savdosi", *[None] * 5], *notebook(cell=lambda n, p: spaced(n * p))]
    file = read(csv_file(rows))
    assert file.total == TOTAL and file.note("title")["written"] == "Dekabr savdosi"
    assert file.info["name"] == "Kunma-kun"


def test_a_sheet_for_each_month_with_its_days_from_1_to_31(read):
    months = {}
    for name, first in (
        ("Oktabr 2026", dt.date(2026, 10, 1)),
        ("Noyabr 2026", dt.date(2026, 11, 1)),
        ("Dekabr 2026", dt.date(2026, 12, 1)),
    ):
        # November has a column for the 31st too, as such tables do, and nothing in it.
        days = [first + dt.timedelta(n) for n in range(31)]
        days = [on if on.month == first.month else None for on in days]
        months[name] = notebook(str, days)
        months[name][0][2:] = range(1, 32)
    file = read(book(**months))
    assert file.total == TOTAL and file.clear and file.info["sheets"] == [3, 4, 5]
    assert file.info["name"] == "Oktabr 2026 + Noyabr 2026 + Dekabr 2026"
    told = file.note("unfolded")
    assert (told["written"], told["read"], told["sure"]) == (day(DAYS[0]), day(DAYS[-1]), True)
    assert [values.date_key(cell)[:10] for cell in file.column("Sana")] == [
        on.isoformat() for on in DAYS
    ]


def test_without_prices_the_pieces_are_known_and_no_money(read):
    rows = [[name, *days] for name, _, *days in notebook()]
    file = read(book(Savdo=rows))
    assert file.total is None and file.names == ["Sana", "Tovar", "Soni"]
    assert sum(map(int, file.column("Soni"))) == PIECES


def test_a_price_beside_the_days_is_never_taken_for_the_money(read):
    """Prices of other days, and a table that cannot be unfolded: no number is better."""
    history = [["Tovar", "Narx", "01.10.2026", "01.11.2026", "01.12.2026"]]
    history += [
        [name, price, round(price * 0.9), round(price * 0.95), price] for name, price in GOODS
    ]
    file = read(book(Narxlar=history))
    assert file.total is None and file.names[-1] == "Ko'rsatkich"
    twice = [[*row, *row[2:]] for row in notebook()]
    assert read(book(Savdo=twice)).total is None


def test_the_numbers_of_the_columns_are_no_sale(read):
    rows = [[*row, "naqd"] for row in table(money=int)]
    printed = [[*NAMES, "To'lov"], [1, 2, 3, 4, 5, 6], *rows]
    assert read(book(Savdo=printed)).total == TOTAL


def test_a_total_under_prices_with_a_word_among_them(read):
    """ "Kelishilgan" is no number, and the sum under it is still a total and not a sale."""
    rows = table(money=int)
    rows[5][4] = "kelishilgan"
    known = TOTAL - SALES[5][2] * SALES[5][3]
    file = read(book(Savdo=[["Sana", "Mahsulot", "Summa"], *([a, b, e] for a, b, _, _, e in rows),
                            ["Jami", None, known]]))  # fmt: skip
    assert file.total == known and file.note("totals")["agrees"]


# --- what others see of it ---------------------------------------------------------------------


def test_what_was_written_can_still_be_searched(read):
    file = read(csv_file([NAMES, *table(money=lambda v: spaced(v) + " so'm")]))

    def matches(search):
        return index.read_page(
            file.path, 0, file.info, offset=0, limit=50, search=search, sort=None,
            descending=False, max_cell=100,
        )[1]  # fmt: skip

    assert matches("310 000 so'm") == matches("310000") > 0


def test_a_cleaned_copy_is_read_exactly_as_it_was_written(tmp_path, read):
    file = read(csv_file([NAMES[:4], *(row[:4] for row in table(money=spaced))]))
    folder = tmp_path / "work"
    folder.mkdir()
    output = folder / "cleaned.csv"
    steps = [{"op": "trim", "columns": [], "collapse_spaces": False}]
    cleaning.clean(file.path, 0, steps, folder, output)

    copy = read(("csv", output.read_bytes()), standard=True)
    assert copy.names == ["Sana", "Mahsulot", "Narx", "Soni", "Narx × Soni"]
    assert copy.column("Narx") == file.column("Narx") and copy.total == TOTAL
    # The calculated column was not saved; it was made again.
    assert output.read_text("utf-8-sig").splitlines()[0] == "Sana;Mahsulot;Narx;Soni"


def test_a_standard_file_is_never_reinterpreted(read):
    rows = [["Nom", "Summa"], ["Jami", "1.234"], ["Un", "2.345"]]
    file = read(csv_file(rows, delimiter=","), standard=True)
    assert file.info["rows"] == 2 and "notes" not in file.info
    assert file.column("Summa") == ["1.234", "2.345"]

"""Days, weeks or months that stand side by side: which columns they are, when they were, and what
the numbers under them are."""

import datetime as dt

import pytest

from dataanalix_engine import across, names
from dataanalix_engine.across import DAY, MONTH, QUARTER, WEEK, WEEKDAY, YEAR, Line

SENT = dt.date(2026, 12, 27)  # when the file came: what "1, 2, 3" can be the days of
A_MONTH = [str(day) for day in range(1, 32)]


def day(text: str) -> dt.date:
    return dt.date.fromisoformat(text)


def when(header, about=(), filled=None):
    """The first and the last day that a header names, and whether that is certain."""
    run = across.find(header)
    has_numbers = [filled is None or n < filled for n in range(len(run.columns))]
    days, sure = across.dates(run, about, has_numbers, SENT)
    return (days[0], days[-1], sure) if days else (None, None, sure)


# --- which columns -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "header, each, count",
    [
        (["№", "товар", "цена", *[f"2026-12-{d:02d}" for d in range(1, 14)]], DAY, 13),
        (["Tovar", "Narx", "01.12.2026", "02.12.2026", "03.12.2026", "Jami"], DAY, 3),
        (["Item", "03/01/2026", "03/02/2026", "03/03/2026", "03/04/2026"], DAY, 4),
        (["Tovar", *[f"{d}-dek" for d in range(1, 9)], "Jami"], DAY, 8),
        (["Tovar", *[f"{d:02d}.12" for d in range(1, 9)]], DAY, 8),
        (["Tovar", "Narx", *A_MONTH, "Jami"], DAY, 31),
        (["Tovar", "Yanvar", "Fevral", "Mart", "Aprel", "Jami"], MONTH, 4),
        (["Товар", "янв.26", "фев.26", "мар.26"], MONTH, 3),
        (["Tovar", "2026-10-01", "2026-11-01", "2026-12-01"], MONTH, 3),  # as Excel keeps them
        (["Tovar", "1-hafta", "2-hafta", "3-hafta", "4-hafta"], WEEK, 4),
        (["Item", "Q1", "Q2", "Q3", "Q4"], QUARTER, 4),
        (["Do'kon", "2024", "2025", "2026"], YEAR, 3),
        (["Tovar", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma"], WEEKDAY, 5),
        (["Товар", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], WEEKDAY, 7),
    ],
)
def test_the_names_of_days_weeks_and_months(header, each, count):
    run = across.find(header)
    assert run.each == each and len(run.columns) == count and not run.twice


@pytest.mark.parametrize(
    "header",
    [
        ["Sana", "Mahsulot", "Narx", "Soni", "Summa"],
        ["Model", "36", "38", "40", "42"],
        ["Model", "20", "22", "24", "26", "28", "30"],
        ["Suv", "0.5", "1", "1.5", "5"],
        ["Tovar", "1-do'kon", "2-do'kon", "3-do'kon"],
        ["", None, " "],
    ],
)
def test_other_names_are_no_days(header):
    assert across.find(header) is None


def test_days_that_are_there_twice_are_told():
    days = ["01.12.2026", "02.12.2026", "03.12.2026"]
    assert across.find(["Tovar", *days, *days]).twice


# --- the header --------------------------------------------------------------------------------


def test_the_header_is_the_row_of_the_days_with_numbers_under_it():
    title = ["Dekabr oyi savdosi", None, None, None, None]
    header = ["Tovar", "Narx", "1-dek", "2-dek", "3-dek"]
    rows = [title, header, ["Non", "4000", "2", None, "5"], ["Choy", "9000", "1", "3", None]]
    assert across.header_at(rows) == 1
    assert across.names_at(rows, 1) == (header, 1)


def test_a_header_of_two_rows():
    rows = [["Tovar", "Narx", "Dekabr", None, None], [None, None, "1-dek", "2-dek", "3-dek"]]
    rows += [["Non", "4000", "2", None, "5"]]
    assert across.header_at(rows) == 1
    assert across.names_at(rows, 1) == (["Tovar", "Narx", "1-dek", "2-dek", "3-dek"], 0)


def test_a_header_over_pieces_with_their_unit():
    header = ["Tovar", "1-dek", "2-dek", "3-dek"]
    assert across.header_at([header, ["Non", "2 ta", "3 ta", None]]) == 0


def test_a_table_with_a_row_for_each_sale_has_no_such_header():
    rows = [["Sana", "Mahsulot", "Summa"], ["01.12.2026", "Non", "8000"]]
    assert across.header_at(rows * 3) is None


def test_the_days_of_the_week_under_the_dates():
    assert across.is_weekdays([None, None, "Du", "Se", "Cho", "Pay", "Ju"])
    assert across.is_weekdays([None, "Ду", "Се", "Чо", "Па", "Жу", "Ша", "Як"])
    assert not across.is_weekdays(["Non", "4000", "2", None, "5"])


# --- when --------------------------------------------------------------------------------------


def test_whole_dates_are_certain():
    header = ["Tovar", "01.12.2026", "02.12.2026", "03.12.2026"]
    assert when(header) == (day("2026-12-01"), day("2026-12-03"), True)


def test_american_dates():
    header = ["Item", "03/01/2026", "03/02/2026", "03/03/2026", "03/04/2026"]
    assert when(header)[:2] == (day("2026-03-01"), day("2026-03-04"))


@pytest.mark.parametrize("about", [["Dekabr 2026"], ["Лист1", "Продажи 12.2026"]])
def test_the_month_is_in_the_name_or_the_title(about):
    header = ["Tovar", *A_MONTH]
    assert when(header, about) == (day("2026-12-01"), day("2026-12-31"), True)


def test_a_year_that_is_not_written_is_a_guess():
    december = ["Tovar", *A_MONTH], ["Dekabr"]
    assert when(*december, filled=26) == (day("2026-12-01"), day("2026-12-31"), False)
    # Sent on the 27th, it has sales on the 31st: that was a year ago.
    assert when(*december) == (day("2025-12-01"), day("2025-12-31"), False)
    header = ["Tovar", "30-dek", "31-dek", "1-yan", "2-yan"]  # over the new year, a year ago
    assert when(header) == (day("2025-12-30"), day("2026-01-02"), False)


def test_days_of_no_month_are_those_before_the_file_was_sent():
    assert when(["Tovar", *A_MONTH], filled=26) == (day("2026-12-01"), day("2026-12-31"), False)
    assert when(["Tovar", *A_MONTH[:30]], filled=30)[0] == day("2026-11-01")
    assert when(["Tovar", *A_MONTH], filled=31)[0] is None  # neither December nor November


def test_november_has_no_31st():
    run = across.find(["Tovar", *A_MONTH])
    days, _ = across.dates(run, ["Noyabr 2026"], [True] * 30 + [False], SENT)
    assert days[29:] == [day("2026-11-30"), None]
    assert across.dates(run, ["Noyabr 2026"], [True] * 31, SENT)[0] is None


def test_months_are_their_first_day():
    assert when(["Товар", "янв.26", "фев.26"])[:2] == (day("2026-01-01"), day("2026-02-01"))


def test_days_of_the_week_have_no_date():
    assert when(["Товар", "Пн", "Вт", "Ср", "Чт", "Пт"])[:2] == (None, None)


def test_the_day_in_the_name_of_a_file_is_when_it_was_saved():
    assert across.without_date("savdo 27.12.2026.xlsx").split() == ["savdo", ".xlsx"]
    assert "Noyabr 2026" in across.without_date("Noyabr 2026.xlsx")


# --- what the numbers are ----------------------------------------------------------------------

PRICES = {"non": 4000, "sut": 12000, "choy": 45000, "tuz": 3000}
PIECES = {"non": (5, 0, 8), "sut": (2, 3, 0), "choy": (0, 1, 1), "tuz": (1, 0, 2)}


def lines(rows, prices=PRICES, first=1):
    """Rows of pieces or of money. `prices`: what stands beside them."""
    return [
        Line(n, name, prices.get(name), tuple(numbers))
        for n, (name, numbers) in enumerate(rows.items(), first)
    ]


def in_money(rows=PIECES):
    return {name: [PRICES[name] * n for n in numbers] for name, numbers in rows.items()}


def a_day(rows):
    return [sum(numbers) for numbers in zip(*rows.values(), strict=True)]


def test_pieces_beside_a_price_are_likely_but_not_certain():
    assert across.understand(lines(PIECES)) == across.Meaning(names.QUANTITY, False)


def test_the_same_goods_in_money_below_prove_the_pieces():
    rows = lines(PIECES) + lines(in_money(), {}, first=6)
    found = across.understand(rows)
    assert (found.kind, found.sure) == (names.QUANTITY, True)
    assert found.money_of == {6: 1, 7: 2, 8: 3, 9: 4}


def test_a_row_that_repeats_another_by_chance_is_no_money():
    rows = lines({"non": (5, 0, 8), "sut": (2, 3, 0)}) + [Line(3, "non", 4000, (5, 0, 7))]
    assert across.understand(rows).money_of == {}


def test_a_total_in_money_proves_the_pieces():
    assert across.understand(lines(PIECES), totals=[a_day(in_money())]).sure
    assert not across.understand(lines(PIECES), totals=[a_day(PIECES)]).sure


def test_the_money_of_each_row_proves_the_pieces():
    rows = [
        Line(n, name, PRICES[name], numbers, (sum(numbers), PRICES[name] * sum(numbers)))
        for n, (name, numbers) in enumerate(PIECES.items())
    ]
    assert across.understand(rows, ["Jami soni", "Jami summa"]).sure


def test_multiples_of_the_price_are_money():
    assert across.understand(lines(in_money())) == across.Meaning(names.AMOUNT, True)


def test_the_price_on_other_days_is_neither():
    history = {name: [price, round(price * 0.95), price] for name, price in PRICES.items()}
    assert across.understand(lines(history)).kind is None


def test_pieces_beside_prices_in_dollars():
    prices = {"tea": 5, "coffee": 7, "sugar": 2.5, "rice": 3}
    pieces = {"tea": (1, 12, 3), "coffee": (3, 20, 1), "sugar": (20, 1, 12), "rice": (1, 12, 20)}
    assert across.understand(lines(pieces, prices)).kind == names.QUANTITY


def test_large_numbers_that_are_no_multiples_are_not_taken_for_pieces():
    """Money of goods sold by weight, or rounded: times the price it would be far too much."""
    by_weight = {"non": (13500, 9100, 21300), "sut": (30700, 25100, 40900)}
    assert across.understand(lines(by_weight)).kind is None


@pytest.mark.parametrize(
    "rows, about, kind",
    [
        (PIECES, (), names.QUANTITY),
        (in_money(), (), names.AMOUNT),
        (in_money(), ["Savdo summasi, dekabr"], names.AMOUNT),
        (in_money(), ["Sotilgan dona"], names.QUANTITY),
        ({"npl": (2.1, 3.4), "kredit": (123456.78, 234567.89)}, (), None),
    ],
)
def test_without_a_price_it_is_a_guess(rows, about, kind):
    found = across.understand(lines(rows, {}), about=about)
    assert (found.kind, found.sure) == (kind, False)


def test_a_total_may_be_of_the_pieces_or_of_their_money():
    rows = lines(PIECES)
    assert across.adds_up(rows, a_day(PIECES)) and across.adds_up(rows, a_day(in_money()))
    assert not across.adds_up(rows, [1, 2, 3])


# --- what the new columns are called -----------------------------------------------------------


@pytest.mark.parametrize(
    "beside, when, number, sheet",
    [
        (["№", "товар", "цена"], "Дата", "Количество", "по дням"),
        (["Tovar", "Narxi"], "Sana", "Soni", "kunma-kun"),
        (["Маҳсулот", "Нархи"], "Сана", "Сони", "кунма-кун"),
        (["Product", "Price"], "Date", "Quantity", "by day"),
        (["", ""], "Sana", "Soni", "kunma-kun"),
    ],
)
def test_the_new_columns_speak_the_language_of_the_table(beside, when, number, sheet):
    assert across.called(beside, DAY, True, names.QUANTITY) == across.Called(when, number, sheet)


def test_a_name_that_is_taken_is_not_given_again():
    assert across.called(["Ko'rsatkich"], MONTH, True, None).number == "Natija"
    assert across.called(["Tovar"], MONTH, True, None).number == "Ko'rsatkich"


def test_the_new_names_mean_to_the_rules_what_they_mean_to_people():
    for own in across._OWN.values():
        assert names.number_kind(own[names.QUANTITY]) == names.QUANTITY
        assert names.number_kind(own[names.AMOUNT]) == names.AMOUNT
        assert names.number_kind(own[None]) is None and names.number_kind(own["other"]) is None

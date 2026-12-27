"""Finding the header of a table, and telling the rows that only add others up from sales."""

from itertools import pairwise

import pytest

from dataanalix_engine import layout, names, values
from dataanalix_engine.layout import DOUBT, ROW, TOTAL
from dataanalix_engine.letters import words

HEADER = ["Sana", "Mahsulot", "Soni", "Narx", "Summa"]
KINDS = {2: names.QUANTITY, 3: names.PRICE, 4: names.AMOUNT}


def sale(day: int, name: str, count: int, price: int) -> list[str | None]:
    return [f"{day:02d}.12.2026", name, str(count), str(price), str(count * price)]


SALES = [sale(1, "Un", 2, 5000), sale(1, "Choy", 1, 12000), sale(2, "Un", 3, 5000),
         sale(2, "Non", 4, 3000)]  # 10 pieces for 49,000  # fmt: skip


def judged(rows, *held):
    """What the rows at the positions `held` are, given all the others."""

    def number(cell):
        return values.number_key(cell, True)

    plain = [at for at in range(len(rows)) if at not in held]
    edges = [-1, *held, len(rows)]
    pieces = []
    for after, before in pairwise(edges):
        some = [rows[at] for at in plain if after < at < before]
        sums = {c: sum(float(number(row[c] or "0")) for row in some) for c in KINDS}
        pieces.append(layout.Piece(len(some), sums))
    usual = {c for c in range(5) if sum(bool(rows[at][c]) for at in plain) >= 0.9 * len(plain)}

    def names_in(piece, column):
        inside = range(edges[piece] + 1, edges[piece + 1])
        return {" ".join(words(rows[at][column])) for at in inside if rows[at][column]}

    def seen(column, text):
        return any(rows[at][column] == text for at in plain)

    around = layout.Around(pieces, dict.fromkeys(KINDS, number), KINDS, usual, names_in, seen)
    return layout.judge_totals([rows[at] for at in held], around)


# --- the header --------------------------------------------------------------------------------


def test_the_header_is_the_first_row_of_an_ordinary_table():
    assert layout.header_at([HEADER, *SALES]) == 0
    assert layout.header_at([]) == 0
    assert layout.header_at([["Nom"], ["Un"], ["Choy"]]) == 0  # one column only


def test_a_title_above_the_table_is_not_the_header():
    title = [["Dekabr savdosi", None, None, None, None], ["Do'kon: Chilonzor"], HEADER, *SALES]
    assert layout.header_at(title) == 2


def test_rows_of_values_are_never_the_header():
    rows = [["Hisobot"], *SALES, HEADER, *SALES]
    assert layout.header_at(rows) == 5
    assert layout.header_at([["Hisobot"], *SALES]) == 0  # no row names the columns


def test_a_row_that_only_numbers_the_columns():
    assert layout.numbers_columns(["1", "2", "3", "4", None])
    assert not layout.numbers_columns(["1", "2", "3"])  # it may be a sale
    assert not layout.numbers_columns(["1", "Non", "3", "4", "5"])
    assert not layout.numbers_columns(["2", "3", "4", "5"])


def test_a_wide_header_over_short_rows_is_kept():
    assert layout.header_at([HEADER, ["01.12.2026", "Un"], ["02.12.2026", "Choy"]]) == 0


# --- labels ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cells, at",
    [
        (["Jami", None, "10", None, "49000"], 0),
        ([None, "ИТОГО:", "10"], 1),
        (["01.12.2026", "Colgate Total", "1"], 1),
        (["01.12.2026", "Un", "1"], None),
        (["Jamila", "Un"], None),
    ],
)
def test_the_label_of_a_total(cells, at):
    assert layout.label_of(cells) == at
    text = " ".join(filter(None, cells)).casefold()
    assert at is None or layout.may_be_total(text)  # the quick look misses none


def test_only_values():
    assert layout.only_values([None, "10", "49 000", "01.12.2026"])
    assert not layout.only_values(["Un", "10"])


# --- totals ------------------------------------------------------------------------------------


def test_a_total_below_the_table():
    assert judged([*SALES, ["Jami", None, "10", None, "49000"]], 4) == [(TOTAL, True)]
    assert judged([*SALES, ["Jami", None, None, None, "999"]], 4) == [(TOTAL, False)]
    assert judged([*SALES, ["Jami", None, None, None, None]], 4) == [(TOTAL, None)]


def test_a_total_above_the_table():
    assert judged([["Jami", None, "10", None, "49000"], *SALES], 0) == [(TOTAL, True)]


def test_a_total_of_each_day_and_one_of_all():
    day = ["Jami 01.12.2026", None, None, None, "22000"]
    next_day = ["Jami 02.12.2026", None, None, None, "27000"]
    rows = [*SALES[:2], day, *SALES[2:], next_day, ["Umumiy jami", None, None, None, "49000"]]
    assert judged(rows, 2, 5, 6) == [(TOTAL, True)] * 3


def test_a_total_of_each_product():
    rows = [sale(1, "Total Quartz", 1, 9000), sale(2, "Total Quartz", 2, 9000),
            [None, "Total Quartz jami", "3", None, "27000"], *SALES]  # fmt: skip
    assert judged(rows, 2)[0][0] == TOTAL


def test_goods_that_are_called_total_are_sales():
    rows = [*SALES, sale(3, "Colgate Total", 1, 15000), sale(3, "Total Quartz", 1, 90000)]
    assert judged(rows, 4, 5) == [(ROW, None)] * 2


def test_what_is_under_the_last_total_is_left_out_with_it():
    rows = [
        *SALES,
        ["Jami", None, None, None, "49000"],
        ["To'landi", None, None, None, "40000"],
        ["Qarz", None, None, None, "9000"],
        [None, "Direktor: A. Aliyev", None, None, None],
    ]
    assert [verdict for verdict, _ in judged(rows, 4, 5, 6, 7)] == [TOTAL] * 4


def test_a_sale_after_a_total_stays():
    rows = [*SALES, ["Jami", None, None, None, "49000"], sale(3, "Un", 1, 5000)]
    assert judged(rows, 4, 5) == [(TOTAL, True), (ROW, None)]


def test_a_total_that_nobody_labelled():
    assert judged([*SALES, [None, None, "10", None, "49000"]], 4) == [(TOTAL, True)]
    assert judged([*SALES, [None, None, None, None, "999"]], 4) == [(DOUBT, False)]


def test_a_rounded_total_agrees():
    rows = [*SALES[:3], sale(2, "Non", 1, 12000)]
    rows[3][4] = "12000,4"
    assert judged([*rows, ["Jami", None, None, None, "49000"]], 4) == [(TOTAL, True)]


def test_an_average_is_left_out_but_proves_nothing():
    assert judged([*SALES, ["O'rtacha", None, None, None, "12250"]], 4) == [(TOTAL, None)]


def test_a_short_table_of_nothing_but_goods_called_total():
    rows = [["Total Quartz", "90000"], ["Colgate Total", "15000"], [None, "Jami: 105000"]]
    assert layout.goods_among(rows) == [0, 1]


# --- a date written once for all the sales of a day ---------------------------------------------


def days(pattern: str) -> list[str | None]:
    """A letter is a day, the later the letter the later the day, and a dot an empty cell."""
    return [None if letter == "." else f"2026-12-{ord(letter) - 96:02d}" for letter in pattern]


@pytest.mark.parametrize("pattern", ["a..b..", "a...b.c....d..", "ab..c.d..e...", "f..d...b.."])
def test_a_date_on_the_first_row_of_its_day_is_the_date_of_the_day(pattern):
    assert layout.once_a_day(days(pattern))


@pytest.mark.parametrize(
    "pattern",
    [
        "",
        "abcdef",  # nothing is empty
        "ab.",  # too little to go by
        "a.....",  # one date, which may be of the first sale alone
        "abcdefgh......",  # sorted: the sales whose date is not known come last
        ".a..b..c..",  # the first has none, so the date may stand under its day
        "aab..bc..cdd..",  # repeated for each sale: an empty one is not known
        "a..f..b..g..c..",  # in no order: birthdays, not days of sale
        "abcd.efgh.ijkl",  # few are empty
    ],
)
def test_an_empty_cell_is_otherwise_a_date_that_is_not_known(pattern):
    assert not layout.once_a_day(days(pattern))

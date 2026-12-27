"""What names say, in three languages and Uzbek's alphabets."""

import pytest

from dataanalix_engine import names
from dataanalix_engine.letters import fold, has, same, words


@pytest.mark.parametrize("name", ["Do'kon", "Doʻkon", "DO`KON", "Дўкон", "Dökon", "dokon"])
def test_a_word_is_the_same_in_every_alphabet(name):
    assert fold(name) == "dokon"


def test_names_are_split_the_way_people_and_programs_join_words():
    for name in ("Sotuv narxi", "sotuv_narxi", "SotuvNarxi", " sotuv-narxi: "):
        assert words(name) == ["sotuv", "narxi"]
    assert words("№ чека") == ["no", "cheka"]


def test_one_name_may_be_written_in_several_ways():
    assert same("Yogʻ  1 l ") == same("YOG'\xa01 L") and same("Чай") == same("ЧАЙ")
    for one, other in (("O't", "Ot"), ("Non 1", "Non 2"), ("Un", "Un.")):
        assert same(one) != same(other)


def test_a_short_stem_must_match_whole():
    assert has(["narxi"], frozenset(["narx"])) and has(["tannarx"], frozenset(["narx"]))
    assert has(["qqs"], frozenset(["qqs"])) and not has(["ndsnik"], frozenset(["nds"]))


@pytest.mark.parametrize(
    "name, kind",
    [
        ("Jami summa", names.AMOUNT),
        ("Жами сумма", names.AMOUNT),
        ("Сумма продажи, сум", names.AMOUNT),
        ("Jami narx", names.AMOUNT),
        ("Savdo", names.AMOUNT),
        ("Выручка", names.AMOUNT),
        ("revenue", names.AMOUNT),
        ("QQS bilan summa", names.AMOUNT),
        ("Сумма со скидкой", names.AMOUNT),
        ("Narxi", names.PRICE),
        ("Narx, sum", names.PRICE),
        ("Sotuv narxi", names.PRICE),
        ("Цена", names.PRICE),
        ("Kelish narxi", names.COST),
        ("Kelish summasi", names.COST),
        ("Себестоимость", names.COST),
        ("Unit cost", names.COST),
        ("Kelishilgan narx", names.PRICE),  # agreed upon, not what the shop paid
        ("Chegirma", names.DISCOUNT),
        ("Сумма скидки", names.DISCOUNT),
        ("НДС", names.TAX),
        ("Foyda", names.OTHER_MONEY),
        ("Qarz summasi", names.OTHER_MONEY),
        ("Naqd", names.PAID),
        ("Jami to'lov", names.AMOUNT),
        ("Soni", names.QUANTITY),
        ("Jami soni", names.QUANTITY),
        ("Кол-во", names.QUANTITY),
        ("Number of items", names.QUANTITY),
        ("Vazn, kg", names.MEASURE),
        ("Foiz", names.SHARE),
        ("Ostatka", names.STOCK),
        ("Qoldiq summasi", names.STOCK),
        ("O'rtacha chek", names.FIGURE),
        ("Reja", names.FIGURE),
        ("Savdo raqami", names.CODE),
        ("Telefon", names.CODE),
        ("Telefon narxi", names.PRICE),
        ("Shtrix-kod", names.CODE),
        ("Qiymati", names.WORTH),
        ("Yosh", None),
    ],
)
def test_what_a_column_of_numbers_holds(name, kind):
    assert names.number_kind(name) == kind


def test_the_sum_of_a_row_comes_before_the_sum_of_its_receipt():
    ranks = [names.amount_rank(n) for n in ("Jami summa", "Summa", "Chek summasi")]
    assert ranks == [0, 1, 2]


@pytest.mark.parametrize(
    "name, kind",
    [
        ("Sotuv", "sales"),
        ("Продажи", "sales"),
        ("Kirim", "other"),
        ("Склад", "other"),
        ("Jami", "other"),
        ("Oktabr", None),
        ("Лист1", None),
    ],
)
def test_what_a_sheet_is_about(name, kind):
    assert names.sheet_kind(name) == kind


@pytest.mark.parametrize(
    "word, number",
    [("yanvar", 1), ("dekabrya", 12), ("sent", 9), ("dek", 12), ("may", 5), ("iyu", None),
     ("oy", None), ("ma", None)],
)  # fmt: skip
def test_months_may_be_cut_but_not_guessed(word, number):
    assert names.month(word) == number


@pytest.mark.parametrize(
    "sheets, expected",
    [
        (["Oktabr", "Noyabr", "Dekabr"], True),
        (["Октябрь", "Ноябрь"], True),
        (["Savdo 10.2026", "Savdo 11.2026"], True),
        (["2025", "2026"], True),
        (["1-chorak", "2-chorak"], True),
        (["Oktabr", "Noyabr", "2026"], False),  # the year holds the months again
        (["Sheet1", "Sheet2"], False),
        (["Chilonzor", "Sergeli"], False),
    ],
)
def test_sheets_that_are_periods(sheets, expected):
    assert names.are_periods(sheets) is expected


def test_a_sheet_of_totals_and_a_copy_hold_the_same_again():
    assert names.repeats("Jami", ["Oktabr"]) and names.repeats("Oktabr (2)", ["Oktabr"])
    assert not names.repeats("Noyabr", ["Oktabr"])
    assert not names.repeats("Oktabr (2)", ["Noyabr"])  # there is nothing it could be a copy of


@pytest.mark.parametrize(
    "text, label",
    [
        ("Jami", (True, "", False)),
        ("ИТОГО:", (True, "", False)),
        ("Jami savdo", (True, "savdo", False)),
        ("Un jami", (False, "un", False)),
        ("Total", (True, "", True)),
        ("Colgate Total", (False, "colgate", True)),
        ("Umumiy daftar 48v", (False, "daftar 48v", True)),
        ("O'rtacha", (True, "", True)),
        ("Jamila atir", None),
        ("Non", None),
    ],
)
def test_labels_of_total_rows(text, label):
    assert names.total_label(text) == label


def test_an_average_is_told_from_a_sum():
    assert names.is_average("O'rtacha chek") and not names.is_average("Jami")

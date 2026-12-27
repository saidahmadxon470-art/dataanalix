"""Several files made into one: nothing is counted twice, lost, or tied together in silence."""

import csv

import pytest

from app.combining import engine
from app.errors import CombineRejected
from app.preview import index

SALES = [
    ["Sana", "Mahsulot", "Soni", "Summa"],
    ["01.10.2026", "Non", "2", "8000"],
    ["01.10.2026", "Non", "2", "8000"],  # two people bought the same
    ["02.10.2026", "Choy", "1", "15000"],
    ["03.10.2026", "Suv", "3", "9000"],
]
NEXT = [
    ["Sana", "Mahsulot", "Soni", "Summa"],
    ["01.11.2026", "Non", "1", "4000"],
    ["02.11.2026", "Shakar", "2", "24000"],
]
COSTS = [
    ["Mahsulot", "Tannarx", "Yetkazuvchi"],
    ["non", "3000", "Ziyo"],
    [" Choy ", "11000", "Anor"],
    ["Suv", "2000", "Anor"],
    ["Sovun", "5000", ""],
]


@pytest.fixture
def part(tmp_path):
    made = []

    def write(rows, name="fayl", between=";", chosen=None):
        source = tmp_path / f"{len(made)}.csv"
        with source.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file, delimiter=between).writerows(rows)
        target = source.with_suffix(".sqlite")
        index.build(source, "csv", target)
        made.append(target)
        return engine.Part(target, 0, name, chosen or {})

    return write


@pytest.fixture
def combine(tmp_path):
    def run(*parts, **options):
        work, output = tmp_path / "work.sqlite", tmp_path / "out.csv"
        work.unlink(missing_ok=True)
        told = engine.combine(list(parts), work, options, output)
        with output.open(encoding="utf-8-sig", newline="") as file:
            return told, list(csv.reader(file))

    return run


def total(rows, column="Summa"):
    at = rows[0].index(column)
    return sum(float(row[at] or 0) for row in rows[1:])


def test_months_are_put_one_under_another(part, combine):
    told, rows = combine(part(SALES, "Oktabr"), part(NEXT, "Noyabr"), source_column="Fayl")

    assert (told["mode"], told["alike"], told["rows"]) == ("stack", True, 6)
    assert rows[0] == ["Sana", "Mahsulot", "Soni", "Summa", "Fayl"]
    assert rows[1] == ["2026-10-01", "Non", "2", "8000", "Oktabr"]
    assert rows[-1] == ["2026-11-02", "Shakar", "2", "24000", "Noyabr"]
    assert total(rows) == 40000 + 28000
    assert told["repeated"] == {"rows": 0, "likely": False, "dropped": 0}
    assert [(p["first"], p["last"]) for p in told["parts"]] == [
        ("2026-10-01", "2026-10-03"),
        ("2026-11-01", "2026-11-02"),
    ]


def test_columns_that_mean_the_same_are_one_and_it_is_said(part, combine):
    other = [["Mahsulot nomi", "Jami summa", "Sanasi", "Soni"], ["Tuz", "3000", "05.11.2026", "1"]]
    told, rows = combine(part(SALES), part(other))
    by = {c["name"]: (c["by"], c["names"]) for c in told["columns"]}
    assert by["Mahsulot"] == ("meaning", ["Mahsulot", "Mahsulot nomi"])
    assert by["Summa"] == ("meaning", ["Summa", "Jami summa"])
    assert by["Soni"][0] == "name"
    assert rows[-1] == ["2026-11-05", "Tuz", "1", "3000"]

    told, rows = combine(part(SALES), part(other), mode="stack", by_meaning=False)
    assert "Jami summa" in rows[0] and told["alike"] is False


def test_the_same_export_twice_is_counted_once(part, combine):
    """October, and October with November: what is in both is one sale."""
    both = SALES + NEXT[1:]
    told, rows = combine(part(SALES), part(both))
    assert told["repeated"] == {"rows": 4, "likely": True, "dropped": 4}
    assert total(rows) == 68000  # the two like sales of 1 October are both still there
    assert [row[1] for row in rows[1:]].count("Non") == 3

    told, rows = combine(part(SALES), part(both), once=False)
    assert total(rows) == 40000 + 68000 and told["repeated"]["dropped"] == 0


def test_a_few_like_sales_of_two_shops_are_not_taken_for_a_mistake(part, combine):
    many = [["01.10.2026", f"Mol {n}", "1", "1000"] for n in range(8)]
    told, rows = combine(part(SALES), part([SALES[0], SALES[1], *many]))
    assert told["repeated"] == {"rows": 1, "likely": False, "dropped": 0}
    assert len(rows) - 1 == 4 + 9


def test_each_way_of_writing_numbers_and_days_is_read(part, combine):
    english = [["Sana", "Mahsulot", "Soni", "Summa"], ["2026-11-01", "Un", "1.5", "7500.5"]]
    uzbek = [["Sana", "Mahsulot", "Soni", "Summa"], ["02.11.2026", "Un", "2,5", "1 250 000,50"]]
    told, rows = combine(part(english, between=","), part(uzbek))
    assert rows[1:] == [
        ["2026-11-01", "Un", "1.5", "7500.5"],
        ["2026-11-02", "Un", "2.5", "1250000.50"],
    ]
    assert [c["type"] for c in told["columns"]] == ["date", "text", "decimal", "decimal"]


def test_numbers_beside_words_are_told(part, combine):
    words = [["Sana", "Mahsulot", "Soni", "Summa"], ["01.11.2026", "Un", "bir", "7500"]]
    told, _ = combine(part(SALES), part(words))
    assert [c["name"] for c in told["columns"] if c["mixed"]] == ["Soni"]


def test_a_price_list_gives_every_sale_its_cost(part, combine, tmp_path):
    told, rows = combine(part(COSTS, "Narxlar"), part(SALES, "Savdo"))  # in whichever order

    assert (told["mode"], told["order"], told["keys"]) == ("lookup", [1, 0], [1, 0])
    assert rows[0] == ["Sana", "Mahsulot", "Soni", "Summa", "Tannarx", "Yetkazuvchi"]
    assert rows[1][1:] == ["Non", "2", "8000", "3000", "Ziyo"]
    assert rows[3][1:] == ["Choy", "1", "15000", "11000", "Anor"]
    assert told["found"]["rows"] == 4 and told["found"]["missing"] == 0
    assert len(rows) == len(SALES)


def test_what_is_not_in_the_list_stays_empty_and_is_named(part, combine):
    told, rows = combine(part([*SALES, ["04.10.2026", "Kofe", "1", "30000"]]), part(COSTS))
    assert rows[-1] == ["2026-10-04", "Kofe", "1", "30000", "", ""]
    assert told["found"]["missing_names"] == ["Kofe"] and told["found"]["missing"] == 1


def test_a_list_with_two_prices_for_one_name_adds_no_rows_and_no_guess(part, combine):
    twice = [*COSTS, ["Non", "3500", "Ziyo"]] + [[f"X{n}", "1", ""] for n in range(20)]
    told, rows = combine(part(SALES), part(twice))
    assert len(rows) == len(SALES) and total(rows) == 40000
    assert rows[1][4:] == ["", "Ziyo"]  # the supplier is the same in both
    assert told["found"]["unclear_names"] == ["Non"]


def test_quantities_do_not_tie_files_together(part, combine):
    other = [["Raqam", "Xodim"], *[[str(n), f"Xodim {n}"] for n in range(1, 9)]]
    told, _ = combine(part(SALES), part(other))
    assert (told["mode"], told["alike"]) == ("stack", False)
    with pytest.raises(CombineRejected) as refused:
        combine(part(SALES), part(other), mode="lookup")
    assert refused.value.code == "combine_nothing_common"


def test_a_column_that_is_in_both_keeps_two_names(part, combine):
    listed = [["Mahsulot", "Summa"], ["Non", "1"], ["Choy", "2"], ["Suv", "3"]]
    told, rows = combine(
        part(SALES), part(listed), mode="lookup", order=[0, 1], keys=(1, 0), add=[1]
    )
    assert rows[0] == ["Sana", "Mahsulot", "Soni", "Summa", "Summa 2"]
    assert rows[1][-1] == "1" and total(rows) == 40000


@pytest.mark.parametrize("options", [{"keys": (9, 0)}, {"keys": (1, 0), "add": [0]}])
def test_columns_that_are_not_there_are_refused(part, combine, options):
    with pytest.raises(CombineRejected):
        combine(part(SALES), part(COSTS), mode="lookup", order=[0, 1], **options)

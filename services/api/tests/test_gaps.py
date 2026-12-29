"""Empty cells: what the file itself can tell is put back, and nothing is invented."""

import pytest

from app.cleaning import engine, gaps
from app.errors import CleanRejected
from app.preview import index

KIND = {"Non": "Oziq-ovqat", "Sovun": "Kimyo", "Choy": "Ichimlik", "Suv": "Ichimlik"}
PRICE = {"Non": 4000, "Sovun": 7500, "Choy": 15000, "Suv": 3000}


def rows(count=40):
    names = list(KIND)
    return [
        [
            f"2026-10-{1 + i % 28:02d}",
            names[i % 4],
            KIND[names[i % 4]],
            ("Chilonzor", "Yunusobod", "Sergeli")[i % 3],
            str(1 + i % 5),
            str(PRICE[names[i % 4]] + 100 * (i % 7)),
            str((1 + i % 5) * (PRICE[names[i % 4]] + 100 * (i % 7))),
        ]
        for i in range(count)
    ]


HEAD = "Sana;Mahsulot;Toifa;Filial;Soni;Narxi;Summa"


@pytest.fixture
def clean(tmp_path):
    def run(table, *steps, head=HEAD, output=None):
        source, target = tmp_path / "a.csv", tmp_path / "a.sqlite"
        source.write_text("\n".join([head, *map(";".join, table)]) + "\n", encoding="utf-8")
        target.unlink(missing_ok=True)
        index.build(source, "csv", target)
        folder = tmp_path / "work"
        folder.mkdir(exist_ok=True)
        return engine.clean(target, 0, list(steps), folder, output)

    return run


def fill(column, method, *of, value=None):
    return {"op": "fill", "column": column, "method": method, "of": list(of), "value": value}


def test_the_sum_the_price_and_the_kind_are_known_from_the_other_cells(clean, tmp_path):
    table = rows()
    whole = [list(row) for row in table]
    table[3][6] = ""  # the sum: price by pieces
    table[8][5] = ""  # the price: sum by pieces
    table[13][4] = ""  # the pieces: sum by price
    table[17][2] = table[30][2] = " "  # the kind of a good that other rows tell
    found = clean(table)["gaps"]
    assert [(gap["column"], gap["missing"], gap["restored"]) for gap in found] == [
        (2, 2, 2), (4, 1, 1), (5, 1, 1), (6, 1, 1),
    ]  # fmt: skip
    steps = [gap["step"] for gap in found]
    assert [(step["method"], step["of"]) for step in steps] == [
        ("same", [1]), ("quotient", [6, 5]), ("quotient", [6, 4]), ("product", [4, 5]),
    ]  # fmt: skip
    output = tmp_path / "out.csv"
    summary = clean(table, *steps, output=output)
    assert summary["cells_changed"] == 5 and summary["rows_removed"] == 0
    saved = output.read_text(encoding="utf-8-sig").splitlines()[1:]
    assert saved == [";".join(row) for row in whole]


def test_what_nothing_proves_is_left_to_the_person(clean):
    table = rows()
    table[5][0] = table[6][3] = table[9][1] = ""  # a date, a branch and the name of a good
    table[11][5] = table[11][6] = ""  # neither the price nor the sum of one sale
    gaps = {gap["column"]: gap for gap in clean(table)["gaps"]}
    assert sorted(gaps) == [0, 1, 3, 5, 6]
    assert all(gap["step"] is None and gap["restored"] == 0 for gap in gaps.values())


RECEIPT_HEAD = "Sana;Chek;Filial;Mahsulot"


def receipts(count=12):
    return [
        [f"2026-10-{1 + r:02d}", str(1000 + r), ("Chilonzor", "Sergeli")[r % 2], good]
        for r in range(count)
        for good in ("Non", "Choy")
    ]


def test_the_day_and_the_branch_come_from_the_same_receipt(clean, tmp_path):
    table = receipts()
    whole = [list(row) for row in table]
    table[2][0] = table[7][2] = ""
    found = clean(table, head=RECEIPT_HEAD)["gaps"]
    assert [(gap["column"], gap["restored"], gap["step"]["of"]) for gap in found] == [
        (0, 1, [1]),
        (2, 1, [1]),
    ]
    output = tmp_path / "out.csv"
    clean(table, *[gap["step"] for gap in found], head=RECEIPT_HEAD, output=output)
    assert output.read_text(encoding="utf-8-sig").splitlines()[1:] == [";".join(r) for r in whole]


def test_a_receipt_with_nothing_filled_or_numbers_that_start_again_give_nothing(clean):
    table = receipts()
    table[2][2] = table[3][2] = ""  # no line of this receipt says the branch
    assert clean(table, head=RECEIPT_HEAD)["gaps"][0]["step"] is None
    table = receipts()
    for row in table:
        row[1] = str(int(row[1]) % 3)  # one number for receipts of many days
    table[2][0] = ""
    assert clean(table, head=RECEIPT_HEAD)["gaps"][0]["step"] is None


def test_a_column_that_nearly_always_says_the_same_proves_nothing(clean):
    table = [[*row[:3], "Chilonzor", *row[4:]] for row in rows(60)]
    table[7][3], table[9][3] = "Sergeli", ""
    assert [gap["step"] for gap in clean(table)["gaps"]] == [None]


def test_a_price_that_changes_is_not_taken_from_another_day(clean):
    head = "Sana;Mahsulot;Narxi"
    table = [[row[0], row[1], row[5]] for row in rows()]
    table[4][2] = ""
    assert [gap["step"] for gap in clean(table, head=head)["gaps"]] == [None]


def test_half_a_piece_among_whole_ones_is_not_written(clean):
    table = rows()
    table[13][4], table[13][6] = "", str(int(table[13][6]) + 1)
    [gap] = clean(table)["gaps"]
    assert (gap["missing"], gap["step"]) == (1, None)


def test_the_choices_of_the_person(clean):
    table = rows()
    table[4][5] = table[5][3] = table[6][3] = ""

    def after(*step):
        summary = clean(table, fill(*step))
        return [(cell["row"], cell["after"]) for cell in summary["changed_examples"]]

    assert [value for _, value in after(3, "previous")] == ["Yunusobod", "Yunusobod"]
    assert [value for _, value in after(3, "frequent")] == ["Chilonzor", "Chilonzor"]
    # Of the ten breads the prices are 4000 to 4600: the one in the middle.
    [(_, price)] = after(5, "typical", 1)
    assert 4000 <= int(price) <= 4600


@pytest.mark.parametrize(
    ("step", "code"),
    [
        (fill(6, "product", 4), "clean_bad_column"),
        (fill(6, "product", 4, 6), "clean_bad_column"),
        (fill(6, "product", 4, 99), "clean_bad_column"),
        (fill(6, "product", 1, 4), "clean_wrong_type"),
        (fill(1, "quotient", 6, 4), "clean_wrong_type"),
        (fill(2, "same"), "clean_bad_column"),
    ],
)
def test_a_step_that_makes_no_sense_is_refused(clean, step, code):
    with pytest.raises(CleanRejected) as refused:
        clean(rows(), step)
    assert refused.value.code == code


def test_decimal_commas_stay_decimal_commas(clean, tmp_path):
    head = "Mahsulot;Kg;Narxi;Summa"
    table = [
        [
            f"Mol {i}",
            f"{i},5",
            f"{i}200,5",
            f"{(i + 0.5) * (i * 1000 + 200.5):.2f}".replace(".", ","),
        ]
        for i in range(1, 10)
    ]
    wanted, table[2][3] = table[2][3], ""
    [gap] = clean(table, head=head)["gaps"]
    summary = clean(table, gap["step"], head=head)
    assert [cell["after"] for cell in summary["changed_examples"]] == [wanted.rstrip("0")]


@pytest.mark.parametrize(
    ("name", "kind", "expected"),
    [
        ("Sana", "date", "previous"),
        ("Filial", "text", "unknown"),
        ("Jami summa", "decimal", "drop"),
        ("Narxi", "decimal", "median"),
        ("Soni", "integer", "median"),
        ("Chegirma", "decimal", "zero"),
        ("Telefon raqami", "integer", None),
        ("Tayyor", "boolean", None),
    ],
)
def test_what_an_analyst_would_do_with_an_empty_cell(name, kind, expected):
    assert gaps.advised(name, kind) == expected

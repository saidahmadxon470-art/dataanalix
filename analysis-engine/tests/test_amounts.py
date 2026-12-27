"""Which column holds the money of a sale."""

import pytest

from dataanalix_engine import amounts


def columns(*names, kind="integer"):
    return [{"name": name, "type": kind} for name in names]


def rows(*lines):
    return [dict(enumerate(map(float, line))) for line in lines]


SOLD = [(5000, 2, 10000), (12000, 1, 12000), (3000, 4, 12000), (7000, 3, 21000)]


def test_the_product_of_price_and_quantity_is_the_money_whatever_its_name():
    assert amounts.proven(columns("Narx", "Soni", "Kirim qilindi"), rows(*SOLD)) == [2]
    assert (
        amounts.proven(columns("Narx", "Soni", "Qoldiq"), rows(*[(p, q, 7) for p, q, _ in SOLD]))
        == []
    )


def test_rows_of_one_piece_prove_nothing():
    assert amounts.proven(columns("Narx", "Soni", "Summa"), rows(*[(5000, 1, 5000)] * 9)) == []


def test_shops_round():
    weighed = [(13990, 1.25, 17500), (8000, 0.75, 6000), (13990, 2, 28000), (8000, 1.1, 8800)]
    assert amounts.proven(columns("Narx", "Kg", "Summa"), rows(*weighed)) == [2]


def test_a_discount_or_a_tax_leads_to_what_was_paid():
    named = columns("Narx", "Soni", "Summa", "Chegirma", "To'lov")
    lines = [
        (p, q, s, off, s - off) for (p, q, s), off in zip(SOLD, (0, 2000, 1000, 500), strict=True)
    ]
    assert amounts.proven(named, rows(*lines))[0] == 4
    named = columns("Narx", "Soni", "Summa", "Chegirma %", "Jami")
    lines = [
        (p, q, s, off, s * (100 - off) / 100)
        for (p, q, s), off in zip(SOLD, (0, 10, 5, 20), strict=True)
    ]
    assert amounts.proven(named, rows(*lines))[0] == 4
    named = columns("Narx", "Soni", "Summa", "QQS", "Umumiy")
    lines = [(p, q, s, s * 0.12, s * 1.12) for p, q, s in SOLD]
    assert amounts.proven(named, rows(*lines))[0] == 4


@pytest.mark.parametrize(
    "names, expected",
    [
        (["Narx", "Soni"], (0, 1)),
        (["Kelish narxi", "Sotuv narxi", "Soni"], (1, 2)),
        (["Narx", "Kg"], (0, 1)),
        (["Narx", "Kg", "Soni"], (0, 2)),
        (["Ulgurji narx", "Chakana narx", "Soni"], (1, 2)),
        (["Narx 1", "Narx 2", "Soni"], None),
        (["Narx", "Soni", "Miqdori"], None),
        (["Narx"], None),
    ],
)
def test_a_price_and_a_quantity_to_multiply(names, expected):
    assert amounts.price_and_quantity(columns(*names)) == expected


@pytest.mark.parametrize(
    "names, given, expected",
    [
        (["Narx", "Soni", "Summa"], {"money": [2]}, (2, True)),
        (["Narx", "Jami summa"], {}, (1, True)),
        (["Chek summasi", "Summa"], {}, (1, True)),
        (["Summa", "Tushum"], {}, (0, False)),  # two that may be it
        (["Narx", "Soni", "Narx × Soni"], {"made": 2}, (2, False)),
        (["Naqd", "Karta"], {}, (None, False)),  # each is a part of the money
        (["Naqd"], {}, (0, False)),
        (["Qiymati"], {}, (0, False)),
        (["Narx"], {}, (0, False)),
        (["Narx", "Soni"], {}, (None, False)),  # prices beside a quantity do not add up to it
        (["Cost"], {}, (0, False)),
        (["Cost", "Price"], {}, (1, False)),  # what the shop itself paid
        (["Cost", "Price", "Qty"], {}, (None, False)),
        (["Cost", "Unit price", "Unit price × Qty"], {"made": 2}, (2, False)),
        (["Kelish narxi", "Foyda", "Qoldiq"], {}, (None, False)),
        (["Shtrix-kod", "Telefon"], {}, (None, False)),
    ],
)
def test_the_column_to_take(names, given, expected):
    choice = amounts.choose(columns(*names), **given)
    assert (choice.at, choice.sure) == expected


def test_nothing_weaker_takes_the_place_of_a_column_that_could_not_be_read():
    named = columns("Summa", "Narx")
    named[0]["type"] = "text"
    assert amounts.choose(named).at == 1
    assert amounts.choose(named, unread=[0]).at is None


def test_the_calculated_money_is_exact():
    assert amounts.product("0.1", "3", False) == "0.3"
    assert amounts.product("13990", "1,25", True) == "17487,5"
    assert amounts.product("5000", "2", False) == "10000"
    assert amounts.product("5000", None, False) is None
    assert amounts.product("bepul", "2", False) is None

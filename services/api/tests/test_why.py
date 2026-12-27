"""Why a time sold more or less than the one before it: the parts add up, no cause is claimed."""

import datetime as dt

import pytest
from test_dashboard_units import DAY, MONDAY, desk, table  # noqa: F401  (fixture)

from app.dashboard import calendar, why

HEADER = ["Sana", "Mahsulot", "Soni", "Narx", "Summa", "Filial", "Chek"]


def two_weeks(first=MONDAY) -> bytes:
    """In the second week bread is dearer and sells less, tea is gone, juice is new, and one
    branch is shut from Thursday."""
    rows = []
    for n in range(14):
        day, late = first + n * DAY, n >= 7
        for branch in ("Chilonzor", "Sergeli"):
            if late and branch == "Sergeli" and n >= 10:
                continue
            goods = [("Non", 6 if late else 10, 5000 if late else 4000)]
            goods.append(("Sharbat", 1, 12000) if late else ("Choy", 2, 15000))
            for good, count, price in goods:
                receipt = f"{day:%d%m}-{branch[0]}"
                rows.append([day.isoformat(), good, count, price, count * price, branch, receipt])
    return table(*rows, header=HEADER)


@pytest.fixture
def told(desk):  # noqa: F811
    made = desk(two_weeks(), days=7, why=True)
    assert made["complete"] and made["comparable"]
    return made["why"]


def test_the_parts_add_up_to_the_change(told):
    change = told["value"] - told["before"]
    assert (told["value"], told["before"]) == (10 * 42000, 14 * 70000)
    for parts in (told["parts"], told["kinds"]):
        assert sum(part["effect"] for part in parts) == pytest.approx(change)
    count, average = told["parts"]
    assert (count["code"], count["value"], count["before"]) == ("receipts", 10, 14)
    assert (average["value"], average["before"]) == (42000, 70000)


def test_prices_pieces_and_goods_that_came_and_went_are_told_apart(told):
    kinds = {part["code"]: part for part in told["kinds"]}
    assert kinds["price"]["effect"] == pytest.approx(1000 * (140 + 60) / 2)
    assert kinds["pieces"]["effect"] == pytest.approx((60 - 140) * 4500)
    assert (kinds["new"]["effect"], kinds["new"]["value"]) == (120000, 1)
    assert (kinds["gone"]["effect"], kinds["gone"]["value"]) == (-420000, 1)
    first = told["goods"][0]
    assert (first["label"], first["effect"], first["is_gone"]) == ("Choy", -420000, True)
    assert told["goods"][-1]["label"] == "Sharbat" and told["goods"][-1]["is_new"]


def test_the_branch_that_explains_the_most_comes_first(told):
    place = told["places"][0]
    assert place["role"] == "location" and place["rows"][0]["label"] == "Sergeli"
    assert place["rows"][0]["effect"] == 3 * 42000 - 7 * 70000


def test_without_a_time_before_there_is_nothing_to_explain(desk):  # noqa: F811
    made = desk(two_weeks(), first="2026-10-05", last="2026-10-11", why=True)
    assert made["comparable"] is False and made["why"] is None
    assert desk(two_weeks(), days=7)["why"] is None  # and it is made only when asked for


def test_more_days_than_the_file_has_twice_are_explained_by_its_last_weeks(desk):  # noqa: F811
    made = desk(two_weeks(), days=10, why=True)
    assert made["comparable"] and made["before"] is None
    assert (made["why"]["value"], made["why"]["before"]) == (10 * 42000, 14 * 70000)
    assert all(card["before"] is None for card in made["cards"])


def test_a_filter_is_kept(desk):  # noqa: F811
    made = desk(two_weeks(), days=7, why=True, filters=[{"column": 5, "value": "Chilonzor"}])
    assert (made["why"]["value"], made["why"]["before"]) == (7 * 42000, 7 * 70000)


def test_pieces_without_prices_are_explained_too(desk):  # noqa: F811
    rows = [
        [(MONDAY + n * DAY).isoformat(), good, count + (5 if n >= 7 and good == "Un" else 0)]
        for n in range(14)
        for good, count in (("Un", 4), ("Tuz", 2))
    ]
    found = desk(table(*rows, header=["Sana", "Mahsulot", "Soni"]), days=7, why=True)["why"]
    assert (found["value"], found["before"], found["kinds"]) == (77, 42, [])
    assert [row["label"] for row in found["goods"]] == ["Un"]


def test_what_no_file_tells_is_said_beside_the_days():
    day = dt.date
    daily = {day(2026, 12, 1) + n * DAY: (100.0 if n < 14 else 40.0, 1) for n in range(28)}
    daily[day(2026, 12, 20)] = (0.0, 0)
    late, early = (day(2026, 12, 15), day(2026, 12, 28)), (day(2026, 12, 1), day(2026, 12, 14))
    notes = [{"first": "2026-12-15", "last": "2026-12-19", "text": "Ta'mirlash"},
             {"first": "2025-01-01", "last": "2025-01-02", "text": "Eski"}]  # fmt: skip
    found = {e["text"] or e["code"]: e for e in why.beside(notes, late, early, daily, False)}

    assert set(found) == {"constitution", "new_year", "Ta'mirlash"}
    note = found["Ta'mirlash"]
    assert (note["days"], note["days_before"], note["inside"]) == (5, 0, 40)
    assert note["outside"] == pytest.approx((14 * 100 + 8 * 40) / 23)
    assert found["constitution"]["inside"] is None  # one day is no usual day
    assert why.closed(daily, late, early) == [1, 0]


def test_the_calendar_follows_the_moon_and_says_when_it_is_not_sure():
    found = calendar.known(dt.date(2026, 2, 1), dt.date(2026, 5, 31))
    first = {event["code"]: (str(event["first"]), event["about"]) for event in found}
    assert first["ramadan"] == ("2026-02-19", False)
    assert first["eid"] == ("2026-03-20", False)
    assert first["sacrifice"] == ("2026-05-27", False)
    later = calendar.known(dt.date(2027, 2, 10), dt.date(2027, 2, 11))
    assert [(event["code"], event["about"]) for event in later] == [("ramadan", True)]
    # Shopping for the New Year begins in the old one.
    assert [e["code"] for e in calendar.known(dt.date(2026, 12, 26), dt.date(2026, 12, 27))] == [
        "new_year"
    ]

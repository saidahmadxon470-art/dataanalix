"""How money and dates written in different ways are read, and when nothing is concluded."""

import pytest

from dataanalix_engine import names
from dataanalix_engine.reading import Judge, Stored, is_value


def judge(cells, kind=names.AMOUNT, comma=True) -> Judge:
    found = Judge(comma, kind)
    found.add(cells)
    return found


def read(cells, kind=names.AMOUNT, comma=True):
    """The cells in the standard form, and whether that is certain. The cells themselves when
    they need no change."""
    reading = judge(cells, kind, comma).reading()
    if reading is None:
        return cells, True
    return [reading.standard(cell) for cell in cells], reading.sure


# --- numbers -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, standard",
    [
        ("52000", "52000"),
        ("52 000", "52000"),
        ("52\u00a0000", "52000"),
        ("52'000", "52000"),
        ("1 252 000,00", "1252000"),
        ("1.252.000", "1252000"),
        ("1,252,000.50", "1252000,50"),
        ("52 000 so'm", "52000"),
        ("52 000 сўм", "52000"),
        ("52000 UZS", "52000"),
        ("-5 000", "-5000"),
        ("(5 000)", "-5000"),
        ("12500,50", "12500,50"),
    ],
)
def test_ways_to_write_money(written, standard):
    assert read([written])[0] == [standard]


def test_thousands_with_a_dot_are_not_decimals():
    assert read(["52.000", "128.500", "7.000"]) == (["52000", "128500", "7000"], True)


def test_thousands_with_a_comma_are_not_decimals():
    assert read(["52,000", "128,500", "7,000"], comma=False) == (["52000", "128500", "7000"], True)


def test_weights_keep_their_three_decimals():
    cells = ["1.250", "0.345", "2.115"]
    assert read(cells, names.MEASURE, comma=False) == (cells, True)
    assert read(["1.250", "2.300"], names.MEASURE, comma=False) == (["1.250", "2.300"], True)


def test_the_other_cells_of_the_column_decide():
    # A fraction elsewhere shows which mark begins it, so the other one separates thousands.
    assert read(["1.234", "12,50"]) == (["1234", "12,50"], True)
    assert read(["1,234,567", "1.234"], comma=False)[0] == ["1234567", "1.234"]


def test_a_price_such_as_1_459_may_be_either():
    cells, sure = read(["1.459", "1.501", "1.467"], names.PRICE, comma=False)
    assert cells == ["1.459", "1.501", "1.467"] and not sure


def test_plain_hundreds_beside_them_show_that_they_are_thousands():
    # 202 and 525 have no mark because they have no thousands. Of a litre they would be a fortune.
    prices = ["2,617", "202", "5,451", "525", "8,287"]
    cells, sure = read(prices, names.PRICE, comma=False)
    assert cells == ["2617", "202", "5451", "525", "8287"] and not sure
    few = ["1.459", "1.501", "1.467", "3", "12"]  # but three and twelve may stand for 3.000
    assert read(few, names.PRICE, comma=False)[0] == few
    # Were there thousands without a mark, the hundreds would show nothing.
    mixed = ["2.617", "202", "52000", "8.287"]
    assert read(mixed, names.PRICE, comma=False)[0] == mixed
    weights = ["1.250", "202", "0.345"]
    assert read(weights, names.MEASURE, comma=False)[0] == weights


def test_thousands_beside_long_plain_numbers_are_doubtful():
    cells, sure = read(["52000", "13.500", "20.000"])
    assert cells == ["52000", "13500", "20000"] and not sure


def test_two_meanings_that_exclude_each_other_are_left_as_text():
    found = judge(["1.234", "5,678"]).reading()
    assert found.kind == "unclear" and found.standard("1.234") == "1.234" and not found.sure


def test_two_currencies_are_never_added_up():
    assert judge(["100 $", "52 000 so'm"]).reading() is None
    assert judge(["100 $", "200"]).reading() is None  # dollars, or not
    assert judge(["100 so'm", "200"]).reading() is not None


def test_a_dash_is_a_cell_without_a_value():
    assert read(["5 000", "-", "7 000"])[0] == ["5000", "", "7000"]


def test_a_few_words_do_not_make_a_column_text_but_are_told():
    found = judge(["5 000"] * 19 + ["bepul"])
    assert found.reading().standard("bepul") == "bepul"
    assert found.is_number and found.words == ("bepul", 1)
    few = judge(["5 000", "bepul"])
    assert few.reading() is None and not few.is_number


@pytest.mark.parametrize(
    "cells, standard",
    [
        (["2 ta", "3", "10ta"], ["2", "3", "10"]),
        (["1,5 kg", "2 кг", "0,250 kg"], ["1,5", "2", "0,250"]),
        (["3 шт.", "1 200 шт", "4 ШТ"], ["3", "1200", "4"]),
    ],
)
def test_a_quantity_may_be_written_with_what_it_is_counted_in(cells, standard):
    assert read(cells, names.QUANTITY) == (standard, True)


def test_grams_beside_kilograms_are_not_read_as_kilograms():
    found = judge(["2 kg"] * 19 + ["500 g"], names.MEASURE)
    assert found.reading().standard("500 g") == "500 g" and found.words == ("500 g", 1)


def test_a_unit_is_read_only_in_a_quantity():
    assert judge(["2 ta", "3 ta"], names.CODE).reading() is None
    assert judge(["2 xona", "3 xona"], names.QUANTITY).reading() is None  # rooms: a name


def test_a_unit_is_read_where_pieces_may_stand_under_a_day():
    day = Judge(True, None, counted=True)
    day.add(["2 ta", "3", "1.500"])
    assert [day.reading().standard(cell) for cell in ("2 ta", "3")] == ["2", "3"]


def test_numbers_a_workbook_stores_are_taken_as_they_are():
    stored = [Stored("1.234"), Stored("52000")]
    assert judge(stored, comma=False).reading() is None


def test_codes_are_not_numbers_to_be_rewritten():
    assert judge(["12.345", "67.890"], names.CODE).reading() is None


def test_plain_numbers_need_no_reading():
    for cells in (["1", "250", "52000"], ["1.5", "2.25"]):
        assert judge(cells, comma=False).reading() is None


def test_a_total_may_show_how_the_others_are_written():
    column = judge(["500", "700"])
    assert column.reading() is None
    assert column.having_seen(["1 200", "Jami", None]).reading().standard("1 200") == "1200"
    assert column.reading() is None  # the first one has learned nothing


# --- dates -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written, standard",
    [
        ("24/12/2026", "24.12.2026"),
        ("24-12-2026", "24.12.2026"),
        ("24.12.26", "24.12.2026"),
        ("5.1.2026", "05.01.2026"),
        ("2026/12/24", "24.12.2026"),
        ("24 dekabr 2026", "24.12.2026"),
        ("24-dekabr, 2026-yil", "24.12.2026"),
        ("2026-yil 24-dekabr", "24.12.2026"),
        ("24 декабря 2026 г.", "24.12.2026"),
        ("24-дек-2026", "24.12.2026"),
        ("Dec 24, 2026", "24.12.2026"),
        ("24.12.26 14:35", "24.12.2026 14:35"),
        ("24/12/2026 2:35 PM", "24.12.2026 14:35"),
    ],
)
def test_ways_to_write_a_date(written, standard):
    assert read([written], None) == ([standard], True)


def test_one_long_date_shows_the_order_of_all():
    assert read(["03/04/2026", "25/04/2026"], None) == (["03.04.2026", "25.04.2026"], True)
    assert read(["03/04/2026", "04/25/2026"], None) == (["04.03.2026", "25.04.2026"], True)


def test_a_date_that_may_be_either_is_read_day_first_and_doubted():
    assert read(["03/04/2026", "05/06/2026"], None) == (["03.04.2026", "05.06.2026"], False)


def test_the_first_year_is_not_taken_for_2001():
    """Some programs write it where there is no date."""
    assert read(["0001-01-01T00:00:00Z", "2026/10/31"], None)[0] == ["01.01.0001", "31.10.2026"]


def test_dates_that_do_not_exist_stay_as_written():
    cells = ["01/02/2026"] * 19 + ["31/02/2026"]
    assert read(cells, None)[0][-1] == "31/02/2026"


@pytest.mark.parametrize(
    "written, standard",
    [
        ("2026-10-31T18:40:05Z", "31.10.2026 23:40:05"),
        ("2026-10-31T18:40:05.123Z", "31.10.2026 23:40:05"),
        ("2026-10-31T18:40:05.123456+00:00", "31.10.2026 23:40:05"),
        ("2026-10-31 18:40:05+00", "31.10.2026 23:40:05"),
        ("2026-10-31 18:40 UTC", "31.10.2026 23:40"),
        ("2026-10-31T18:40:05+05:00", "31.10.2026 18:40:05"),
        ("2026-10-31 18:40:05 +0500", "31.10.2026 18:40:05"),
        ("2026-10-31T21:40:05+03:00", "31.10.2026 23:40:05"),
        ("2026-10-31T13:40:05-05:00", "31.10.2026 23:40:05"),
        ("31.10.2026 18:40:05 +0300", "31.10.2026 20:40:05"),
        ("Oct 31, 2026, 6:40 PM UTC", "31.10.2026 23:40"),
        ("2026-10-31T20:00:00Z", "01.11.2026 01:00:00"),  # already November, in Tashkent
        ("2026-12-31T19:00:00Z", "01.01.2027"),
        ("2028-02-28T22:30:00Z", "29.02.2028 03:30:00"),
    ],
)
def test_a_time_with_its_zone_is_told_in_tashkent_time(written, standard):
    found = judge([written], None).reading()
    assert (found.kind, found.sure) == ("moment", True)
    assert found.standard(written) == standard


@pytest.mark.parametrize("zone", ["Z", ".000Z", "+00:00", "+03:00", "+09:00", "-05:00"])
def test_a_day_that_was_written_as_a_midnight_stays_that_day(zone):
    found = judge([f"2026-10-{day}T00:00:00{zone}" for day in (30, 31)], None).reading()
    assert (found.kind, found.sure) == ("date", True)
    assert found.standard(f"2026-10-31T00:00:00{zone}") == "31.10.2026"


@pytest.mark.parametrize(
    "written",
    [
        "2026-10-31 09:00-12:00",  # from nine to twelve
        "2026-10-31 00:00-12:00",
        "2026-10-31 10:00-18:00",
        "2026-10-31T18:40:05+15:00",  # no clock is so far ahead
        "2026-10-31T18:40:05-13:00",
        "2026-10-31T18:40:05+05:75",
        "2026-10-31Z",
        "2026-10-31+05:00",
        "2026-02-30T18:40:05Z",
        "9999-12-31T23:59:59Z",  # nobody can say when that is in Tashkent
        "0001-01-01T01:00:00+14:00",
        "2026-10-31T18:40:05 MSK",
    ],
)
def test_what_only_looks_like_a_time_with_a_zone_is_left_alone(written):
    assert not is_value(written)
    assert judge([written], None).reading() is None


def test_times_with_and_without_a_zone_in_one_column():
    cells = ["2026-10-31 10:00", "2026-10-31T18:40:05Z", "2026-11-01 08:00:00"]
    found = judge(cells, None).reading()
    assert (found.kind, found.written) == ("moment", cells[1])
    # Without a zone it is the shop's own clock.
    assert [found.standard(cell) for cell in cells] == [cells[0], "31.10.2026 23:40:05", cells[2]]


def test_a_doubt_about_the_order_is_told_before_the_zone():
    assert read(["03/04/2026 18:40 UTC"], None) == (["03.04.2026 23:40"], False)
    assert judge(["03/04/2026 18:40 UTC"], None).reading().kind == "date"
    found = judge(["03/04/2026 18:40 UTC", "03/25/2026 20:00 UTC"], None).reading()
    assert (found.kind, found.standard("03/25/2026 20:00 UTC")) == ("moment", "26.03.2026 01:00")


def test_ordinary_dates_need_no_reading():
    for cells in (["2026-12-24", "2026-12-25"], ["24.12.2026", "25.12.2026"]):
        assert judge(cells, None).reading() is None


@pytest.mark.parametrize(
    "text, expected",
    [("52 000 so'm", True), ("24 dekabr 2026", True), ("12,5", True), ("Un 1 kg", False),
     ("Oktabr", False), ("Savdo 2026", False)],
)  # fmt: skip
def test_what_is_a_value_and_what_are_words(text, expected):
    assert is_value(text) is expected

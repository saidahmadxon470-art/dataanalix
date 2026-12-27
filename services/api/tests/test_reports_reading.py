"""What a report says beyond its numbers: which columns it took, how its file was read, what that
does to the "verified" mark, and whether sales really changed."""

import pytest
from dataanalix_engine.analytics.timeseries import next_period

from app.reports import change, detect, findings, reading
from app.reports.text import Words


def sheet(*columns, name="", rows=9, notes=(), **more) -> dict:
    return {
        "name": name, "rows": rows, "comma": False, "notes": list(notes),
        "columns": [{"name": title, "type": kind} for title, kind in columns],
    } | more  # fmt: skip


SHOP = (("Sana", "date"), ("Mahsulot", "text"), ("Summa", "integer"), ("Soni", "integer"))
CHOSEN = {"date": 0, "amount": 2, "product": 1, "category": None, "location": None, "quantity": 3}


# --- columns -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "names, expected, unsure",
    [
        (["Yaroqlilik muddati", "Yetkazish sanasi", "Sana"], 2, False),
        (["Sana", "Sotuv sanasi"], 1, False),
        (["Дата отгрузки", "Дата"], 1, False),
        (["Boshlanish sanasi", "Tugash sanasi"], 0, True),
        (["Срок годности"], None, False),  # a sale by its goods' expiry date makes no sense
        (["Qachon"], 0, False),
    ],
)
def test_the_date_of_the_sale_is_told_from_others(names, expected, unsure):
    found = detect.detect(sheet(*((name, "date") for name in names), ("Summa", "integer")))
    assert found["date"] == expected and ("date" in found["unsure"]) is unsure


def test_columns_in_cyrillic_and_as_1c_names_them():
    found = detect.detect(
        sheet(("Дата", "date"), ("Склад", "text"), ("Номенклатура", "text"), ("Группа", "text"),
              ("Количество", "integer"), ("Цена", "integer"), ("Сумма", "integer"))
    )  # fmt: skip
    assert {role: found[role] for role in detect.ROLES} == {
        "date": 0, "location": 1, "product": 2, "category": 3, "quantity": 4, "amount": 6,
    }  # fmt: skip
    assert found["unsure"] == []


def test_a_price_is_a_price_even_when_the_user_chose_it():
    shop = sheet(("Narx", "integer"), ("Soni", "integer"), ("Narx × Soni", "integer"), made=2)
    assert detect.is_price(shop, 0) and not detect.is_price(shop, 2)
    assert not detect.is_price(shop, None)
    assert not detect.is_price(shop | {"money": [0]}, 0)  # the numbers show otherwise


# --- how the file was read ---------------------------------------------------------------------

GUESS = {"code": "number", "column": 2, "sure": False, "written": "52.000", "read": "52000"}
PLAIN = {"code": "date", "column": 0, "sure": True, "written": "24/12/2026", "read": "24.12.2026"}
WRONG_TOTAL = {"code": "totals", "sure": False, "count": 1, "written": "Jami", "agrees": False}


def section(positions, status="verified", reason=None) -> dict:
    return {"id": "s", "state": "ok", "positions": positions,
            "verification": {"status": status, "reason": reason}}  # fmt: skip


def statuses(sections) -> list[str]:
    return [part["verification"]["status"] for part in sections]


def test_a_guess_lowers_only_the_sections_that_rest_on_it():
    info = sheet(*SHOP, notes=[GUESS, PLAIN])
    told = reading.notes([info], 0, {0, 2})
    assert [note["code"] for note in told] == ["number", "date"]
    assert [note["name"] for note in told] == ["Summa", "Sana"]
    parts = [section([2]), section([0, 3]), section([0, 2]), section([2], "failed", "mismatch")]
    reading.mark(parts, told, info)
    assert statuses(parts) == ["partially_verified", "verified", "partially_verified", "failed"]
    assert parts[0]["verification"]["reason"] == reading.GUESSED


def test_a_doubt_about_the_rows_lowers_every_section():
    info = sheet(*SHOP, notes=[WRONG_TOTAL])
    parts = [section([2]), section([])]
    reading.mark(parts, reading.notes([info], 0, {2}), info)
    assert statuses(parts) == ["partially_verified"] * 2


def test_a_file_read_without_a_guess_stays_verified():
    info = sheet(*SHOP, notes=[PLAIN])
    parts = [section([0, 2])]
    reading.mark(parts, reading.notes([info], 0, {0, 2}, chosen=CHOSEN), info)
    assert statuses(parts) == ["verified"] and not reading.only_guessed(parts)


def test_notes_about_unused_columns_are_not_told():
    assert reading.notes([sheet(*SHOP, notes=[GUESS])], 0, {0, 1}) == []


def test_calculated_money_rests_on_the_columns_it_was_made_from():
    made = {"code": "multiplied", "column": 4, "sure": False, "names": ["Summa", "Soni"]}
    info = sheet(*SHOP, ("Summa × Soni", "integer"), notes=[made, GUESS], made=4, made_of=[2, 3])
    chosen = CHOSEN | {"amount": 4}
    told = reading.notes([info], 0, {4}, chosen=chosen, guessed=["amount"])
    assert [note["code"] for note in told] == ["multiplied", "number"]  # and not "chosen" as well
    # Chosen by the user, the calculation is no guess, but the way its numbers are written still is.
    told = reading.notes([info], 0, {4}, chosen=chosen, guessed=[])
    assert [note["sure"] for note in told] == [True, False]
    parts = [section([4]), section([1])]
    reading.mark(parts, told, info)
    assert statuses(parts) == ["partially_verified", "verified"]


def test_what_was_only_likely_and_what_was_left_out_is_told():
    sheets = [
        sheet(*SHOP, name="Sotuv"), sheet(*SHOP, name="Kirim"), sheet(*SHOP, name="Bo'sh", rows=0),
    ]  # fmt: skip
    told = reading.notes(sheets, 0, {2}, chosen=CHOSEN, guessed=["amount"], sheet_sure=False)
    assert told[0] == {"code": "chosen", "sure": False, "role": "amount", "column": 2,
                       "name": "Summa"}  # fmt: skip
    assert told[1] == {"code": "sheet", "sure": False, "count": 1, "names": ["Kirim"],
                       "name": "Sotuv"}  # fmt: skip
    # The sheets that were put together are all in it.
    joined = sheet(*SHOP, name="Sotuv + Kirim", sheets=[0, 1])
    assert reading.notes([*sheets, joined], 3, {2}, chosen=CHOSEN) == []


def test_only_a_guess_is_told_from_numbers_that_were_not_confirmed():
    guessed = section([2], "partially_verified", reading.GUESSED)
    assert reading.only_guessed([guessed, section([0])])
    assert not reading.only_guessed([guessed, section([0], "unverified", "timeout")])
    assert not reading.only_guessed([section([0], "partially_verified", "precision_limited")])


def test_every_note_is_worded_in_each_language():
    facts = {"written": "52.000", "read": "52000", "count": 14, "row": 7, "name": "Summa",
             "names": ["Oktabr", "Noyabr"], "role": "amount"}  # fmt: skip
    codes = ("number", "date", "moment", "unclear", "not_number", "spelling", "carried", "title",
             "totals", "maybe_total", "joined", "multiplied", "chosen", "sheet", "unfolded",
             "taken_as", "repeated", "skipped")  # fmt: skip
    for language in ("en", "uz", "ru"):
        words = Words(language)
        for sure in (True, False):
            told = {"reading": [{"code": code, "sure": sure} | facts for code in codes]}
            lines = words.how_read(told)
            assert [doubtful for _, doubtful in lines] == [not sure] * len(codes)
            for text, _ in lines:
                assert "{" not in text and "None" not in text and "?" not in text
            confirmed = words.how_read(told | {"reading_confirmed": True})
            assert not any(doubtful for _, doubtful in confirmed)
            assert len(confirmed) == len(codes) + (not sure)
        assert "Oktabr, Noyabr, +12" in " ".join(text for text, _ in lines)
        assert words.how_read({}) == []  # a report made before notes were kept
        # Neither was it counted, once, how many cells are words.
        old = {"code": "not_number", "sure": False, "written": "qarz", "name": "Summa"}
        [(line, _)] = words.how_read({"reading": [old]})
        assert "qarz" in line and "None" not in line


def test_the_mark_says_what_was_not_certain():
    words = Words("en")
    guessed = {"overall": "partially_verified", "reading": True}
    assert "read in more than one way" in words.trust(guessed)
    assert words.trust(guessed) != words.trust(guessed | {"reading": False})
    assert "by a guess" in words.doubt({"status": "partially_verified", "reason": reading.GUESSED})
    assert "by a guess" not in words.doubt({"status": "unverified", "reason": "analysis_timeout"})
    assert words.doubt({"status": "verified", "reason": None}) is None


# --- whether sales changed ---------------------------------------------------------------------


def points(values, period="month", label="2026-01") -> list[dict]:
    found = []
    for value in values:
        found.append({"label": label, "value": value, "rows": 5})
        label = next_period(label, period)
    return found


@pytest.mark.parametrize(
    "first, last, labels",
    [
        ("2026-10-01", "2026-10-25", ["2026-W41", "2026-W42", "2026-W43"]),  # from a Thursday
        ("2026-09-28", "2026-10-24", ["2026-W40", "2026-W41", "2026-W42"]),  # to a Saturday
        ("2026-09-28T08:00:00", "2026-10-25T20:00:00",
         ["2026-W40", "2026-W41", "2026-W42", "2026-W43"]),
    ],
)  # fmt: skip
def test_a_week_that_the_file_begins_or_ends_in_is_not_a_whole_one(first, last, labels):
    trend = {"period": "week", "first": first, "last": last,
             "points": points([1, 2, 3, 4], "week", "2026-W40")}  # fmt: skip
    assert [point["label"] for point in change.whole(trend)] == labels


def test_a_month_may_lack_a_few_days():
    trend = {"period": "month", "first": "2026-01-03", "last": "2026-03-29",
             "points": points([1, 2, 3])}  # fmt: skip
    assert len(change.whole(trend)) == 3
    assert len(change.whole(trend | {"first": "2026-01-10"})) == 2
    assert len(change.whole(trend | {"period": "day"})) == 3  # a day has no part


@pytest.mark.parametrize(
    "values, percent, clear",
    [
        ([100, 110, 118, 131, 142, 150], 29, True),
        ([150, 142, 131, 118, 110, 100], -22, True),
        ([100, 140, 90, 150, 95, 135], 15, False),  # up and down as always
        ([100, 100, 100, 100, 100, 400], 100, False),  # one good month is no growth
        ([1000, 1001, 1002, 1003, 1004, 1005], 0, False),  # certain, but nothing to tell
        ([100] * 6, 0, False),
    ],
)
def test_a_change_is_told_only_when_chance_would_seldom_make_it(values, percent, clear):
    found = change.lately(points(values), "month")
    assert (found.count, round(found.percent), found.clear) == (3, percent, clear)


def test_days_are_compared_by_whole_weeks():
    week = [100, 90, 110, 95, 105, 180, 200]
    unchanged = change.lately(points(week * 3, "day", "2026-01-05"), "day")
    assert (unchanged.count, unchanged.percent, unchanged.clear) == (7, 0, False)
    grown = [*week, *week, *(value * 1.4 for value in week)]
    assert change.lately(points(grown, "day", "2026-01-05"), "day").clear
    assert change.lately(points(week + week[:6], "day", "2026-01-05"), "day") is None


def test_too_few_periods_or_none_to_compare_with_say_nothing():
    assert change.lately(points([1, 2, 3, 4]), "month") is None
    assert change.lately(points([0, 0, 0, 1, 2, 3]), "month") is None
    assert change.lately([], "day") is None


def told(values, period="month", label="2026-01", **ends) -> dict[str, dict]:
    view = {"period": period, "points": points(values, period, label)} | ends
    trend = {"id": "trend", "state": "ok", "verification": {"status": "verified"}, "view": view}
    return {finding["code"]: finding for finding in findings.build([trend])}


def test_the_weakest_period_is_never_one_that_the_file_only_touches():
    found = told([5, 100, 80, 90, 4], first="2026-01-30", last="2026-05-02")
    assert found["best_period"]["params"]["label"] == "2026-02"
    assert found["worst_period"]["params"]["label"] == "2026-03"
    # Two whole months are too few to call one of them the weakest.
    assert "worst_period" not in told([5, 100, 80], first="2026-01-30", last="2026-03-31")


@pytest.mark.parametrize(
    "values, code, english, uzbek",
    [
        ([100, 110, 118, 131, 142, 150], "trend_up", "29% more", "29% ko'p"),
        ([150, 142, 131, 118, 110, 100], "trend_down", "22.5% less", "22,5% kam"),
        ([100, 140, 90, 150, 95, 135], "trend_maybe_up", "may be chance", "15,2% ko'p"),
        ([135, 95, 150, 90, 140, 100], "trend_maybe_down", "may be chance", "13,2% kam"),
        ([100, 102, 99, 101, 103, 100], "trend_same", "Sales are steady", "1% farq"),
    ],
)
def test_what_is_said_about_a_change(values, code, english, uzbek):
    found = told(values)
    assert {name for name in found if name.startswith("trend")} == {code}
    said = [findings.text(found[code], Words(language)) for language in ("en", "uz")]
    assert english in said[0] and "3 months" in said[0]
    assert uzbek in said[1] and "3 oy" in said[1]


def test_equal_rows_are_a_warning_only_when_something_tells_records_apart():
    def quality(**more):
        view = {"duplicate_rows": 3, "duplicate_percent": 1.5} | more
        return findings.build([{"id": "quality", "state": "ok", "view": view,
                                "verification": {"status": "verified"}}])  # fmt: skip

    assert [f["code"] for f in quality(has_key=True)] == ["duplicates"]
    [usual] = quality(has_key=False)
    assert usual["code"] == "same_rows" and "natural" in findings.text(usual, Words("en"))

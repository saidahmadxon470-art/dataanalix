"""Known answers: every number here can be checked by hand or with `statistics`."""

import json
import statistics
from collections import Counter

from dataanalix_engine import values
from dataanalix_engine.profiling import profile_column, summarise


def column(cells, kind=None, *, comma=False):
    """Groups the cells as the storage layer does, detecting the type the same way."""
    counts = Counter(cells)
    groups = [(value, count, cells.index(value) + 1) for value, count in counts.items()]
    if kind is None:
        detector = values.Detector(comma)
        for cell in cells:
            detector.add(cell)
        kind = detector.result
    return profile_column("c", kind, groups, comma=comma)


def codes(result):
    return {finding["code"]: finding for finding in result["findings"]}


def test_numeric_statistics_match_the_standard_library():
    numbers = [5, 1, 4, 1, 3, 9, 2.5]
    result = column([str(n) for n in numbers])
    stats = result["numeric"]
    assert result["type"] == "decimal" and result["read_as"] is None
    assert (stats["count"], stats["min"], stats["max"]) == (7, "1", "9")
    assert stats["mean"] == statistics.fmean(numbers)
    assert stats["median"] == statistics.median(numbers)
    assert abs(stats["stddev"] - statistics.stdev(numbers)) < 1e-12
    assert result["unique"] == 6
    assert result["top"] == [{"value": "1", "count": 2}]


def test_even_count_median_and_a_single_value():
    assert column(["1", "2", "3", "10"])["numeric"]["median"] == 2.5
    assert column(["7"])["numeric"]["stddev"] is None


def test_missing_kinds_are_counted_apart():
    result = column(["a", None, "", "   ", "a"])
    assert (result["nulls"], result["empties"], result["blanks"]) == (1, 1, 1)
    assert (result["missing"], result["missing_percent"]) == (3, 60.0)
    assert codes(result)["high_missing"]["count"] == 3
    assert codes(result)["constant"]["count"] == 2


def test_high_missing_starts_at_twenty_percent():
    assert "high_missing" in codes(column(["1", "2", "3", "4", ""]))
    assert "high_missing" not in codes(column(["1", "2", "3", "4", "5", ""]))


def test_a_column_with_nothing_in_it():
    result = column(["", None])
    assert result["type"] == "empty" and result["unique"] == 0
    assert list(codes(result)) == ["all_missing"]
    assert column([])["findings"] == []


def test_numbers_with_a_few_other_cells_keep_their_statistics():
    result = column([str(n) for n in range(1, 19)] + ["n/a", "twelve"])
    assert (result["type"], result["read_as"]) == ("text", "integer")
    assert result["numeric"]["count"] == 18 and result["excluded"] == 2
    found = codes(result)
    assert found["mixed_type"]["examples"] == [{"row": 20, "value": "twelve"}]
    assert found["mixed_type"]["expected"] == "integer"
    assert found["placeholder"]["examples"] == [{"row": 19, "value": "n/a"}]


def test_mostly_words_are_not_read_as_numbers():
    result = column(["1", "2", "apple", "pear"])
    assert result["read_as"] is None and result["numeric"] is None
    assert "mixed_type" not in codes(result)


def test_impossible_dates_and_mixed_formats():
    cells = [f"2026-01-{day:02d}" for day in range(1, 19)] + ["2026-02-30", "31.12.2025"]
    result = column(cells)
    assert (result["type"], result["read_as"]) == ("text", "date")
    assert result["date"] == {
        "formats": ["DD.MM.YYYY", "YYYY-MM-DD"],
        "min": "2025-12-31",
        "max": "2026-01-18",
    }
    found = codes(result)
    assert found["invalid_date"]["examples"] == [{"row": 19, "value": "2026-02-30"}]
    assert "mixed_type" not in found  # the impossible date is reported once
    assert found["mixed_date_formats"]["count"] == 19


def test_date_and_time_range():
    result = column(["2026-03-01 09:30", "2026-01-05 18:00"])
    assert result["type"] == "datetime"
    assert result["date"]["min"] == "2026-01-05T18:00:00"


def test_outliers_are_far_outside_the_middle_half():
    result = column([str(n) for n in range(10, 30)] + ["100000"])
    assert codes(result)["outlier"]["examples"] == [{"row": 21, "value": "100000"}]
    assert "outlier" not in codes(column(["5"] * 20 + ["6"]))  # no spread to judge by


def test_spaces_and_spellings():
    result = column(["Toshkent", "Toshkent", "toshkent", "Toshkent ", "Buxoro"])
    found = codes(result)
    assert found["surrounding_space"]["count"] == 1
    assert found["inconsistent_spelling"]["count"] == 2
    assert result["unique"] == 4  # nothing is merged


def test_comma_decimals_and_long_and_huge_numbers():
    assert column(["1,5", "2,5"], comma=True)["numeric"]["mean"] == 2.0
    assert column(["123456789012345678", "1"])["numeric"]["max"] == "123456789012345678"
    huge = column(["1e999", "1", "2"])
    assert codes(huge)["not_finite"]["count"] == 1
    assert huge["numeric"]["max"] == "2"
    json.dumps(column(["1e308", "1e308", "-1e308"]), allow_nan=False)


def test_long_and_null_characters_are_safe_to_store():
    result = column(["x" * 500, "x" * 500, "a\x00b", "a\x00b"])
    assert result["top"][0]["value"] == "x" * 100 + "…"
    assert result["top"][1]["value"] == "ab"


def test_the_table_summary():
    columns = [column(["1", "", "1"]), column(["a", "b", "a"])]
    result = summarise(3, columns, [(2, 1)])
    assert (result["cells"], result["missing_cells"], result["complete_percent"]) == (6, 1, 83.33)
    assert (result["duplicate_rows"], result["duplicate_percent"]) == (1, 33.33)
    assert result["duplicate_examples"] == [1]
    assert summarise(0, [], [])["complete_percent"] is None


def key_of(rows, *columns, copies=()):
    """The column that tells the records of a table apart. `columns`: a name and its cells."""
    profiles = []
    for name, cells in columns:
        assert len(cells) == rows
        profiles.append(column([str(cell) for cell in cells]) | {"name": name})
    return summarise(rows, profiles, copies)["key_column"]


def test_a_receipt_number_tells_records_apart():
    goods = ["Un", "Choy"] * 15
    assert key_of(30, ("Mahsulot", goods), ("Chek", range(100, 130))) == 1
    assert key_of(30, ("Mahsulot", goods), ("Summa", [5000] * 30)) is None
    # One receipt that was pasted twice is still one record.
    assert key_of(30, ("Chek", [*range(29), 0]), copies=[(2, 1)]) == 0
    assert key_of(30, ("Chek", [*range(29), 0])) is None  # its lines differ: not the key of a row


def test_a_few_rows_may_differ_by_chance():
    prices = [100, 200, 300, 400]
    assert key_of(4, ("Summa", prices)) is None
    assert key_of(4, ("Summa", prices), ("Chek raqami", [1, 2, 3, 4])) == 1


def test_a_key_is_on_every_row():
    assert key_of(30, ("Chek raqami", [*range(29), ""])) is None

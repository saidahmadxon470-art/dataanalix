import pytest

from dataanalix_engine import cleaning


@pytest.mark.parametrize(
    ("value", "target", "expected"),
    [
        (" 12 ", "integer", "12"),
        ("12.0", "integer", "12"),
        ("12.5", "integer", None),
        ("1 200 000", "integer", "1200000"),
        ("007", "integer", None),
        ("123456789012345678", "integer", "123456789012345678"),
        ("0.10", "decimal", "0.10"),
        ("1,5", "decimal", "1.5"),
        ("1,200", "decimal", None),  # ambiguous
        ("1,200.50", "decimal", "1200.50"),
        ("1e3", "decimal", "1000"),
        ("1e999", "decimal", None),
        ("twelve", "decimal", None),
        ("31.12.2025", "date", "2025-12-31"),
        ("2026-03-01 09:30", "date", "2026-03-01 09:30:00"),
        ("2026-02-30", "date", None),
        ("03/04/2026", "date", None),  # day or month first?
        ("Ha", "boolean", "true"),
        ("yo'q", "boolean", "false"),
        ("maybe", "boolean", None),
    ],
)
def test_conversion_reads_only_what_has_one_meaning(value, target, expected):
    assert cleaning.convert(value, target) == expected


def test_comma_files_keep_their_decimal_comma():
    assert cleaning.convert("1,200", "decimal", comma=True) == "1,200"
    assert cleaning.convert("2.5", "decimal", comma=True) == "2,5"


def test_text_rules():
    assert cleaning.trim("  a   b ") == "a   b"
    assert cleaning.trim("  a \t b ", collapse=True) == "a b"
    assert cleaning.change_case("o'ZBEK tili", "title") == "O'zbek Tili"
    assert cleaning.change_case("Ab", "upper") == "AB"
    assert [cleaning.is_blank(v) for v in (None, "", "  ", "0")] == [True, True, True, False]
    assert cleaning.is_placeholder(" N/A ") and not cleaning.is_placeholder("nap")


def test_mean_and_median():
    pairs = [(10.0, 2), (40.0, 1)]
    assert cleaning.mean(pairs) == "20"
    assert cleaning.median(pairs) == "10"
    assert cleaning.median([(1.0, 1), (2.0, 1)]) == "1.5"
    assert cleaning.mean([(1.0, 2), (2.0, 1)]) == "1.333333"
    assert cleaning.mean([(1.0, 2), (2.0, 1)], comma=True) == "1,333333"
    assert cleaning.mean([]) is None and cleaning.median([]) is None


@pytest.mark.parametrize(
    "value", ["=1+1", '=HYPERLINK("x")', "@SUM(A1)", "+cmd|' /C calc'!A0", "-1+A1"]
)
def test_text_a_spreadsheet_might_run(value):
    assert cleaning.looks_like_formula(value)


@pytest.mark.parametrize(
    "value",
    [None, "", "-", "--", "=", "-5", "-1 200,50", "+998 90 123 45 67", "-12%", "a=b", " =1"],
)
def test_text_that_is_safe_to_open(value):
    assert not cleaning.looks_like_formula(value)

"""Known answers, worked out by hand, checked on both execution backends."""

import math
import random

import pytest

from dataanalix_engine import analytics
from dataanalix_engine.analytics import AnalyticsError, Limits, MemorySource
from dataanalix_engine.analytics.timeseries import next_period

NAMES = ["city", "product", "qty", "price", "sales", "day"]
CITY, PRODUCT, QTY, PRICE, SALES, DAY = range(6)
SHOP = [
    ["Tashkent", "apple", "1", "10", "100", "2026-01-05"],
    ["Tashkent", "banana", "2", "20", "200", "2026-01-20"],
    ["Samarkand", "apple", "3", "30", "300", "2026-02-03"],
    ["Samarkand", "banana", "4", "40", "400", "2026-04-10"],
    ["Bukhara", "apple", "5", "50", "", "2026-04-11"],
    ["", "banana", "6", "60", "600", ""],
]
SUM = {"fn": "sum", "column": SALES}


@pytest.fixture(params=["pandas", "duckdb"])
def backend(request):
    return request.param


@pytest.fixture
def run(backend):
    limits = Limits(duckdb_cells=10**12 if backend == "pandas" else 0)

    def run(operation, parameters, *, source=None, filters=(), **changes):
        chosen = Limits(**{**limits.__dict__, **changes}) if changes else limits
        source = source or MemorySource(NAMES, SHOP)
        result = analytics.run(source, operation, parameters, filters, chosen)
        assert result["engine"] == backend
        return result

    return run


def one_column(cells, **options):
    return MemorySource(["x"], [[cell] for cell in cells], **options)


def codes(result):
    return {w["code"]: w["count"] for w in result["warnings"]}


def test_summary_of_numbers(run):
    item = run("summary", {"columns": [SALES]})["data"]["columns"][0]
    assert item == {
        "column": SALES,
        "kind": "number",
        "count": 5,
        "missing": 1,
        "invalid": 0,
        "unique": 5,
        "sum": 1600,
        "mean": 320,
        "median": 300,
        "min": 100,
        "max": 600,
        # squared distances from 320 add up to 148000; a sample divides by n - 1 = 4
        "variance": 37000,
        "std_dev": pytest.approx(math.sqrt(37000)),
        "q1": 200,
        "q3": 400,
    }


def test_summary_of_text_and_dates(run):
    city, day = run("summary", {"columns": [CITY, DAY]})["data"]["columns"]
    assert (city["kind"], city["count"], city["missing"], city["unique"]) == ("category", 5, 1, 3)
    assert (city["top"], city["top_count"]) == ("Samarkand", 2)
    assert (day["kind"], day["min"], day["max"]) == (
        "time",
        "2026-01-05T00:00:00",
        "2026-04-11T00:00:00",
    )


def test_result_describes_the_run(run):
    result = run("summary", {"columns": [SALES]})
    assert result["operation"] == "summary" and result["version"] == analytics.VERSION
    assert result["status"] == "succeeded"
    assert result["parameters"] == {"columns": [SALES]}
    assert result["columns"] == [{"index": SALES, "name": "sales", "type": "integer"}]
    assert (result["rows_total"], result["rows_used"]) == (6, 6)
    assert result["duration_ms"] >= 0
    assert result["warnings"] == [{"code": "missing_excluded", "column": SALES, "count": 1}]


def test_frequency_and_percentages(run):
    data = run("frequency", {"column": CITY})["data"]
    assert data["distinct"] == 3 and data["counted"] == 5 and data["other_count"] == 0
    assert data["values"] == [
        {"value": "Samarkand", "count": 2, "percent": 40},
        {"value": "Tashkent", "count": 2, "percent": 40},
        {"value": "Bukhara", "count": 1, "percent": 20},
    ]
    top = run("frequency", {"column": CITY, "limit": 1})["data"]
    assert [v["value"] for v in top["values"]] == ["Samarkand"] and top["other_count"] == 3


def test_group_by(run):
    data = run("aggregate", {"group_by": [CITY], "measures": [SUM, {"fn": "count"}]})["data"]
    assert data["totals"] == [1600, 6]
    assert [(g["key"][0], g["values"]) for g in data["groups"]] == [
        ("Bukhara", [None, 1]),  # nothing to add up is unknown, not zero
        ("Samarkand", [700, 2]),
        ("Tashkent", [300, 2]),
        (None, [600, 1]),
    ]
    assert [g["shares"][0] for g in data["groups"]] == [None, 43.75, 18.75, 37.5]


def test_group_by_two_keys_sorted_and_limited(run):
    result = run(
        "aggregate",
        {"group_by": [CITY], "measures": [SUM], "sort_by": 0, "order": "desc", "limit": 2},
    )
    assert [g["key"][0] for g in result["data"]["groups"]] == ["Samarkand", None]
    assert result["data"]["group_count"] == 4
    assert codes(result)["result_truncated"] == 2
    two = run("aggregate", {"group_by": [PRODUCT, CITY], "measures": [{"fn": "count"}]})
    assert [tuple(g["key"]) for g in two["data"]["groups"]][:3] == [
        ("apple", "Bukhara"),
        ("apple", "Samarkand"),
        ("apple", "Tashkent"),
    ]


def averages(result):
    """What an average period comes to: (other key, measure, how many periods, average)."""
    return [
        (*a.get("key", []), a["fn"], a["column"], a["periods"], a["average"])
        for a in result["data"].get("averages", [])
    ]


MONTH, OF_DAYS = {"column": DAY, "period": "month"}, {"column": DAY, "period": "day"}
MEAN, ROWS = {"fn": "mean", "column": SALES}, {"fn": "count"}


def test_what_an_average_day_and_month_come_to(run):
    # January 100 + 200, February 300, nothing in March, April 400 and one sale without its money.
    # The 600 without a date are in no month.
    months = run("aggregate", {"group_by": [MONTH], "measures": [SUM, ROWS]})
    assert averages(months) == [
        ("sum", SALES, 3, pytest.approx(1000 / 3)),
        ("count", None, 3, pytest.approx(5 / 3)),
    ]
    assert {a["per"] for a in months["data"]["averages"]} == {"month"}
    assert "edge_periods_may_be_partial" in codes(months)

    days = run("aggregate", {"group_by": [OF_DAYS], "measures": [SUM], "limit": 1})
    assert len(days["data"]["groups"]) == 1  # the average is of all of them
    assert averages(days) == [("sum", SALES, 4, 250)]  # the sum of the fifth is not known
    assert "edge_periods_may_be_partial" not in codes(days)
    assert averages(run("trend", {**OF_DAYS, "measure": SUM})) == [("sum", SALES, 4, 250)]
    assert averages(run("trend", {**OF_DAYS})) == [("count", None, 5, 1)]


def test_the_mean_of_a_sale_is_not_what_a_day_comes_to(run):
    table = [["", "", "1", "", str(n), day] for n, day in ((10, "2026-01-05"), (30, "2026-01-05"),
                                                            (50, "2026-01-07"))]  # fmt: skip
    asked = {"source": MemorySource(NAMES, table)}
    for result in (
        run("aggregate", {"group_by": [OF_DAYS], "measures": [MEAN]}, **asked),
        run("aggregate", {"group_by": [OF_DAYS], "measures": [MEAN, SUM]}, **asked),  # told once
        run("trend", {**OF_DAYS, "measure": MEAN}, **asked),
    ):
        assert averages(result) == [("sum", SALES, 2, 45)]  # 40 and 50; the mean of a sale is 30


def test_the_average_of_each_category(run):
    asked = {"group_by": [CITY, MONTH], "measures": [SUM, {"fn": "unique", "column": PRODUCT}]}
    found = [
        ("Bukhara", "unique", PRODUCT, 1, 1),  # what it sold for is not known
        ("Samarkand", "sum", SALES, 2, 350),
        ("Samarkand", "unique", PRODUCT, 2, 1),
        ("Tashkent", "sum", SALES, 1, 300),
        ("Tashkent", "unique", PRODUCT, 1, 2),
    ]
    assert averages(run("aggregate", asked)) == found
    assert averages(run("aggregate", asked | {"group_by": [MONTH, CITY]})) == found
    assert averages(run("aggregate", asked | {"limit": 1})) == found[:1]


def test_the_best_category_on_an_average_day_is_told_first(run):
    # A city's sales by day. Bukhara sells most in all, on four days; Tashkent most on a day.
    table = [[city, "", "1", "", str(n), f"2026-01-0{day}"] for city, day, n in (
        ("Bukhara", 1, 100), ("Bukhara", 2, 100), ("Bukhara", 3, 100), ("Bukhara", 4, 100),
        ("Samarkand", 1, 150), ("Samarkand", 1, 20), ("Tashkent", 2, 300), ("Urgench", 3, ""),
    )]  # fmt: skip
    source = MemorySource(NAMES, table)
    asked = {"group_by": [CITY, OF_DAYS], "measures": [SUM], "sort_by": 0}
    told = {"Tashkent": 300, "Samarkand": 170, "Bukhara": 100}

    def of(**more):
        data = run("aggregate", asked | more, source=source)["data"]
        assert data["averages_count"] == (4 if ROWS in more.get("measures", []) else 3)
        return {a["key"][0]: a["average"] for a in data["averages"]}, data["averages_order"]

    assert of() == (told, "desc") and list(of()[0]) == list(told)
    assert list(of(order="asc")[0]) == list(told)[::-1]
    assert of(limit=1) == ({"Tashkent": 300}, "desc")  # by name it would have been Bukhara
    assert of(limit=1, order="asc")[0] == {"Bukhara": 100}
    assert of(measures=[MEAN], limit=1)[0] == {"Tashkent": 300}
    # The city without a known sum comes last, and is there when something else of it is known.
    by_rows = of(measures=[SUM, ROWS])[0]
    assert list(by_rows) == ["Tashkent", "Samarkand", "Bukhara", "Urgench"]
    one_key = run("aggregate", asked | {"group_by": [OF_DAYS]}, source=source)["data"]
    assert "averages" in one_key and "averages_count" not in one_key  # nothing to put in order
    assert "averages_order" not in one_key
    highest = {"measures": [{"fn": "max", "column": SALES}, SUM]}
    unsorted = run("aggregate", asked | highest, source=source)["data"]
    assert "averages_order" not in unsorted and unsorted["averages"][0]["key"] == ["Bukhara"]


@pytest.mark.parametrize(
    "parameters",
    [
        {"group_by": [CITY], "measures": [SUM]},
        {"group_by": [], "measures": [SUM]},
        {"group_by": [{"column": DAY}], "measures": [SUM]},  # a date as it is written
        {"group_by": [MONTH, OF_DAYS], "measures": [SUM]},  # of which of them?
        {"group_by": [MONTH], "measures": [{"fn": "max", "column": SALES}]},
    ],
)
def test_no_average_where_there_is_none(run, parameters):
    assert "averages" not in run("aggregate", parameters)["data"]


def test_no_average_of_nothing(run):
    nobody = [{"column": CITY, "op": "eq", "value": "Nowhere"}]
    for operation, parameters in (
        ("aggregate", {"group_by": [MONTH], "measures": [SUM]}),
        ("trend", {**MONTH, "measure": SUM}),
    ):
        assert "averages" not in run(operation, parameters, filters=nobody)["data"]


def test_every_aggregation_function(run):
    measures = [
        {"fn": fn, "column": QTY}
        for fn in ("count", "unique", "sum", "mean", "median", "min", "max", "variance")
    ]
    # qty is 1..6: mean 3.5, sample variance 17.5 / 5
    data = run("aggregate", {"measures": measures})["data"]
    assert data["totals"] == [6, 6, 21, 3.5, 3.5, 1, 6, 3.5]


def test_ratio(run):
    data = run(
        "ratio",
        {"numerator": SUM, "denominator": {"fn": "sum", "column": QTY}, "group_by": PRODUCT},
    )["data"]
    assert data["overall"]["ratio"] == pytest.approx(1600 / 21)
    assert [(g["key"], g["ratio"]) for g in data["groups"]] == [
        ("apple", pytest.approx(400 / 9)),
        ("banana", 100),
    ]


def test_the_average_receipt_is_what_was_sold_by_the_receipts(run):
    """Two goods on one receipt are two rows and one purchase."""
    names = ["receipt", "branch", "day", "sum"]
    rows = [
        ["1", "A", "2026-01-05", "100"], ["1", "A", "2026-01-05", "300"],
        ["2", "B", "2026-01-07", "900"], ["3", "B", "2026-02-01", "100"],
        ["4", "C", "2026-02-02", ""], ["5", "a", "2026-02-02", "50"],
    ]  # fmt: skip
    source = MemorySource(names, rows)
    each = {"numerator": {"fn": "sum", "column": 3}, "denominator": {"fn": "unique", "column": 0}}
    whole = run("ratio", each, source=source)["data"]
    assert whole["overall"] == {"numerator": 1450, "denominator": 5, "ratio": 290}
    assert whole["groups"] == [] and whole["group_count"] == 0
    best = run("ratio", each | {"group_by": [1], "order": "desc", "limit": 3}, source=source)
    told = [(g["key"], g["ratio"]) for g in best["data"]["groups"]]
    assert told == [(["B"], 500), (["A"], 400), (["a"], 50)]  # nobody knows it of C: it is last
    assert best["data"]["group_count"] == 4 and codes(best)["result_truncated"] == 1
    assert "similar_categories" in codes(best)  # "A" and "a"
    worst = run("ratio", each | {"group_by": [1], "order": "asc", "limit": 1}, source=source)
    assert [g["key"] for g in worst["data"]["groups"]] == [["a"]]
    month = {"column": 2, "period": "month"}
    by_both = run("ratio", each | {"group_by": [month, 1]}, source=source)["data"]["groups"]
    assert [(g["key"], g["ratio"]) for g in by_both][:2] == [
        (["2026-01", "A"], 400), (["2026-01", "B"], 900),
    ]  # fmt: skip


def test_division_by_zero_gives_no_number(run):
    source = MemorySource(["a", "b"], [["5", "0"], ["3", "0"]])
    result = run(
        "ratio",
        {"numerator": {"fn": "sum", "column": 0}, "denominator": {"fn": "sum", "column": 1}},
        source=source,
    )
    assert result["data"]["overall"]["ratio"] is None
    assert codes(result) == {"division_by_zero": 1}


def test_top_and_bottom(run):
    result = run("ranking", {"category": CITY, "measure": SUM, "n": 1})
    assert result["data"]["top"] == [{"value": "Samarkand", "result": 700, "share": 43.75}]
    assert result["data"]["bottom"] == [{"value": "Tashkent", "result": 300, "share": 18.75}]
    assert result["data"]["categories"] == 3
    assert "top_bottom_overlap" not in codes(result)


def test_compare_categories(run):
    data = run(
        "compare", {"column": CITY, "measure": SUM, "first": "Tashkent", "second": "Samarkand"}
    )["data"]
    assert data["difference"] == 400
    assert data["percent_change"] == 133.3333
    assert data["ratio"] == pytest.approx(7 / 3)


def test_compare_periods(run):
    data = run(
        "compare",
        {
            "column": DAY,
            "period": "month",
            "measure": SUM,
            "first": "2026-02",
            "second": "2026-04-30",
        },
    )["data"]
    assert (data["first"]["result"], data["second"]["result"]) == (300, 400)
    assert (data["difference"], data["percent_change"]) == (100, 33.3333)


def test_compare_with_something_absent(run):
    result = run("compare", {"column": CITY, "measure": SUM, "first": "Nukus", "second": "Bukhara"})
    assert result["data"]["difference"] is None
    assert "no_matching_rows" in codes(result)


def test_trend_by_month(run):
    result = run("trend", {"column": DAY, "period": "month", "measure": SUM})
    assert [
        (p["period"], p["result"], p["rows"], p["change"], p["percent_change"])
        for p in result["data"]["series"]
    ] == [
        ("2026-01", 300, 2, None, None),
        ("2026-02", 300, 1, 0, 0),
        ("2026-03", 0, 0, -300, -100),
        ("2026-04", 400, 2, 400, None),  # no percentage of zero
    ]
    assert result["data"]["first_date"] == "2026-01-05"
    assert codes(result)["periods_without_rows"] == 1
    assert "edge_periods_may_be_partial" in codes(result)


def test_trend_by_quarter_counts_rows(run):
    series = run("trend", {"column": DAY, "period": "quarter"})["data"]["series"]
    assert [(p["period"], p["result"]) for p in series] == [("2026-Q1", 3), ("2026-Q2", 2)]


def test_weeks_follow_iso():
    assert next_period("2020-W52", "week") == "2020-W53"
    assert next_period("2020-W53", "week") == "2021-W01"
    assert next_period("2026-12", "month") == "2027-01"
    assert next_period("2026-Q4", "quarter") == "2027-Q1"
    assert next_period("2028-02-28", "day") == "2028-02-29"


def test_too_many_periods(run):
    with pytest.raises(AnalyticsError, match="analysis_too_many_groups"):
        run(
            "trend", {"column": 0, "period": "day"}, source=one_column(["1990-01-01", "2026-01-01"])
        )


OUTLIER_CELLS = [str(n) for n in range(10, 19)] + ["100"]


def test_outliers_by_quartiles(run):
    data = run("outliers", {"column": 0}, source=one_column(OUTLIER_CELLS))["data"]
    # q1 12.25, q3 16.75, so 3 x 4.5 either side of them
    assert (data["q1"], data["q3"], data["lower"], data["upper"]) == (12.25, 16.75, -1.25, 30.25)
    assert data["count"] == 1 and data["percent"] == 10
    assert data["examples"] == [{"row": 10, "value": 100}]


def test_outliers_by_median_distance(run):
    data = run("outliers", {"column": 0, "method": "mad"}, source=one_column(OUTLIER_CELLS))["data"]
    reach = 3.5 * 2.5 / 0.6744897501960817  # median distance from 14.5 is 2.5
    assert data["lower"] == pytest.approx(14.5 - reach)
    assert data["upper"] == pytest.approx(14.5 + reach)
    assert data["count"] == 1


@pytest.mark.parametrize(
    ("cells", "warning"),
    [(["1", "2", "3"], "small_sample"), (["5", "5", "5", "5", "9"], "no_spread")],
)
def test_outliers_declines_to_guess(run, cells, warning):
    result = run("outliers", {"column": 0}, source=one_column(cells))
    assert result["data"]["count"] == 0 and result["data"]["upper"] is None
    assert warning in codes(result)


def test_distribution(run):
    data = run("distribution", {"column": 0, "bins": 3}, source=one_column(map_str(range(1, 11))))[
        "data"
    ]
    assert [b["count"] for b in data["histogram"]] == [3, 3, 4]
    assert [(b["from"], b["to"]) for b in data["histogram"]] == [(1, 4), (4, 7), (7, 10)]
    assert data["mean"] == 5.5 and data["skewness"] == 0
    assert data["std_dev"] == pytest.approx(math.sqrt(82.5 / 9))
    assert [q["value"] for q in data["quantiles"]] == [1.45, 3.25, 5.5, 7.75, 9.55]


def map_str(numbers):
    return [str(n) for n in numbers]


RELATED = MemorySource(
    ["x", "double", "down", "square", "flat"],
    [[str(x), str(2 * x), str(6 - x), str(x * x), "7"] for x in range(1, 6)],
)


def test_pearson(run):
    result = run("correlation", {"columns": [0, 1, 2, 3, 4]}, source=RELATED)
    r = {(p["a"], p["b"]): p["r"] for p in result["data"]["pairs"]}
    assert r[0, 1] == 1 and r[0, 2] == -1
    assert r[0, 3] == pytest.approx(60 / math.sqrt(10 * 374))
    assert r[0, 4] is None
    assert codes(result)["correlation_undefined"] == 4
    assert "correlation_not_causation" in codes(result)


def test_spearman_with_ties(run):
    source = MemorySource(["a", "b"], [["1", "1"], ["2", "2"], ["2", "3"], ["3", "4"]])
    data = run("correlation", {"columns": [0, 1], "method": "spearman"}, source=source)["data"]
    assert data["pairs"][0]["r"] == pytest.approx(4.5 / math.sqrt(4.5 * 5))
    curve = run("correlation", {"columns": [0, 3], "method": "spearman"}, source=RELATED)["data"]
    assert curve["pairs"][0]["r"] == 1


def test_crosstab(run):
    tied = MemorySource(["a", "b"], [["m", "x"]] * 10 + [["n", "y"]] * 10)
    data = run("crosstab", {"rows": 0, "columns": 1}, source=tied)["data"]
    assert data["counts"] == [[10, 0], [0, 10]]
    assert data["row_percent"] == [[100, 0], [0, 100]]
    assert data["cramers_v"] == 1
    free = MemorySource(["a", "b"], [["m", "x"], ["m", "y"], ["n", "x"], ["n", "y"]] * 5)
    assert run("crosstab", {"rows": 0, "columns": 1}, source=free)["data"]["cramers_v"] == 0


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ({"column": CITY, "op": "eq", "value": "Tashkent"}, [1, 2]),
        ({"column": CITY, "op": "ne", "value": "Tashkent"}, [3, 4, 5]),
        ({"column": CITY, "op": "in", "value": ["Bukhara", "Tashkent"]}, [1, 2, 5]),
        ({"column": CITY, "op": "contains", "value": "KAND"}, [3, 4]),
        ({"column": CITY, "op": "contains", "value": ["KAND", "bukh"]}, [3, 4, 5]),
        ({"column": CITY, "op": "is_missing"}, [6]),
        ({"column": SALES, "op": "not_missing"}, [1, 2, 3, 4, 6]),
        ({"column": SALES, "op": "gt", "value": "300"}, [4, 6]),
        ({"column": SALES, "op": "lte", "value": "200"}, [1, 2]),
        ({"column": SALES, "op": "between", "value": ["200", "400"]}, [2, 3, 4]),
        ({"column": DAY, "op": "gte", "value": "01.04.2026"}, [4, 5]),
    ],
)
def test_filters(run, condition, expected):
    result = run("rows", {"columns": [CITY]}, filters=[condition])
    assert [row["row"] for row in result["data"]["rows"]] == expected
    assert result["rows_used"] == len(expected)


# What a cash register writes: the day with the time of the sale.
MOMENTS = MemorySource(
    ["sold", "id"],
    [
        ["01.10.2026 00:00", "1"],
        ["30.10.2026 10:00", "2"],
        ["31.10.2026 00:00", "3"],
        ["31.10.2026 23:59:59", "4"],
        ["01.11.2026 00:00", "5"],
        ["01.11.2026 08:30", "6"],
    ],
)


@pytest.mark.parametrize(
    ("op", "value", "expected"),
    [
        ("between", ["2026-10-01", "2026-10-31"], [1, 2, 3, 4]),
        ("between", ["01.10.2026", "31.10.2026"], [1, 2, 3, 4]),
        ("between", ["2026-10-31", "2026-11-01 08:00"], [3, 4, 5]),
        ("between", ["2026-10-30 10:00", "2026-10-31 00:00"], [2, 3]),
        ("eq", "2026-10-31", [3, 4]),
        ("eq", "2026-10-31 00:00", [3]),
        ("ne", "2026-10-31", [1, 2, 5, 6]),
        ("in", ["2026-10-30", "2026-11-01 08:30"], [2, 6]),
        ("in", ["2026-10-31 00:00", "2026-11-01 08:30"], [3, 6]),
        ("gt", "2026-10-31", [5, 6]),
        ("gt", "2026-10-31 00:00", [4, 5, 6]),
        ("gte", "2026-10-31", [3, 4, 5, 6]),
        ("lt", "2026-10-31", [1, 2]),
        ("lte", "2026-10-31", [1, 2, 3, 4]),
        ("lte", "2026-10-31 00:00", [1, 2, 3]),
    ],
)
def test_a_date_without_a_time_is_the_whole_day(run, op, value, expected):
    """The sales of the last day of a month were left out of the month, and nothing said so."""
    condition = {"column": 0, "op": op, "value": value}
    result = run("rows", {"columns": [1]}, source=MOMENTS, filters=[condition])
    assert [row["row"] for row in result["data"]["rows"]] == expected


def test_filtered_rows_are_sorted_as_numbers(run):
    data = run(
        "rows",
        {"columns": [CITY, SALES], "sort": [{"column": SALES, "order": "desc"}], "limit": 3},
        filters=[{"column": SALES, "op": "gt", "value": "200"}],
    )["data"]
    assert data["matched"] == 3
    assert [r["values"] for r in data["rows"]] == [
        [None, "600"],
        ["Samarkand", "400"],
        ["Samarkand", "300"],
    ]


def test_nothing_matches(run):
    result = run(
        "aggregate",
        {"group_by": [CITY], "measures": [SUM]},
        filters=[{"column": CITY, "op": "eq", "value": "Nukus"}],
    )
    assert result["data"]["groups"] == [] and result["data"]["totals"] == [None]
    assert "no_matching_rows" in codes(result)


def test_a_mostly_numeric_column_is_used_and_the_rest_reported(run):
    source = one_column(map_str(range(1, 10)) + ["n/a"])
    result = run("summary", {"columns": [0]}, source=source)
    item = result["data"]["columns"][0]
    assert (item["kind"], item["count"], item["invalid"], item["sum"]) == ("number", 9, 1, 45)
    assert codes(result) == {"invalid_excluded": 1}


def test_mixed_and_coded_columns_are_not_numbers(run):
    for cells in (["1", "two", "3", "four"], ["007", "008", "009"]):
        with pytest.raises(AnalyticsError, match="analysis_wrong_type"):
            run("aggregate", {"measures": [{"fn": "sum", "column": 0}]}, source=one_column(cells))


def test_decimal_commas(run):
    source = one_column(["1,5", "2,25"], comma=True)
    data = run("aggregate", {"measures": [{"fn": "sum", "column": 0}]}, source=source)["data"]
    assert data["totals"] == [3.75]


def test_noise_is_rounded_away(run):
    source = one_column(["0.1", "0.2"])
    data = run("aggregate", {"measures": [{"fn": "sum", "column": 0}]}, source=source)["data"]
    assert data["totals"] == [0.3]


def test_huge_numbers_are_flagged(run):
    result = run("summary", {"columns": [0]}, source=one_column(["9007199254740993", "1"]))
    assert "precision_limited" in codes(result)


def test_near_duplicate_categories_are_counted_apart_and_reported(run):
    result = run("frequency", {"column": 0}, source=one_column(["Apple", "apple ", "apple"]))
    assert result["data"]["distinct"] == 3
    assert codes(result) == {"similar_categories": 2}


def test_an_empty_table(run):
    source = MemorySource(["x"], [])
    data = run("aggregate", {"measures": [{"fn": "count"}]}, source=source)["data"]
    assert data["totals"] == [0]


@pytest.mark.parametrize(
    ("operation", "parameters", "code"),
    [
        ("drop table", {}, "analysis_bad_parameter"),
        ("summary", {"columns": [99]}, "analysis_bad_column"),
        ("summary", {"columns": []}, "analysis_bad_parameter"),
        ("summary", {"columns": ["0; drop table t"]}, "analysis_bad_column"),
        ("aggregate", {"measures": [{"fn": "eval", "column": 0}]}, "analysis_bad_parameter"),
        ("aggregate", {"measures": [{"fn": "sum", "column": CITY}]}, "analysis_wrong_type"),
        ("aggregate", {"measures": [{"fn": "sum", "column": DAY}]}, "analysis_wrong_type"),
        ("aggregate", {"measures": [{"fn": "sum"}]}, "analysis_bad_column"),
        ("trend", {"column": SALES}, "analysis_wrong_type"),
        ("correlation", {"columns": [QTY]}, "analysis_bad_parameter"),
        ("outliers", {"column": CITY}, "analysis_wrong_type"),
        ("crosstab", {"rows": CITY, "columns": CITY}, "analysis_bad_parameter"),
        ("distribution", {"column": QTY, "bins": 10**6}, "analysis_bad_parameter"),
    ],
)
def test_bad_requests_are_refused(run, operation, parameters, code):
    with pytest.raises(AnalyticsError) as refused:
        run(operation, parameters)
    assert refused.value.code == code


@pytest.mark.parametrize(
    "condition",
    [
        {"column": SALES, "op": "gt", "value": "abc"},
        {"column": SALES, "op": "like", "value": "1"},
        {"column": SALES, "op": "between", "value": ["1"]},
        {"column": CITY, "op": "eq", "value": ""},
    ],
)
def test_bad_filters_are_refused(run, condition):
    with pytest.raises(AnalyticsError, match="analysis_bad_filter"):
        run("rows", {"columns": [CITY]}, filters=[condition])


def test_hostile_text_is_only_ever_a_value(run):
    hostile = "x'); drop table t; --"
    source = one_column([hostile, hostile])
    result = run("frequency", {"column": 0}, source=source)
    assert result["data"]["values"][0] == {"value": hostile, "count": 2, "percent": 100}
    kept = run(
        "rows",
        {"columns": [0]},
        source=source,
        filters=[{"column": 0, "op": "eq", "value": hostile}],
    )
    assert kept["rows_used"] == 2


def test_time_limit(run):
    with pytest.raises(AnalyticsError, match="analysis_timeout"):
        run("summary", {"columns": [SALES]}, seconds=-1)


def test_too_many_categories_for_a_crosstab(run):
    source = MemorySource(["a", "b"], [[f"n{i}", "x"] for i in range(51)])
    with pytest.raises(AnalyticsError, match="analysis_too_many_groups"):
        run("crosstab", {"rows": 0, "columns": 1}, source=source)


# --- the two backends must agree -------------------------------------------------------------


def _random_table(rows=3000):
    random.seed(7)
    table = []
    for _ in range(rows):
        table.append(
            [
                random.choice(["north", "south", "east", "west", "Юг", ""]),
                random.choice(["a", "b", "c"]),
                random.choice([str(random.randint(-50, 50)), str(random.randint(0, 5)), ""]),
                f"{random.lognormvariate(3, 1):.2f}",
                f"{random.uniform(-1000, 1000):.3f}",
                random.choice(
                    [f"2025-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}", ""]
                ),
            ]
        )
    return MemorySource(NAMES, table)


EVERYTHING = [
    ("summary", {"columns": list(range(6))}),
    ("frequency", {"column": CITY}),
    (
        "aggregate",
        {"group_by": [CITY, PRODUCT], "measures": [SUM, {"fn": "std_dev", "column": PRICE}]},
    ),
    ("aggregate", {"group_by": [{"column": DAY, "period": "week"}], "measures": [SUM]}),
    ("aggregate", {"group_by": [CITY, OF_DAYS, PRODUCT], "measures": [SUM, MEAN, ROWS]}),
    (
        "aggregate",
        {"group_by": [QTY], "measures": [{"fn": "median", "column": PRICE}], "sort_by": 0},
    ),
    ("ratio", {"numerator": SUM, "denominator": {"fn": "sum", "column": PRICE}, "group_by": CITY}),
    ("ranking", {"category": CITY, "measure": {"fn": "mean", "column": PRICE}, "n": 2}),
    ("compare", {"column": CITY, "measure": SUM, "first": "north", "second": "south"}),
    ("rows", {"columns": [CITY, SALES], "sort": [{"column": PRICE, "order": "desc"}], "limit": 20}),
    ("trend", {"column": DAY, "period": "day", "measure": SUM}),
    ("outliers", {"column": PRICE}),
    ("outliers", {"column": PRICE, "method": "mad"}),
    ("distribution", {"column": PRICE}),
    ("distribution", {"column": QTY, "bins": 17}),
    ("correlation", {"columns": [QTY, PRICE, SALES]}),
    ("correlation", {"columns": [QTY, PRICE, SALES], "method": "spearman"}),
    ("crosstab", {"rows": CITY, "columns": PRODUCT}),
]


def _same(first, second, where="data"):
    if isinstance(first, float) or isinstance(second, float):
        assert first == pytest.approx(second, rel=1e-9, abs=1e-9), where
    elif isinstance(first, dict):
        assert first.keys() == second.keys(), where
        for key in first:
            _same(first[key], second[key], f"{where}.{key}")
    elif isinstance(first, list):
        assert len(first) == len(second), where
        for at, pair in enumerate(zip(first, second, strict=True)):
            _same(*pair, f"{where}[{at}]")
    else:
        assert first == second, where


@pytest.fixture(scope="module")
def random_table():
    return _random_table()


@pytest.mark.parametrize(("operation", "parameters"), EVERYTHING)
def test_backends_agree(random_table, operation, parameters):
    inside = analytics.run(random_table, operation, parameters, limits=Limits(duckdb_cells=10**12))
    outside = analytics.run(random_table, operation, parameters, limits=Limits(duckdb_cells=0))
    assert (inside["engine"], outside["engine"]) == ("pandas", "duckdb")
    _same(inside["data"], outside["data"])
    assert inside["warnings"] == outside["warnings"]
    again = analytics.run(random_table, operation, parameters, limits=Limits(duckdb_cells=0))
    assert again["data"] == outside["data"]


def test_absurdly_large_numbers_are_left_out_not_overflowed(run):
    source = one_column([str(n) for n in range(1, 10)] + ["1e308"])
    result = run("distribution", {"column": 0}, source=source)
    assert result["data"]["max"] == 9 and result["data"]["count"] == 9
    assert codes(result)["invalid_excluded"] == 1


# --- shapes for drawing -----------------------------------------------------------------------


def series_of(result):
    return [(s["name"], s["values"]) for s in result["data"]["series"]]


def test_series_keeps_the_largest_and_adds_up_the_rest(run):
    result = run("series", {"x": CITY, "measure": SUM, "limit": 2})
    data = result["data"]
    assert data["categories"] == ["Samarkand", None]
    assert series_of(result) == [(None, [700, 600])]
    assert (data["other"], data["total"], data["total_categories"]) == (300, 1600, 4)
    assert codes(result)["result_truncated"] == 2


def test_series_of_means_has_no_rest_to_add_up(run):
    data = run("series", {"x": CITY, "measure": {"fn": "mean", "column": SALES}, "limit": 1})[
        "data"
    ]
    assert data["categories"] == [None] and data["other"] is None


def test_series_over_months_fills_the_gap(run):
    result = run(
        "series",
        {
            "x": {"column": DAY, "period": "month"},
            "measure": SUM,
            "order": "category",
            "limit": 100,
        },
    )
    assert result["data"]["categories"] == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert series_of(result) == [(None, [300, 300, 0, 400])]
    assert codes(result)["periods_without_rows"] == 1


def test_series_split(run):
    result = run("series", {"x": PRODUCT, "split": CITY, "measure": SUM, "order": "category"})
    assert result["data"]["categories"] == ["apple", "banana"]
    assert series_of(result) == [
        ("Bukhara", [None, 0]),  # an apple row without sales: unknown, not zero
        ("Samarkand", [300, 400]),
        ("Tashkent", [100, 200]),
        (None, [0, 600]),
    ]


def test_series_over_numbers_runs_in_number_order(run):
    source = one_column(["10", "9", "100", "9"])
    data = run("series", {"x": 0, "order": "category"}, source=source)["data"]
    assert data["categories"] == ["9", "10", "100"]
    assert data["series"][0]["values"] == [2, 1, 1]


@pytest.mark.parametrize(
    ("parameters", "code"),
    [
        ({"x": DAY}, "analysis_wrong_type"),  # a date axis needs a period
        ({"x": CITY, "split": CITY}, "analysis_bad_parameter"),
        (
            {"x": CITY, "split": DAY, "measure": {"fn": "sum", "column": CITY}},
            "analysis_wrong_type",
        ),
        ({"x": QTY, "order": "category", "limit": 2}, "analysis_too_many_groups"),
    ],
)
def test_series_refuses(run, parameters, code):
    with pytest.raises(AnalyticsError) as refused:
        run("series", parameters)
    assert refused.value.code == code


def test_points_are_every_pair(run):
    result = run("points", {"x": QTY, "y": SALES, "split": PRODUCT})
    data = result["data"]
    assert data["total"] == 5  # the row without sales has no point
    assert data["points"][0] == {"row": 1, "x": 1, "y": 100, "group": "apple"}
    assert [p["row"] for p in data["points"]] == [1, 2, 3, 4, 6]


def test_many_points_are_thinned_evenly_and_keep_the_extremes(run):
    cells = [[str(i), str(i % 7)] for i in range(1000)]
    cells[501] = ["501", "999"]  # not on the even step
    source = MemorySource(["a", "b"], cells)
    result = run("points", {"x": 0, "y": 1, "limit": 100}, source=source)
    found = result["data"]["points"]
    xs = [p["x"] for p in found]
    assert result["data"]["total"] == 1000 and 100 <= len(found) <= 104
    assert min(xs) == 0 and max(xs) == 999 and max(p["y"] for p in found) == 999
    assert codes(result)["points_sampled"] == 1000 - len(found)


def test_boxplot(run):
    result = run("boxplot", {"column": 0}, source=one_column(OUTLIER_CELLS))
    [box] = result["data"]["boxes"]
    # q1 12.25 and q3 16.75: whiskers may reach 5.5 to 23.5
    assert (box["q1"], box["median"], box["q3"]) == (12.25, 14.5, 16.75)
    assert (box["whisker_low"], box["whisker_high"], box["max"]) == (10, 18, 100)
    assert box["outliers"] == 1 and box["examples"] == [{"row": 10, "value": 100}]


def test_boxplot_per_category(run):
    boxes = run("boxplot", {"column": SALES, "by": CITY})["data"]["boxes"]
    assert [(b["group"], b["count"], b["median"]) for b in boxes] == [
        ("Samarkand", 2, 350),
        ("Tashkent", 2, 150),
        (None, 1, 600),
    ]


SHAPES = [
    ("series", {"x": CITY, "measure": SUM, "limit": 2}),
    ("series", {"x": CITY, "split": PRODUCT, "measure": {"fn": "mean", "column": PRICE}}),
    ("series", {"x": {"column": DAY, "period": "week"}, "order": "category", "limit": 500}),
    ("series", {"x": QTY, "measure": {"fn": "median", "column": PRICE}, "limit": 50}),
    ("points", {"x": QTY, "y": PRICE, "split": PRODUCT, "limit": 200}),
    ("boxplot", {"column": PRICE, "by": CITY}),
    ("boxplot", {"column": QTY}),
]


@pytest.mark.parametrize(("operation", "parameters"), SHAPES)
def test_shapes_agree_on_both_backends(random_table, operation, parameters):
    inside = analytics.run(random_table, operation, parameters, limits=Limits(duckdb_cells=10**12))
    outside = analytics.run(random_table, operation, parameters, limits=Limits(duckdb_cells=0))
    _same(inside["data"], outside["data"])
    assert inside["warnings"] == outside["warnings"]

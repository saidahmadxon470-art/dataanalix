"""The independent verifier: known answers, corrupted results and the cases it must not hide."""

import copy
import json
import random

import pytest

from dataanalix_engine import analytics, verification
from dataanalix_engine.analytics import Limits, MemorySource
from dataanalix_engine.verification import stats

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
NOTHING = {"fn": "count"}
BY_MONTH = {"column": DAY, "period": "month"}


def shop() -> MemorySource:
    return MemorySource(NAMES, SHOP)


def run(source, operation, parameters, filters=(), **limits):
    result = analytics.run(source, operation, parameters, list(filters), Limits(**limits))
    stored = {k: result[k] for k in ("rows_total", "rows_used", "data")}
    return json.loads(json.dumps(stored))  # as it comes back from the database


def verify(source, operation, parameters, stored, filters=(), **limits):
    return verification.verify(
        source, operation, json.loads(json.dumps(parameters)), list(filters), stored,
        verification.Limits(**limits) if limits else None,
    )  # fmt: skip


def failing(report):
    return [c for c in report["checks"] if c["outcome"] == "failed"]


# --- the second implementation, against numbers worked out by hand --------------------------


def test_plain_python_statistics_match_known_values():
    data = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
    assert stats.total(data) == 40 and stats.mean(data) == 5
    assert stats.quantile(data, 0.5) == 4.5
    assert stats.quantile(data, 0.25) == 4.0 and stats.quantile(data, 0.75) == 5.5
    assert stats.variance(data) == pytest.approx(32 / 7)  # of a sample: divided by n - 1
    assert stats.std_dev(data) == pytest.approx((32 / 7) ** 0.5)
    assert stats.skewness([1.0, 2.0, 3.0, 4.0, 10.0]) == pytest.approx(
        1.69706, abs=1e-4
    )  # worked out by hand
    assert stats.correlation([1, 2, 3, 4], [2, 4, 6, 8]) == pytest.approx(1.0)
    assert stats.correlation([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert stats.correlation([1, 2, 3, 4], [1, 4, 9, 16], "spearman") == pytest.approx(1.0)
    assert stats.correlation([1, 2], [3, 4]) is None  # fewer than three pairs
    assert stats.correlation([1, 1, 1], [3, 4, 5]) is None  # one side does not vary
    assert stats.mean([]) is None and stats.total([]) is None and stats.variance([5.0]) is None


# --- every supported operation verifies against the engine, on both backends -----------------

CASES = [
    ("summary", {"columns": [CITY, QTY, SALES, DAY]}),
    ("frequency", {"column": CITY, "limit": 2}),
    ("aggregate", {"group_by": [CITY], "measures": [SUM, NOTHING], "sort_by": 0}),
    ("aggregate", {"group_by": [{"column": DAY, "period": "month"}], "measures": [SUM]}),
    ("aggregate", {"group_by": [], "measures": [SUM, {"fn": "mean", "column": PRICE}]}),
    ("ranking", {"category": CITY, "measure": SUM, "n": 2}),
    ("compare", {"column": CITY, "first": "Tashkent", "second": "Samarkand", "measure": SUM}),
    (
        "compare",
        {
            "column": DAY,
            "period": "month",
            "first": "2026-01",
            "second": "2026-02-15",
            "measure": SUM,
        },
    ),  # fmt: skip
    ("trend", {"column": DAY, "period": "month", "measure": SUM}),
    ("trend", {"column": DAY, "period": "day", "measure": {"fn": "mean", "column": SALES}}),
    ("trend", {"column": DAY, "period": "week"}),
    (
        "aggregate",
        {
            "group_by": [CITY, {"column": DAY, "period": "month"}],
            "measures": [
                {"fn": "mean", "column": SALES},
                SUM,
                NOTHING,
                {"fn": "unique", "column": PRODUCT},
                {"fn": "max", "column": PRICE},
            ],
        },
    ),
    (
        "aggregate",
        {"group_by": [{"column": DAY, "period": "day"}, CITY], "measures": [SUM], "limit": 2},
    ),
    (
        "aggregate",
        {
            "group_by": [CITY, {"column": DAY, "period": "day"}],
            "measures": [NOTHING, {"fn": "mean", "column": SALES}],
            "sort_by": 1,
            "limit": 1,
        },
    ),
    (
        "aggregate",
        {
            "group_by": [CITY, PRODUCT, {"column": DAY, "period": "month"}],
            "measures": [SUM],
            "sort_by": 0,
            "order": "asc",
        },
    ),
    ("correlation", {"columns": [QTY, PRICE, SALES]}),
    ("correlation", {"columns": [QTY, SALES], "method": "spearman"}),
    ("distribution", {"column": QTY}),
    ("distribution", {"column": PRICE, "bins": 3}),
]
FILTERS = [
    [],
    [{"column": CITY, "op": "eq", "value": "Tashkent"}],
    [{"column": QTY, "op": "gt", "value": "2"}],
    [{"column": CITY, "op": "eq", "value": "Nowhere"}],  # no row matches
]


@pytest.mark.parametrize("duck", [False, True])
@pytest.mark.parametrize(("operation", "parameters"), CASES)
@pytest.mark.parametrize("filters", FILTERS)
def test_correct_results_are_verified(operation, parameters, filters, duck):
    source = shop()
    stored = run(source, operation, parameters, filters, duckdb_cells=0 if duck else 10**12)
    report = verify(source, operation, parameters, stored, filters)
    assert report["status"] == "verified", report["checks"]
    assert all(c["outcome"] == "passed" for c in report["checks"])
    assert report["version"] == verification.VERSION and report["duration_ms"] >= 0


def random_table(seed: int, rows: int) -> MemorySource:
    r = random.Random(seed)
    data = [
        [
            r.choice(["A", "B", "a ", None]),
            None if r.random() < 0.1 else str(r.randint(-20, 90)),
            None if r.random() < 0.1 else f"{r.uniform(0, 9):.3f}",
            None if r.random() < 0.1 else f"2026-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}",
            r.choice(["x", "7", "n/a", None, "9"]),
        ]
        for _ in range(rows)
    ]
    return MemorySource(["k", "n", "f", "d", "mixed"], data)


@pytest.mark.parametrize("rows", [0, 1, 2, 9, 120])
def test_nulls_mixed_types_and_empty_tables_agree_with_the_engine(rows):
    source = random_table(rows + 1, rows)
    cases = [
        ("summary", {"columns": [0, 1, 2, 3, 4]}),
        ("aggregate", {"group_by": [0, 4], "measures": [{"fn": "sum", "column": 1},
                                                      {"fn": "mean", "column": 2},
                                                      {"fn": "median", "column": 1},
                                                      {"fn": "count", "column": 4}]}),
        ("ranking", {"category": 0, "measure": {"fn": "mean", "column": 2}, "n": 1}),
        ("trend", {"column": 3, "period": "quarter", "measure": {"fn": "mean", "column": 1}}),
        ("correlation", {"columns": [1, 2]}),
        ("distribution", {"column": 2}),
        ("frequency", {"column": 4}),
    ]  # fmt: skip
    for operation, parameters in cases:
        stored = run(source, operation, parameters)
        report = verify(source, operation, parameters, stored)
        assert report["status"] == "verified", (operation, rows, report["checks"])


def test_rounding_and_floating_point_noise_do_not_cause_false_alarms():
    source = MemorySource(["x"], [["0.1"], ["0.2"], ["0.3"]] * 7)  # 0.1 + 0.2 != 0.3 in floats
    for operation, parameters in (
        ("summary", {"columns": [0]}),
        ("distribution", {"column": 0, "bins": 4}),
        ("aggregate", {"group_by": [], "measures": [{"fn": "sum", "column": 0}]}),
    ):
        stored = run(source, operation, parameters)
        assert verify(source, operation, parameters, stored)["status"] == "verified"


# --- corrupted results are caught, and where --------------------------------------------------


def corrupted(operation, parameters, change, filters=()):
    source = shop()
    stored = run(source, operation, parameters, filters)
    change(stored)
    return verify(source, operation, parameters, stored, filters)


@pytest.mark.parametrize(
    ("operation", "parameters", "change", "path"),
    [
        ("summary", {"columns": [SALES]},
         lambda s: s["data"]["columns"][0].__setitem__("sum", 1601), "columns[4].sum"),
        ("summary", {"columns": [SALES]},
         lambda s: s["data"]["columns"][0].__setitem__("median", 350), "columns[4].median"),
        ("summary", {"columns": [SALES]},
         lambda s: s["data"]["columns"][0].__setitem__("missing", 0),
         "summary_counts_do_not_add_up"),
        ("aggregate", {"group_by": [CITY], "measures": [SUM]},
         lambda s: s["data"]["groups"][0]["values"].__setitem__(0, 999999), "groups[0].values[0]"),
        ("aggregate", {"group_by": [CITY], "measures": [SUM]},
         lambda s: s["data"]["totals"].__setitem__(0, 1), "totals[0]"),
        ("aggregate", {"group_by": [CITY], "measures": [SUM]},
         lambda s: s["data"].__setitem__("group_count", 9), "group_count"),
        ("aggregate", {"group_by": [BY_MONTH], "measures": [SUM]},
         lambda s: s["data"]["averages"][0].__setitem__("average", 320), "averages[0].average"),
        ("aggregate", {"group_by": [BY_MONTH], "measures": [SUM]},
         lambda s: s["data"]["averages"][0].__setitem__("periods", 4), "averages[0].periods"),
        ("aggregate", {"group_by": [BY_MONTH], "measures": [SUM]},
         lambda s: s["data"]["averages"][0].__setitem__("per", "day"), "averages[0].per"),
        ("aggregate", {"group_by": [BY_MONTH], "measures": [SUM, NOTHING]},
         lambda s: s["data"]["averages"].pop(), "averages.length"),
        ("aggregate", {"group_by": [CITY, BY_MONTH], "measures": [SUM]},
         lambda s: s["data"]["averages"].pop(), "averages.keys"),
        ("aggregate", {"group_by": [CITY, BY_MONTH], "measures": [SUM]},
         lambda s: s["data"]["averages"][0].__setitem__("key", ["Bukhara"]), "averages[0]"),
        ("aggregate", {"group_by": [CITY], "measures": [SUM]},
         lambda s: s["data"].__setitem__("averages", [{"per": "day", "average": 1}]), "averages"),
        ("trend", {"column": DAY, "period": "month", "measure": SUM},
         lambda s: s["data"]["averages"][0].__setitem__("average", 250), "averages[0].average"),
        ("frequency", {"column": CITY},
         lambda s: s["data"]["values"][0].__setitem__("count", 99),
         "frequency_counts_do_not_add_up"),
        ("ranking", {"category": CITY, "measure": SUM, "n": 2},
         lambda s: s["data"]["top"][0].__setitem__("result", 5), "top_not_sorted"),
        ("compare", {"column": CITY, "first": "Tashkent", "second": "Samarkand", "measure": SUM},
         lambda s: s["data"]["first"].__setitem__("result", 301), "first.result"),
        ("trend", {"column": DAY, "period": "month", "measure": SUM},
         lambda s: s["data"]["series"][1].__setitem__("result", 1), "series[1].result"),
        ("correlation", {"columns": [QTY, PRICE]},
         lambda s: s["data"]["pairs"][0].__setitem__("r", 0.5), "pairs[0].r"),
        ("distribution", {"column": QTY},
         lambda s: s["data"].__setitem__("mean", 10), "mean"),
        ("distribution", {"column": QTY},
         lambda s: s["data"]["histogram"][0].__setitem__("count", 4), "histogram_does_not_add_up"),
    ],
)  # fmt: skip
def test_a_changed_number_fails_verification_and_names_the_place(
    operation, parameters, change, path
):
    report = corrupted(operation, parameters, change)
    assert report["status"] == "failed"
    # Found by a recalculation (a path into the result) or sooner, by a self-contradiction.
    paths = [m["path"] for c in failing(report) for m in c["mismatches"]]
    assert any(path in p for p in paths), paths


BEST_DAYS = {"group_by": [CITY, {"column": DAY, "period": "day"}], "measures": [SUM], "sort_by": 0}


def test_an_average_that_is_not_among_the_best_is_no_answer_to_which_is_best():
    # Each number is right, only the best city is missing.
    others = run(shop(), "aggregate", BEST_DAYS)["data"]["averages"]
    for limit, shown in ((1, others[1:2]), (100, others[::-1])):
        report = corrupted(
            "aggregate",
            BEST_DAYS | {"limit": limit},
            lambda s, a=shown: s["data"].update(averages=a),
        )
        assert report["status"] == "failed"
        [found] = failing(report)
        assert {m["path"].split("[")[0] for m in found["mismatches"]} == {"averages.rank"}
    for said, path in (({"averages_order": "asc"}, "order"), ({"averages_count": 9}, "count")):
        report = corrupted("aggregate", BEST_DAYS, lambda s, said=said: s["data"].update(said))
        assert f"averages.{path}" in [m["path"] for m in failing(report)[0]["mismatches"]]


def test_an_older_engine_told_the_averages_by_name_and_is_still_right():
    every = run(shop(), "aggregate", BEST_DAYS)["data"]["averages"]

    def by_name(stored):
        stored["data"].pop("averages_order")
        stored["data"]["averages"] = sorted(every, key=lambda one: one["key"])[:1]

    assert corrupted("aggregate", BEST_DAYS | {"limit": 1}, by_name)["status"] == "verified"


def test_a_result_of_an_older_engine_has_no_averages_and_is_still_right():
    for operation, parameters in (
        ("aggregate", {"group_by": [BY_MONTH], "measures": [SUM]}),
        ("trend", {**BY_MONTH, "measure": SUM}),
    ):
        report = corrupted(operation, parameters, lambda s: s["data"].pop("averages"))
        assert report["status"] == "verified", report["checks"]


@pytest.mark.parametrize(
    ("operation", "parameters"),
    [
        ("frequency", {"column": 0}),
        ("aggregate", {"group_by": [0], "measures": [{"fn": "sum", "column": 1}]}),
        ("aggregate", {"group_by": [0, {"column": 2, "period": "day"}],
                       "measures": [{"fn": "sum", "column": 1}]}),
        ("ranking", {"category": 0, "measure": {"fn": "sum", "column": 1}}),
        ("compare", {"column": 0, "first": "Choy", "second": "Un " * 100 + "1",
                     "measure": {"fn": "sum", "column": 1}}),
    ],
)  # fmt: skip
def test_a_name_that_is_cut_is_still_the_same_name(operation, parameters):
    rows = [["Un " * 100 + "1", "20", "2026-10-01"], ["Choy", "5", "2026-10-02"]]
    source = MemorySource(["good", "money", "day"], rows)
    report = verify(source, operation, parameters, run(source, operation, parameters))
    assert report["status"] == "verified", report["checks"]


def test_the_mismatch_shows_the_expected_and_the_stored_number():
    report = corrupted(
        "summary", {"columns": [SALES]}, lambda s: s["data"]["columns"][0].__setitem__("sum", 1601)
    )
    mismatch = failing(report)[0]["mismatches"][0]
    assert mismatch["expected"] == 1600 and mismatch["actual"] == 1601
    assert report["reason"] == "mismatch"


def test_a_result_that_contradicts_itself_fails_without_needing_the_data():
    def flip(stored):
        stored["data"]["histogram"][0]["count"] = 4

    report = corrupted("distribution", {"column": QTY}, flip)
    assert report["status"] == "failed"
    assert [c["name"] for c in failing(report)] == ["internal_consistency"]
    assert not any(c["kind"] == "recompute" for c in report["checks"])  # not even recalculated


def test_changed_row_counts_and_a_dropped_group_are_caught():
    assert (
        corrupted("frequency", {"column": CITY}, lambda s: s.__setitem__("rows_used", 5))["status"]
        == "failed"
    )
    assert (
        corrupted("frequency", {"column": CITY}, lambda s: s.__setitem__("rows_total", 9))["status"]
        == "failed"
    )

    def drop(stored):
        del stored["data"]["groups"][1]

    report = corrupted("aggregate", {"group_by": [CITY], "measures": [SUM]}, drop)
    assert report["status"] == "failed"
    assert any(m["path"] == "groups.length" for c in failing(report) for m in c["mismatches"])


def test_a_result_computed_with_other_filters_is_caught():
    source = shop()
    stored = run(source, "aggregate", {"group_by": [], "measures": [SUM]})
    other = [{"column": CITY, "op": "eq", "value": "Tashkent"}]
    report = verify(source, "aggregate", {"group_by": [], "measures": [SUM]}, stored, other)
    assert report["status"] == "failed"  # the stored numbers are of the whole table


def test_the_wrong_dataset_is_caught():
    stored = run(shop(), "summary", {"columns": [SALES]})
    different = MemorySource(NAMES, SHOP + [["Khiva", "pear", "7", "70", "700", "2026-05-01"]])
    report = verify(different, "summary", {"columns": [SALES]}, stored)
    assert report["status"] == "failed"
    assert failing(report)[0]["code"] == "row_counts_do_not_match_the_file"


def test_malformed_results_and_parameters_fail_safely():
    source = shop()
    stored = run(source, "summary", {"columns": [SALES]})
    broken = copy.deepcopy(stored)
    del broken["data"]["columns"][0]["sum"]
    assert verify(source, "summary", {"columns": [SALES]}, broken)["status"] == "failed"
    for bad in ({}, {"data": "text"}, {"data": None, "rows_used": 1, "rows_total": 6}):
        assert verify(source, "summary", {"columns": [SALES]}, bad)["status"] == "failed"
    for params in ({}, {"columns": [99]}, {"columns": "x"}):
        assert verify(source, "summary", params, stored)["status"] == "failed"
    bad_filter = [{"column": 99, "op": "eq", "value": "x"}]
    assert verify(source, "summary", {"columns": [SALES]}, stored, bad_filter)["status"] == "failed"
    not_a_number = copy.deepcopy(stored)
    not_a_number["data"]["columns"][0]["sum"] = float("inf")
    assert verify(source, "summary", {"columns": [SALES]}, not_a_number)["status"] == "failed"


PER_PRODUCT = {"numerator": SUM, "denominator": {"fn": "unique", "column": PRODUCT}}


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {"group_by": CITY},
        {"group_by": BY_MONTH},
        {"group_by": [CITY], "order": "desc", "limit": 2},
        {"group_by": [BY_MONTH, CITY], "order": "asc"},
        {"denominator": {"fn": "sum", "column": PRICE}, "group_by": [PRODUCT]},
        {"denominator": NOTHING, "group_by": [CITY]},
    ],
)
def test_one_measure_by_another_is_divided_again(parameters):
    source, parameters = shop(), PER_PRODUCT | parameters
    stored = run(source, "ratio", parameters)
    assert verify(source, "ratio", parameters, stored)["status"] == "verified"
    for change in (
        lambda data: data["overall"].update(ratio=data["overall"]["ratio"] + 1),
        lambda data: data["overall"].update(denominator=7),
        lambda data: data["groups"] and data["groups"][0].update(ratio=1),
        lambda data: data["groups"] and data["groups"].pop(),
        lambda data: data["groups"] and data.update(group_count=99),
    ):
        broken = copy.deepcopy(stored)
        change(broken["data"])
        if broken != stored:
            assert verify(source, "ratio", parameters, broken)["status"] == "failed"
    older = copy.deepcopy(stored)  # one that did not say how many groups there are
    del older["data"]["group_count"]
    assert verify(source, "ratio", parameters, older)["status"] == "verified"


def test_a_ratio_that_is_not_among_the_best_is_found():
    source = shop()
    best = PER_PRODUCT | {"group_by": [CITY], "order": "desc", "limit": 1}
    by_name = run(source, "ratio", PER_PRODUCT | {"group_by": [CITY], "limit": 1})
    assert by_name["data"]["groups"][0]["key"] == ["Bukhara"]
    report = verify(source, "ratio", best, by_name)
    assert report["status"] == "failed"
    assert run(source, "ratio", best)["data"]["groups"][0]["key"] == [None]  # 600 without a city


# --- what cannot be checked is never reported as checked --------------------------------------


@pytest.mark.parametrize(
    ("operation", "parameters"),
    [
        ("crosstab", {"rows": CITY, "columns": PRODUCT}),
        ("outliers", {"column": SALES}),
    ],
)
def test_an_operation_without_a_second_implementation_is_unverified(operation, parameters):
    source = shop()
    result = analytics.run(source, operation, parameters)
    stored = {k: result[k] for k in ("rows_total", "rows_used")} | {"data": result["data"]}
    stored = json.loads(json.dumps(stored))
    report = verify(source, operation, parameters, stored)
    assert report["status"] == "unverified" and report["reason"] == "unsupported_operation"
    assert not any(c["outcome"] == "passed" and c["kind"] == "recompute" for c in report["checks"])


def test_a_table_over_the_limit_and_a_timeout_are_unverified_not_verified():
    source = shop()
    stored = run(source, "summary", {"columns": [SALES]})
    big = verify(source, "summary", {"columns": [SALES]}, stored, max_cells=5)
    assert big["status"] == "unverified" and big["reason"] == "too_large"
    slow = verify(source, "summary", {"columns": [SALES]}, stored, seconds=-1)
    assert slow["status"] == "unverified" and slow["reason"] == "timeout"
    # The cheap checks that need no data still ran, and passed.
    assert [c["outcome"] for c in big["checks"] if c["kind"] == "consistency"] == ["passed"] * 2


def test_an_unverified_result_with_a_contradiction_is_still_a_failure():
    source = shop()
    stored = run(source, "distribution", {"column": QTY})
    stored["data"]["histogram"][0]["count"] = 4
    report = verify(source, "distribution", {"column": QTY}, stored, max_cells=1)
    assert report["status"] == "failed"


def test_numbers_beyond_exact_float_range_are_only_partly_verified():
    source = MemorySource(
        ["big"], [["9007199254740993"], ["9007199254740995"], ["9007199254740999"]]
    )
    stored = run(source, "summary", {"columns": [0]})
    report = verify(source, "summary", {"columns": [0]}, stored)
    assert report["status"] == "partially_verified" and report["reason"] == "precision_limited"
    assert [c["outcome"] for c in report["checks"] if c["name"] == "recompute.rows"] == ["passed"]
    stored["data"]["columns"][0]["sum"] *= 1.01  # but a real change is still a failure
    assert verify(source, "summary", {"columns": [0]}, stored)["status"] == "failed"


def test_it_never_changes_the_source():
    source = shop()
    before = [list(r) for r in source._rows]
    stored = run(source, "summary", {"columns": [SALES]})
    verify(source, "summary", {"columns": [SALES]}, stored)
    assert [list(r) for r in source._rows] == before


# --- the duplicate count of a profile ---------------------------------------------------------


def test_duplicate_rows_are_counted_again_and_a_wrong_count_fails():
    rows = [["a", "1"], ["a", "1"], ["b", "2"], ["a", "1"], [None, "3"], ["", "3"]]
    source = MemorySource(["k", "v"], rows)  # missing and empty are the same when comparing rows
    right = {"rows": 6, "duplicate_rows": 3, "duplicate_percent": 50.0}
    assert verification.verify_profile(source, right)["status"] == "verified"
    wrong = right | {"duplicate_rows": 2}
    report = verification.verify_profile(source, wrong)
    assert report["status"] == "failed" and failing(report)[0]["mismatches"][0]["path"] == (
        "duplicate_rows"
    )
    assert (
        verification.verify_profile(source, right, verification.Limits(max_cells=1))["status"]
        == "unverified"
    )
    assert verification.verify_profile(source, {})["status"] == "failed"
    empty = MemorySource(["k"], [])
    zero = {"rows": 0, "duplicate_rows": 0, "duplicate_percent": 0.0}
    assert verification.verify_profile(empty, zero)["status"] == "verified"


def test_how_many_rows_a_list_found_is_counted_again():
    source = shop()
    result = analytics.run(source, "rows", {"columns": [CITY]})
    totals = {k: result[k] for k in ("rows_total", "rows_used")}
    kept = {"columns": result["data"]["columns"], "matched": result["data"]["matched"]}
    stored = json.loads(json.dumps(totals | {"data": kept}))
    assert verify(source, "rows", {"columns": [CITY]}, stored)["status"] == "verified"
    stored["data"]["matched"] += 1
    assert verify(source, "rows", {"columns": [CITY]}, stored)["status"] == "failed"

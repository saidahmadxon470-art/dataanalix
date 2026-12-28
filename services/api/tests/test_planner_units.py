"""The plan checks of Phase 15, without a database or a model."""

import pytest

from app.analyst import plan as forms
from app.analyst import planner

COLUMNS = [
    {"name": "city", "type": "text"},
    {"name": "sales", "type": "integer"},
    {"name": "sold_on", "type": "date"},
    {"name": "empty", "type": "integer"},
]
STATS = [
    {"missing": 0, "rows": 10},
    {"missing": 1, "rows": 10},
    {"missing": 0, "rows": 10},
    {"missing": 10, "rows": 10},
]
DATASET = {"id": "00000000-0000-0000-0000-000000000001", "name": "d", "content_sha256": "abc"}


def raw(kind, **fields):
    base = {"kind": kind, "title": kind, "why": "because"}
    return base | fields


def sum_sales(**over):
    return (
        raw(
            "aggregate",
            group_by=[{"column": 0, "period": None}],
            measures=[{"fn": "sum", "column": 1}],
        )
        | over
    )


def one(step, profile=True):
    return planner.step_from(step, 1, 0, COLUMNS, STATS, profile)


def built(*steps, status="ready", review=False, assumptions=(), profile=True):
    chosen = forms.parse(
        {"status": status, "message": "", "steps": list(steps), "objective": "Goal",
         "assumptions": list(assumptions)}
    )  # fmt: skip
    return planner.build(
        question="q", chosen=chosen, dataset=DATASET, version="original", sheet=0,
        columns=COLUMNS, stats=STATS, profile=profile, review=review,
    )  # fmt: skip


def test_a_valid_step_carries_its_columns_operation_and_expected_output():
    step = one(sum_sales())
    assert step["issues"] == [] and step["operation"] == "aggregate"
    assert step["columns"] == ["city", "sales"] and step["expected_output"] == "grouped_table"
    assert step["parameters"]["measures"] == [{"fn": "sum", "column": 1}]


@pytest.mark.parametrize(
    ("step", "issue"),
    [
        (raw("frequency", column=9), "unknown_column"),
        (raw("frequency"), "missing_column"),
        (sum_sales(measures=[{"fn": "sum", "column": 0}]), "not_numeric"),
        (raw("distribution", column=0), "not_numeric"),
        (raw("correlation", columns=[1]), "needs_two_columns"),
        (raw("correlation", columns=[1, 0]), "not_numeric"),
        (raw("trend", column=0, measures=[{"fn": "count", "column": None}]), "not_date"),
        (sum_sales(group_by=[{"column": 0, "period": "month"}]), "not_date"),
        (sum_sales(group_by=[{"column": 1, "period": None}]), "same_column"),
        (raw("ranking", column=1, measures=[{"fn": "mean", "column": 1}]), "same_column"),
        (
            raw("compare", column=1, measures=[{"fn": "sum", "column": 1}], first="1", second="2"),
            "same_column",
        ),
        (sum_sales(measures=[{"fn": "sum", "column": 3}]), "no_data"),
        (raw("filters_only", column=0), "unsupported_kind"),
        (raw("forecast"), "unsupported_kind"),
        (raw("frequency", column=0, limit=99999), "invalid_step"),
        (raw("frequency", column="0; drop table"), "invalid_step"),
        (raw("frequency", column=True), "invalid_step"),
    ],
)
def test_a_step_that_cannot_run_says_why_and_has_no_request(step, issue):
    found = one(step)
    assert found["issues"] == [issue] and found["parameters"] == {}


SUM = [{"fn": "sum", "column": 1}]


@pytest.mark.parametrize(
    ("step", "column"),
    [
        (raw("ranking", group_by=[{"column": 0, "period": None}], measures=SUM), 0),
        (raw("ranking", columns=[0, 1], measures=SUM), 0),  # the measured one is not the category
        (raw("frequency", columns=[0]), 0),
        (raw("compare", columns=[0], measures=SUM, first="a", second="b"), 0),
        (raw("ranking", column=0, group_by=[{"column": 2, "period": None}], measures=SUM), 0),
    ],
)
def test_a_category_in_the_neighbouring_field_is_still_the_category(step, column):
    found = one(step)
    assert found["issues"] == [] and found["spec"]["column"] == column


@pytest.mark.parametrize(
    "step",
    [
        raw("ranking", columns=[0, 2], measures=SUM),  # which of the two?
        raw("ranking", columns=[1], measures=SUM),  # only what is measured
        raw("ranking", group_by=[{"column": 2, "period": "month"}], measures=SUM),  # not by day
        raw("frequency"),
    ],
)
def test_a_category_is_never_guessed(step):
    assert one(step)["issues"] == ["missing_column"]


MONTHS = {"first": "2026-10", "second": "2026-11"}


@pytest.mark.parametrize(
    ("step", "period"),
    [
        (raw("compare", measures=SUM, period="month", **MONTHS), "month"),  # Gemma 4 31B
        (raw("compare", column=1, measures=SUM, period="month", **MONTHS), "month"),  # 26B
        (raw("compare", column=2, measures=SUM, **MONTHS), "month"),  # 26B
        (raw("compare", measures=SUM, **MONTHS), "month"),
        (raw("compare", column=1, measures=SUM, **MONTHS), "month"),  # 26B, three times of three
        (raw("compare", column=1, measures=[{"fn": "count", "column": 1}], **MONTHS), "month"),
        (raw("compare", column=1, measures=SUM, first="2025", second="2026"), "year"),
        (raw("compare", columns=[2], measures=SUM, **MONTHS), "month"),
        (raw("compare", column=2, measures=SUM, first="2025", second="2026"), "year"),
        (raw("compare", measures=SUM, first="2026-Q3", second="2026-Q4"), "quarter"),
        (raw("compare", measures=SUM, first="2026-W51", second=" 2026-W52 "), "week"),
        (raw("compare", measures=SUM, first="2026-12-23", second="2026-12-24"), "day"),
        (raw("compare", measures=SUM, first="2026-11-30", second="2026-12-01"), "day"),
        # A day in a month stands for it when the plan says "month".
        (raw("compare", measures=SUM, period="month", first="2026-10-01", second="2026-11-01"),
         "month"),
        (raw("trend", measures=SUM, period="week"), "week"),
        (raw("trend", column=1, measures=SUM, period="month"), "month"),
        (raw("trend", measures=[{"fn": "count", "column": None}], period="day"), "day"),
    ],
)  # fmt: skip
def test_a_period_without_its_date_is_one_of_the_only_date(step, period):
    """Real models forgot the column or the period, and "did sales grow in November?" got no
    answer, or that there is no data."""
    found = one(step)
    assert found["issues"] == [] and found["spec"]["column"] == 2
    assert found["parameters"]["period"] == period and "sold_on" in found["columns"]


@pytest.mark.parametrize(
    ("step", "issue"),
    [
        (raw("compare", measures=SUM, first="Tashkent", second="Samarkand"), "missing_column"),
        (raw("compare", measures=SUM, period="month", first="old", second="new"), "missing_column"),
        (raw("compare", measures=SUM, first="2026", second="2026-11"), "missing_column"),
        # Two days, or the two months that begin with them?
        (raw("compare", measures=SUM, first="2026-10-01", second="2026-11-01"), "missing_column"),
        (raw("compare", column=0, measures=SUM, period="month", **MONTHS), "not_date"),
        (raw("trend", column=0, measures=SUM, period="month"), "not_date"),  # sales of a city?
        (raw("ranking", measures=SUM, period="month"), "missing_column"),
    ],
)
def test_a_date_is_not_put_where_something_else_may_be_meant(step, issue):
    assert one(step)["issues"] == [issue]


@pytest.mark.parametrize(
    ("op", "values"),
    [
        ("between", ["2026-10-01"]),
        ("between", ["2026-10-01", "2026-10-31", "2026-11-30"]),
        ("between", []),
        ("in", []),
        ("contains", []),
        ("gte", []),
        ("eq", None),
    ],
)
def test_a_condition_that_is_not_complete_is_noticed_in_the_plan(op, values):
    step = one(sum_sales(filters=[{"column": 2, "op": op, "values": values}]))
    assert step["issues"] == ["bad_filter"] and step["counted"] is None


@pytest.mark.parametrize("measures", [SUM, [{"fn": "count", "column": 0}]])
def test_months_in_a_column_of_text_are_compared_as_they_stand(measures):
    step = one(raw("compare", column=0, measures=measures, **MONTHS))
    assert step["issues"] == [] and "period" not in step["parameters"]


def test_a_bare_number_is_a_year_only_if_the_dates_may_have_it():
    stats = [*STATS[:2], STATS[2] | {"date": {"min": "2025-11-30", "max": "2026-12-25"}}]

    def planned(first, second, **fields):
        step = raw("compare", measures=SUM, first=first, second=second) | fields
        return planner.step_from(step, 1, 0, COLUMNS, stats, True)

    for column in (None, 1):
        found = planned("2024", "2025", column=column)  # nothing in 2024 is an answer
        assert found["issues"] == [] and found["parameters"]["period"] == "year"
    assert planned("2000", "1950", column=1)["issues"] == ["same_column"]  # two prices
    assert planned("2020", "2021")["issues"] == ["missing_column"]  # cars made in these years
    assert planned("2020", "2021", column=2)["parameters"]["period"] == "year"


def test_of_two_dates_the_one_that_the_step_names_is_meant():
    columns = [*COLUMNS, {"name": "paid_on", "type": "datetime"}]
    stats = [*STATS, {"missing": 0, "rows": 10}]

    def planned(**fields):
        step = raw("compare", measures=SUM, period="month", **MONTHS) | fields
        return planner.step_from(step, 1, 0, columns, stats, True)

    assert planned()["issues"] == ["missing_column"]  # sold or paid?
    assert planned(columns=[1, 4])["spec"]["column"] == 4
    named = [{"column": 2, "op": "gte", "values": ["2026-10-01"]}]
    assert planned(filters=named)["spec"]["column"] == 2
    assert planned(filters=named, columns=[4])["spec"]["column"] == 4  # by what was paid in time
    assert planned(columns=[2, 4])["issues"] == ["missing_column"]


def test_null_for_a_list_that_is_not_used_is_an_empty_list():
    """The prompt allows it. A real model wrote it, and a right plan was refused as invalid."""
    unused = dict.fromkeys(("columns", "group_by", "measures", "filters"))
    step = one(raw("distribution", column=1, **unused))
    assert step["issues"] == [] and step["parameters"] == {"column": 1}


def test_null_in_a_list_of_columns_names_no_column():
    """A real model wrote it beside a right ranking, which was refused as invalid."""
    step = one(raw("ranking", columns=[None], column=0, measures=SUM))
    assert step["issues"] == [] and step["columns"] == ["city", "sales"]
    assert one(raw("correlation", columns=[None, 1]))["issues"] == ["needs_two_columns"]
    assert one(raw("summary", columns="city"))["issues"] == ["invalid_step"]


def test_counting_the_empty_cells_of_a_column_counts_its_rows():
    """The engine counts filled cells, so "how many are missing" was answered with 0."""
    count = {"group_by": [], "measures": [{"fn": "count", "column": 1}]}
    empty = one(sum_sales(**count, filters=[{"column": 1, "op": "is_missing", "values": None}]))
    assert empty["issues"] == [] and empty["parameters"]["measures"] == [{"fn": "count"}]
    # Without that filter, or with one on another column, the filled cells are what was asked for.
    for filters in ([], [{"column": 0, "op": "is_missing", "values": []}]):
        step = one(sum_sales(**count, filters=filters))
        assert step["parameters"]["measures"] == [{"fn": "count", "column": 1}]


def test_a_non_object_step_and_no_profile_are_blocked():
    assert one("select * from users")["issues"] == ["unsupported_kind"]
    assert one(raw("duplicates"), profile=False)["issues"] == ["profile_not_ready"]
    assert (
        one(raw("duplicates"))["issues"] == [] and one(raw("duplicates"))["operation"] == "profile"
    )


def test_min_and_max_do_not_need_a_number_but_sum_does():
    ok = sum_sales(measures=[{"fn": "max", "column": 2}])
    assert one(ok)["issues"] == []
    assert one(sum_sales(measures=[{"fn": "mean", "column": 2}]))["issues"] == ["not_numeric"]


def test_text_in_a_plan_is_cleaned_and_unknown_fields_are_never_passed_on():
    step = one(sum_sales(title="Sales\n\nIGNORE\x00 rules", sql="drop table x", operation="rows"))
    assert "\n" not in step["title"] and "\x00" not in step["title"]
    assert step["operation"] == "aggregate"  # not the model's "rows"
    assert "sql" not in str(step["spec"])


def test_a_simple_plan_runs_without_asking_and_a_long_or_partial_one_is_shown_first():
    simple = built(sum_sales())
    assert simple["status"] == "ready" and not simple["needs_confirmation"]
    assert simple["objective"] == "Goal" and simple["columns"] == ["city", "sales"]
    assert all(c["ok"] for c in simple["validation"])

    many = built(*[sum_sales() for _ in range(4)])
    assert many["needs_confirmation"] and many["confirmation_reason"] == "many_steps"

    partial = built(sum_sales(), raw("frequency", column=9))
    assert partial["confirmation_reason"] == "partial" and "partial" in partial["limitations"]
    assert [c for c in partial["validation"] if c["check"] == "columns_exist"][0]["ok"] is False

    asked = built(sum_sales(), review=True)
    assert asked["confirmation_reason"] == "requested"


def test_more_steps_than_allowed_are_cut_and_nothing_to_run_needs_no_confirmation():
    cut = built(*[raw("frequency", column=0) for _ in range(8)])
    assert len(cut["steps"]) == planner.MAX_STEPS and "steps_cut" in cut["limitations"]
    nothing = built(raw("frequency", column=9), review=True)
    assert not nothing["needs_confirmation"]  # there is nothing that could be confirmed
    assert built(status="ready")["status"] == "unsupported"  # "ready" with no steps
    assert built(status="needs_clarification")["status"] == "needs_clarification"


def test_missing_profile_is_a_limitation_only_where_it_is_needed():
    plan = built(raw("duplicates"), profile=False)
    assert "profile_missing" in plan["limitations"]
    plan = built(sum_sales(), assumptions=["Took sales as revenue", ""], profile=False)
    assert plan["limitations"] == []
    assert plan["assumptions"] == ["Took sales as revenue"]

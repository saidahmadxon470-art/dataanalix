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
        (sum_sales(measures=[{"fn": "sum", "column": 3}]), "no_data"),
        (raw("filters_only", column=0), "unsupported_kind"),
        (raw("rows"), "unsupported_kind"),
        (raw("frequency", column=0, limit=99999), "invalid_step"),
        (raw("frequency", column="0; drop table"), "invalid_step"),
        (raw("frequency", column=True), "invalid_step"),
    ],
)
def test_a_step_that_cannot_run_says_why_and_has_no_request(step, issue):
    found = one(step)
    assert found["issues"] == [issue] and found["parameters"] == {}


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


def test_missing_profile_is_a_limitation_and_assumptions_are_kept_short():
    plan = built(sum_sales(), assumptions=["Took sales as revenue", ""], profile=False)
    assert "profile_missing" in plan["limitations"]
    assert plan["assumptions"] == ["Took sales as revenue"]

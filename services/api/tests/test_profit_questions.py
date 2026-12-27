"""Questions about profit and loss, without a model: the plans are those that models wrote."""

import json

import pytest

from app.analyst import context, planner, profit
from app.analyst import plan as forms

DATE, GOODS, SALES, COST, PROFIT = range(5)
PLAIN = [
    {"name": "Sana", "type": "date"},
    {"name": "Mahsulot", "type": "text"},
    {"name": "Summa", "type": "integer"},
    {"name": "Tannarx", "type": "integer"},
]
WHOLE = [*PLAIN[:2], PLAIN[2] | {"role": "sales"}, PLAIN[3]]
WHOLE += [{"name": "Foyda (Summa − Tannarx)", "type": "decimal", "role": "profit"}]
STATS = [{"missing": 0, "rows": 9}] * 5
LOSS = "Which products were sold at a loss?"


@pytest.mark.parametrize(
    ("question", "asked", "only_loss"),
    [
        ("Eng foydali 3 ta mahsulot qaysi?", True, False),
        ("noyabrda qancha foyda qildim", True, False),
        ("фойда қанча бўлди", True, False),
        ("Какой филиал самый прибыльный?", True, False),
        ("What is the profit margin by branch?", True, False),
        ("Qaysi mollar zarariga sotilyapti?", True, True),
        ("қайси маҳсулот зиён келтиряпти", True, True),
        ("minusga ishlayapmizmi", True, True),
        ("Какие товары продаются в убыток?", True, True),
        ("Что продаём себе в минус?", True, True),
        (LOSS, True, True),
        ("Are there goods that lose money?", True, True),
        ("Qancha foyda va qancha zarar?", True, False),
        # Words that only look like them.
        ("foydalanuvchilar soni nechta", False, False),
        ("Clickdan foydalangan mijozlar qancha oldi", False, False),
        ("Lost customers by month", False, False),
        ("Summa minus chegirma", False, False),
        ("Eng ko'p sotilgan mahsulot", False, False),
        ("Сколько продали в ноябре?", False, False),
    ],
)
def test_words_about_profit_are_known_in_every_language(question, asked, only_loss):
    assert (profit.asked(question), profit.only_loss(question)) == (asked, only_loss)


def planned(question, *steps, columns=WHOLE):
    chosen = forms.parse(
        {"status": "ready", "message": "", "objective": "", "assumptions": [], "names": [],
         "steps": [{"title": "T", "why": "", **step} for step in steps]}
    )  # fmt: skip
    built = planner.build(
        question=question, chosen=chosen, version="original", sheet=0, columns=columns,
        dataset={"id": "a", "name": "Shop", "content_sha256": "0"}, stats=STATS, profile=True,
        review=False,
    )  # fmt: skip
    assert [step["issues"] for step in built["steps"]] == [[]] * len(steps)
    return [step["parameters"] for step in built["steps"]]


def total(column, fn="sum"):
    return {"fn": fn, "column": column}


BY_GOODS = {
    "kind": "aggregate", "group_by": [{"column": GOODS, "period": None}], "order": "desc",
    "limit": 5,
}  # fmt: skip


def test_a_plan_that_took_sales_for_profit_is_mended():
    # What a model planned: all goods by their sales.
    [step] = planned(LOSS, BY_GOODS | {"measures": [total(SALES), {"fn": "count"}]})
    assert step["measures"] == [total(PROFIT), total(SALES), {"fn": "count"}]
    assert (step["sort_by"], step["order"]) == (0, "asc")  # what loses most comes first
    [step] = planned("Eng foydali mahsulotlar", BY_GOODS | {"measures": [total(SALES)]})
    assert step["measures"] == [total(PROFIT), total(SALES)] and step["order"] == "desc"


def test_a_step_with_room_for_one_measure_gets_the_profit():
    ask = "Прибыль по месяцам"
    [step] = planned(
        ask, {"kind": "trend", "column": DATE, "period": "month", "measures": [total(SALES)]}
    )
    assert step["measure"] == total(PROFIT)
    [step] = planned(ask, {"kind": "summary", "columns": [SALES]})
    assert step["columns"] == [PROFIT, SALES]


@pytest.mark.parametrize(
    ("question", "step"),
    [
        # The profit is read already, also by a condition.
        ("Foyda va savdo", BY_GOODS | {"measures": [total(PROFIT)]}),
        (LOSS, BY_GOODS | {"measures": [total(SALES)],
                           "filters": [{"column": PROFIT, "op": "lt", "values": ["0"]}]}),
        # Nobody asked about profit.
        ("Eng ko'p sotilgan mahsulotlar", BY_GOODS | {"measures": [total(SALES)]}),
        ("Clickdan foydalanganlar", BY_GOODS | {"measures": [total(SALES)]}),
        # Something else was counted, and what was meant is not certain.
        (LOSS, BY_GOODS | {"measures": [{"fn": "count", "column": None}]}),
        (LOSS, BY_GOODS | {"measures": [total(COST)]}),
    ],
)  # fmt: skip
def test_other_plans_stay_as_they_are(question, step):
    [found] = planned(question, step)
    asked = [{k: v for k, v in m.items() if v is not None} for m in step["measures"]]
    assert found["measures"] == asked and found["order"] == "desc"


def test_a_table_without_a_profit_is_planned_and_told_as_before():
    [step] = planned(LOSS, BY_GOODS | {"measures": [total(SALES)]}, columns=PLAIN)
    assert step["measures"] == [total(SALES)]

    def told(columns):
        sheets = [{"name": "Sheet", "rows": 9}]
        return context.build({"name": "Shop"}, sheets, 0, columns, None)["columns"]

    assert "about" not in json.dumps(told(PLAIN)) and "role" not in json.dumps(told(WHOLE))
    assert [column.get("about") for column in told(WHOLE)] == [None] * 4 + [profit.ABOUT]

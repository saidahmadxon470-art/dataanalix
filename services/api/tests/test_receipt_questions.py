"""Questions about the average receipt, without a model: the plans are those that models wrote."""

import pytest

from app.analyst import average, context, counted, planner, receipts, service
from app.analyst import plan as forms
from app.dashboard import columns as roles

DATE, RECEIPT, GOODS, BRANCH, PIECES, SALES, PROFIT = range(7)
COLUMNS = [
    {"name": "Sana", "type": "date"},
    {"name": "Chek", "type": "integer", "role": "receipt"},
    {"name": "Mahsulot", "type": "text"},
    {"name": "Filial", "type": "text"},
    {"name": "Soni", "type": "integer", "role": "quantity"},
    {"name": "Summa", "type": "integer", "role": "sales"},
    {"name": "Foyda (Summa − Tannarx)", "type": "decimal", "role": "profit"},
]
STATS = [{"missing": 0, "rows": 9}] * 9
HOW_MUCH = "O'rtacha chek qancha?"
BY_MONTH = "O'rtacha chek oylar bo'yicha qanday o'zgardi?"
BEST = "Qaysi filialda o'rtacha chek eng katta?"
MONTHS = {"column": DATE, "period": "month"}
BRANCHES = {"column": BRANCH, "period": None}


@pytest.mark.parametrize(
    ("question", "asked"),
    [
        (HOW_MUCH, True),
        (BY_MONTH, True),
        ("ўртача чек қанча", True),
        ("ortacha chekimiz qancha", True),
        ("Bitta buyurtmaning o'rtacha summasi", True),
        ("Каков средний чек по филиалам?", True),
        ("средняя сумма заказа", True),
        ("Средняя сумма покупки", True),
        ("average receipt by month", True),
        ("What is our average order value?", True),
        ("Kuniga o'rtacha chek qancha?", True),
        # No average, of something else, or by people.
        ("Nechta chek bor?", False),
        ("Kuniga o'rtacha savdo qancha?", False),
        ("O'rtacha narx qancha?", False),
        ("Bir mijoz o'rtacha qancha xarid qiladi?", False),
        ("Средняя покупка одного клиента", False),
        ("Har bir buyurtmachi o'rtacha qancha oladi?", False),
        ("How do average sales look? Check it", False),
    ],
)
def test_the_average_receipt_is_known_in_every_language(question, asked):
    assert receipts.asked(question) is asked
    assert not asked or average.asked(question) == set()  # never the average of a day as well


def test_how_many_goods_there_are_on_a_receipt_is_not_about_money():
    for question in ("Bitta chekda o'rtacha nechta tovar bor?", "Сколько товаров в среднем в чеке?",
                     "How many goods are there in an average receipt?"):  # fmt: skip
        assert receipts.asked(question) and not receipts.of_money(question)
    for question in (HOW_MUCH, "Сколько в среднем составляет чек?"):
        assert receipts.of_money(question)


def planned(question, *steps, columns=COLUMNS):
    chosen = forms.parse(
        {"status": "ready", "message": "", "objective": "", "assumptions": [], "names": [],
         "steps": [{"title": "T", "why": "", **step} for step in steps]}
    )  # fmt: skip
    return planner.build(
        question=question, chosen=chosen, version="original", sheet=0, columns=columns,
        dataset={"id": "a", "name": "Shop", "content_sha256": "0"}, stats=STATS, profile=True,
        review=False,
    )["steps"]  # fmt: skip


def of(fn, column=None):
    return [{"fn": fn, "column": column}]


def divided(step, column=SALES):
    assert (step["operation"], step["issues"]) == ("ratio", [])
    asked = step["parameters"]
    assert asked["numerator"] == {"fn": "sum", "column": column}
    assert asked["denominator"] == {"fn": "unique", "column": RECEIPT}
    assert step["counted"]["average"] == "receipt"
    return asked.get("group_by"), asked.get("order"), asked["limit"]


@pytest.mark.parametrize("column", [SALES, RECEIPT])
@pytest.mark.parametrize(
    ("question", "step", "told"),
    [
        (HOW_MUCH, {"kind": "aggregate"}, ([], None, 100)),
        (BY_MONTH, {"kind": "trend", "column": DATE, "period": "month"}, ([MONTHS], None, 1000)),
        (BY_MONTH, {"kind": "trend", "column": DATE}, ([MONTHS], None, 1000)),
        (BY_MONTH, {"kind": "aggregate", "group_by": [MONTHS]}, ([MONTHS], None, 1000)),
        (BEST, {"kind": "ranking", "column": BRANCH, "limit": 1}, ([BRANCH], "desc", 1)),
        (BEST, {"kind": "aggregate", "group_by": [BRANCHES]}, ([BRANCH], "desc", 100)),
        (
            "Har bir filialda o'rtacha chek oylar bo'yicha",
            {"kind": "aggregate", "group_by": [MONTHS, BRANCHES]},
            ([MONTHS, BRANCH], None, 1000),
        ),
    ],
)
def test_the_mean_of_a_row_or_of_the_numbers_becomes_the_average_receipt(
    question, step, told, column
):
    [found] = planned(question, step | {"measures": of("mean", column)})
    assert divided(found) == told


def test_the_summary_of_a_column_and_the_two_parts_become_it_as_well():
    [found] = planned(HOW_MUCH, {"kind": "summary", "columns": [SALES]})
    assert divided(found) == ([], None, 100)
    parts = of("sum", SALES) + of("unique", RECEIPT)
    [found] = planned(BEST, {"kind": "aggregate", "group_by": [BRANCHES], "measures": parts})
    assert divided(found) == ([BRANCH], "desc", 100)
    each = {"kind": "aggregate", "group_by": [{"column": RECEIPT, "period": None}]}
    [found] = planned(HOW_MUCH, each | {"measures": of("sum", SALES)})  # a row for each receipt
    assert divided(found) == ([], None, 100)


def test_two_branches_are_compared_by_their_receipts():
    sides = {"kind": "compare", "column": BRANCH, "first": "Chilonzor", "second": "Yunusobod"}
    [found] = planned(BEST, sides | {"measures": of("mean", SALES)})
    assert divided(found) == ([BRANCH], "desc", 100)
    assert found["filters"] == [{"column": BRANCH, "op": "in", "value": ["Chilonzor", "Yunusobod"]}]
    months = {"kind": "compare", "column": DATE, "period": "month", "first": "2026-10",
              "second": "2026-11", "measures": of("mean", SALES)}  # fmt: skip
    [found] = planned(BY_MONTH, months)
    assert divided(found) == ([MONTHS], None, 1000) and found["filters"] == []


def test_goods_and_profit_on_a_receipt():
    pieces = {"kind": "aggregate", "measures": of("mean", PIECES)}
    [found] = planned("Bitta chekda o'rtacha nechta tovar bor?", pieces)
    assert divided(found, PIECES) == ([], None, 100)
    [found] = planned(
        "O'rtacha chekda qancha foyda bor?", {"kind": "aggregate", "measures": of("mean", PROFIT)}
    )
    assert divided(found, PROFIT) == ([], None, 100)


def test_what_is_right_already_stays_as_it_is():
    [found] = planned("Kuniga o'rtacha nechta chek uriladi?",
                      {"kind": "trend", "column": DATE, "period": "day",
                       "measures": of("unique", RECEIPT)})  # fmt: skip
    assert found["operation"] == "trend"
    [found] = planned("Jami savdo va o'rtacha chek?",
                      {"kind": "aggregate", "measures": of("sum", SALES)})  # fmt: skip
    assert found["operation"] == "aggregate"
    without = [c if at != RECEIPT else c | {"role": None} for at, c in enumerate(COLUMNS)]
    [found] = planned(HOW_MUCH, {"kind": "aggregate", "measures": of("mean", SALES)},
                      columns=without)  # fmt: skip
    assert found["operation"] == "aggregate"  # a file without receipts: a row is a sale


def test_the_numbers_of_receipts_are_never_added_up():
    for fn in ("sum", "mean", "median", "variance", "std_dev"):
        [found] = planned("Savdo qancha?", {"kind": "aggregate", "measures": of(fn, RECEIPT)})
        assert found["issues"] == ["not_numeric"]
    for fn in ("unique", "count", "max"):
        [found] = planned("Nechta chek?", {"kind": "aggregate", "measures": of(fn, RECEIPT)})
        assert found["issues"] == []


def test_a_saved_plan_is_divided_the_same_when_it_is_confirmed():
    question, step = BEST, {"kind": "ranking", "column": BRANCH, "measures": of("mean", SALES)}
    steps = planned(question, step)
    saved = {"question": question, "steps": steps, "choices": []}
    [again] = planner.confirmed(
        saved, [], sheet=0, columns=COLUMNS, stats=STATS, profile=True, look=lambda *_: []
    )
    assert again == steps[0]


def test_what_was_counted_and_what_the_model_reads():
    [step] = planned(BY_MONTH, {"kind": "trend", "column": DATE, "measures": of("mean", RECEIPT)})
    told = step["counted"]
    assert told["measures"] == [{"fn": "per", "columns": ["Summa", "Chek"]}]
    assert told["groups"] == [{"column": "Sana", "period": "month"}]
    part = {"numerator": 900, "denominator": 3, "ratio": 300}
    data = {"numerator": {"fn": "sum", "column": SALES}, "group_count": 1, "overall": part,
            "groups": [{"key": ["2026-06"]} | part]}  # fmt: skip
    done = {"status": "succeeded", "title": "T", "verification": {"status": "verified"}}
    read = service._for_model(done | {"data": data}, told)["data"]
    named = {"per_receipt": 300, "sum": 900, "receipts": 3}
    assert read["overall"] == named and read["groups"] == [{"key": ["2026-06"]} | named]


def test_a_stored_run_tells_it_by_the_name_of_the_column():
    def run(name, over="sum"):
        columns = [{"index": 1, "name": name, "type": "integer"},
                   {"index": 5, "name": "Summa", "type": "integer"}]  # fmt: skip
        asked = {"numerator": {"fn": over, "column": 5}, "group_by": [],
                 "denominator": {"fn": "unique", "column": 1}}  # fmt: skip
        return {"operation": "ratio", "parameters": asked, "result": {"columns": columns}}

    assert counted.of_run(run("Chek raqami"))["average"] == "receipt"
    assert "average" not in counted.of_run(run("Mijoz"))  # what a customer brings is no receipt
    assert counted.of_run(run("Chek raqami", over="max")) is None


def test_the_model_is_told_what_the_numbers_are():
    told = context.build({"name": "a"}, [{"name": "S", "rows": 9}], 0, COLUMNS, None)["columns"]
    assert told[RECEIPT]["about"] == receipts.ABOUT and "about" not in told[SALES]
    assert "role" not in told[RECEIPT]


@pytest.mark.parametrize(
    ("name", "found"),
    [
        ("Chek", True), ("Чек №", True), ("Kassa cheki", True), ("Order ID", True),
        ("Номер заказа", True), ("Накладная", True), ("Mijoz buyurtma raqami", True),
        ("Hisob-faktura", True), ("Чек ККМ", True), ("Расходная накладная", True),
        ("Order Status", False), ("Buyurtma holati", False), ("Order Priority", False),
        ("Способ получения заказа", False), ("Check in", False), ("Chek summasi", False),
        ("Buyurtmachi", False), ("Заказчик", False), ("Buyurtma soni", False), ("Summa", False),
        # How many orders a customer has made.
        ("Orders", False), ("Buyurtmalar", False), ("Заказы", False), ("Чеки", False),
    ],
)  # fmt: skip
def test_only_the_number_of_a_receipt_counts_receipts(name, found):
    info = {"columns": [{"name": "Sana", "type": "date"}, {"name": name, "type": "text"},
                        {"name": "Jami summa", "type": "integer"}]}  # fmt: skip
    assert roles.names_receipt(name) is found
    assert roles.find(info)[0]["receipt"] == (1 if found else None)


def test_who_orders_is_a_customer():
    for name in ("Buyurtmachi", "Заказчик"):
        info = {"columns": [{"name": name, "type": "text"}, {"name": "Summa", "type": "integer"}]}
        assert roles.find(info)[0]["customer"] == 0

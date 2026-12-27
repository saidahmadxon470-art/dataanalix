"""What a step is told to count, without a database or a model: read from what the engine is asked,
whatever the model wrote about it."""

import json
import random

import pytest
from dataanalix_engine import analytics
from dataanalix_engine.analytics import MemorySource
from dataanalix_engine.analytics.loading import compile_filters
from dataanalix_engine.values import date_key

from app.analyst import counted, matching, planner
from app.analyst import plan as forms
from app.preview.index import SHEET_COLUMN
from app.reports import detect
from app.schemas.analyst import Counted

DATE, GOODS, KIND, PIECES, PRICE, PROFIT, PAYMENT = range(7)
ROWS = [
    ("2026-12-01", "Redmi Note 13", "Телефон", "1", "3650000", "260000", "Бўлиб тўлаш"),
    ("2026-12-02", "Наушник TWS", "Аксессуар", "2", "120000", "50000", "Нақд"),
    ("2026-12-02", "Samsung A54", "Телефон", "1", "4200000", "310000", "бўлиб тўлаш"),
    ("2026-12-24", "Чехол", "Аксессуар", "5", "40000", "15000", "Карта"),
]
SHOP = MemorySource(["Сана", "Товар", "Тури", "Дона", "Нархи", "Фойда", "Тўлов"], ROWS)
COLUMNS = [{"name": c.name, "type": c.type} for c in SHOP.columns]
STATS = [{"missing": 0, "rows": len(ROWS)}] * len(COLUMNS)


def step(kind, **fields):
    return {"kind": kind, "title": "t", "why": "w"} | fields


def told(asked, table=COLUMNS):
    """What a step says that it counts, in the form that the page gets."""
    made = planner.step_from(asked, 1, 0, table, STATS, True)
    assert made["issues"] == []
    return Counted.model_validate(made["counted"]).model_dump()


def total(*filters):
    """How many pieces, over the rows that the conditions keep: each is (column, op, values...)."""
    return step(
        "aggregate",
        measures=[{"fn": "sum", "column": PIECES}],
        filters=[{"column": at, "op": op, "values": list(values)} for at, op, *values in filters],
    )


def conditions(*filters):
    said = told(total(*filters))["conditions"]
    return [(c["column"], c["kind"], c["op"], *c["values"]) for c in said]


def test_what_nobody_narrowed_is_named_whatever_the_model_wrote():
    """How two real models read "how many telephones were sold on credit": they counted all the
    goods that were, and called them telephones."""
    asked = step(
        "aggregate", title="Telephones sold on credit",
        measures=[{"fn": "sum", "column": PIECES}],
        filters=[{"column": PAYMENT, "op": "contains", "values": ["Бўлиб тўлаш"]}],
    )  # fmt: skip
    made = planner.step_from(asked, 1, 0, COLUMNS, STATS, True)
    assert made["counted"] == {
        "measures": [{"fn": "sum", "columns": ["Дона"]}],
        "groups": [],
        "compared": [],
        "conditions": [
            {"column": "Тўлов", "kind": "text", "op": "contains", "values": ["Бўлиб тўлаш"],
             "count": 1}
        ],
        "whole": ["Товар", "Сана"],
    }  # fmt: skip
    assert "elephones" not in json.dumps(made["counted"])
    # With the telephones asked for, the goods are no longer whole.
    both = total((PAYMENT, "contains", "Бўлиб тўлаш"), (KIND, "eq", "Телефон"))
    assert told(both)["whole"] == ["Сана"]


@pytest.mark.parametrize(
    ("asked", "measures", "groups", "compared", "whole"),
    [
        (step("summary", columns=[PIECES, PRICE]), [("summary", "Дона", "Нархи")], [], [],
         ["Товар", "Сана", "Тўлов"]),
        (step("frequency", column=PAYMENT), [("count",)], [("Тўлов", None)], [],
         ["Товар", "Сана"]),
        (step("ranking", column=GOODS, measures=[{"fn": "sum", "column": PROFIT}]),
         [("sum", "Фойда")], [("Товар", None)], [], ["Сана", "Тўлов"]),
        (step("aggregate", measures=[{"fn": "count"}, {"fn": "mean", "column": PRICE}],
              group_by=[{"column": DATE, "period": "day"}, {"column": KIND}]),
         [("count",), ("mean", "Нархи")], [("Сана", "day"), ("Тури", None)], [], ["Тўлов"]),
        (step("trend", column=DATE, measures=[{"fn": "sum", "column": PROFIT}]),
         [("sum", "Фойда")], [("Сана", "month")], [], ["Товар", "Тўлов"]),
        (step("trend", column=DATE, period="week"), [("count",)], [("Сана", "week")], [],
         ["Товар", "Тўлов"]),
        (step("compare", column=PAYMENT, first="Нақд", second="Карта",
              measures=[{"fn": "sum", "column": PROFIT}]),
         [("sum", "Фойда")], [("Тўлов", None)], ["Нақд", "Карта"], ["Товар", "Сана"]),
        (step("compare", column=DATE, period="month", first="2026-11-05", second="2026-12",
              measures=[{"fn": "sum", "column": PROFIT}]),
         [("sum", "Фойда")], [("Сана", "month")], ["2026-11", "2026-12"], ["Товар", "Тўлов"]),
        (step("correlation", columns=[PRICE, PROFIT]), [("correlation", "Нархи", "Фойда")], [], [],
         ["Товар", "Сана", "Тўлов"]),
        (step("distribution", column=PRICE), [("distribution", "Нархи")], [], [],
         ["Товар", "Сана", "Тўлов"]),
        # What is measured is named already.
        (step("aggregate", measures=[{"fn": "unique", "column": GOODS}]), [("unique", "Товар")],
         [], [], ["Сана", "Тўлов"]),
        # Repeated rows are found by all of their cells together.
        (step("duplicates"), [("duplicates",)], [], [], []),
    ],
)  # fmt: skip
def test_each_kind_of_step_tells_what_it_counts(asked, measures, groups, compared, whole):
    said = told(asked)
    assert [(m["fn"], *m["columns"]) for m in said["measures"]] == measures
    assert [(g["column"], g["period"]) for g in said["groups"]] == groups
    assert (said["compared"], said["conditions"], said["whole"]) == (compared, [], whole)


@pytest.mark.parametrize(
    ("asked", "expected"),
    [
        ((PAYMENT, "eq", "Нақд"), ("text", "in", "Нақд")),
        ((PAYMENT, "in", "Нақд", "Карта"), ("text", "in", "Нақд", "Карта")),
        ((GOODS, "contains", "Redmi", "Samsung"), ("text", "contains", "Redmi", "Samsung")),
        ((PRICE, "contains", "50"), ("text", "contains", "50")),  # looked for as it is written
        ((GOODS, "is_missing"), ("text", "is_missing")),
        ((DATE, "not_missing"), ("text", "not_missing")),
        ((PRICE, "gt", "1000000"), ("number", "gt", "1000000")),
        ((PRICE, "gte", "1000,5"), ("number", "gte", "1000.5")),
        ((PRICE, "between", "100", "200"), ("number", "between", "100", "200")),
        ((PRICE, "eq", "40000"), ("number", "in", "40000")),
        ((PRICE, "gt", "1e400"), ("text", "gt", "1e400")),  # the page could not write it
        # A day is taken whole, so "after" it and "before" it are told by the days that are in.
        ((DATE, "eq", "24.12.2026"), ("date", "in", "2026-12-24")),
        ((DATE, "gt", "2026-11-30"), ("date", "gte", "2026-12-01")),
        ((DATE, "lt", "2026-12-01"), ("date", "lte", "2026-11-30")),
        ((DATE, "lte", "2026-12-31"), ("date", "lte", "2026-12-31")),
        ((DATE, "gt", "9999-12-31"), ("date", "gt", "9999-12-31")),
        ((DATE, "between", "2026-12-01", "2026-12-31"),
         ("date", "between", "2026-12-01", "2026-12-31")),
        # A moment stays one.
        ((DATE, "gt", "2026-12-01 18:30"), ("date", "gt", "2026-12-01T18:30:00")),
    ],
)  # fmt: skip
def test_each_condition_is_told_as_the_engine_reads_it(asked, expected):
    assert conditions(asked) == [(COLUMNS[asked[0]]["name"], *expected)]


def test_the_two_ends_of_a_range_are_one_condition():
    december = ("Сана", "date", "between", "2026-12-01", "2026-12-31")
    assert conditions((DATE, "gte", "2026-12-01"), (DATE, "lt", "2027-01-01")) == [december]
    assert conditions((DATE, "lte", "2026-12-31"), (DATE, "gt", "2026-11-30")) == [december]
    assert conditions((PRICE, "gte", "10"), (PRICE, "lte", "20")) == [
        ("Нархи", "number", "between", "10", "20")
    ]
    # More than 10 and up to 20 is not "from 10 to 20".
    assert [c[2] for c in conditions((PRICE, "gt", "10"), (PRICE, "lte", "20"))] == ["gt", "lte"]
    # Nothing is both after December and before October, and no page should turn that round.
    apart = conditions((DATE, "gte", "2026-12-01"), (DATE, "lte", "2026-10-01"))
    assert [c[2] for c in apart] == ["gte", "lte"]
    assert conditions((DATE, "between", "2026-12-01", "2026-10-01")) == apart
    assert [c[2] for c in conditions((PRICE, "gte", "20"), (PRICE, "lte", "10"))] == ["gte", "lte"]


def test_all_that_a_column_leaves_out_is_one_condition():
    left_out = conditions((PAYMENT, "ne", "Нақд"), (PAYMENT, "ne", "Карта"), (GOODS, "ne", "Чехол"))
    assert left_out == [
        ("Тўлов", "text", "ne", "Нақд", "Карта"),
        ("Товар", "text", "ne", "Чехол"),
    ]


def test_a_long_list_is_cut_and_says_how_long_it_is():
    names = [f"Mahsulot {n} " + "x" * 200 for n in range(60)]
    [condition] = told(total((GOODS, "in", *names)))["conditions"]
    assert condition["count"] == 60 and len(condition["values"]) == counted.LISTED
    assert all(len(value) <= 80 for value in condition["values"])


def test_a_number_column_with_a_stray_word_is_still_compared_as_numbers():
    table = [{"name": "Сумма", "type": "text"}, {"name": "Когда", "type": "text"}]
    asked = [
        {"column": 0, "op": "gt", "values": ["1000000"]},
        {"column": 1, "op": "gte", "values": ["2026-12-01"]},
    ]
    said = told(step("frequency", column=0, filters=asked), table)
    assert [(c["kind"], c["op"], c["values"]) for c in said["conditions"]] == [
        ("number", "gt", ["1000000"]),
        ("date", "gte", ["2026-12-01"]),
    ]


def takes(condition, cell):
    """Whether a told condition takes a cell, as a person would read it."""
    if condition["kind"] == "number":
        cell, values = float(cell), [float(value) for value in condition["values"]]
        each = [(cell, value) for value in values]
    else:  # a day is the whole of it
        moment = date_key(cell)
        each = [(moment[: len(value)], value) for value in condition["values"]]
    return {
        "in": lambda: any(at == value for at, value in each),
        "ne": lambda: all(at != value for at, value in each),
        "gt": lambda: each[0][0] > each[0][1],
        "gte": lambda: each[0][0] >= each[0][1],
        "lt": lambda: each[0][0] < each[0][1],
        "lte": lambda: each[0][0] <= each[0][1],
        "between": lambda: each[0][0] >= each[0][1] and each[1][0] <= each[1][1],
    }[condition["op"]]()


def a_day(draw):
    day = draw.randint(1, 9)
    at = draw.choice(["", " 00:00", " 09:30", " 23:59:59"]) if draw.random() < 0.4 else ""
    return draw.choice([f"2026-12-0{day}", f"0{day}.12.2026"]) + at


def a_number(draw):
    return str(draw.choice([draw.randint(-9, 9), draw.randint(-90, 90) / 10]))


@pytest.mark.parametrize(("write", "kind"), [(a_day, "date"), (a_number, "number")])
def test_what_is_told_takes_the_same_rows_as_the_engine(write, kind):
    draw = random.Random(1)
    kept = 0
    for _ in range(3000):
        cells = [write(draw) for _ in range(12)]
        source = MemorySource(["x"], [(cell,) for cell in cells])
        filters = []
        for _ in range(draw.randint(1, 4)):
            op = draw.choice(["eq", "ne", "in", "gt", "gte", "lt", "lte", "between"])
            many = {"in": draw.randint(1, 4), "between": 2}.get(op)
            value = [write(draw) for _ in range(many)] if many else write(draw)
            filters.append({"column": 0, "op": op, "value": value})
        tests = [test for _, test in compile_filters(source, filters)]
        engine = [cell for cell in cells if all(test(cell) for test in tests)]
        request = {"operation": "frequency", "column": 0, "filters": filters}
        said = counted.of(request, [{"name": "x", "type": source.columns[0].type}])["conditions"]
        assert {condition["kind"] for condition in said} == {kind}
        assert [c for c in cells if all(takes(one, c) for one in said)] == engine, filters
        kept += len(engine)
    assert kept > 3000  # and not because nothing is ever taken


# --- names, and steps that cannot run ---------------------------------------------------------


def built(*steps):
    chosen = forms.parse(
        {"status": "ready", "message": "", "objective": "Goal", "steps": list(steps)}
    )
    return planner.build(
        question="q", chosen=chosen, dataset={"id": "1", "name": "d", "content_sha256": "abc"},
        version="original", sheet=0, columns=COLUMNS, stats=[], profile=True, review=False,
        look=matching.reader(SHOP),
    )  # fmt: skip


def test_names_are_told_as_the_table_writes_them():
    [made] = built(total((PAYMENT, "eq", "Bo'lib to'lash")))["steps"]
    [condition] = made["counted"]["conditions"]
    assert condition["values"] == ["Бўлиб тўлаш", "бўлиб тўлаш"]
    [made] = built(total((PAYMENT, "ne", "naqd")))["steps"]
    [condition] = made["counted"]["conditions"]
    assert (condition["op"], condition["values"]) == ("ne", ["Нақд"])


def test_a_step_that_waits_for_a_name_says_what_it_counts_once_it_is_picked():
    plan = built(total((GOODS, "eq", "Redmi")), total((DATE, "eq", "2026-12-24")))
    waiting, other = plan["steps"]
    assert waiting["counted"] is None and other["counted"] is not None
    labels = [option["label"] for option in plan["choices"][0]["options"]]
    steps = planner.confirmed(
        json.loads(json.dumps(plan)), [labels.index("Redmi Note 13")], sheet=0, columns=COLUMNS,
        stats=[], profile=True, look=matching.reader(SHOP),
    )  # fmt: skip
    [condition] = steps[0]["counted"]["conditions"]
    assert condition["values"] == ["Redmi Note 13"] and steps[1]["counted"] == other["counted"]


@pytest.mark.parametrize(
    "asked",
    [
        {"kind": "sql", "title": "t"},
        step("aggregate", measures=[{"fn": "sum", "column": GOODS}]),
        step("frequency", column=99),
        step("trend", column=GOODS),
    ],
)
def test_a_step_that_cannot_run_counts_nothing(asked):
    made = planner.step_from(asked, 1, 0, COLUMNS, STATS, True)
    assert made["issues"] and made["counted"] is None


# --- the columns that people ask by ------------------------------------------------------------


def matters(*names, **types):
    """The matters found, by the names of their columns. All are text unless said otherwise."""
    columns = [{"name": name, "type": types.get(name, "text")} for name in names]
    return [[names[at] for at in matter] for matter in detect.asked_by(columns)]


def test_the_columns_that_people_ask_by_are_known_in_every_alphabet():
    assert matters("sana", "mahsulot", "soni", "summa", "tolov", "sotuvchi",
                   sana="date", soni="integer", summa="integer") == [
        ["mahsulot"], ["sana"], ["tolov"], ["sotuvchi"],
    ]  # fmt: skip
    assert matters("Сана", "Товар", "Тури", "Дона", "Тўлов", Сана="date", Дона="integer") == [
        ["Товар", "Тури"], ["Сана"], ["Тўлов"],
    ]  # fmt: skip
    assert matters("Дата", "Филиал", "Номенклатура", "Вид оплаты", "Контрагент",
                   Дата="datetime") == [
        ["Номенклатура"], ["Дата"], ["Филиал"], ["Вид оплаты"], ["Контрагент"],
    ]  # fmt: skip
    assert matters("Date", "Item", "Category", "Store", "Customer", "Cashier", Date="date") == [
        ["Item", "Category"], ["Date"], ["Store"], ["Customer"], ["Cashier"],
    ]  # fmt: skip
    # The name of a file is a word of ours, and no table that was put together goes without it.
    assert matters("Nomi", SHEET_COLUMN) == [["Nomi"], [SHEET_COLUMN]]


def test_money_of_two_kinds_and_returns_are_asked_by_too():
    """Sums of money in soums and in dollars were added up: the line shows that nobody chose."""
    names = ("Товар", "Валюта", "Вид операции", "Holati")
    assert matters(*names) == [["Товар"], ["Валюта"], ["Вид операции", "Holati"]]


def test_columns_that_nobody_asks_by_are_not_named():
    assert matters("Mijoz telefoni", "Mijoz kodi", "ИНН контрагента", "Адрес клиента", "Izoh",
                   "Hujjat turi", "Tovar kodi", "Shtrix kod") == []  # fmt: skip
    # Another day than that of the sale, and a year that is not when.
    assert matters("Срок годности", "Ishlab chiqarilgan yil", **{
        "Срок годности": "date", "Ishlab chiqarilgan yil": "integer"}) == []  # fmt: skip


def test_months_and_years_in_columns_of_their_own_are_the_time():
    assert matters("Yil", "Oy", "Tovar", Yil="integer") == [["Tovar"], ["Yil", "Oy"]]
    assert matters("Дата", "Месяц", "Savdo oyi", Дата="date") == [["Дата", "Месяц", "Savdo oyi"]]


def test_only_so_many_columns_are_named_and_the_goods_and_the_time_come_first():
    people = [f"{word} {n}" for n in range(5) for word in ("Mijoz", "Kassir")]
    names = [*people, "Sana", "Tovar", "Summa"]
    types = {"Sana": "date", "Summa": "integer"}
    table = [{"name": name, "type": types.get(name, "text")} for name in names]
    asked = step("aggregate", measures=[{"fn": "sum", "column": names.index("Summa")}])
    said = counted.of(forms.to_request(asked, 0), table)
    assert said["whole"][:2] == ["Tovar", "Sana"] and len(said["whole"]) == counted.MOST


@pytest.mark.parametrize(
    ("asked", "expected"),
    [
        ({"operation": "aggregate", "measures": [{"fn": "sum", "column": 1}]}, {"Foyda": 2}),
        ({"operation": "ranking", "category": 0, "measure": {"fn": "mean", "column": 1}},
         {"Foyda": 2}),
        # Counted from the rows that were asked for, not from the whole table.
        ({"operation": "aggregate", "measures": [{"fn": "sum", "column": 1}],
          "filters": [{"column": 0, "op": "eq", "value": "Non"}]}, {"Foyda": 1}),
        # A number of rows is whole. So is a sum of a column that is filled in everywhere.
        ({"operation": "aggregate", "measures": [{"fn": "count"}]}, {}),
        ({"operation": "aggregate", "measures": [{"fn": "sum", "column": 2}]}, {}),
        ({"operation": "aggregate", "group_by": [0],
          "measures": [{"fn": "sum", "column": 2}, {"fn": "max", "column": 1}]}, {"Foyda": 2}),
    ],
)  # fmt: skip
def test_rows_without_a_number_are_told_beside_the_sum(asked, expected):
    table = MemorySource(
        ["Mahsulot", "Foyda", "Summa"],
        [["Non", "500", "4000"], ["Choy", "900", "5000"]] * 30
        + [["Non", "", "3000"], ["Choy", "bilmayman", "1000"]],
    )
    operation = asked["operation"]
    parameters = {k: v for k, v in asked.items() if k not in ("operation", "filters")}
    done = analytics.run(table, operation, parameters, asked.get("filters", []))
    assert done["status"] == "succeeded"
    found = counted.left_out(asked, done)
    assert {item["column"]: item["count"] for item in found} == expected


def test_a_stored_run_is_told_from_the_columns_it_kept():
    used = [
        {"index": 2, "name": "Product", "type": "text"},
        {"index": 8, "name": "Amount", "type": "integer"},
    ]
    run = {
        "status": "succeeded",
        "operation": "aggregate",
        "parameters": {
            "group_by": [2],
            "measures": [{"fn": "sum", "column": 8}],
            "filters": [{"column": 2, "op": "ne", "value": "Bag"}],
        },
        "result": {"columns": used},
    }
    told = counted.of_run(run)
    assert told["measures"] == [{"fn": "sum", "columns": ["Amount"]}]
    assert told["groups"] == [{"column": "Product", "period": None}]
    assert told["conditions"][0]["values"] == ["Bag"] and told["whole"] == []

    # A column that the run does not name, a run without a result, and cleaning: nothing is told.
    run["result"] = {"columns": used[1:]}
    assert counted.of_run(run) is None
    assert counted.of_run(run | {"result": None}) is None
    assert counted.of_run(run | {"operation": "clean", "result": {"columns": used}}) is None

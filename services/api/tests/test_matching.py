"""Names in a question against the names in a table, without a database or a model."""

import json
import random

import pytest
from dataanalix_engine.analytics import MemorySource
from dataanalix_engine.analytics.loading import compile_filters

from app.analyst import matching, planner
from app.analyst import plan as forms

CITY, SALES, CHANNEL, SOLD_ON, PRODUCT = range(5)
ROWS = [
    ("Tashkent", "100", "online", "2026-01-05", "Телефон Samsung A54"),
    ("Tashkent", "200", "store", "2026-01-20", "Телефон Samsung S23"),
    ("Samarkand", "300", "online", "2026-02-03", "Телефон Redmi 12"),
    ("Bukhara", "400", "Do'kon", "2026-04-10", "Чойнак"),
    ("Andijan", "500", "ДЎКОН", "2026-04-11", "Telefon g'ilofi"),
]
SOURCE = MemorySource(["city", "sales", "channel", "sold_on", "product"], ROWS)
COLUMNS = [{"name": c.name, "type": c.type} for c in SOURCE.columns]
STATS = [{"missing": 0, "rows": len(ROWS)}] * len(COLUMNS)
DATASET = {"id": "00000000-0000-0000-0000-000000000001", "name": "d", "content_sha256": "abc"}
SUM = [{"fn": "sum", "column": SALES}]


def where(column, op, *values, **over):
    """The total of the rows that a filter keeps."""
    filters = [{"column": column, "op": op, "values": list(values)}]
    return {
        "kind": "aggregate",
        "title": "t",
        "why": "w",
        "measures": SUM,
        "filters": filters,
    } | over


def counted(op, *values):
    """How often each name comes in the first column, among those that a filter keeps."""
    filters = [{"column": 0, "op": op, "values": list(values)}]
    return {"kind": "frequency", "column": 0, "filters": filters}


def versus(first, second, column=CHANNEL, **over):
    return {"kind": "compare", "column": column, "measures": SUM, "first": first,
            "second": second} | over  # fmt: skip


def built(*steps, status="ready", source=SOURCE, review=False, names=()):
    chosen = forms.parse(
        {"status": status, "message": "", "steps": list(steps), "objective": "Goal",
         "names": [{"written": written, "also": also} for written, *also in names]}
    )  # fmt: skip
    columns = [{"name": c.name, "type": c.type} for c in source.columns]
    return planner.build(
        question="q", chosen=chosen, dataset=DATASET, version="original", sheet=0,
        columns=columns, stats=[], profile=True, review=review, look=matching.reader(source),
    )  # fmt: skip


def confirmed(plan, *picks, source=SOURCE):
    """The steps as they run after the person has picked. The plan is stored in between."""
    columns = [{"name": c.name, "type": c.type} for c in source.columns]
    return planner.confirmed(
        json.loads(json.dumps(plan)), list(picks), sheet=0, columns=columns, stats=[],
        profile=True, look=matching.reader(source),
    )  # fmt: skip


def labels(choice):
    return [option["label"] for option in choice["options"]]


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Do'kon", "ДЎКОН"),
        ("Doʻkon", "dokon"),
        ("Onlayn", "ОНЛАЙН"),
        ("Самарқанд", "samarqand"),
        ("Алиев", "Aliyev"),
        ("Coca-Cola", "кока  кола"),
        ("Romashka MChJ", "«Ромашка»  МЧЖ"),
    ],
)
def test_the_same_name_in_other_letters_is_the_same(one, other):
    assert matching.key(one) == matching.key(other)


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Onlayn", "online"),
        ("Toshkent", "Tashkent"),
        ("Samsung A54", "Samsung A55"),
        ("Choy", "Coy"),
    ],
)
def test_a_name_that_only_looks_alike_is_another_name(one, other):
    assert matching.key(one) != matching.key(other)


def test_a_name_is_written_as_the_table_has_it_and_the_step_says_so():
    plan = built(where(CHANNEL, "eq", "Online"))
    step = plan["steps"][0]
    assert step["filters"] == [{"column": CHANNEL, "op": "eq", "value": "online"}]
    assert step["names"] == [
        {"at": CHANNEL, "column": "channel", "written": "Online", "found": ["online"], "count": 1,
         "every": False, "picked": False, "left_out": []}
    ]  # fmt: skip
    assert plan["choices"] == [] and not plan["needs_confirmation"]


@pytest.mark.parametrize(
    "step",
    [
        where(CITY, "eq", "Tashkent"),
        where(CITY, "in", "Tashkent", "Bukhara"),
        where(SALES, "eq", "777"),  # a number that is not there is an answer, not a misspelling
        where(SALES, "gt", "100"),
        where(SOLD_ON, "between", "2026-01-01", "2026-01-31"),
        where(CITY, "is_missing"),
        where(PRODUCT, "contains", "Samsung"),
        where(CITY, "eq", "-"),
        versus("2026-01", "2026-02", column=SOLD_ON, period="month"),
        versus("online", "store"),
    ],
)
def test_a_step_that_needs_no_help_stays_as_it_was(step):
    settled = built(step)
    assert settled["steps"][0]["names"] == [] and settled["choices"] == []
    without = planner.step_from(step, 1, 0, COLUMNS, STATS, True)
    assert settled["steps"][0] == without


def test_every_way_of_writing_a_name_is_counted_in():
    step = built(where(CHANNEL, "eq", "dokon"))["steps"][0]
    assert step["filters"] == [{"column": CHANNEL, "op": "in", "value": ["Do'kon", "ДЎКОН"]}]
    assert step["names"][0]["found"] == ["Do'kon", "ДЎКОН"]
    # ...or out: with one filter for each, since they all have to hold.
    step = built(where(CHANNEL, "ne", "do'kon"))["steps"][0]
    assert step["filters"] == [
        {"column": CHANNEL, "op": "ne", "value": "Do'kon"},
        {"column": CHANNEL, "op": "ne", "value": "ДЎКОН"},
    ]


def test_a_name_that_is_not_there_is_asked_about_and_nothing_is_guessed():
    plan = built(where(CHANNEL, "eq", "Onlayn"))
    assert plan["status"] == "ready" and plan["needs_confirmation"]
    assert plan["confirmation_reason"] == "name_missing"
    assert plan["steps"][0]["spec"]["filters"][0]["values"] == ["Onlayn"]
    (choice,) = plan["choices"]
    assert (choice["column"], choice["written"], choice["more"]) == ("channel", "Onlayn", 0)
    assert labels(choice) == ["online", "store", "Do'kon"]  # the likeliest first

    (step,) = confirmed(plan, 0)
    assert step["filters"] == [{"column": CHANNEL, "op": "eq", "value": "online"}]
    assert step["names"][0] | {"picked": True, "written": "Onlayn"} == step["names"][0]


def test_a_list_keeps_what_was_found_while_the_person_is_asked_about_the_rest():
    plan = built(where(CITY, "in", "TASHKENT", "Buxoro", "Samarkand"))
    assert [c["written"] for c in plan["choices"]] == ["Buxoro"]
    at = labels(plan["choices"][0]).index("Bukhara")
    (step,) = confirmed(plan, at)
    assert step["filters"][0]["value"] == ["Tashkent", "Bukhara", "Samarkand"]
    assert [n["written"] for n in plan["steps"][0]["names"]] == ["TASHKENT"]
    assert [n["written"] for n in step["names"]] == ["TASHKENT", "Buxoro"]


def test_several_names_under_equals_are_any_of_them():
    """A small model wrote them so, and all but the first were dropped without a word."""
    step = built(where(CITY, "eq", "tashkent", "Bukhara"))["steps"][0]
    assert step["filters"] == [{"column": CITY, "op": "in", "value": ["Tashkent", "Bukhara"]}]
    step = built(where(SALES, "eq", "100", "200"))["steps"][0]
    assert step["filters"] == [{"column": SALES, "op": "in", "value": ["100", "200"]}]
    step = built(where(CITY, "ne", "Tashkent", "Bukhara"))["steps"][0]  # neither of them
    assert [(f["op"], f["value"]) for f in step["filters"]] == [
        ("ne", "Tashkent"), ("ne", "Bukhara"),
    ]  # fmt: skip


def test_two_ways_of_writing_one_name_in_a_list_are_one_name():
    """A real model listed both, since it is not told which of them the table has."""
    plan = built(where(CITY, "in", "Toshkent", "Tashkent"))
    assert plan["choices"] == []
    assert plan["steps"][0]["filters"] == [{"column": CITY, "op": "eq", "value": "Tashkent"}]
    assert plan["steps"][0]["names"][0]["written"] == "Toshkent"
    # Another number is another thing, however much the rest looks alike.
    plan = built(where(PRODUCT, "in", "Телефон Samsung A54", "Телефон Samsung A55"))
    assert [c["written"] for c in plan["choices"]] == ["Телефон Samsung A55"]


def test_a_name_in_several_steps_is_asked_about_once():
    plan = built(
        where(CHANNEL, "eq", "Onlayn"),
        where(CHANNEL, "eq", "onlayn", group_by=[{"column": CITY}]),
        versus("Onlayn", "store"),
    )
    assert [c["written"] for c in plan["choices"]] == ["Onlayn"]
    steps = confirmed(plan, 0)
    assert [s["filters"][0]["value"] for s in steps[:2]] == ["online", "online"]
    assert steps[2]["parameters"]["first"] == "online"


def test_both_sides_of_a_comparison_are_looked_for():
    step = built(versus("ONLINE", "Store"))["steps"][0]
    assert (step["parameters"]["first"], step["parameters"]["second"]) == ("online", "store")
    plan = built(versus("Onlayn", "magazin"))
    assert [c["written"] for c in plan["choices"]] == ["Onlayn", "magazin"]
    (step,) = confirmed(plan, 0, labels(plan["choices"][1]).index("store"))
    assert (step["parameters"]["first"], step["parameters"]["second"]) == ("online", "store")


def test_a_side_of_a_comparison_is_one_way_of_writing_and_the_others_are_told():
    step = built(versus("online", "ДЎКОН"))["steps"][0]
    assert step["parameters"]["second"] == "ДЎКОН"
    assert step["names"][0]["left_out"] == ["Do'kon"]


def test_a_part_of_many_names_can_stand_for_all_of_them():
    plan = built(where(PRODUCT, "eq", "samsung"))
    every, *each = plan["choices"][0]["options"]
    assert (every["label"], every["count"], every["every"]) == ("Samsung", 2, True)
    assert [o["label"] for o in each[:2]] == ["Телефон Samsung A54", "Телефон Samsung S23"]
    (step,) = confirmed(plan, 0)
    assert step["filters"] == [{"column": PRODUCT, "op": "contains", "value": "Samsung"}]
    read = step["names"][0]
    assert (read["found"], read["count"], read["every"], read["picked"]) == (
        ["Samsung"], 2, True, True,
    )  # fmt: skip
    # Two such words in a list are the names with any of them.
    plan = built(where(PRODUCT, "in", "samsung", "telefon"))
    (step,) = confirmed(plan, 0, 0)
    assert step["filters"][0] == {
        "column": PRODUCT, "op": "contains", "value": ["Samsung", "Телефон", "Telefon"],
    }  # fmt: skip
    # A word and a whole name can only be told name by name.
    plan = built(where(PRODUCT, "in", "samsung", "чойнак"))
    (step,) = confirmed(plan, 0)
    assert step["filters"][0]["op"] == "in" and len(step["filters"][0]["value"]) == 3
    # Also when the word only looks like the table's: "choy" is "чай" in Russian.
    tea = MemorySource(["product"], [("Чай Ахмад",), ("Чай Акбар",), ("Кофе Нескафе",)])
    step = counted("eq", "choy")
    plan = built(step, source=tea)
    every = plan["choices"][0]["options"][0]
    assert (every["label"], every["count"], every["every"]) == ("Чай", 2, True)
    (step,) = confirmed(plan, 0, source=tea)
    assert step["filters"] == [{"column": 0, "op": "contains", "value": "Чай"}]
    # Neither a side of a comparison nor what is left out can be many names at once.
    for step in (versus("Samsung", "Чойнак", column=PRODUCT), where(PRODUCT, "ne", "Samsung")):
        assert not any(o["every"] for o in built(step)["choices"][0]["options"])


def test_a_word_inside_the_names_is_found_in_the_letters_of_the_table():
    step = built(where(PRODUCT, "contains", "telefon"))["steps"][0]
    assert step["filters"] == [
        {"column": PRODUCT, "op": "contains", "value": ["Телефон", "Telefon"]}
    ]
    assert step["names"][0]["count"] == 4 and step["names"][0]["every"]
    plan = built(where(PRODUCT, "contains", "muzlatgich"))
    assert plan["choices"][0]["written"] == "muzlatgich"
    (step,) = confirmed(plan, labels(plan["choices"][0]).index("Чойнак"))
    assert step["filters"] == [{"column": PRODUCT, "op": "eq", "value": "Чойнак"}]
    # One of two words is there. The other waits, and neither is dropped.
    plan = built(where(PRODUCT, "contains", "telefon", "idish"))
    assert [c["written"] for c in plan["choices"]] == ["idish"]
    (step,) = confirmed(plan, labels(plan["choices"][0]).index("Чойнак"))
    assert step["filters"][0]["op"] == "in"
    assert sorted(step["filters"][0]["value"]) == sorted(row[PRODUCT] for row in ROWS)


# A shop where each seller wrote in their own language.
SOLD = [
    ("Рис Лазер 1кг", "naqd"), ("Рис Девзира 1кг", "Наличные"), ("Ирис конфеты", "Карта"),
    ("Чай Ahmad 250г", "Безналичные"), ("Choy Toshkent 95", "Рассрочка"),
    ("Чайник Эмаль", "naqd"), ("Наушник AirPods 3", "Карта"), ("Kungaboqar yog'i", "naqd"),
]  # fmt: skip
SHOP = MemorySource(["product", "paid"], SOLD)
RICE, TEA = ("guruch", "рис", "rice"), ("choy", "чай", "tea")
CASH = ("naqd", "наличные", "cash")


def goods(op, *values, column=0, names=(), **over):
    step = {"kind": "frequency", "column": 0,
            "filters": [{"column": column, "op": op, "values": list(values)}]}  # fmt: skip
    return built(step | over, source=SHOP, names=names)


def filtered(plan):
    assert plan["choices"] == []
    return [(f["op"], f["value"]) for f in plan["steps"][0]["filters"]]


def test_a_name_is_found_in_another_language_and_the_step_says_so():
    plan = goods("contains", "guruch", names=[RICE])
    assert filtered(plan) == [("in", ["Рис Лазер 1кг", "Рис Девзира 1кг"])]  # and not "Ирис"
    read = plan["steps"][0]["names"][0]
    assert (read["written"], read["found"], read["count"], read["every"]) == (
        "guruch", ["Рис"], 2, True,
    )  # fmt: skip
    # A dictionary has another form of the word than the table.
    plan = goods("contains", "quloqchin", names=[("quloqchin", "наушники", "earphones")])
    assert filtered(plan) == [("contains", "Наушник")]
    # Without the other words nothing is guessed.
    assert goods("contains", "guruch")["choices"][0]["written"] == "guruch"


def test_what_one_seller_wrote_does_not_hide_what_the_other_did():
    """The total for "Choy" was without "Чай", and nothing said so."""
    plan = goods("contains", "choy", names=[TEA])
    assert filtered(plan) == [("in", ["Чай Ahmad 250г", "Choy Toshkent 95"])]  # no teapot
    assert plan["steps"][0]["names"][0]["found"] == ["Чай", "Choy"]
    plan = goods("eq", "naqd", column=1, names=[CASH])
    assert filtered(plan) == [("in", ["naqd", "Наличные"])]
    plan = goods("ne", "naqd", column=1, names=[CASH])
    assert filtered(plan) == [("ne", "naqd"), ("ne", "Наличные")]


def test_a_part_of_a_longer_word_is_another_word():
    """No cash in "Безналичные", and no flour ("un") in "Kungaboqar"."""
    plan = goods("contains", "наличные", column=1)
    assert filtered(plan) == [("eq", "Наличные")]
    plan = goods("contains", "un")
    assert plan["choices"][0]["written"] == "un"
    assert labels(plan["choices"][0])[0] == "Kungaboqar yog'i"


@pytest.mark.parametrize(
    ("asked", "found"),
    [
        ("samsung", ["Samsung A54", "Samsung15 128GB"]),
        ("samsung a", ["Samsung A54"]),
        ("a54 samsung", ["Samsung A54"]),
        ("54", ["Samsung A54"]),
        ("128", ["Samsung15 128GB"]),
        ("a5", []),
        ("28", []),
        ("sam", []),
    ],
)
def test_a_word_ends_where_a_number_begins(asked, found):
    table = matching.Table(["Samsung A54", "Samsung15 128GB", "Samsungcha"])
    assert list(table.having(asked)) == found


def test_other_forms_count_for_a_kind_of_thing_and_never_for_a_person():
    step = counted("contains", "Aziz")
    people = MemorySource(["who"], [("Aziz",), ("Aziza Karimova",), ("Aziz Umarov",)])
    plan = built(step, source=people)
    assert filtered(plan) == [("in", ["Aziz", "Aziz Umarov"])]
    assert plan["steps"][0]["names"][0]["left_out"] == ["Aziza Karimova"]  # and it is told
    step["filters"][0]["values"] = ["choy"]
    teas = MemorySource(
        ["what"], [("Ko'k choy",), ("Ahmad choyi",), ("Чай зелёный",), ("Choynak",)]
    )
    plan = built(step, source=teas, names=[TEA])
    assert filtered(plan) == [("in", ["Ko'k choy", "Ahmad choyi", "Чай зелёный"])]
    assert plan["steps"][0]["names"][0]["left_out"] == []


def test_a_word_in_more_names_than_a_filter_can_list_is_looked_for_as_it_is():
    source = MemorySource(["product"], [(f"Телефон {n}",) for n in range(150)] + [("Телефония",)])
    step = counted("contains", "telefon")
    plan = built(step, source=source)
    assert filtered(plan) == [("contains", "Телефон")]
    assert plan["steps"][0]["names"][0]["count"] == 151  # what is told is what is counted


def test_the_other_words_in_the_filter_itself_are_the_same_name():
    plan = goods("contains", "guruch", "рис", "rice", names=[RICE])
    assert filtered(plan) == [("in", ["Рис Лазер 1кг", "Рис Девзира 1кг"])]
    assert [n["written"] for n in plan["steps"][0]["names"]] == ["guruch"]
    # A model may have the table's language in the filter and the question's in the list.
    assert filtered(goods("contains", "rice", names=[RICE])) == filtered(plan)


def test_both_sides_of_a_comparison_are_found_in_another_language():
    step = {"kind": "compare", "column": 1, "measures": [{"fn": "count", "column": None}],
            "first": "cash", "second": "bo'lib to'lash"}  # fmt: skip
    plan = built(step, source=SHOP, names=[CASH, ("bo'lib to'lash", "рассрочка")])
    asked = plan["steps"][0]["parameters"]
    assert (asked["first"], asked["second"]) == ("naqd", "Рассрочка")
    # One side is one value: the other ways of writing it are told.
    assert plan["steps"][0]["names"][0]["left_out"] == ["Наличные"]


def test_a_part_of_names_in_another_language_can_be_picked_for_all_of_them():
    plan = goods("eq", "guruch", names=[RICE])
    every, *each = plan["choices"][0]["options"]
    assert (every["label"], every["count"], every["every"]) == ("Рис", 2, True)
    assert [option["label"] for option in each] == [name for name, _ in SOLD]
    (step,) = confirmed(plan, 0, source=SHOP)
    assert step["filters"][0]["value"] == ["Рис Лазер 1кг", "Рис Девзира 1кг"]
    assert step["names"][0]["found"] == ["Рис"] and step["names"][0]["picked"]


def test_a_pick_for_one_name_changes_nothing_about_the_others():
    """The names that were found are looked for in the same way when the plan goes on."""
    who = [("Aziz",), ("Aziza Karimova",), ("Aziz Umarov",), ("Чай",), ("Choy Ahmad",), ("Non",)]
    source = MemorySource(["who"], who)
    step = counted("contains", "Aziz", "choy", "sut")
    plan = built(step, source=source, names=[TEA])
    assert [choice["written"] for choice in plan["choices"]] == ["sut"]
    options = labels(plan["choices"][0])
    (step,) = confirmed(plan, options.index("Non"), source=source)
    assert step["filters"] == [
        {"column": 0, "op": "in", "value": ["Aziz", "Aziz Umarov", "Чай", "Choy Ahmad", "Non"]}
    ]
    assert [(n["written"], n["found"], n["picked"]) for n in step["names"]] == [
        ("Aziz", ["Aziz"], False), ("choy", ["Чай", "Choy"], False), ("sut", ["Non"], True),
    ]  # fmt: skip


def test_names_that_are_too_many_to_list_are_taken_by_their_words_and_it_is_told():
    """Each word alone has few enough names, and both together have too many."""
    who = [(f"{name} {n}",) for n in range(60) for name in ("Aziz", "Aziza", "Bek", "Bekzod")]
    step = counted("contains", "Aziz", "Bek")
    plan = built(step, source=MemorySource(["who"], who))
    assert filtered(plan) == [("contains", ["Aziz", "Bek"])]
    assert [(n["written"], n["count"]) for n in plan["steps"][0]["names"]] == [
        ("Aziz", 120), ("Bek", 120),
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("said", "table"),
    [
        ("наушники", "Наушник AirPods 3"),
        ("краска", "Краски масляные"),
        ("чай", "Чаи Ahmad"),
        ("яблоко", "Яблоки Голден"),
        ("носок", "Носки 3 пары"),
        ("подсолнечное масло", "Масло подсолнечное 1л"),
        ("белый хлеб", "Хлеб белый"),
        ("зелёный чай", "Чай (зелёный)"),
        ("kitob", "Kitoblar"),
        ("RICE", "Rice, long grain"),
    ],
)
def test_the_forms_of_a_word_are_one_word(said, table):
    assert matching.Table([table]).having("xxx", [said])


@pytest.mark.parametrize(
    ("said", "table"),
    [
        ("чай", "Чайник Эмаль"),
        ("рис", "Ирис конфеты"),
        ("наличные", "Безналичные"),
        ("сыр", "Сырок глазированный"),
        ("торт", "Торф"),
        ("подсолнечное масло", "Масло сливочное"),
        ("", "Рис"),
        ("«»", "Рис"),
    ],
)
def test_another_word_is_another_thing(said, table):
    assert not matching.Table([table]).having("xxx", [said])


def test_other_words_that_make_no_sense_are_left_out():
    assert matching.synonyms([None, 5, "x", {}, {"written": "a"}, {"written": "a", "also": 7},
                              {"written": None, "also": ["b"]}, {"written": "a", "also": ["A"]},
                              {"written": "", "also": [None, 3]}]) == []  # fmt: skip
    many = [{"written": f"a{n}", "also": [f"b{n} {m}" for m in range(50)]} for n in range(50)]
    groups = matching.synonyms(many)
    assert len(groups) == matching.THINGS and len(groups[0]) == matching.OTHERS + 1
    plan = built(where(CITY, "eq", "Tashkent"), names=[("a",), ("", "b")])
    assert plan["choices"] == [] and plan["synonyms"] == []


def test_a_word_of_two_things_stands_for_both():
    """ "Масло" is oil and butter."""
    others = matching.others_of([["yog'", "масло"], ["sariyog'", "масло", "butter"]])
    assert others["maslo"] == ["yog'", "sariyog'", "butter"]
    assert others["yog"] == ["масло"]


def test_a_word_in_thousands_of_names_stays_one_short_filter():
    """The plan is stored with the conversation, where a message has a limited size."""
    source = MemorySource(
        ["product"], [(f"{kind} {n}",) for n in range(3000) for kind in ("Телефон", "Telefon")]
    )
    step = counted("contains", "telefon")
    plan = built(step, source=source)
    assert plan["steps"][0]["filters"][0]["value"] == ["Телефон", "Telefon"]
    assert plan["steps"][0]["names"][0]["count"] == 3000  # the names, however they are written
    assert len(json.dumps(plan, ensure_ascii=False).encode()) < 5000


def test_what_is_offered_is_short_and_says_how_much_is_not_shown():
    names = [f"Mahsulot {i:03d}" for i in range(300)]
    source = MemorySource(["product", "sales"], [(name, "1") for name in names])
    (choice,) = built(
        {"kind": "aggregate", "measures": [{"fn": "sum", "column": 1}],
         "filters": [{"column": 0, "op": "eq", "values": ["Mahsulot 299 (yangi)"]}]},
        source=source,
    )["choices"]  # fmt: skip
    assert len(choice["options"]) == matching.SHOWN and choice["more"] == 300 - matching.SHOWN
    assert labels(choice)[0] == "Mahsulot 299"


def test_other_goods_are_not_offered_when_the_word_is_found():
    goods = ["Телефон Redmi 12", "Сахар 1кг", "Чай Ахмад 200г", "Чай Акбар 100г"]
    assert labels(matching.Table(goods).offer("choy", True)) == ["Чай", *goods[2:], *goods[:2]]
    table = matching.Table([*goods, *(f"Мука {n}" for n in range(20))])
    offered = table.offer("choy", True)
    assert labels(offered) == ["Чай", "Чай Ахмад 200г", "Чай Акбар 100г"]
    assert offered["more"] == 22
    assert len(table.offer("muzlatgich", True)["options"]) == matching.SHOWN


def test_the_likeliest_name_comes_first():
    english = ["Tashkent", "Samarkand", "Bukhara", "Andijan", "Fergana", "Namangan", "Kokand",
               "Khiva", "Urgench", "Nukus", "Karshi", "Termez", "Jizzakh", "Navoi", "Gulistan",
               "Margilan", "Chirchik", "Bekabad", "Shahrisabz", "Zarafshan"]  # fmt: skip
    table = matching.Table(english)
    for asked, meant in (
        ("Toshkent", "Tashkent"), ("Samarqand", "Samarkand"), ("Buxoro", "Bukhara"),
        ("Farg'ona", "Fergana"), ("Xiva", "Khiva"), ("Qarshi", "Karshi"), ("Termiz", "Termez"),
        ("Жиззах", "Jizzakh"), ("Чирчиқ", "Chirchik"), ("Марғилон", "Margilan"),
    ):  # fmt: skip
        assert table.offer(matching.key(asked), True)["options"][0]["label"] == meant, asked


def test_columns_that_hold_no_names_are_left_to_the_engine(monkeypatch):
    long = MemorySource(["note"], [("Mijoz " + "juda " * 60,), ("Телефон",)])
    step = counted("contains", "telefon")
    # The word may stand in a text that is too long to be a name, so the filter stays as it is.
    assert built(step, source=long)["steps"][0]["filters"][0]["op"] == "contains"
    monkeypatch.setattr(matching, "MOST", 3)
    plan = built(where(CITY, "eq", "Toshkent"))
    assert plan["choices"] == [] and plan["steps"][0]["filters"][0]["value"] == "Toshkent"


def test_the_question_back_is_short_enough_to_store():
    long = [f"{'Маҳсулотнинг жуда узун номи ' * 4}{n:04d}" for n in range(300)]
    source = MemorySource(["product", "sales"], [(name, "1") for name in long])
    plan = built(
        *({"kind": "aggregate", "measures": [{"fn": "sum", "column": 1}],
           "filters": [{"column": 0, "op": "eq", "values": [f"Noma'lum {'abcdefgh'[n]}"]}]}
          for n in range(5)), source=source,
    )  # fmt: skip
    assert len(plan["choices"]) == 5
    assert len(json.dumps(plan, ensure_ascii=False).encode()) < 40_000  # of 65,536


def test_nobody_is_asked_about_a_long_list_of_unknown_names():
    many = (f"Shahar{chr(97 + i)}" for i in range(matching.MAX_CHOICES + 1))
    plan = built(where(CITY, "in", *many), where(CITY, "eq", "Tashkent"))
    assert plan["choices"] == [] and plan["steps"][0]["issues"] == ["unknown_names"]
    assert plan["confirmation_reason"] == "partial"
    # It cannot come back to life when the rest of the plan is confirmed.
    assert plan["steps"][0]["spec"] is None and plan["steps"][1]["spec"] is not None


def test_a_plan_that_is_not_ready_reads_nothing():
    def look(column):
        raise AssertionError("read")

    chosen = forms.parse(
        {"status": "needs_clarification", "message": "Which?", "steps": [where(CITY, "eq", "x")]}
    )
    plan = planner.build(
        question="q", chosen=chosen, dataset=DATASET, version="original", sheet=0,
        columns=COLUMNS, stats=STATS, profile=True, review=False, look=look,
    )  # fmt: skip
    assert plan["status"] == "needs_clarification" and plan["choices"] == []


def test_a_pick_that_the_table_no_longer_has_is_told_apart():
    plan = built(where(CHANNEL, "eq", "Onlayn"))
    other = MemorySource(["a", "b", "channel"], [("1", "2", "store")])
    assert confirmed(plan, 0, source=other) is None


def test_a_plan_whose_other_name_is_not_found_any_more_does_not_run():
    """The rules may be newer than the plan."""
    source = MemorySource(["who"], [("Aziz",), ("Bek",)])
    step = counted("in", "Aziz", "Dilshod")
    plan = built(step, source=source)
    at = labels(plan["choices"][0]).index("Bek")
    assert confirmed(plan, at, source=source)[0]["filters"][0]["value"] == ["Aziz", "Bek"]
    other = MemorySource(["who"], [("Bek",)])
    assert confirmed(plan, at, source=other) is None


def test_a_plan_asked_for_first_is_shown_with_its_question():
    plan = built(where(CHANNEL, "eq", "Onlayn"), review=True)
    assert plan["confirmation_reason"] == "requested" and len(plan["choices"]) == 1


# Goods, and ways that people write them. The rows that a question means are known from here.
WAYS = {
    "choy ahmad": ["Choy Ahmad", "ЧОЙ АҲМАД", "choy-ahmad"],
    "choynak": ["Choynak", "чойнак"],
    "dokon": ["Do'kon", "Doʻkon", "ДЎКОН"],
    "olma": ["Olma", "олма"],
    "olma sharbati": ["OLMA SHARBATI", "Олма  шарбати"],
    "samsung": ["SAMSUNG", "самсунг"],
    "samsung a54": ["Samsung A54", "Самсунг А54"],
}


@pytest.mark.parametrize("op", ["eq", "in", "ne", "contains"])
def test_on_random_tables_exactly_the_meant_rows_are_kept(op):
    rnd = random.Random(op)
    found = picked = 0
    for _ in range(150):
        goods = rnd.choices([*WAYS], k=rnd.randint(1, 25))
        cells = [rnd.choice(WAYS[name]) for name in goods]
        source = MemorySource(["product", "sales"], [(cell, "1") for cell in cells])
        asked = rnd.sample([*WAYS], 2 if op == "in" else 1)
        plan = built(where(0, op, *(rnd.choice(WAYS[name]) for name in asked)), source=source)
        if not plan["choices"]:
            found += 1
            assert kept(plan["steps"][0], source, cells) == meant(
                goods, asked, op, op == "contains"
            )
            continue
        here = {name for name in asked if any(meant(goods, [name], "in", op == "contains"))}
        assert [choice["key"] for choice in plan["choices"]] == [n for n in asked if n not in here]
        for position, option in enumerate(plan["choices"][0]["options"] if len(asked) == 1 else []):
            picked += 1
            step = confirmed(plan, position, source=source)[0]
            assert kept(step, source, cells) == meant(goods, [option["key"]], op, option["every"])
    assert found > 20 and (picked > 20 or op == "in")


# What a dictionary says for each of these, and the names in both languages.
BOTH = {
    "choy": ("чай", ["Choy Ahmad", "ЧОЙ зелёный", "Чай Ahmad", "ЧАЙ Акбар"]),
    "choynak": ("чайник", ["Choynak", "Чайник эмаль", "чойнак"]),
    "guruch": ("рис", ["Guruch lazer", "Рис Девзира", "РИС-Лазер"]),
    "kraska": ("краски", ["Краска белая", "Белая краска 3л"]),
    "naqd": ("наличные", ["naqd", "Наличные", "НАҚД"]),
    "o'tkazma": ("безналичный", ["Безналичные", "O'tkazma"]),
    "iris": ("ирис", ["Ирис конфеты"]),
}


@pytest.mark.parametrize("op", ["contains", "ne"])
def test_in_two_languages_exactly_the_meant_rows_are_kept(op):
    rnd = random.Random(op)
    found = 0
    for _ in range(300):
        rows = rnd.choices([*BOTH], k=rnd.randint(1, 20))
        cells = [rnd.choice(BOTH[thing][1]) for thing in rows]
        source = MemorySource(["product", "sales"], [(cell, "1") for cell in cells])
        asked = rnd.choice([*BOTH])
        plan = built(where(0, op, asked), source=source, names=[(asked, BOTH[asked][0])])
        there = asked in rows if op == "contains" else asked == "naqd" and asked in rows
        if plan["choices"]:
            # For what is left out only whole names count, and the person picks them.
            assert not there
            continue
        found += 1
        if op == "contains" or asked == "naqd":
            assert kept(plan["steps"][0], source, cells) == meant(rows, [asked], op, False)
    assert found > 30


def kept(step, source, cells):
    """For each row, whether the engine keeps it."""
    tests = [test for _, test in compile_filters(source, step["filters"])]
    return [all(test(cell) for test in tests) for cell in cells]


def meant(goods, names, op, inside):
    """For each row, whether a person who asks for these names means it."""
    rows = [any(name in one if inside else name == one for name in names) for one in goods]
    return [not row for row in rows] if op == "ne" else rows

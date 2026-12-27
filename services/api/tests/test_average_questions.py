"""Questions about an average day, week or month, without a model: the plans are those that models
wrote for the shops of the exam and for tables with the months side by side."""

import pytest

from app.analyst import average, planner, service
from app.analyst import plan as forms

DATE, BRANCH, GOODS, PRICE, PIECES, SALES, PROFIT = range(7)
COLUMNS = [
    {"name": "Sana", "type": "date"},
    {"name": "Filial", "type": "text"},
    {"name": "Mahsulot", "type": "text"},
    {"name": "Narxi", "type": "integer"},
    {"name": "Soni", "type": "integer", "role": "quantity"},
    {"name": "Summa", "type": "integer", "role": "sales"},
    {"name": "Foyda (Summa − Tannarx)", "type": "decimal", "role": "profit"},
]
STATS = [{"missing": 0, "rows": 9}] * 9
MONTHLY = "O'rtacha oylik savdo qancha?"
DAILY = "Qaysi filial kuniga o'rtacha eng ko'p savdo qiladi?"


@pytest.mark.parametrize(
    ("question", "periods"),
    [
        (MONTHLY, {"month"}),
        (DAILY, {"day"}),
        ("ўртача ойлик савдо қанча", {"month"}),
        ("kunlik o'rtacha tushum", {"day"}),
        ("Bir kunda o'rtacha qancha sotamiz?", {"day"}),
        ("Haftasiga o'rtacha necha dona sotiladi?", {"week"}),
        ("oyiga ortacha qancha foyda qilaman", {"month"}),
        ("Какая среднемесячная выручка?", {"month"}),
        ("Сколько мы в среднем продаём в день?", {"day"}),
        ("средняя дневная выручка по филиалам", {"day"}),
        ("What are my average monthly sales?", {"month"}),
        ("How much do we sell on an average day?", {"day"}),
        ("average revenue per week", {"week"}),
        ("Kuniga va oyiga o'rtacha savdo qancha?", {"day", "month"}),
        # No average, or of something else, or a time and not what is averaged.
        ("Oylik savdo qancha?", set()),
        ("Kunlar bo'yicha savdo", set()),
        ("O'rtacha chek oylar bo'yicha qanday o'zgardi?", set()),
        ("Har oyda o'rtacha narx qancha bo'lgan?", set()),
        ("Средний чек в месяц", set()),
        ("average order value by month", set()),
        ("Oxirgi 30 kunda o'rtacha savdo qancha?", set()),
        ("Shu oyda bitta savdo o'rtacha qancha?", set()),
        ("O'rtacha oylik maosh qancha?", set()),
        ("Средняя зарплата в месяц", set()),
        ("O'rtacha harorat kunlar bo'yicha", set()),
    ],
)
def test_the_period_whose_average_is_asked_is_known_in_every_language(question, periods):
    assert average.asked(question) == periods


def planned(question, *steps, columns=COLUMNS):
    chosen = forms.parse(
        {"status": "ready", "message": "", "objective": "", "assumptions": [], "names": [],
         "steps": [{"title": "T", "why": "", **step} for step in steps]}
    )  # fmt: skip
    built = planner.build(
        question=question, chosen=chosen, version="original", sheet=0, columns=columns,
        dataset={"id": "a", "name": "Shop", "content_sha256": "0"}, stats=STATS, profile=True,
        review=False,
    )  # fmt: skip
    assert not [step["issues"] for step in built["steps"] if step["issues"]]
    return built["steps"]


def by(*groups, kind="aggregate", fn="mean", column=SALES, **more):
    keys = [{"column": g, "period": None} if isinstance(g, int) else
            {"column": DATE, "period": g} for g in groups]  # fmt: skip
    fns = [fn] if isinstance(fn, str) else fn
    measures = [{"fn": one, "column": None if one == "count" else column} for one in fns]
    return {"kind": kind, "group_by": keys, "measures": measures} | more


def asked_of(step):
    """What the engine is asked: the groups, the measures and which average is the answer."""
    given = step["parameters"]
    keys = [k if isinstance(k, int) else k["period"] for k in given["group_by"]]
    measures = [(m["fn"], m.get("column")) for m in given["measures"]]
    return keys, measures, step["counted"]["average"]


@pytest.mark.parametrize(
    ("question", "step", "groups"),
    [
        (MONTHLY, by("month"), ["month"]),  # the mean of a sale stood for a month
        (DAILY, by(BRANCH, "day"), [BRANCH, "day"]),
        (MONTHLY, by(), ["month"]),  # the mean of all rows
        (DAILY, by(BRANCH), [BRANCH, "day"]),
        (MONTHLY, by("month", fn=["sum", "mean"]), ["month"]),  # both: one of them is enough
        (MONTHLY, by("month", fn="sum"), ["month"]),  # a right plan
        (MONTHLY, {"kind": "summary", "columns": [SALES]}, ["month"]),
        (
            DAILY,
            {
                "kind": "ranking",
                "column": BRANCH,
                "limit": 1,
                "measures": [{"fn": "mean", "column": SALES}],
            },
            [BRANCH, "day"],
        ),
    ],
)
def test_the_mean_of_a_sale_does_not_stand_for_a_day_or_a_month(question, step, groups):
    [mended] = planned(question, step)
    asked = "day" if question == DAILY else "month"
    assert asked_of(mended) == (groups, [("sum", SALES)], asked)
    assert mended["counted"]["measures"] == [{"fn": "sum", "columns": ["Summa"]}]
    # Of several branches the best come first, because a long list is cut.
    assert mended["parameters"].get("sort_by") == (0 if BRANCH in groups else None)


def test_pieces_and_profit_are_added_up_as_sales_are():
    [pieces] = planned("Haftasiga o'rtacha necha dona sotiladi?", by("week", column=PIECES))
    assert asked_of(pieces) == (["week"], [("sum", PIECES)], "week")
    [profit] = planned("oyiga o'rtacha qancha foyda qilaman", by("month", column=PROFIT))
    assert asked_of(profit) == (["month"], [("sum", PROFIT)], "month")


def test_a_trend_keeps_its_form():
    trend = {"kind": "trend", "column": DATE, "period": "month",
             "measures": [{"fn": "mean", "column": SALES}]}  # fmt: skip
    [step] = planned(MONTHLY, trend)
    assert step["operation"] == "trend" and step["counted"]["average"] == "month"
    assert step["parameters"]["measure"] == {"fn": "sum", "column": SALES}
    [other] = planned("Kuniga o'rtacha savdo qancha?", trend)  # by months it tells no day
    assert other["parameters"]["measure"]["fn"] == "mean" and not other["counted"]["average"]


@pytest.mark.parametrize(
    ("question", "step", "how"),
    [
        ("Oylar bo'yicha savdo", by("month"), {}),  # no average is asked for
        ("O'rtacha chek oyma-oy qancha?", by("month"), {}),  # that of one sale is
        (MONTHLY, by("month", column=PRICE), {}),  # prices are never added up
        (MONTHLY, by("day"), {}),  # another period
        (MONTHLY, {"kind": "ranking", "column": GOODS,
                   "measures": [{"fn": "mean", "column": PRICE}]}, {}),
        (MONTHLY, by(), {"columns": [*COLUMNS, {"name": "To'landi", "type": "date"}]}),  # of which?
        ("O'rtacha kunlik savdo?", by("day"), {"columns": [COLUMNS[0], *(
            {**c, "role": None} for c in COLUMNS[1:])]}),  # it is not known that these add up
    ],
)  # fmt: skip
def test_other_means_stay_as_they_are(question, step, how):
    [kept] = planned(question, step, **how)
    given = kept["parameters"]
    assert {m["fn"] for m in given.get("measures") or [given["measure"]]} == {"mean"}


def test_what_people_earn_is_not_what_they_sell():
    wages = [COLUMNS[0], {"name": "Oylik maosh", "type": "integer", "role": "sales"}]
    assert average.of_rows(wages) == set()
    assert average.of_rows(COLUMNS) == {PIECES, SALES, PROFIT}


def test_the_best_one_of_a_list_is_not_calculated_again():
    every = by(BRANCH, "day", fn="sum", order="desc", limit=100)
    best = by(BRANCH, "day", fn="sum", order="desc", limit=1)
    for steps in ((every, best), (best, every)):
        [step] = planned(DAILY, *steps)
        assert step["n"] == 1 and step["parameters"]["limit"] == 100
    # The mean and the sum of the same days are one step after the mean is mended.
    assert len(planned(DAILY, by(BRANCH, "day"), by(BRANCH, "day", fn="sum"))) == 1
    assert [s["n"] for s in planned(DAILY, every, by("month", fn="sum"), best)] == [1, 2]
    # For another question the best three and the whole list are two things.
    assert len(planned("Filiallar kunma-kun", every, best)) == 2


def test_the_model_reads_the_averages_and_not_hundreds_of_days():
    told = {"key": ["Chilonzor"], "per": "day", "fn": "sum", "column": SALES, "average": 5}
    done = {
        "status": "succeeded",
        "title": "T",
        "verification": {"status": "verified"},
        "data": {"totals": [90], "averages": [told], "groups": [{}] * 442, "group_count": 442},
    }
    shown = service._for_model(done, {"average": "day"})["data"]
    assert shown == {"totals": [90], "averages": [told]}
    assert len(service._for_model(done, {"average": None})["data"]["groups"]) == 442
    assert len(service._for_model(done)["data"]["groups"]) == 442
    # What the prices of a day add up to is nothing, so nobody is told it unasked.
    prices = {**told, "column": PRICE}
    of_prices = done | {"data": done["data"] | {
        "averages": [prices, told, {**prices, "fn": "count", "column": None}],
        "measures": [{"fn": "mean", "column": PRICE}, {"fn": "sum", "column": SALES}]}}  # fmt: skip
    kept = service._for_model(of_prices)["data"]["averages"]
    assert [a["column"] for a in kept] == [SALES, None]
    # Without branches the days are few words more, and tell which was the best.
    alone = done | {"data": done["data"] | {"averages": [{**told, "key": None} | {}]}}
    del alone["data"]["averages"][0]["key"]
    assert len(service._for_model(alone, {"average": "day"})["data"]["groups"]) == 442

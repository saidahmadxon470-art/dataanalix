"""The desk of a file: which columns it takes, the profit it works out, the rules that say what
stands out, and that every number on it comes from the engine and was checked."""

import csv
import datetime as dt
import io
import time

import pytest
from dataanalix_engine import analytics

from app.analysis import service as analysis
from app.analysis.sheet import open_sheet
from app.analyst import counted
from app.dashboard import choice, columns, derive, service, source
from app.preview import index
from app.schemas.dashboard import Dashboard, DashboardRequest
from app.verification import service as verifying

DAY = dt.timedelta(days=1)
MONDAY = dt.date(2026, 10, 5)
NOBODY = "00000000-0000-0000-0000-000000000000"


def table(*rows, header) -> bytes:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([header, *rows])
    return out.getvalue().encode()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Makes the desk of a file without a database: only finding the kept index is left out."""
    limits, memory = analytics.Limits(), service.Memory()

    def make(
        content: bytes, seconds: float = 60, sent: str = "2027-02-01", kept: dict | None = None,
        **body,
    ) -> dict:  # fmt: skip
        path, target = tmp_path / "file.csv", tmp_path / f"{hash(content)}.sqlite"
        when = dt.datetime.fromisoformat(sent).replace(tzinfo=dt.UTC)
        if not target.exists():
            path.write_bytes(content)
            index.build(path, "csv", target, sent=when.date())
        monkeypatch.setattr(service, "indexed", lambda *_: (target, None))
        made = service.make(
            None, None,
            {"id": "a", "content_sha256": str(hash(content)), "created_at": when,
             "desk_choice": kept},
            DashboardRequest(**body), limits, memory, seconds,
        )  # fmt: skip
        Dashboard(dataset_id=NOBODY, **made)  # what the API may answer
        return made

    return make


def panel(made: dict, name: str) -> dict | None:
    return next((p for p in made["panels"] if p["id"] == name), None)


def card(made: dict, name: str) -> dict | None:
    return next((c for c in made["cards"] if c["id"] == name), None)


def told(made: dict) -> dict:
    return {i["code"]: i["facts"] for i in made["insights"]}


# --- columns ---------------------------------------------------------------------------------


def info(*named) -> dict:
    return {"name": "", "rows": 9, "comma": False,
            "columns": [{"name": name, "type": kind} for name, kind in named]}  # fmt: skip


def test_finds_what_else_people_ask_by():
    roles, unsure = columns.find(
        info(("Sana", "date"), ("Chek raqami", "integer"), ("Mahsulot", "text"),
             ("Soni", "integer"), ("Summa", "integer"), ("To'lov turi", "text"),
             ("Sotuvchi", "text"), ("Mijoz telefoni", "text"), ("Mijoz", "text"),
             ("Tannarx", "integer"))
    )  # fmt: skip
    assert {role: at for role, at in roles.items() if at is not None} == {
        "date": 0, "receipt": 1, "product": 2, "quantity": 3, "amount": 4, "payment": 5,
        "seller": 6, "customer": 8, "cost": 9,
    }  # fmt: skip
    assert unsure == []


def test_a_chosen_column_wins_and_none_means_none():
    shop = info(("Sana", "date"), ("Mahsulot", "text"), ("Tur", "text"), ("Summa", "integer"))
    roles, _ = columns.find(shop, {"product": 2, "category": None})
    assert (roles["product"], roles["category"], roles["amount"]) == (2, None, 3)
    assert columns.bad(shop["columns"], roles) is None
    assert columns.bad(shop["columns"], roles | {"amount": 1}) == "amount"
    assert columns.bad(shop["columns"], roles | {"date": 3}) == "date"
    assert columns.bad(shop["columns"], roles | {"seller": 40}) == "seller"


def test_profit_in_percent_is_not_profit():
    assert source.profit_column(info(("Foyda, %", "decimal"))["columns"]) is None
    assert source.profit_column(info(("Foyda", "integer"))["columns"]) == 0


# --- the rules -------------------------------------------------------------------------------


def daily(values, first=MONDAY) -> derive.Daily:
    return {first + n * DAY: (float(v), int(bool(v))) for n, v in enumerate(values)}


def test_weeks_that_the_file_covers_in_part_are_marked():
    found = derive.series(daily([1] * 17, MONDAY + 2 * DAY), "week")
    assert [(p["value"], p["partial"]) for p in found] == [(5, True), (7, False), (5, True)]
    assert [p["partial"] for p in derive.series(daily([1] * 14), "week")] == [False, False]
    months = derive.series(daily([1] * 40, dt.date(2026, 10, 1)), "month")
    assert [(p["label"], p["value"], p["partial"]) for p in months] == [
        ("2026-10", 31, False), ("2026-11", 9, True),
    ]  # fmt: skip


def test_a_line_has_a_readable_number_of_points():
    assert derive.periods(daily([1] * 20)) == (["day"], "day")
    assert derive.periods(daily([1] * 90)) == (["day", "week", "month"], "week")
    assert derive.periods(daily([1] * 800)) == (["week", "month"], "month")


def test_weekdays_leave_out_days_without_sales():
    found = derive.weekdays(daily([10, 0, 20, 0, 0, 0, 0, 30, 0, 40, 0, 0, 0, 0]))
    assert [(d["weekday"], d["value"], d["days"]) for d in found[:3]] == [
        (1, 20, 2), (2, 0, 0), (3, 30, 2),
    ]  # fmt: skip
    assert derive.weekdays(daily([1] * 13)) == []


def test_abc_by_hand():
    # 60 + 15 + 5 = 80 %, then 15 %, then the rest.
    values = [60, 15, 5, 5, 5, 5, 2, 1, 1, 1]
    assert derive.abc(values) == {"a": 3, "b": 3, "c": 4, "goods": 10}
    assert derive.abc(values[:9]) is None  # too few to sort
    assert derive.abc([0.0] * 20) is None


def test_movers_are_changes_that_matter():
    found = derive.movers(
        {"A": 300, "B": 100, "C": 1001, "New": 50, "Tiny": 2},
        {"A": 100, "B": 200, "C": 1000, "Gone": 70, "Tiny": 1},
    )
    assert [(c["label"], c["percent"]) for c in found["up"]] == [("A", 200)]
    assert [(c["label"], c["percent"]) for c in found["down"]] == [("B", -50)]


def test_goods_that_stopped_selling():
    assert derive.asleep({"A": 1.0}, {"A": 5.0, "B": 3.0, "C": 9.0, "D": 0.0}) == [
        {"label": "C", "value": 9.0},
        {"label": "B", "value": 3.0},
    ]


def test_an_unusual_day_is_told_and_an_unfinished_one_is_not():
    values = [100] * 35
    values[8], values[20], values[34] = 400, 10, 5
    found = derive.unusual(daily(values))
    assert [(f["day"], f["value"], f["usual"]) for f in found] == [
        ("2026-10-25", 10, 100), ("2026-10-13", 400, 100),
    ]  # fmt: skip
    assert derive.unusual(daily(values[:27])) == []


def test_the_forecast_is_the_usual_week_and_says_how_far_off_it_was():
    week = [100, 100, 100, 100, 100, 200, 50]
    found = derive.forecast(daily(week * 9))
    assert (found["first"], found["last"], found["value"]) == ("2026-12-07", "2026-12-13", 750)
    assert found["error"] == 0 and (found["low"], found["high"]) == (712.5, 787.5)
    assert derive.forecast(daily(week * 6)) is None  # too little to try it on
    wild = [value * (1 + 9 * (n // 7 % 2)) for n, value in enumerate(week * 9)]
    assert derive.forecast(daily(wild)) is None  # it was too far off


# --- the desk ----------------------------------------------------------------------------------

GOODS = {"Non": (4000, 3000), "Sut": (12000, 9000), "Choy": (30000, 33000)}


def shop(days: int = 70) -> bytes:
    """Three goods a day; tea costs more than it brings, and is not sold in the last month."""
    rows = []
    for n in range(days):
        day = MONDAY + n * DAY
        for good, (price, cost) in GOODS.items():
            if good == "Choy" and n >= days - 28:
                continue
            count = 1 + n % 3 + 2 * (day.isoweekday() == 6)
            pay = "Naqd" if n % 2 else "Karta"
            rows.append([day.isoformat(), good, count, price, cost, count * price, pay])
    return table(*rows, header=["Sana", "Mahsulot", "Soni", "Narx", "Tannarx", "Summa", "To'lov"])


def by_hand(content: bytes, first=None, last=None, **where) -> dict:
    """Added up with the standard library only."""
    rows = list(csv.DictReader(io.StringIO(content.decode())))
    rows = [r for r in rows if all(r[k] == v for k, v in where.items())]
    if first:
        rows = [r for r in rows if first <= r["Sana"] <= last]
    sales = sum(int(r["Summa"]) for r in rows)
    return {
        "sales": sales,
        "profit": sales - sum(int(r["Tannarx"]) * int(r["Soni"]) for r in rows),
        "rows": len(rows),
        "quantity": sum(int(r["Soni"]) for r in rows),
    }


def test_the_figures_are_right_and_checked(desk):
    content = shop()
    made, wanted = desk(content), by_hand(shop())
    assert made["status"] == "ready" and made["complete"] and made["measure"] == "money"
    assert {name: card(made, name)["value"] for name in wanted} == wanted
    assert card(made, "average")["value"] == pytest.approx(wanted["sales"] / wanted["rows"])
    assert card(made, "profit")["share"] == pytest.approx(wanted["profit"] / wanted["sales"] * 100)
    assert card(made, "sales")["before"] is None  # the whole file: nothing before it
    assert made["checks"]["unverified"] == made["checks"]["failed"] == 0
    assert made["checks"]["verified"] >= 5
    assert (made["span"]["first"], made["stretch"]) == ("2026-10-05", 70)


def test_the_panels_of_a_shop(desk):
    content = shop()
    made = desk(content)
    goods = panel(made, "product")
    assert [r["label"] for r in goods["rows"]] == ["Choy", "Sut", "Non"]
    for row in goods["rows"]:
        assert row["value"] == by_hand(content, Mahsulot=row["label"])["sales"]
        assert row["profit"] == by_hand(content, Mahsulot=row["label"])["profit"]
    assert {r["label"] for r in panel(made, "payment")["rows"]} == {"Naqd", "Karta"}
    assert (
        sum(p["value"] for p in panel(made, "trend")["series"]["week"]) == by_hand(content)["sales"]
    )
    assert [d["weekday"] for d in panel(made, "weekdays")["rows"]] == [1, 2, 3, 4, 5, 6, 7]
    asleep = panel(made, "asleep")
    assert asleep["count"] == 1 and asleep["rows"][0]["label"] == "Choy"


def test_what_stands_out(desk):
    found = told(desk(shop()))
    assert found["loss"]["label"] == "Choy" and found["loss"]["value"] < 0
    assert found["asleep"]["labels"] == ["Choy"]
    assert found["weekday"]["strong"] == 6
    assert found["best"]["label"] == "Choy"


def test_a_time_is_shown_beside_as_much_time_before_it(desk):
    content = shop()
    made = desk(content, days=14)
    first, last = "2026-11-30", "2026-12-13"
    assert (made["window"]["first"], made["window"]["last"]) == (first, last)
    now, before = by_hand(content, first, last), by_hand(content, "2026-11-16", "2026-11-29")
    sales = card(made, "sales")
    assert (sales["value"], sales["before"]) == (now["sales"], before["sales"])
    assert sales["percent"] == pytest.approx((now["sales"] / before["sales"] - 1) * 100)
    assert "forecast" not in told(made)


def test_dates_can_be_given_and_the_first_days_have_nothing_before(desk):
    made = desk(shop(), first="2026-10-05", last="2026-10-11")
    assert made["window"]["last"] == "2026-10-11" and made["before"] is None
    assert card(made, "sales")["before"] is None


def test_a_click_on_one_value_filters_everything(desk):
    content = shop()
    made = desk(content, filters=[{"column": 6, "value": "Naqd"}])
    assert card(made, "sales")["value"] == by_hand(content, **{"To'lov": "Naqd"})["sales"]
    trend = panel(made, "trend")["series"]["week"]
    assert sum(p["value"] for p in trend) == card(made, "sales")["value"]
    assert panel(made, "payment") is None  # one value has nothing to be compared with
    assert "forecast" not in told(made)


def test_empty_cells_can_be_clicked_too(desk):
    rows = [["2026-10-05", "Non", 5], ["2026-10-06", "", 7], ["2026-10-07", "Sut", 9]]
    content = table(*rows, header=["Sana", "Mahsulot", "Summa"])
    assert None in [r["label"] for r in panel(desk(content), "product")["rows"]]
    made = desk(content, filters=[{"column": 1, "value": None}])
    assert card(made, "sales")["value"] == 7


def test_the_cost_of_the_whole_sale_is_not_multiplied_again(desk):
    rows = [["2026-10-05", "Non", n, n * 4000, n * 3000] for n in range(2, 9)]
    content = table(*rows, header=["Sana", "Mahsulot", "Soni", "Summa", "Tannarx summasi"])
    assert card(desk(content), "profit")["value"] == sum(n * 1000 for n in range(2, 9))


def test_cost_beside_the_money_of_the_sale_is_what_the_goods_cost(desk):
    rows = [["2026-10-05", "Tea", n, 4000, 3000, n * 4000] for n in range(2, 9)]
    content = table(*rows, header=["Date", "Product", "Qty", "Price", "Cost", "Total"])
    made = desk(content)
    assert card(made, "sales")["value"] == sum(n * 4000 for n in range(2, 9))
    assert card(made, "profit")["value"] == sum(n * 1000 for n in range(2, 9))
    # But where price times quantity is the cost, that is the money of the sale.
    rows = [["2026-10-05", "Tea", n, 4000, n * 4000] for n in range(2, 9)]
    made = desk(table(*rows, header=["Date", "Product", "Qty", "Price", "Cost"]))
    assert card(made, "sales")["value"] == sum(n * 4000 for n in range(2, 9))
    assert card(made, "profit") is None


def test_a_cost_that_cannot_be_true_gives_no_profit(desk):
    rows = [["2026-10-05", "Non", n, n * 4000, 90000 * n] for n in range(2, 9)]
    content = table(*rows, header=["Sana", "Mahsulot", "Soni", "Summa", "Tannarx"])
    assert card(desk(content), "profit") is None


def test_a_sale_without_a_known_cost_is_left_out_of_the_profit(desk):
    rows = [["2026-10-05", "Non", 2, 8000, 3000], ["2026-10-06", "Sut", 2, 24000, ""],
            ["2026-10-07", "Non", 3, 12000, 3000]]  # fmt: skip
    content = table(*rows, header=["Sana", "Mahsulot", "Soni", "Summa", "Tannarx"])
    made = desk(content)
    assert card(made, "sales")["value"] == 44000
    profit = card(made, "profit")
    assert (profit["value"], profit["missing"]) == (5000, 1)
    # 5,000 is no known part of 44,000, and says nothing of every 100 of sales.
    assert profit["share"] is None and "margin" not in told(made)
    whole = desk(shop())
    assert card(whole, "profit")["missing"] == 0 and "margin" in told(whole)


def test_a_question_about_profit_finds_the_same_profit_as_the_desk(tmp_path):
    content = shop()
    path, target = tmp_path / "file.csv", tmp_path / "file.sqlite"
    path.write_bytes(content)
    index.build(path, "csv", target)
    sheet = open_sheet(target, 0)
    assert [c.name for c in sheet.columns][6:] == ["To'lov", "Foyda (Summa − Tannarx × Soni)"]
    asked = {"measures": [{"fn": "sum", "column": 7}], "group_by": [{"column": 1}]}
    done = analysis.execute(target, 0, "aggregate", asked, [], analytics.Limits())
    found = {group["key"][0]: group["values"][0] for group in done["data"]["groups"]}
    assert found == {name: by_hand(content, Mahsulot=name)["profit"] for name in GOODS}
    assert found["Choy"] < 0  # sold for less than it cost
    status = verifying.check_result(
        sheet, "aggregate", asked, [], done, seconds=30, wait=1
    )  # fmt: skip
    assert status == "verified"
    # What makes two rows alike is only what the file itself holds.
    assert len(verifying._own_rows(target, 0).columns) == 7
    assert open_sheet(target, 1) is None


def test_an_answer_about_profit_says_how_many_sales_have_no_cost(tmp_path):
    head, *lines = shop().decode().splitlines()
    at = head.split(",").index("Tannarx")
    for n in (3, 5, 8):  # nobody wrote what these cost
        cells = lines[n].split(",")
        cells[at] = ""
        lines[n] = ",".join(cells)
    path, target = tmp_path / "file.csv", tmp_path / "file.sqlite"
    path.write_text("\n".join([head, *lines]), encoding="utf8")
    index.build(path, "csv", target)
    name, last = open_sheet(target, 0).columns[-1].name, 7
    assert name.startswith("Foyda (")
    asked = {"measures": [{"fn": "sum", "column": last}], "group_by": []}
    done = analysis.execute(target, 0, "aggregate", asked, [], analytics.Limits())
    told = counted.left_out({"operation": "aggregate", **asked}, done)
    assert told == [{"column": name, "count": 3}]


def test_a_profit_that_was_worked_out_is_named_in_the_language_of_the_file():
    def named(*names, quantity=None):
        rows = [{"name": name, "type": "integer"} for name in names]
        return source._named(rows, 0, 1, quantity)

    assert named("Summa", "Kelish narxi", "Soni", quantity=2) == (
        "Foyda (Summa − Kelish narxi × Soni)"
    )
    assert named("Сумма", "Себестоимость") == "Прибыль (Сумма − Себестоимость)"
    assert named("Сумма", "Таннархи", "Маҳсулот") == "Фойда (Сумма − Таннархи)"
    assert named("Amount", "Unit cost") == "Profit (Amount − Unit cost)"
    assert named("Summa " * 20, "Tannarx") == "Foyda"  # too long to be shown whole


def test_a_file_that_is_not_about_sales(desk):
    rows = [[f"Kishi {n}", ["Toshkent", "Samarqand"][n % 2], 20 + n % 30, "ha" if n % 3 else "yo'q"]
            for n in range(60)]  # fmt: skip
    made = desk(table(*rows, header=["Ism", "Shahar", "Yosh", "Rozi"]))
    assert made["measure"] == "count" and card(made, "rows")["value"] == 60
    assert card(made, "sales") is None and card(made, "mean")["name"] == "Yosh"
    names = [p["name"] for p in made["panels"]]
    assert "Shahar" in names and "Rozi" in names and "Ism" not in names


def test_numbers_that_the_verifier_does_not_agree_with_are_not_shown(desk, monkeypatch):
    monkeypatch.setattr(service.verifying, "check_result", lambda *_, **__: "failed")
    made = desk(shop())
    assert made["cards"] == [] and made["panels"] == [] and made["insights"] == []
    assert made["checks"]["failed"] > 0


def test_what_does_not_fit_in_the_time_is_said_to_be_missing(desk):
    made = desk(shop(), seconds=0)
    assert made["complete"] is False and made["cards"] == []
    assert desk(shop())["complete"] is True  # nothing wrong was remembered


def test_the_same_question_is_answered_from_memory(desk, monkeypatch):
    first = desk(shop())
    monkeypatch.setattr(service.analysis, "execute", lambda *_, **__: pytest.fail("asked again"))
    started = time.perf_counter()
    assert desk(shop()) == first
    assert time.perf_counter() - started < 1


def test_wrong_columns_are_refused(desk):
    assert desk(shop(), columns={"amount": 1})["error_code"] == "dashboard_bad_columns"
    assert desk(shop(), filters=[{"column": 77, "value": "x"}])["error_code"] == (
        "dashboard_bad_columns"
    )
    assert desk(shop(), sheet=3)["error_code"] == "dashboard_empty"


def test_memory_forgets_the_oldest():
    memory = service.Memory(20)  # room for two of these
    for name in "abc":
        memory.put(name, {"n": name})
    assert memory.get("a") is None and memory.get("c") == {"n": "c"}
    memory.put("b", {"n": "b"})  # written again, it takes its room once
    assert memory.get("b") == {"n": "b"} and memory.get("c") == {"n": "c"}


# --- lists of goods, days side by side, months -------------------------------------------------

PRICES = {"Non": 4000, "Sut": 12000, "Choy": 45000}
MONTHS = [f"{name} 2026" for name in ("Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun")]


def notebook(names, sold=lambda n, good: (n * 7 + good) % 5) -> bytes:
    """A row for each good and a column for each day or month, with the pieces that were sold."""
    rows = [
        [name, price, *(sold(n, good) or "" for n in range(len(names)))]
        for good, (name, price) in enumerate(PRICES.items())
    ]
    return table(*rows, header=["Tovar", "Narx", *names])


def growing(n: int, good: int) -> int:
    return 40 + 9 * n + good


def counted_by_hand(content: bytes) -> tuple[int, int]:
    _, *rows = csv.reader(io.StringIO(content.decode()))
    pieces = {name: sum(int(cell or 0) for cell in cells) for name, _, *cells in rows}
    return sum(pieces.values()), sum(PRICES[name] * count for name, count in pieces.items())


def test_goods_without_prices_are_told_in_pieces(desk):
    sold = [n % 7 + 1 for n in range(70)]
    rows = [[MONDAY + n * DAY, name, count] for n, count in enumerate(sold) for name in "AB"]
    made = desk(table(*rows, header=["Sana", "Mahsulot", "Soni"]))
    assert made["measure"] == "pieces"
    assert [c["id"] for c in made["cards"]] == ["quantity", "rows", "day"]
    assert card(made, "quantity")["value"] == sum(row[2] for row in rows)
    assert [row["value"] for row in panel(made, "product")["rows"]] == [sum(sold)] * 2
    assert "best_pieces" in told(made) and "best" not in told(made)
    assert told(made)["forecast_pieces"]["value"] == 2 * sum(sold[:7])


def test_days_side_by_side_make_a_desk_like_any_other(desk):
    content = notebook([f"{MONDAY + n * DAY:%d.%m.%Y}" for n in range(28)])
    made = desk(content)
    pieces, money = counted_by_hand(content)
    assert made["measure"] == "money" and made["span"] == {
        "first": MONDAY.isoformat(), "last": (MONDAY + 27 * DAY).isoformat(),
    }  # fmt: skip
    assert (card(made, "sales")["value"], card(made, "quantity")["value"]) == (money, pieces)
    assert made["checks"]["failed"] == made["checks"]["unverified"] == 0
    # A row is what came of one good on one day: how many sales that were, nobody knows.
    assert card(made, "rows") is card(made, "average") is None
    points = panel(made, "trend")["series"]["day"]
    assert len(points) == 28 and {point["rows"] for point in points} == {None}
    assert {row["rows"] for row in panel(made, "product")["rows"]} == {None}
    assert panel(made, "weekdays") is not None
    # The sheet as it is in the file is not offered: nothing in it is the money.
    assert made["sheet"] == 1 and [s["index"] for s in made["sheets"]] == [1]


def test_a_file_by_months_says_nothing_of_days(desk):
    content = notebook(MONTHS, growing)
    made = desk(content, sent="2026-07-03")
    assert card(made, "sales")["value"] == counted_by_hand(content)[1]
    assert made["span"] == {"first": "2026-01-01", "last": "2026-06-30"}
    trend = panel(made, "trend")
    assert list(trend["series"]) == ["month"] and len(trend["series"]["month"]) == 6
    assert not any(point["partial"] for point in trend["series"]["month"])
    assert card(made, "day") is None and panel(made, "weekdays") is None
    assert not told(made).keys() & {"weekday", "unusual_high", "unusual_low", "forecast"}
    assert panel(made, "movers") is not None  # June beside May


def test_the_last_months_are_put_beside_as_many_before(desk):
    made = desk(notebook(MONTHS, growing), sent="2026-07-03", days=90)
    assert made["window"] == {"first": "2026-04-01", "last": "2026-06-30"}
    assert made["before"] == {"first": "2026-01-01", "last": "2026-03-31"}
    now, before = (
        sum(price * growing(n, good) for n in months for good, price in enumerate(PRICES.values()))
        for months in (range(3, 6), range(3))
    )
    assert card(made, "sales")["value"] == now and card(made, "sales")["before"] == before


def test_a_month_that_has_not_ended_is_not_put_beside_a_whole_one(desk):
    content = notebook(MONTHS, growing)
    made = desk(content, sent="2026-06-12")
    assert [p["partial"] for p in panel(made, "trend")["series"]["month"]] == [False] * 5 + [True]
    may = next(row for row in panel(made, "movers")["up"] if row["label"] == "Choy")
    assert (may["value"], may["before"]) == tuple(45000 * growing(n, 2) for n in (4, 3))
    assert desk(content, sent="2026-06-12", days=30)["before"] is None


def test_goods_that_stopped_selling_are_told_by_months_too(desk):
    # Bread has not sold since March, and milk not in May, but again in the days of June.
    empty = {(n, 0) for n in range(3, 6)} | {(4, 1)}
    content = notebook(MONTHS, lambda n, good: 0 if (n, good) in empty else growing(n, good))
    made = desk(content, sent="2026-06-12")
    assert [row["label"] for row in panel(made, "asleep")["rows"]] == ["Non"]
    assert told(made)["asleep"]["labels"] == ["Non"]


def test_of_a_month_a_file_by_months_knows_only_all_of_it(desk):
    made = desk(notebook(MONTHS, growing), sent="2026-07-03", first="2026-04-20", last="2026-05-03")
    assert made["window"] == {"first": "2026-04-01", "last": "2026-05-31"}
    assert made["before"] == {"first": "2026-02-01", "last": "2026-03-31"}
    assert card(made, "sales")["value"] == sum(
        price * growing(n, good) for n in (3, 4) for good, price in enumerate(PRICES.values())
    )


def test_numbers_that_the_file_does_not_name_are_asked_about(desk):
    rows = [["Kreditlar", 1234567.89, 2234567.91], ["Mijozlar", 1203, 1310], ["NPL, %", 2.1, 3.4]]
    content = table(*rows, header=["Ko'rsatkich", "Yanvar 2026", "Fevral 2026"])
    made = desk(content)
    assert made["measure"] == "count" and made["unsure"] == ["amount"]
    names = {column["index"]: column["name"] for column in made["columns"]}
    assert names[2] == "Natija"  # what the user may choose
    chosen = desk(content, columns={"amount": 2})
    assert chosen["measure"] == "money" and chosen["unsure"] == []


# --- what the owner chose -----------------------------------------------------------------------

OWED = ["Sana", "Mahsulot", "Summa", "Qarz summasi"]
KEPT = {
    "sheet": 0,
    "columns": {"0": {"amount": {"at": 3, "name": "Qarz summasi"}, "product": None}},
}


def test_columns_that_were_chosen_before_are_taken_again(desk):
    rows = [[MONDAY + n * DAY, "Non", 1000 + n, 500 + n] for n in range(20)]
    content = table(*rows, header=OWED)
    assert desk(content)["roles"]["amount"] == 2 and desk(content)["chosen"] == []
    made = desk(content, kept=KEPT)
    assert made["roles"]["amount"] == 3 and made["chosen"] == ["amount", "product"]
    assert card(made, "sales")["value"] == sum(row[3] for row in rows)
    assert panel(made, "product") is None
    # What is asked for now goes before it, and what is to be forgotten is not used.
    assert desk(content, kept=KEPT, columns={"amount": 2})["roles"]["product"] == 1
    forgotten = desk(content, kept=KEPT, remember=False)
    assert forgotten["roles"]["amount"] == 2 and forgotten["chosen"] == []


def test_a_choice_follows_its_column_and_never_breaks_the_desk():
    info = {
        "columns": [
            {"name": "Sana", "type": "date"},
            {"name": "Izoh", "type": "text"},
            {"name": "Summa", "type": "integer"},
        ]
    }
    chosen = {
        "amount": {"at": 1, "name": "Summa"},  # read by newer rules, it stands elsewhere
        "cost": {"at": 1, "name": "Izoh"},  # holds words now
        "profit": {"at": 5, "name": "Foyda"},  # is gone
        "seller": None,
    }
    dataset = {"desk_choice": {"sheet": 7, "columns": {"0": chosen}}}
    assert choice.columns(dataset, 0, info) == {"amount": 2, "seller": None}
    assert choice.columns(dataset, 1, info) == choice.columns({}, 0, info) == {}
    sheets = [info | {"name": "Savdo", "rows": 9}, info | {"name": "Bo'sh", "rows": 0}]
    assert choice.sheet(dataset, sheets) == choice.sheet({}, sheets) == (0, True)
    assert choice.sheet({"desk_choice": {"sheet": 1}}, sheets) == (0, True)  # nothing is in it


def test_a_column_that_was_named_is_nothing_else_any_more():
    names = ["Sana", "Mahsulot", "Summa", "Foyda"]
    kinds = ["date", "text", "integer", "integer"]
    info = {"columns": [{"name": n, "type": k} for n, k in zip(names, kinds, strict=True)]}
    assert columns.find(info)[0]["profit"] == 3
    roles, _ = columns.find(info, {"amount": 3, "seller": 1})
    assert (roles["amount"], roles["profit"]) == (3, None)
    assert (roles["seller"], roles["product"]) == (1, None)


def test_the_profit_goes_by_the_cost_that_was_chosen(tmp_path):
    path, target = tmp_path / "file.csv", tmp_path / "file.sqlite"
    bread, milk = (4500, 3000), (12000, 10000)  # what a piece is sold for, and what it cost
    sold = [("Non", 2, bread), ("Non", 3, bread), ("Non", 1, bread), ("Sut", 1, milk),
            ("Sut", 4, milk)]  # fmt: skip
    rows = [[name, count, count * price, cost] for name, count, (price, cost) in sold]
    path.write_bytes(table(*rows, header=["Mahsulot", "Soni", "Summa", "Zavodga"]))
    index.build(path, "csv", target)
    assert open_sheet(target, 0).profit is None  # nothing says that "Zavodga" is a cost
    cost = {"cost": {"at": 3, "name": "Zavodga"}}
    dataset = {"desk_choice": {"sheet": 0, "columns": {"0": cost}}}
    asked = {"group_by": [], "measures": [{"fn": "sum", "column": 4}]}
    done = analysis.execute(target, 0, "aggregate", asked, [], analytics.Limits(), dataset=dataset)
    assert done["data"]["totals"] == [sum(count * (p - c) for _, count, (p, c) in sold)]


def test_a_pharmacy_is_not_the_goods_and_an_empty_sum_is_not_in_the_average(desk):
    header = ["Sana", "Apteka_nomi", "Dori_nomi", "Jami_summa"]
    rows = [
        [f"2026-10-{1 + i % 28:02d}", ("Omad", "Shifo")[i % 2], ("Analgin", "Vizin")[i % 2], "1000"]
        for i in range(40)
    ]
    for row in rows[:10]:
        row[3] = ""
    made = desk(table(*rows, header=header))
    assert made["roles"]["product"] == 2
    cards = {card["id"]: card["value"] for card in made["cards"]}
    assert cards["sales"] == 30_000 and cards["average"] == 1000

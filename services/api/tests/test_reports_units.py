"""Reports without a database: wording, column detection, what a report shows of a result,
the rules for key findings and AI text, and the files themselves (PDF and Excel)."""

import io
import string
from datetime import date, timedelta

import pytest
from dataanalix_engine import analytics
from dataanalix_engine.analytics import Limits, MemorySource
from openpyxl import load_workbook
from reportlab.platypus import Image, KeepTogether, Paragraph, Table

from app.errors import ReportRejected
from app.preview import index
from app.profiling import service as profiling
from app.reports import ai as report_ai
from app.reports import collect, detect, findings, fmt, pdf, view, xlsx
from app.reports import why as explanation
from app.reports.text import LANGUAGES, NOUNS, STRINGS, TEXTS, Words

TOTAL = {"fn": "sum", "column": 5}
BY_DAY = {"group_by": [{"column": 0, "period": "day"}], "measures": [TOTAL], "limit": 50}


def shop() -> MemorySource:
    names = ["Sana", "Mahsulot", "Kategoriya", "Filial", "Soni", "Jami summa"]
    rows = []
    start = date(2025, 1, 1)
    for i in range(240):
        rows.append(
            [
                (start + timedelta(days=i * 3)).isoformat(),
                ["Non", "Sut", "<b>Qand</b>", "=1+1 Sovun", "Чой"][i % 5],
                ["Oziq-ovqat", "Uy"][i % 2],
                ["Chilonzor", "Yunusobod", "Sergeli"][i % 3],
                str(1 + i % 7),
                str(1000 * (1 + i % 11)),
            ]
        )
    return MemorySource(names, rows)


def result(op: str, params: dict) -> dict:
    found = analytics.run(shop(), op, params, [], Limits())
    return {k: found[k] for k in ("columns", "rows_total", "rows_used", "data", "warnings")}


def section(sid, title, op, params, status="verified", reason=None, state="ok", shape=None) -> dict:
    found = result(op, params)
    base = {
        "id": sid, "title": title, "operation": op, "run_id": None, "reused": False,
        "verification": {"status": status, "reason": reason, "id": None},
        "columns": view.used_columns(found["columns"]), "rows_used": found["rows_used"],
        "rows_total": found["rows_total"], "warnings": [],
    }  # fmt: skip
    if state == "ok":
        data, names = found["data"], found["columns"]
        shown = shape(data, names) if shape else view.normalize(op, data, names)
        base |= {"state": "ok", "view": shown}
    else:
        base |= {"state": state}
    return base


def sections(**status) -> list[dict]:
    return [
        section(
            "overview", "s_overview", "summary", {"columns": [5]},
            status.get("overview", "verified"),
        ),
        section("trend", "s_trend", "trend", {"column": 0, "period": "month", "measure": TOTAL},
                status.get("trend", "verified")),
        section("products", "s_products", "ranking", {"category": 1, "measure": TOTAL, "n": 3},
                status.get("products", "verified")),
        section("locations", "s_locations", "aggregate",
                {"group_by": [3], "measures": [TOTAL, {"fn": "count"}]},
                status.get("locations", "verified")),
        {"id": "quality", "title": "s_quality", "operation": "profile", "run_id": None,
         "reused": True, "verification": {"status": "verified", "reason": None, "id": None},
         "columns": [], "rows_used": 240, "rows_total": 240, "warnings": [], "state": "ok",
         "view": view.normalize("profile", {"rows": 240, "duplicate_rows": 4,
                                            "duplicate_percent": 1.6667}, [])
         | {"has_key": True}},
        section("daily", "s_daily", "aggregate", BY_DAY, status.get("daily", "verified"),
                shape=view.average_day),
    ]  # fmt: skip


def content(language="en", parts=None, ai=None, kind="sales", overall="verified") -> dict:
    parts = parts if parts is not None else sections()
    statuses = [p["verification"]["status"] for p in parts if "verification" in p]
    return {
        "version": 1, "kind": kind, "language": language, "title": "Test report",
        "generated_at": "2026-12-18T10:00:00+00:00",
        "dataset": {"id": "d", "name": "Shop", "filename": "shop.csv", "format": "csv",
                    "version": "original", "sheet": 0, "sheet_name": None, "rows": 240,
                    "columns": 6, "sha256": "ab" * 32},
        "columns_used": {"date": "Sana", "amount": "Jami summa", "product": "Mahsulot"},
        "verification": {"overall": overall, "counts": {
            "verified": statuses.count("verified"),
            "partially_verified": statuses.count("partially_verified"),
            "unverified": statuses.count("unverified"), "failed": statuses.count("failed"),
            "errors": sum(p["state"] in ("error", "skipped") for p in parts)}},
        "sections": parts, "findings": findings.build(parts) if kind == "sales" else [],
        "ai": ai or {"state": "off"},
        "limitations": ["section_cap", "currency", "columns_guessed", "cut_edge"],
    }  # fmt: skip


def plain(story) -> str:
    """Every word a story would print, so a test can read what a report says."""
    texts: list[str] = []

    def walk(item):
        if isinstance(item, Paragraph):
            texts.append(item.getPlainText())
        elif isinstance(item, KeepTogether):
            for sub in item._content:
                walk(sub)
        elif isinstance(item, Table):
            for row in item._cellvalues:
                for cell in row:
                    for sub in cell if isinstance(cell, list) else [cell]:
                        walk(sub)

    for item in story:
        walk(item)
    return "\n".join(texts)


# --- wording ----------------------------------------------------------------------------------


def test_every_language_has_every_word_with_the_same_blanks():
    def blanks(text: str) -> set[str]:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}

    assert LANGUAGES == ("en", "uz", "ru") == tuple(STRINGS)
    for key, texts in TEXTS.items():
        assert len(texts) == len(LANGUAGES) and all(texts), key
        assert len({frozenset(blanks(text)) for text in texts}) == 1, key
    for language in STRINGS:
        words = Words(language)
        assert words("kind_sales") and words.status("verified")
        for status in (
            "verified",
            "partially_verified",
            "unverified",
            "failed",
            "error",
            "skipped",
        ):
            assert words.status(status)


def test_counted_things_take_the_form_their_number_asks_for():
    russian = Words("ru")
    told = [russian.many(count, "week") for count in (1, 2, 5, 11, 21, 22, 112)]
    assert told == [
        "1 неделя", "2 недели", "5 недель", "11 недель", "21 неделя", "22 недели", "112 недель",
    ]  # fmt: skip
    assert [Words("en").many(count, "day") for count in (1, 2)] == ["1 day", "2 days"]
    assert Words("uz").many(5, "week") == "5 hafta"
    assert russian.many(1361, "row", fmt.number(1361, "ru")) == "1\u00a0361 строка"
    for noun, forms in NOUNS.items():
        assert len(forms) == len(LANGUAGES), noun


def test_statuses_are_never_worded_as_better_than_they_are():
    for language in LANGUAGES:
        words = Words(language)
        assert words.status("verified") != words.status("partially_verified")
        assert words.status("unverified") != words.status("verified")
        assert words.status("failed") not in (words.status("verified"), words.status("unverified"))


def test_every_reason_and_warning_the_engine_can_give_is_worded():
    for code in ("mismatch", "too_large", "busy", "timeout", "unsupported_operation",
                 "run_not_recorded", "analysis_wrong_type",
                 "analysis_too_many_groups"):  # fmt: skip
        for language in LANGUAGES:
            assert Words(language).reason(code) != Words(language)("r_other")
    assert Words("en").warning("missing_excluded", 3) == "empty cells left out: 3"
    assert Words("en").warning("nothing_like_this", 1) is None


def test_numbers_are_written_as_each_language_reads_them():
    assert fmt.number(1234567.891, "en") == "1,234,567.89"
    assert fmt.number(1234567.891, "uz") == "1 234 567,89"
    assert fmt.number(5, "en") == "5" and fmt.number(None) == "-"
    assert fmt.number(1234567.891, "ru") == "1\u00a0234\u00a0567,89"
    assert fmt.number(float("nan")) == "-" and fmt.percent(12.34, "en") == "12.3%"
    assert fmt.percent(12.34, "uz") == "12,3%" and fmt.percent(12.34, "ru") == "12,3\u00a0%"
    assert fmt.percent(12.34, "en", signed=True) == "+12.3%"
    assert fmt.percent(-12.34, "en", signed=True) == "-12.3%"
    assert fmt.amount(39680.5, "en") == "39,681" and fmt.amount(12.345, "en") == "12.35"
    units = ("K", "M", "B")
    assert [fmt.short(n, "en", units) for n in (950, 12_400, 1_250_000, 340.4e6, 2.5e9)] == [
        "950", "12.4K", "1.3M", "340M", "2.5B",
    ]  # fmt: skip
    assert fmt.number(-0.001, "en") == "0" and fmt.number(1e40, "en").count(",") == 13


def test_days_are_written_as_people_say_them():
    def span(*days: str) -> list[str]:
        first, last = (date.fromisoformat(day) for day in days)
        return [fmt.span(first, last, language) for language in LANGUAGES]

    assert span("2026-11-01", "2026-11-30") == [
        "November 2026", "2026-yil noyabr", "ноябрь 2026",
    ]  # fmt: skip
    assert span("2026-10-01", "2026-11-30") == [
        "October – November 2026", "2026-yil oktabr – noyabr", "октябрь – ноябрь 2026",
    ]  # fmt: skip
    assert span("2026-12-01", "2027-01-31") == [
        "December 2026 – January 2027", "2026-yil dekabr – 2027-yil yanvar",
        "декабрь 2026 – январь 2027",
    ]  # fmt: skip
    assert span("2026-10-01", "2026-11-29") == [
        "October 1 – November 29, 2026", "2026-yil 1-oktabr – 29-noyabr",
        "1 октября – 29 ноября 2026",
    ]  # fmt: skip
    assert span("2026-11-16", "2026-11-22") == [
        "November 16–22, 2026", "2026-yil 16–22-noyabr", "16–22 ноября 2026",
    ]  # fmt: skip
    assert span("2026-11-05", "2026-11-05") == [
        "November 5, 2026", "2026-yil 5-noyabr", "5 ноября 2026",
    ]  # fmt: skip
    for language in LANGUAGES:  # the engine's names of periods never reach a reader
        for label, kind in (("2026-W48", "week"), ("2026-Q4", "quarter"), ("2026-11", "month")):
            assert label not in fmt.period(label, kind, language)
            assert label not in fmt.period(label, kind, language, short=True)
    assert fmt.period("2026-W48", "week", "en") == "November 23–29, 2026"


# --- finding the columns of a shop's file -----------------------------------------------------


def columns(*pairs):
    return [{"name": name, "type": kind} for name, kind in pairs]


def sheet(*pairs, **known):
    return {"columns": columns(*pairs)} | known


def test_columns_are_found_from_names_in_english_and_uzbek():
    english = detect.detect(sheet(("Date", "date"), ("Product", "text"), ("City", "text"),
                                    ("Qty", "integer"), ("Revenue", "decimal")))  # fmt: skip
    assert (english["date"], english["product"], english["location"]) == (0, 1, 2)
    assert (english["quantity"], english["amount"]) == (3, 4)
    uzbek = detect.detect(sheet(("order_id", "integer"), ("Sana", "date"),
                                  ("Mahsulot nomi", "text"), ("Kategoriya", "text"),
                                  ("Filial", "text"), ("Soni", "integer"), ("Narx", "decimal"),
                                  ("Jami summa", "decimal"), ("Chegirma", "decimal")))  # fmt: skip
    assert uzbek["amount"] == 7  # the total, not the price or the discount
    assert uzbek["date"] == 1 and uzbek["quantity"] == 5 and uzbek["location"] == 4
    assert uzbek["amount_is_price"] is False


def test_an_id_is_never_taken_for_an_amount_and_a_price_is_a_flagged_fallback():
    found = detect.detect(sheet(("id", "integer"), ("Narx", "decimal"), ("Sana", "date")))
    assert found["amount"] == 1 and found["amount_is_price"] is True
    nothing = detect.detect(sheet(("order_id", "integer"), ("Note", "text")))
    assert nothing["amount"] is None


def test_a_choice_of_columns_is_checked_against_the_types_the_engine_needs():
    shop = columns(("Sana", "date"), ("Mahsulot", "text"), ("Summa", "decimal"))
    assert detect.check(shop, {"amount": 2, "date": 0}) is None
    assert detect.check(shop, {"amount": 1}) == "amount"  # text is not an amount
    assert detect.check(shop, {"amount": 2, "date": 1}) == "date"
    assert detect.check(shop, {"amount": 9}) == "amount"
    assert detect.check(shop, {"amount": None}) == "amount"


def test_sensitive_looking_columns_are_found():
    names = ["Email", "Telefon raqami", "Card number", "Mahsulot", "Jami summa", "Parol"]
    assert collect.sensitive_columns(names) == ["Email", "Telefon raqami", "Card number", "Parol"]


def test_the_period_follows_the_length_of_the_data():
    assert collect.sales_period("2026-01-01", "2026-01-20") == "day"
    assert collect.sales_period("2026-01-01", "2026-04-01") == "week"
    assert collect.sales_period("2025-01-01", "2026-06-01") == "month"
    assert collect.sales_period(None, None) == "month"


# --- what a report shows of a result ----------------------------------------------------------


def test_every_supported_result_has_a_plain_shape():
    cases = {
        "summary": {"columns": [5]},
        "frequency": {"column": 1, "limit": 3},
        "aggregate": {"group_by": [3], "measures": [TOTAL]},
        "ranking": {"category": 1, "measure": TOTAL, "n": 2},
        "compare": {"column": 3, "first": "Chilonzor", "second": "Sergeli", "measure": TOTAL},
        "trend": {"column": 0, "period": "month", "measure": TOTAL},
        "correlation": {"columns": [4, 5]},
        "distribution": {"column": 5, "bins": 5},
    }
    assert set(cases) == set(view.SUPPORTED)
    for operation, params in cases.items():
        found = result(operation, params)
        shown = view.normalize(operation, found["data"], found["columns"])
        assert shown["kind"]
        assert "column" not in str(shown) or "index" not in str(shown)  # names, not positions


def test_rows_are_not_a_supported_result():
    assert "rows" not in view.SUPPORTED
    with pytest.raises(ValueError):
        view.normalize("rows", {}, [])


def test_long_lists_are_cut_to_what_a_document_holds():
    found = result("aggregate", {"group_by": [0], "measures": [TOTAL]})
    shown = view.normalize("aggregate", found["data"], found["columns"])
    assert shown["group_count"] == 240 and len(shown["rows"]) == view.MAX_GROUPS


# --- key findings -----------------------------------------------------------------------------


def test_findings_come_from_trusted_sections_only():
    all_good = {f["code"] for f in findings.build(sections())}
    assert {"total", "best_period", "top_item", "duplicates"} <= all_good
    unchecked = findings.build(sections(overview="unverified", trend="failed"))
    codes = {f["section"] for f in unchecked}
    assert "overview" not in codes and "trend" not in codes  # nothing rests on them
    assert "products" in codes
    partly = findings.build(sections(overview="partially_verified"))
    assert any(f["section"] == "overview" and f["status"] == "partially_verified" for f in partly)


def test_a_withheld_or_failed_section_gives_no_finding():
    parts = sections()
    parts[0] = {"id": "overview", "title": "s_overview", "operation": "summary",
                "state": "withheld",
                "verification": {"status": "failed", "reason": "mismatch"}}  # fmt: skip
    assert all(f["section"] != "overview" for f in findings.build(parts))


def test_findings_read_in_every_language_with_the_numbers_of_the_results():
    for language in LANGUAGES:
        words = Words(language)
        for finding in findings.build(sections()):
            assert "{" not in findings.text(finding, words)
    total = next(f for f in findings.build(sections()) if f["code"] == "total")
    assert fmt.number(total["params"]["total"], "en") in findings.text(total, Words("en"))


def test_an_average_day_is_told_with_the_days_it_is_over():
    # 240 days with one sale each, every third day: a day without a sale is not one of them.
    [day] = [f for f in findings.build(sections()) if f["code"] == "average_day"]
    assert day["params"] == {"value": 1431000 / 240, "count": 240}
    assert (day["section"], day["status"]) == ("daily", "verified")
    assert findings.text(day, Words("en")) == (
        "A day brings 5,963 on average. Days that have sales: 240."
    )
    assert findings.text(day, Words("uz")) == (
        "Kuniga o'rtacha 5\u00a0963 savdo bo'ladi. Savdo yozilgan kunlar: 240."
    )
    for status in ("unverified", "failed"):
        told = findings.build(sections(daily=status))
        assert "average_day" not in {f["code"] for f in told}


def days_apart(*gaps: int) -> dict | None:
    """What is shown of an average day of a file with sales on days that lie so far apart."""
    day, rows = date(2026, 1, 3), []
    for gap in (0, *gaps):
        day += timedelta(days=gap)
        rows.append([day.isoformat(), "100"])
    asked = BY_DAY | {"measures": [{"fn": "sum", "column": 1}]}
    found = analytics.run(MemorySource(["Sana", "Summa"], rows), "aggregate", asked, [], Limits())
    return view.average_day(found["data"], found["columns"])


def test_a_file_that_does_not_tell_days_has_no_average_day():
    # One row for each month or week holds the sales of a month or a week, not of a day.
    assert days_apart(31, 28, 31, 30) is None
    assert days_apart(7, 7, 7, 7, 7) is None
    assert days_apart() is None  # and one day has no average
    assert days_apart(7, 7, 1, 7, 7, 7) is None  # one more sale does not change that
    # Every day but Sunday, a market at weekends, and a year that was typed wrong.
    for gaps in ((1, 1, 1, 1, 1, 2, 1, 1), (1, 6, 1, 6), (6, 1, 6), (360, 1, 1, 1, 1), (1,)):
        shown = days_apart(*gaps)
        assert (shown["average"], shown["days"]) == (100, len(gaps) + 1), gaps


# --- a report about chosen days ---------------------------------------------------------------


def d(text: str) -> date:
    return date.fromisoformat(text)


FILE = (d("2026-09-14"), d("2026-11-29"))


def test_the_days_of_a_report_are_those_that_the_file_has():
    assert collect.covered(None, FILE) == FILE and collect.covered(None, None) is None
    asked = (d("2026-10-05"), d("2026-10-11"))
    assert collect.covered(asked, FILE) == asked == collect.covered(asked, None)
    # The last day of November was a day off: it is still November.
    assert collect.covered((d("2026-11-01"), d("2026-11-30")), FILE)[1] == d("2026-11-30")
    # Half of September is not September.
    assert collect.covered((d("2026-09-01"), d("2026-09-30")), FILE)[0] == d("2026-09-14")
    with pytest.raises(ReportRejected) as refused:
        collect.covered((d("2026-12-01"), d("2026-12-31")), FILE)
    assert refused.value.code == "report_no_rows"


def test_what_came_before_is_as_long_or_the_whole_month_before():
    def before(first: str, last: str):
        found = collect.time_before((d(first), d(last)), FILE)
        return found and tuple(day.isoformat() for day in found)

    assert before("2026-11-01", "2026-11-30") == ("2026-10-01", "2026-10-31")
    assert before("2026-10-05", "2026-10-11") == ("2026-09-28", "2026-10-04")
    assert before("2026-10-05", "2026-10-05") == ("2026-10-04", "2026-10-04")
    # The file has only a part of September: a comparison with it would show a growth that is not.
    assert before("2026-10-01", "2026-10-31") is None
    assert before("2026-09-14", "2026-09-20") is None
    assert collect.time_before((d("2026-11-01"), d("2026-11-30")), None) is None


class Calculating:
    """Sections calculated from rows in memory, in place of the database and the stored files."""

    def __init__(self, source: MemorySource):
        self.source, self.asked = source, {}

    def section(self, sid, title, operation, parameters, filters=None, shape=None) -> dict:
        self.asked[sid] = filters or []
        found = analytics.run(self.source, operation, parameters, filters or [], Limits())
        base = {"id": sid, "title": title, "operation": operation, "run_id": None, "reused": False,
                "verification": {"status": "verified", "reason": None, "id": None},
                "columns": view.used_columns(found["columns"]),
                "warnings": collect._warnings(found["warnings"]),
                "rows_used": found["rows_used"], "rows_total": found["rows_total"]}  # fmt: skip
        if not found["rows_used"]:
            return base | {"state": "error", "reason": "no_rows"}
        data, names = found["data"], found["columns"]
        shown = shape(data, names) if shape else view.normalize(operation, data, names)
        return base | {"state": "ok", "view": shown}

    def quality(self, sid, title, profile) -> dict:
        self.asked[sid] = []
        return sections()[4]


def two_months(november: int = 150) -> MemorySource:
    """100 a day in October and `november` a day in November, sold at eleven at night."""
    rows = []
    for at in range(61):
        day = date(2026, 10, 1) + timedelta(days=at)
        amount = 100 if day.month == 10 else november
        rows.append([f"{day.isoformat()}T23:00:00", ["Non", "Sut"][at % 2], str(amount)])
    return MemorySource(["Sana", "Mahsulot", "Summa"], rows)


NOVEMBER = (date(2026, 11, 1), date(2026, 11, 30))


def test_a_month_is_told_beside_the_month_before_it():
    made = Calculating(two_months())
    columns = {"date": 0, "product": 1, "amount": 2}
    parts, days = collect.sales_sections(made, columns, None, NOVEMBER)
    assert days == NOVEMBER
    by_id = {part["id"]: part for part in parts}
    # What changes comes first, the tables for checking last; equal rows are not known for a month.
    assert [part["id"] for part in parts] == ["trend", "before", "products", "daily", "overview"]
    # Every part looks at the same days, the last one from morning to night.
    assert by_id["overview"]["view"]["columns"][0]["sum"] == 150 * 30
    assert by_id["daily"]["view"]["days"] == 30
    for sid in ("trend", "products", "daily", "overview"):
        assert made.asked[sid] == made.asked["overview"] != [], sid
    then = by_id["before"]["view"]
    assert (then["first"], then["last"]) == ("2026-10-01", "2026-10-31")
    assert (then["value"], then["now"], round(then["percent"], 1)) == (3100, 4500, 45.2)

    told = findings.build(parts)
    assert [f["code"] for f in told[:2]] == ["total", "more"]
    assert findings.text(told[1], Words("en")) == (
        "That is 45.2% more than the time before (October 2026), which brought 3,100."
    )
    assert "2026-yil oktabr" in findings.text(told[1], Words("uz"))
    assert "октябрь 2026" in findings.text(told[1], Words("ru"))
    [sales, day, rows] = findings.figures(parts, Words("en"))
    assert (sales["value"], sales["note"]) == ("4,500", "+45.2% against the time before")
    assert (day["value"], rows["value"], rows["note"]) == ("150", "30", "150 each on average")


@pytest.mark.parametrize("november, code", [(50, "less"), (103, "as_before"), (105, "more")])
def test_a_difference_is_told_for_what_it_is(november, code):
    # 100 a day for 31 days against 30 days: 103 a day brings nearly the same.
    parts, _ = collect.sales_sections(
        Calculating(two_months(november)), {"date": 0, "amount": 2}, None, NOVEMBER
    )
    assert findings.build(parts)[1]["code"] == code


def test_the_whole_file_is_compared_with_nothing():
    made = Calculating(two_months())
    parts, days = collect.sales_sections(made, {"date": 0, "amount": 2}, None)
    assert days == (date(2026, 10, 1), date(2026, 11, 30))
    assert "before" not in {part["id"] for part in parts}
    assert "quality" in {part["id"] for part in parts}
    assert all(filters == [] for filters in made.asked.values())
    # Without a date column there are no days at all.
    parts, days = collect.sales_sections(made, {"amount": 2}, None)
    assert days is None and {part["id"] for part in parts} == {"overview", "quality"}


def test_a_time_before_without_sales_is_left_out():
    rows = [["2026-10-01", "5"], *[[f"2026-11-{at:02}", "7"] for at in range(1, 31)]]
    made = Calculating(MemorySource(["Sana", "Summa"], rows))
    week = (date(2026, 11, 1), date(2026, 11, 7))
    parts, _ = collect.sales_sections(made, {"date": 0, "amount": 1}, None, week)
    assert made.asked["before"] and "before" not in {part["id"] for part in parts}
    assert [f["code"] for f in findings.build(parts)][0] == "total"


# --- files kept by months, and those with the days side by side --------------------------------

HALF_YEAR = (date(2026, 1, 1), date(2026, 6, 30))
JUNE = (date(2026, 6, 1), date(2026, 6, 30))


def by_months(*money: int) -> MemorySource:
    rows = [[f"2026-{at:02}-01", str(brought)] for at, brought in enumerate(money, 1)]
    return MemorySource(["Oy", "Summa"], rows)


def of_months(asked=None, months=HALF_YEAR):
    made = Calculating(by_months(300, 320, 310, 330, 350, 200))
    parts, days = collect.sales_sections(made, {"date": 0, "amount": 1}, None, asked, months=months)
    return {part["id"]: part for part in parts}, days


def test_the_date_of_a_month_tells_of_all_of_it():
    parts, days = of_months()
    assert days == HALF_YEAR and parts["trend"]["view"]["period"] == "month"
    assert "daily" not in parts  # a month's sales are not a day's
    [worst] = [f for f in findings.build([*parts.values()]) if f["code"] == "worst_period"]
    assert worst["params"]["label"] == "2026-06" and worst["params"]["value"] == 200
    # A spring of three months is not drawn by weeks.
    spring, _ = of_months((date(2026, 3, 1), date(2026, 5, 31)))
    assert [p["label"] for p in spring["trend"]["view"]["points"]] == [
        "2026-03", "2026-04", "2026-05",
    ]  # fmt: skip


def test_a_month_is_told_beside_the_one_before_it_where_each_has_one_date():
    parts, days = of_months(JUNE)
    then = parts["before"]["view"]
    assert days == JUNE and (then["first"], then["last"]) == ("2026-05-01", "2026-05-31")
    assert (then["value"], then["now"], round(then["percent"])) == (350, 200, -43)


def test_a_month_that_was_not_over_is_no_fall():
    """The file was sent on the 12th of June."""
    sent = (HALF_YEAR[0], date(2026, 6, 12))
    parts, days = of_months(JUNE, sent)
    assert days == (date(2026, 6, 1), date(2026, 6, 12)) and "before" not in parts
    parts, days = of_months(months=sent)
    [worst] = [f for f in findings.build([*parts.values()]) if f["code"] == "worst_period"]
    assert days == sent and worst["params"]["label"] == "2026-01"


def test_only_what_the_file_has_a_part_of_is_called_incomplete():
    def told(part: dict) -> bool:
        return collect.EDGES in {warning["code"] for warning in part["warnings"]}

    assert not told(of_months()[0]["trend"])  # six whole months
    assert told(of_months(months=(HALF_YEAR[0], date(2026, 6, 12)))[0]["trend"])
    columns, year = {"date": 0, "amount": 1}, date(2026, 1, 1)
    for first, last, period, expected in (
        ("2026-01-01", "2026-12-31", "month", False),
        ("2026-01-01", "2026-12-18", "month", True),
        ("2026-01-05", "2026-04-26", "week", False),  # from a Monday to a Sunday
        ("2026-01-07", "2026-04-26", "week", True),
        ("2026-01-07", "2026-01-31", "day", False),  # a day has no part
    ):
        days = [(year + timedelta(days=at)).isoformat() for at in range(365)]
        rows = [[day, "10"] for day in days if first <= day <= last]
        made = Calculating(MemorySource(["Sana", "Summa"], rows))
        parts, _ = collect.sales_sections(made, columns, None)
        [trend] = [part for part in parts if part["id"] == "trend"]
        assert (trend["view"]["period"], told(trend)) == (period, expected), (first, last)


@pytest.mark.parametrize(
    "cells, sent, expected",
    [
        (["2026-01-01", "2026-02-01", "2026-02-01"], None, ("2026-01-01", "2026-02-28", True)),
        (["31.01.2026", "28.02.2026"], "2026-03-02", ("2026-01-01", "2026-02-28", True)),
        (["2026-01-01", "2026-02-01"], "2026-02-10", ("2026-01-01", "2026-02-10", True)),
        (["2026-01-01", "2026-02-01"], "2026-01-10", ("2026-01-01", "2026-02-28", True)),
        (["2026-01-01", "2026-02-02"], None, ("2026-01-01", "2026-02-02", False)),
        (["2026-02-01", "2026-02-01"], None, ("2026-02-01", "2026-02-01", False)),
    ],
)
def test_the_days_that_a_file_covers(tmp_path, cells, sent, expected):
    source, target = tmp_path / "file.csv", tmp_path / "file.sqlite"
    source.write_text("Sana,Summa\n" + "".join(f"{cell},{at}\n" for at, cell in enumerate(cells)))
    index.build(source, "csv", target)
    first, last, monthly = profiling.covered(target, 0, 0, sent and date.fromisoformat(sent))
    assert (first.isoformat(), last.isoformat(), monthly) == expected
    assert profiling.covered(target, 0, 1) is None  # a column without dates


def test_what_a_good_came_to_in_a_day_is_not_called_a_sale():
    made = Calculating(two_months())
    parts, _ = collect.sales_sections(made, {"date": 0, "amount": 2}, None, each="day")
    told = findings.build(parts)
    assert [f["code"] for f in told].count("sum") == 1 and "total" not in {f["code"] for f in told}
    said = [findings.text(told[0], Words(language)) for language in LANGUAGES]
    said = [text.replace("\N{NO-BREAK SPACE}", " ") for text in said]
    assert said == ["Sales came to 7,600.", "Jami savdo 7 600.", "Всего продано на 7 600."]
    labels = [figure["label"] for figure in findings.figures(parts, Words("en"))]
    assert labels == ["Sales", "Sales on an average day"]
    [seen] = [s for s in report_ai._sections(parts) if s["id"] == "overview"]
    assert "in one day, not one sale" in seen["data"]["one_row"]


def test_the_change_of_a_part_of_a_week_is_not_told():
    rows = [[(date(2026, 10, 1) + timedelta(days=at)).isoformat(), "10"] for at in range(28)]
    found = analytics.run(
        MemorySource(["Sana", "Summa"], rows), "trend",
        {"column": 0, "period": "week", "measure": {"fn": "sum", "column": 1}}, [], Limits(),
    )  # fmt: skip
    shown = view.normalize("trend", found["data"], found["columns"])
    # From a Thursday to a Wednesday: the first and the last week are parts of one.
    assert view.changes(shown) == [None, None, 0, 0, None]
    assert [p["percent_change"] for p in shown["points"]][1] == 75


def test_the_first_page_and_the_first_sheet_say_the_days_and_the_figures():
    parts, days = collect.sales_sections(
        Calculating(two_months()), {"date": 0, "product": 1, "amount": 2}, None, NOVEMBER
    )
    told = content("uz", parts) | {
        "days": {"first": days[0].isoformat(), "last": days[1].isoformat(), "whole": False}
    }
    text = plain(pdf.build_story(told, "id")[0])
    assert text.index("2026-yil noyabr") < text.index("4\u00a0500") < text.index("Qisqasi")
    assert "avvalgi davrga nisbatan +45,2%" in text and "2026-yil oktabr" in text
    # The average day is on the first page; it is not said again further down.
    assert "O'rtacha kun" not in text.split("Qanday hisoblandi")[0]
    book = load_workbook(io.BytesIO(xlsx.render(told, "id")))
    first = {row[0].value: row[1].value for row in book["Qisqasi"].iter_rows()}
    assert "2026-yil noyabr" in first and first["Savdo"] == 4500
    compared = [[cell.value for cell in row] for row in book[
        "Avvalgi davr bilan solishtirish"].iter_rows(min_row=4)]  # fmt: skip
    assert compared[0][1:3] == ["2026-yil noyabr", "2026-yil oktabr"]
    assert compared[1][:3] == ["Savdo", 4500, 3100] and round(compared[1][3], 3) == 0.452


@pytest.mark.parametrize("most", [950, 2_286_227.27, 1_234_567_890.5, 98_765_432_109.75])
def test_a_large_number_is_not_cut_in_two(most):
    column = {"name": "Narxi × Soni", "type": "number", "count": 12345, "missing": 0}
    column |= {"sum": most * 9, "mean": most, "median": most, "min": most / 7, "max": most}
    page = pdf._Writer(content("uz"), "id")
    [table] = page.body_stats({"kind": "stats", "columns": [column]})
    assert sum(table._colWidths) == pytest.approx(page.width)
    for at, width in enumerate(table._colWidths):
        for row in table._cellvalues:
            assert len(row[at].breakLines(width - 10).lines) == 1, plain([row[at]])


def test_a_name_is_not_among_the_best_and_the_worst_at_once():
    text = plain(pdf.build_story(content("en"), "id")[0])
    ranked = text.split("Sold most")[1].split("Branches or cities")[0]
    best, worst = ranked.split("Sold least")
    names = {"Non", "Sut", "<b>Qand</b>", "=1+1 Sovun", "Чой"}
    top, bottom = ({name for name in names if name in part} for part in (best, worst))
    assert len(top) == 3 and bottom == names - top


# --- the AI text ------------------------------------------------------------------------------


def good_text(**extra):
    return {"summary": "Total sales were 1000.", "recommendations": ["Check the lowest."],
            "caveats": []} | extra  # fmt: skip


def test_ai_text_is_shown_only_when_every_number_is_in_the_results():
    parts = sections()
    shown = report_ai._sections(parts)
    total = next(f for f in findings.build(parts) if f["code"] == "total")["params"]["total"]
    state, text = report_ai.check(good_text(summary=f"Total sales were {total:g}."), shown, [])
    assert state == "written" and text["summary"].startswith("Total")
    state, text = report_ai.check(
        good_text(summary="Sales will reach 987654 next year."), shown, []
    )
    assert (state, text) == ("withheld", None)
    state, text = report_ai.check(good_text(recommendations=["Raise prices by 37.3%"]), shown, [])
    assert state == "withheld"


def test_ai_text_names_periods_and_writes_numbers_as_people_read_them():
    trend = {"kind": "series", "period": "week", "points": [{"label": "2026-W48", "value": 7}]}
    [point] = report_ai._named(trend, "uz")["points"]
    assert point == {"label": "2026-yil 23–29-noyabr", "value": 7}
    params = {"label": "2026-11", "period": "month", "value": 5}
    assert report_ai._named_finding(params, "ru")["label"] == "ноябрь 2026"
    assert report_ai._named_finding({"total": 5}, "ru") == {"total": 5}

    said = (
        "Savdo 534380000 so'm, 1200 ta chek, o'rtacha 282441.860465. Kola 1.5 l ulushi 48.72%, "
        "2026-12-24 da 0.125, 24.12.2026 da 3.50."
    )
    assert fmt.sentence(said, "uz", {"Kola 1.5 l", "2026-12-24"}).replace("\u00a0", " ") == (
        "Savdo 534 380 000 so'm, 1200 ta chek, o'rtacha 282 442. Kola 1.5 l ulushi 48,72%, "
        "2026-yil 24-dekabrda 0,125, 24.12.2026 da 3,5."
    )
    # Days, weeks, months and quarters; not a code, a wrong date or a time.
    said = "с 2026-10-01 по 2026-10-31, 2026-W48, 2026-10, 2026-Q4; 2026-13, 2026-02-30, AB-2026-10"
    assert fmt.sentence(said, "ru") == (
        "с 1 октября 2026 по 31 октября 2026, 23–29 ноября 2026, октябрь 2026, 4 квартал 2026; "
        "2026-13, 2026-02-30, AB-2026-10"
    )
    said = "2026-10-01 dan 2026-10-31gacha, 2026-11 dagi savdo"
    told = "2026-yil 1-oktabrdan 2026-yil 31-oktabrgacha, 2026-yil noyabrdagi savdo"
    assert fmt.sentence(said, "uz") == told and fmt.sentence(told, "uz") == told
    assert fmt.sentence("2026-10-01T09:30:00 and 12:40", "en") == "2026-10-01T09:30:00 and 12:40"
    assert fmt.sentence("In 2026: 1234567.891, 48.7% and 12 450 000.", "en") == (
        "In 2026: 1,234,568, 48.7% and 12,450,000."
    )
    # A number is not broken over two lines; two that stand side by side stay two.
    said = "2026 100 000 dan 1 250 000,50 gacha, 12 45 000"
    assert fmt.sentence(said, "uz") == (
        "2026 100\u00a0000 dan 1\u00a0250\u00a0001 gacha, 12 45\u00a0000"
    )
    # All of a number or nothing, and nothing that would run into the digits before it.
    said = "o'rtacha 22 277 083.3333, 22277 083.33, 5.367 ta, Choy 95 100000, Choy 95 1250000"
    assert fmt.sentence(said, "uz").replace("\u00a0", " ") == (
        "o'rtacha 22 277 083, 22277 083.33, 5.367 ta, Choy 95 100000, Choy 95 1 250 000"
    )
    # A name that is a number stays, and is not taken for the beginning of another one.
    said = "5 lik 55000000 so'm, 12500 kodli 1.5 lik tovar 5.25 dan"
    assert fmt.sentence(said, "uz", {"5", "12500", "1.5"}).replace("\u00a0", " ") == (
        "5 lik 55 000 000 so'm, 12500 kodli 1.5 lik tovar 5,25 dan"
    )
    assert fmt.sentence("a loss of -1274000, -1 274 000 and -0.5; AB-12345", "en") == (
        "a loss of -1,274,000, -1,274,000 and -0.5; AB-12345"
    )
    # A word that a model wrote with letters of two alphabets, but not a name of the table.
    said = "Noyabr ойidagi savdo эsa Шакарning йиғindisidan ko'p, Кофеin ham, SMS ham"
    assert fmt.sentence(said, "uz", {"Шакар оқ", "Кофеin"}) == (
        "Noyabr oyidagi savdo esa Шакарning yig'indisidan ko'p, Кофеin ham, SMS ham"
    )
    assert fmt.sentence("SMSни, Excelда", "ru") == "SMSни, Excelда"
    assert fmt.sentence("SMSни", "uz", latin=False) == "SMSни"


def test_a_malformed_ai_answer_is_treated_as_unavailable():
    for raw in ({}, {"summary": ""}, {"summary": "x"}, None, "text", {"summary": 5, "caveats": 1}):
        assert report_ai.check(raw, [], [])[0] in ("unavailable",)


def test_the_model_never_sees_numbers_that_failed_verification():
    parts = sections(overview="failed")
    parts[0] = {**parts[0], "state": "withheld"}
    seen = report_ai._sections(parts)
    assert all(s["id"] != "overview" for s in seen)
    assert {s["status"] for s in seen} <= {"verified", "partially_verified", "unverified"}


# --- the files --------------------------------------------------------------------------------


def test_the_pdf_of_each_language_is_a_real_document_with_page_numbers():
    for language in LANGUAGES:
        data = pdf.render(content(language), "11111111-2222-3333-4444-555555555555")
        assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
        assert data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 1


def test_what_the_pdf_says_matches_the_status_of_each_section():
    parts = sections(overview="unverified", trend="partially_verified")
    parts[2] = {"id": "products", "title": "s_products", "operation": "ranking",
                "state": "withheld", "verification": {"status": "failed", "reason": "mismatch"},
                "columns": [], "warnings": []}  # fmt: skip
    parts[3] = {"id": "locations", "title": "s_locations", "operation": "aggregate",
                "state": "error", "reason": "analysis_wrong_type", "columns": []}  # fmt: skip
    story, words = pdf.build_story(content("en", parts, overall="failed"), "id")
    text = plain(story)
    assert words.status("unverified") in text and words.status("partially_verified") in text
    assert words("withheld") in text
    assert "could not be calculated" in text
    assert words.status("failed") in text  # the banner of a report with a failed section
    # numbers of a withheld section are not carried into the document
    assert "Non" not in text.split(words("s_products"))[1].split(words("s_locations"))[0]


def test_a_report_of_unverified_numbers_cannot_read_as_verified():
    parts = [section("overview", "s_overview", "summary", {"columns": [5]}, "unverified", "busy")]
    story, words = pdf.build_story(
        content("en", parts, overall="unverified"), "11111111-2222-3333-4444-555555555555"
    )
    text = plain(story)
    assert words("trust_unverified") in text
    assert words("trust_verified") not in text
    assert "Sales came to" not in text  # no finding rests on it
    assert "1,431,000" not in text.split(words("s_overview"))[0]  # nor a number at the top


def test_text_from_the_file_cannot_become_markup_or_pull_in_a_file():
    parts = sections()
    parts[2]["view"]["top"][0]["label"] = '<img src="file:///etc/passwd"/><b>x</b>'
    story, _ = pdf.build_story(content("en", parts), "id")

    def images(items):
        found = []
        for item in items:
            if isinstance(item, Image):
                found.append(item)
            elif isinstance(item, KeepTogether):
                found += images(item._content)
        return found

    assert images(story) == []
    assert '<img src="file:///etc/passwd"/>' in plain(story)  # shown as text
    assert pdf.render(content("en", parts), "id").startswith(b"%PDF-")


def test_characters_the_font_lacks_are_replaced_not_dropped_into_boxes():
    assert pdf.safe("Чой Ўзбекистон ʻ") == "Чой Ўзбекистон ʻ"
    assert "?" in pdf.safe("a✓b")  # a check mark is not in the font
    assert pdf.safe("a\x00b\x07c") == "a?b?c"


def test_a_large_report_stays_small_and_cuts_its_tables():
    big = result("aggregate", {"group_by": [0], "measures": [TOTAL]})
    part = {"id": "locations", "title": "s_locations", "operation": "aggregate", "run_id": None,
            "reused": False, "verification": {"status": "verified", "reason": None, "id": None},
            "columns": [], "rows_used": 240, "rows_total": 240, "warnings": [], "state": "ok",
            "view": view.normalize("aggregate", big["data"], big["columns"])}  # fmt: skip
    data = pdf.render(content("uz", [part]), "id")
    assert len(data) < 400_000
    text = plain(pdf.build_story(content("uz", [part]), "id")[0])
    assert "Excel" in text  # says where the rest is


def test_the_excel_file_holds_the_numbers_and_the_statuses():
    parts = sections(overview="unverified")
    data = xlsx.render(content("en", parts), "11111111-2222-3333-4444-555555555555")
    book = load_workbook(io.BytesIO(data))
    assert book.sheetnames[0] == "In short" and book.sheetnames[-1] == "How calculated"
    text = "\n".join(
        str(c.value) for sheet in book for row in sheet.iter_rows() for c in row if c.value
    )
    assert "Not checked" in text and "Checked" in text
    methods = book["How calculated"]
    assert any(c.value == "Not checked" for row in methods.iter_rows() for c in row)
    products = next(book[n] for n in book.sheetnames if n.startswith("Products"))
    assert len(products._charts) == 1  # a native chart, no picture


def test_both_files_hold_the_average_day_as_a_number_of_its_own():
    text = plain(pdf.build_story(content("uz"), "id")[0])
    assert "Kuniga o'rtacha savdo\n5\u00a0963\nSavdo yozilgan kunlar: 240" in text
    book = load_workbook(io.BytesIO(xlsx.render(content("uz"), "id")))
    cells = {row[0].value: row[1].value for row in book["O'rtacha kun"].iter_rows()}
    assert cells["Kuniga o'rtacha savdo"] == 5962.5
    assert cells["Savdo yozilgan kunlar"] == 240


def test_the_excel_file_has_no_formulas_even_for_labels_that_look_like_one():
    parts = sections()
    parts[2]["view"]["top"][0]["label"] = '=HYPERLINK("http://evil.test","x")'
    parts[3]["view"]["rows"][0]["key"] = ["@SUM(1+1)"]
    data = xlsx.render(content("en", parts), "id")
    book = load_workbook(io.BytesIO(data))
    kinds = {c.data_type for sheet in book for row in sheet.iter_rows() for c in row if c.value}
    assert "f" not in kinds
    shown = [c.value for sheet in book for row in sheet.iter_rows() for c in row]
    assert '=HYPERLINK("http://evil.test","x")' in shown  # kept as text, readable
    with zipfile_of(data) as names:
        assert not any("vbaProject" in n or "externalLinks" in n for n in names)


class zipfile_of:  # noqa: N801
    def __init__(self, data):
        import zipfile

        self.zip = zipfile.ZipFile(io.BytesIO(data))

    def __enter__(self):
        return self.zip.namelist()

    def __exit__(self, *args):
        self.zip.close()


def test_sheet_names_are_valid_and_unique():
    parts = sections()
    parts += [dict(parts[0], id="x1"), dict(parts[0], id="x2")]
    book = load_workbook(io.BytesIO(xlsx.render(content("en", parts), "id")))
    assert len(set(book.sheetnames)) == len(book.sheetnames)
    assert all(len(name) <= 31 and not set("[]:*?/\\") & set(name) for name in book.sheetnames)


def test_both_files_say_how_the_source_was_read():
    notes = [
        {"code": "totals", "sure": True, "count": 1, "written": "Jami", "name": "x"},
        {"code": "number", "sure": False, "column": 5, "written": "52.000", "read": "52000",
         "name": "Jami summa"},
    ]  # fmt: skip
    parts = sections(overview="partially_verified")
    parts[0]["verification"]["reason"] = "reading"
    told = content(parts=parts, overall="partially_verified") | {"reading": notes}
    told["verification"]["reading"] = True

    def in_both(report) -> list[str]:
        book = load_workbook(io.BytesIO(xlsx.render(report, "r")))
        cells = " ".join(str(c.value) for ws in book for row in ws.rows for c in row if c.value)
        return [plain(pdf.build_story(report, "r")[0]), cells]

    for text in in_both(told):
        assert "How the file was read" in text and "52.000 was read as 52000, but" in text
        assert "Please check" in text and "read in more than one way" in text
    for text in in_both(told | {"reading_confirmed": True}):
        assert "Please check" not in text and "looked at this and confirmed it" in text
    for text in in_both(content()):  # a report without notes, such as an older one
        assert "How the file was read" not in text


def test_a_report_of_chosen_calculations_has_no_fixed_findings():
    parts = [section("run1", "s_run", "ranking", {"category": 1, "measure": TOTAL, "n": 2})]
    story, words = pdf.build_story(content("en", parts, kind="runs"), "id")
    assert words("key_findings") not in plain(story)
    assert "The highest and the lowest" in plain(story)


def test_the_uzbek_thousands_space_is_drawn_not_replaced():
    assert pdf.safe(fmt.number(1234567, "uz")) == fmt.number(1234567, "uz")
    assert "?" not in pdf.safe(fmt.number(103763000, "uz"))


@pytest.mark.parametrize(
    ("value", "parts", "goods", "expected"),
    [
        (
            50,
            [("receipts", -45), ("average", -5)],
            [("Tea", -30)],
            ("why_top_receipts_down", "Tea"),
        ),
        (50, [("rows", -10), ("average", -40)], [("Tea", 20)], ("why_top_average_down", None)),
        (150, [("receipts", 25), ("average", 25)], [], ("why_top_both", None)),
        (150, [], [("", 40), ("Tea", 10)], (None, "Tea")),
        (100.5, [("receipts", 0.5)], [("Tea", 0.5)], (None, None)),  # hardly any change
    ],
)
def test_the_sentence_names_what_moved_the_sales_most(value, parts, goods, expected):
    key, _, good = explanation.biggest(
        {
            "value": value,
            "before": 100,
            "parts": [{"code": code, "effect": effect} for code, effect in parts],
            "goods": [{"label": label, "effect": effect} for label, effect in goods],
        }
    )
    assert (key, good and good["label"]) == expected

"""Reports without a database: wording, column detection, what a report shows of a result,
the rules for key findings and AI text, and the files themselves (PDF and Excel)."""

import io
from datetime import date, timedelta

import pytest
from dataanalix_engine import analytics
from dataanalix_engine.analytics import Limits, MemorySource
from openpyxl import load_workbook
from reportlab.platypus import Image, KeepTogether, Paragraph, Table

from app.reports import ai as report_ai
from app.reports import collect, detect, findings, fmt, pdf, view, xlsx
from app.reports.text import STRINGS, Words, missing_keys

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
        "limitations": ["section_cap", "currency", "columns_guessed", "partial_edge"],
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


def test_both_languages_have_every_word():
    assert missing_keys() == []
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


def test_statuses_are_never_worded_as_better_than_they_are():
    for language in ("en", "uz"):
        words = Words(language)
        assert words.status("verified") != words.status("partially_verified")
        assert words.status("unverified") != words.status("verified")
        assert words.status("failed") not in (words.status("verified"), words.status("unverified"))


def test_every_reason_and_warning_the_engine_can_give_is_worded():
    for code in ("mismatch", "too_large", "busy", "timeout", "unsupported_operation",
                 "run_not_recorded", "analysis_wrong_type",
                 "analysis_too_many_groups"):  # fmt: skip
        for language in ("en", "uz"):
            assert Words(language).reason(code) != Words(language)("r_other")
    assert Words("en").warning("missing_excluded", 3) == "3 missing values were left out"
    assert Words("en").warning("nothing_like_this", 1) is None


def test_numbers_are_written_as_each_language_reads_them():
    assert fmt.number(1234567.891, "en") == "1,234,567.89"
    assert fmt.number(1234567.891, "uz") == "1 234 567,89"
    assert fmt.number(5, "en") == "5" and fmt.number(None) == "-"
    assert fmt.number(float("nan")) == "-" and fmt.percent(12.34, "en") == "12.3%"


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


def test_findings_read_in_both_languages_with_the_numbers_of_the_results():
    for language in ("en", "uz"):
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
        "An average day brings 5,962.5, over the 240 days that have sales."
    )
    assert findings.text(day, Words("uz")) == (
        "Kuniga o'rtacha savdo 5\u00a0962,5: savdo yozilgan 240 kun bo'yicha."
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
    for language in ("en", "uz"):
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
    assert "Verification failed" in text  # the banner of a report with a failed section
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
    assert "Total sales are" not in text  # no finding rests on it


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
    assert book.sheetnames[0] == "Summary" and book.sheetnames[-1] == "Methods"
    text = "\n".join(
        str(c.value) for sheet in book for row in sheet.iter_rows() for c in row if c.value
    )
    assert "Not independently verified" in text and "Verified" in text
    methods = book["Methods"]
    assert any(c.value == "Not independently verified" for row in methods.iter_rows() for c in row)
    products = next(book[n] for n in book.sheetnames if n.startswith("Products"))
    assert len(products._charts) == 1  # a native chart, no picture


def test_both_files_hold_the_average_day_as_a_number_of_its_own():
    text = plain(pdf.build_story(content("uz"), "id")[0])
    assert "Kuniga o'rtacha savdo\n5\u00a0962,5\nSavdo yozilgan kunlar\n240" in text
    book = load_workbook(io.BytesIO(xlsx.render(content("uz"), "id")))
    cells = {row[0].value: row[1].value for row in book["Kunlik o'rtacha"].iter_rows()}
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
    assert "Ranking" in plain(story)


def test_the_uzbek_thousands_space_is_drawn_not_replaced():
    assert pdf.safe(fmt.number(1234567, "uz")) == fmt.number(1234567, "uz")
    assert "?" not in pdf.safe(fmt.number(103763000, "uz"))

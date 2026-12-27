"""The Excel workbook of a report: the same numbers as the PDF, in tables a user can work with,
with the full lists the PDF cuts and a native chart where a chart helps. Numbers and shares are
stored as numbers, so they can be added up and sorted.

Cells are written as values, never as formulas: text from the user's file that starts with "=" is
stored as text (openpyxl would otherwise store it as a formula that Excel runs), and the workbook
has no formulas, links or macros.
"""

import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.reports import findings, fmt
from app.reports import why as explanation
from app.reports.text import Words
from app.reports.view import changes, lowest

_BAD_SHEET = re.compile(r"[\[\]:*?/\\]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
STATUS_FILL = {
    "verified": "D7EFED",
    "partially_verified": "FEF3C7",
    "unverified": "FFEDD5",
    "failed": "FEE2E2",
    "error": "E5E7EB",
    "skipped": "E5E7EB",
}
HEAD = "EEF5F5"
CHART = "0C8387"
NUMBER = "#,##0.00"
WHOLE = "#,##0"
SHARE = "0.0%"
BOLD = Font(bold=True)
MAX_CELL = 2000


def clean(value):
    """A value that is stored as it is: text stays text, whatever it starts with."""
    if isinstance(value, str):
        return _CONTROL.sub("", value)[:MAX_CELL]
    return value


def put(sheet: Worksheet, row: int, column: int, value, *, bold=False, fill=None, number=None):
    cell = sheet.cell(row=row, column=column)
    value = clean(value)
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # never "f": a label like "=1+1" must not become a formula
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    elif number and isinstance(value, int | float):
        # "#,##0.##" would leave a lone comma or point after a whole number.
        cell.number_format = WHOLE if number == NUMBER and float(value).is_integer() else number
    if bold:
        cell.font = BOLD
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    return cell


def _sheet_name(workbook: Workbook, wanted: str) -> str:
    name = _BAD_SHEET.sub(" ", wanted).strip()[:31] or "Sheet"  # Excel allows no more
    candidate, count = name, 1
    while candidate in workbook.sheetnames:
        count += 1
        candidate = f"{name[:27]} {count}"
    return candidate


def _widths(sheet: Worksheet, widths: dict[int, int]) -> None:
    for column, width in widths.items():
        sheet.column_dimensions[get_column_letter(column)].width = width


def _header(sheet: Worksheet, row: int, labels: list[str]) -> None:
    for index, label in enumerate(labels, start=1):
        put(sheet, row, index, label, bold=True, fill=HEAD)


def _status_line(sheet, row, words: Words, section: dict) -> int:
    status = section["verification"]["status"] if "verification" in section else section["state"]
    put(sheet, row, 1, f"{words('x_status_col')}: {words.status(status).lower()}",
        fill=STATUS_FILL.get(status))  # fmt: skip
    row += 1
    if section["state"] == "withheld":
        put(sheet, row, 1, words("withheld"))
        row += 1
    elif section["state"] in ("error", "skipped"):
        key = "not_calculated" if section["state"] == "error" else "skipped"
        put(sheet, row, 1, words(key, reason=words.reason(section.get("reason"))))
        row += 1
    else:
        if note := words.doubt(section["verification"]):
            put(sheet, row, 1, note)
            row += 1
        for warning in section.get("warnings", []):
            text = words.warning(warning["code"], warning["count"])
            if text:
                put(sheet, row, 1, text[:1].upper() + text[1:])
                row += 1
    return row + 1


def _chart(sheet, kind, title, first_row, last_row, label_col, value_col, anchor, horizontal=False):
    chart = LineChart() if kind == "line" else BarChart()
    if kind != "line":
        chart.type = "bar" if horizontal else "col"
        chart.gapWidth = 40
    if horizontal:  # Excel draws the first row at the bottom otherwise
        chart.x_axis.scaling.orientation = "maxMin"
    chart.title = clean(title)
    chart.legend = None
    chart.height, chart.width = 8, 17
    values = Reference(sheet, min_col=value_col, min_row=first_row - 1, max_row=last_row)
    labels = Reference(sheet, min_col=label_col, min_row=first_row, max_row=last_row)
    chart.add_data(values, titles_from_data=True)
    chart.set_categories(labels)
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
    chart.y_axis.numFmt = WHOLE
    series = chart.series[0]
    if kind == "line":
        series.graphicalProperties.line.solidFill = CHART
        series.smooth = False
    else:
        series.graphicalProperties.solidFill = CHART
    sheet.add_chart(chart, anchor)


def _part(percent: float | None) -> float | None:
    """A share as Excel counts it: 0.25 is 25%."""
    return None if percent is None else percent / 100


def _body(sheet: Worksheet, row: int, words: Words, content: dict, view: dict, title: str) -> int:
    kind, language, sales = view["kind"], words.language, content["kind"] == "sales"
    value = words("sales" if sales else "value")
    if kind == "stats":
        _header(sheet, row, [words(k) for k in ("column", "total", "mean", "median", "min", "max",
                                               "count", "missing")])  # fmt: skip
        for col in view["columns"]:
            row += 1
            put(sheet, row, 1, col["name"])
            for index, key in enumerate(("sum", "mean", "median", "min", "max", "count", "missing"),
                                        start=2):  # fmt: skip
                put(sheet, row, index, col.get(key), number=NUMBER)
        return row + 2
    if kind == "before":
        now = content.get("days") and content["days"] | {"whole": False}
        _header(sheet, row, ["", fmt.days(now, language, "") or words("now"),
                             fmt.days({"first": view["first"], "last": view["last"]}, language, ""),
                             words("change_percent")])  # fmt: skip
        for label, one, other in ((words("sales"), view["now"], view["value"]),
                                  (words("records"), view["now_rows"], view["rows"])):  # fmt: skip
            row += 1
            put(sheet, row, 1, label)
            put(sheet, row, 2, one, number=NUMBER)
            put(sheet, row, 3, other, number=NUMBER)
            if label == words("sales"):
                put(sheet, row, 4, _part(view["percent"]), number=SHARE)
        return row + 2
    if kind == "series":
        if not sales:
            put(sheet, row, 1, words.measure(view["measure"]), bold=True)
            row += 1
        _header(sheet, row, [words(f"period_{view['period']}"), value, words("change_percent"),
                             words("rows_in_period")])  # fmt: skip
        first = row + 1
        for p, changed in zip(view["points"], changes(view), strict=True):
            row += 1
            put(sheet, row, 1, fmt.period(p["label"], view["period"], language))
            put(sheet, row, 2, p["value"], number=NUMBER)
            put(sheet, row, 3, _part(changed), number=SHARE)
            put(sheet, row, 4, p["rows"], number=WHOLE)
        if row >= first + 1:
            kind_chart = "bar" if len(view["points"]) <= 45 else "line"
            _chart(sheet, kind_chart, title, first, row, 1, 2, "F3")
        return row + 2
    if kind == "ranking":
        if not sales:
            measured = f"{words.measure(view['measure'])}, {view['category']}"
            put(sheet, row, 1, measured, bold=True)
            row += 1
        for key, other, some in (
            ("top", "highest", view["top"]),
            ("bottom", "lowest", lowest(view)),
        ):
            if not some:
                continue
            _header(sheet, row, [words(key if sales else other), value, words("share")])
            first = row + 1
            for item in some:
                row += 1
                put(sheet, row, 1, item["label"] if item["label"] is not None else "-")
                put(sheet, row, 2, item["value"], number=NUMBER)
                put(sheet, row, 3, _part(item["share"]), number=SHARE)
            if key == "top" and row >= first:
                _chart(sheet, "bar", title, first, row, 1, 2, "F3", horizontal=True)
            row += 2
        return row
    if kind == "groups":
        measures = [words.measure(m) for m in view["measures"]]
        if sales and measures:
            measures[0] = value
        _header(sheet, row, [", ".join(view["group_by"]), *measures, words("share")])
        first = row + 1
        periods = view.get("periods") or [None] * len(view["group_by"])
        for g in view["rows"]:
            row += 1
            parts = zip(g["key"], periods, strict=True)
            put(sheet, row, 1, ", ".join(fmt.period(k, kind, language) for k, kind in parts))
            for index, number in enumerate(g["values"], start=2):
                put(sheet, row, index, number, number=NUMBER)
            put(sheet, row, len(g["values"]) + 2, _part(g["shares"][0]), number=SHARE)
        if row >= first:
            _chart(sheet, "bar", title, first, min(row, first + 19), 1, 2, "H3", horizontal=True)
        if view["group_count"] > len(view["rows"]):
            row += 1
            put(sheet, row, 1, words("all_in_excel", shown=len(view["rows"]),
                                     total=view["group_count"]))  # fmt: skip
        return row + 2
    if kind == "comparison":
        _header(sheet, row, [words.measure(view["measure"]), words("value"),
                             words("rows_in_period")])  # fmt: skip
        for key in ("first", "second"):
            row += 1
            put(sheet, row, 1, fmt.period(view[key]["label"], view.get("period"), language))
            put(sheet, row, 2, view[key]["value"], number=NUMBER)
            put(sheet, row, 3, view[key]["rows"], number=WHOLE)
        for label, number, form in (("difference", view["difference"], NUMBER),
                                    ("change_percent", _part(view["percent_change"]), SHARE),
                                    ("ratio", view["ratio"], NUMBER)):  # fmt: skip
            row += 1
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, number, number=form)
        return row + 2
    if kind == "frequency":
        _header(sheet, row, [view["column"], words("count"), words("share")])
        first = row + 1
        for item in view["values"]:
            row += 1
            put(sheet, row, 1, item["label"] if item["label"] is not None else "-")
            put(sheet, row, 2, item["count"], number=WHOLE)
            put(sheet, row, 3, _part(item["percent"]), number=SHARE)
        if row >= first:
            _chart(sheet, "bar", title, first, min(row, first + 19), 1, 2, "F3", horizontal=True)
        return row + 2
    if kind == "distribution":
        _header(sheet, row, [view["column"], words("value")])
        for key in ("count", "min", "max", "mean", "std_dev"):
            row += 1
            put(sheet, row, 1, words(key))
            put(sheet, row, 2, view[key], number=NUMBER)
        for q in view["quantiles"]:
            row += 1
            put(sheet, row, 1, words("below", share=fmt.percent(q["q"] * 100, language)))
            put(sheet, row, 2, q["value"], number=NUMBER)
        row += 2
        _header(sheet, row, [words("from"), words("to"), words("count")])
        first = row + 1
        for b in view["histogram"]:
            row += 1
            put(sheet, row, 1, b["from"], number=NUMBER)
            put(sheet, row, 2, b["to"], number=NUMBER)
            put(sheet, row, 3, b["count"], number=WHOLE)
        if row >= first:
            _chart(sheet, "bar", words("histogram"), first, row, 1, 3, "F3")
        return row + 2
    if kind == "correlation":
        _header(sheet, row, [words("pairs"), words("correlation"), words("pair_rows")])
        for p in view["pairs"]:
            row += 1
            put(sheet, row, 1, f"{p['a']} × {p['b']}")
            put(sheet, row, 2, p["r"], number="0.000")
            put(sheet, row, 3, p["n"], number=WHOLE)
        return row + 2
    if kind == "average_day":
        for label, number in (("average_day", view["average"]), ("days_with_sales", view["days"])):
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, number, number=NUMBER)
            row += 1
        return row + 1
    if kind == "quality":
        for label, number, form in (("q_rows", view["rows"], WHOLE),
                                    ("q_duplicates", view["duplicate_rows"], WHOLE),
                                    ("q_duplicates_percent", _part(view["duplicate_percent"]),
                                     "0.00%")):  # fmt: skip
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, number, number=form)
            row += 1
        return row + 1
    return row


def _summary(sheet: Worksheet, words: Words, content: dict) -> None:
    """The first sheet: what the first page of the PDF says."""
    language, verification = words.language, content["verification"]
    _widths(sheet, {1: 62, 2: 30, 3: 46})
    put(sheet, 1, 1, content["title"], bold=True)
    sheet["A1"].font = Font(bold=True, size=16)
    row = 2
    days = fmt.days(content.get("days"), language, words("whole_file"))
    if days and days not in content["title"]:
        put(sheet, row, 1, days[:1].upper() + days[1:])
        row += 1
    overall = verification["overall"] or "unverified"
    put(sheet, row, 1, words.trust(verification))
    put(sheet, row, 2, words.status(overall), bold=True, fill=STATUS_FILL[overall])
    row += 2
    if content["kind"] == "sales":
        for item in findings.figures(content["sections"], words):
            put(sheet, row, 1, item["label"])
            shown = put(sheet, row, 2, item["number"], bold=True, number=NUMBER)
            shown.alignment = Alignment(horizontal="left")
            put(sheet, row, 3, item["note"])
            row += 1
        row += 1
    doubts = [text for text, doubtful in words.how_read(content) if doubtful]
    for text in doubts:
        put(sheet, row, 1, text)
        put(sheet, row, 2, words("reading_check"), fill=STATUS_FILL["partially_verified"])
        row += 1
    row += bool(doubts)
    if content["kind"] == "sales":
        put(sheet, row, 1, words("key_findings"), bold=True)
        row += 1
        for item in content["findings"]:
            put(sheet, row, 1, findings.text(item, words))
            if item["status"] != "verified":
                put(sheet, row, 2, words.status(item["status"]), fill=STATUS_FILL[item["status"]])
            row += 1
        if not content["findings"]:
            put(sheet, row, 1, words("no_findings"))
            row += 1
        row += 1
    ai = content["ai"]
    if ai["state"] == "off":
        return
    put(sheet, row, 1, words("ai_title"), bold=True)
    row += 1
    if ai["state"] != "written":
        put(sheet, row, 1, words(f"ai_{ai['state']}"))
        return
    put(sheet, row, 1, words("ai_note"))
    put(sheet, row + 1, 1, ai["summary"])
    row += 2
    for key, title in (("recommendations", "ai_recommendations"), ("caveats", "ai_caveats")):
        if ai.get(key):
            put(sheet, row, 1, words(title), bold=True)
            row += 1
        for text in ai.get(key) or []:
            put(sheet, row, 1, text)
            row += 1


def _why(sheet: Worksheet, words: Words, shown: dict) -> None:
    """Why the sales changed, on a sheet of its own."""
    _widths(sheet, {1: 48, 2: 40, 3: 26})
    put(sheet, 1, 1, shown["title"], bold=True)
    sheet["A1"].font = Font(bold=True, size=14)
    put(sheet, 2, 1, shown["times"])
    put(sheet, 3, 1, shown["was"])
    put(sheet, 3, 2, shown["change"], bold=True)
    put(sheet, 4, 1, shown["summary"])
    row = 6
    for part in shown["lists"]:
        _header(sheet, row, [part["title"], "", words("why_effect")])
        for line in part["rows"]:
            row += 1
            put(sheet, row, 1, line["label"])
            put(sheet, row, 2, line["note"])
            put(sheet, row, 3, line["effect"])
        row += 2
    if shown["beside"]:
        put(sheet, row, 1, shown["beside_title"], bold=True)
        for item in shown["beside"]:
            row += 1
            put(sheet, row, 1, item["title"])
            put(sheet, row, 2, item["time"])
            put(sheet, row, 3, item["note"])
        row += 2
    put(sheet, row, 1, shown["honest"])


def _methods(sheet: Worksheet, words: Words, content: dict, report_id: str) -> None:
    """The last sheet: how the figures were calculated, from which file, what to keep in mind."""
    _widths(sheet, {1: 62, 2: 38, 3: 18, 4: 26, 5: 40})
    put(sheet, 1, 1, words("method_text"))
    put(sheet, 2, 1, words("trust_counts", **content["verification"]["counts"]))
    heads = ("method_operation", "method_columns", "method_rows", "method_status", "method_run")
    _header(sheet, 4, [words(key) for key in heads])
    row = 5
    for section in content["sections"]:
        status = (
            section["verification"]["status"] if "verification" in section else section["state"]
        )
        put(sheet, row, 1, words.title(section))
        put(sheet, row, 2, ", ".join(section.get("columns", [])))
        put(sheet, row, 3, section.get("rows_used"), number=WHOLE)
        put(sheet, row, 4, words.status(status), fill=STATUS_FILL.get(status))
        put(sheet, row, 5, section.get("run_id") or "")
        row += 1
    row += 1
    ds = content["dataset"]
    info = [
        (words("file"), ds.get("filename") or ds["name"]),
        (words("version"), words(f"version_{ds['version']}")),
        (words("sheet"), ds.get("sheet_name") or ""),
        (words("rows"), ds.get("rows")), (words("columns"), ds.get("columns")),
        *(
            (f"{words('column')}: {words(f'role_{role}').lower()}", name)
            for role, name in content.get("columns_used", {}).items() if name
        ),
        (words("generated"), fmt.moment(content["generated_at"], words.language)),
        (words("fingerprint"), (ds.get("sha256") or "")[:12]), (words("report_id"), report_id),
    ]  # fmt: skip
    put(sheet, row, 1, words("dataset"), bold=True)
    for label, value in info:
        row += 1
        put(sheet, row, 1, label)
        put(sheet, row, 2, value, number=WHOLE)
    row += 2
    read = [text for text, doubtful in words.how_read(content) if not doubtful]
    limits = [
        words(f"l_{code}", rows=20) if code == "section_cap" else words(f"l_{code}")
        for code in content["limitations"]
    ]
    for title, lines in (
        (words("reading_title"), read if content.get("reading") else []),
        (words("limitations"), limits),
    ):
        if not lines:
            continue
        put(sheet, row, 1, title, bold=True)
        for text in lines:
            row += 1
            put(sheet, row, 1, text)
        row += 2
    put(sheet, row, 1, words("privacy"))


def render(content: dict, report_id: str) -> bytes:
    words = Words(content["language"])
    workbook = Workbook()
    workbook.properties.title = clean(content["title"])[:120]
    workbook.properties.creator = "DATAANALIX"
    sheet = workbook.active
    sheet.title = words("x_summary")
    _summary(sheet, words, content)
    if shown := explanation.told(content.get("why"), words):
        _why(workbook.create_sheet(_sheet_name(workbook, words("why_sheet"))), words, shown)
    for section in content["sections"]:
        title = words.title(section)
        data = workbook.create_sheet(_sheet_name(workbook, title))
        _widths(data, {1: 40, 2: 20, 3: 20, 4: 18, 5: 16, 6: 16, 7: 16, 8: 16})
        put(data, 1, 1, title, bold=True)
        data["A1"].font = Font(bold=True, size=14)
        position = _status_line(data, 2, words, section)
        if section["state"] == "ok":
            _body(data, position, words, content, section["view"], title)
    _methods(workbook.create_sheet(words("x_methods")), words, content, report_id)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

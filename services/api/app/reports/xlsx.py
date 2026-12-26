"""The Excel workbook of a report: the same numbers as the PDF, in tables a user can work with,
with the full lists the PDF cuts and a native chart where a chart helps.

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

from app.reports import findings
from app.reports.text import Words

_BAD_SHEET = re.compile(r"[\[\]:*?/\\]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
STATUS_FILL = {
    "verified": "DCFCE7",
    "partially_verified": "FEF3C7",
    "unverified": "FFEDD5",
    "failed": "FEE2E2",
    "error": "E5E7EB",
    "skipped": "E5E7EB",
}
HEAD = PatternFill("solid", fgColor="F3F4F6")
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
        cell.number_format = number
    if bold:
        cell.font = BOLD
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    return cell


def _sheet_name(workbook: Workbook, wanted: str) -> str:
    name = _BAD_SHEET.sub(" ", wanted).strip()[:28] or "Sheet"
    candidate, count = name, 1
    while candidate in workbook.sheetnames:
        count += 1
        candidate = f"{name[:25]} {count}"
    return candidate


def _widths(sheet: Worksheet, widths: dict[int, int]) -> None:
    for column, width in widths.items():
        sheet.column_dimensions[get_column_letter(column)].width = width


def _header(sheet: Worksheet, row: int, labels: list[str]) -> None:
    for index, label in enumerate(labels, start=1):
        put(sheet, row, index, label, bold=True, fill="F3F4F6")


def _status_line(sheet, row, words: Words, section: dict) -> int:
    status = section["verification"]["status"] if "verification" in section else section["state"]
    put(sheet, row, 1, words("x_status_col"), bold=True)
    put(sheet, row, 2, words.status(status), bold=True, fill=STATUS_FILL.get(status))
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
                put(sheet, row, 1, text)
                row += 1
    return row + 1


def _measure(words: Words, measure: dict) -> str:
    if measure["column"] is None:
        return words("records")
    return words("of_column", fn=words.function(measure["fn"]), column=measure["column"])


def _title_of(words: Words, section: dict) -> str:
    if section["title"] == "s_run":
        columns = ", ".join(section.get("columns", []))
        return words.operation(section["operation"]) + (f": {columns}" if columns else "")
    return words(section["title"])


def _chart(sheet, kind, title, first_row, last_row, label_col, value_col, anchor, horizontal=False):
    chart = LineChart() if kind == "line" else BarChart()
    if kind != "line":
        chart.type = "bar" if horizontal else "col"
    chart.title = clean(title)
    chart.legend = None
    chart.height, chart.width = 8, 16
    values = Reference(sheet, min_col=value_col, min_row=first_row - 1, max_row=last_row)
    labels = Reference(sheet, min_col=label_col, min_row=first_row, max_row=last_row)
    chart.add_data(values, titles_from_data=True)
    chart.set_categories(labels)
    sheet.add_chart(chart, anchor)


def _body(sheet: Worksheet, row: int, words: Words, view: dict, title: str) -> int:
    n = "#,##0.##"
    kind = view["kind"]
    if kind == "stats":
        _header(sheet, row, [words(k) for k in ("label", "count", "missing", "total", "mean",
                                               "median", "min", "max")])  # fmt: skip
        for col in view["columns"]:
            row += 1
            put(sheet, row, 1, col["name"])
            for index, key in enumerate(("count", "missing", "sum", "mean", "median", "min", "max"),
                                        start=2):  # fmt: skip
                put(sheet, row, index, col.get(key), number=n)
        return row + 2
    if kind == "series":
        put(sheet, row, 1, _measure(words, view["measure"]), bold=True)
        row += 1
        _header(sheet, row, [words("period"), words("value"), words("rows_in_period"),
                             words("change_percent")])  # fmt: skip
        first = row + 1
        for p in view["points"]:
            row += 1
            put(sheet, row, 1, p["label"])
            put(sheet, row, 2, p["value"], number=n)
            put(sheet, row, 3, p["rows"], number="#,##0")
            put(sheet, row, 4, p["percent_change"], number="0.0")
        if row >= first + 1:
            kind_chart = "bar" if len(view["points"]) <= 24 else "line"
            _chart(sheet, kind_chart, title, first, row, 1, 2, "F3")
        return row + 2
    if kind == "ranking":
        put(sheet, row, 1, f"{_measure(words, view['measure'])} · {view['category']}", bold=True)
        row += 1
        for key in ("top", "bottom"):
            _header(sheet, row, [words(key), words("value"), words("share")])
            first = row + 1
            for item in view[key]:
                row += 1
                put(sheet, row, 1, item["label"] if item["label"] is not None else "-")
                put(sheet, row, 2, item["value"], number=n)
                put(sheet, row, 3, item["share"], number="0.0")
            if key == "top" and row >= first:
                _chart(sheet, "bar", title, first, row, 1, 2, "F3", horizontal=True)
            row += 2
        return row
    if kind == "groups":
        measures = [_measure(words, m) for m in view["measures"]]
        _header(sheet, row, [" / ".join(view["group_by"]), *measures, words("share")])
        first = row + 1
        for g in view["rows"]:
            row += 1
            put(sheet, row, 1, " / ".join(k if k is not None else "-" for k in g["key"]))
            for index, value in enumerate(g["values"], start=2):
                put(sheet, row, index, value, number=n)
            put(sheet, row, len(g["values"]) + 2, g["shares"][0], number="0.0")
        if row >= first:
            _chart(sheet, "bar", title, first, min(row, first + 19), 1, 2, "H3", horizontal=True)
        if view["group_count"] > len(view["rows"]):
            row += 1
            put(sheet, row, 1, words("all_in_excel", shown=len(view["rows"]),
                                     total=view["group_count"]))  # fmt: skip
        return row + 2
    if kind == "comparison":
        _header(sheet, row, [_measure(words, view["measure"]), words("value"),
                             words("rows_in_period")])  # fmt: skip
        for key, name in (("first", "first"), ("second", "second")):
            row += 1
            put(sheet, row, 1, f"{words(name)}: {view[key]['label']}")
            put(sheet, row, 2, view[key]["value"], number=n)
            put(sheet, row, 3, view[key]["rows"], number="#,##0")
        for label, value in (("difference", view["difference"]),
                             ("change_percent", view["percent_change"]),
                             ("ratio", view["ratio"])):  # fmt: skip
            row += 1
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, value, number=n)
        return row + 2
    if kind == "frequency":
        _header(sheet, row, [view["column"], words("count"), words("share")])
        first = row + 1
        for item in view["values"]:
            row += 1
            put(sheet, row, 1, item["label"] if item["label"] is not None else "-")
            put(sheet, row, 2, item["count"], number="#,##0")
            put(sheet, row, 3, item["percent"], number="0.0")
        if row >= first:
            _chart(sheet, "bar", title, first, min(row, first + 19), 1, 2, "F3", horizontal=True)
        return row + 2
    if kind == "distribution":
        _header(sheet, row, [view["column"], words("value")])
        for key in ("count", "min", "max", "mean", "std_dev"):
            row += 1
            put(sheet, row, 1, words(key))
            put(sheet, row, 2, view[key], number=n)
        for q in view["quantiles"]:
            row += 1
            put(sheet, row, 1, f"{words('quantile')} {q['q'] * 100:g}")
            put(sheet, row, 2, q["value"], number=n)
        row += 2
        _header(sheet, row, [words("from"), words("to"), words("count")])
        first = row + 1
        for b in view["histogram"]:
            row += 1
            put(sheet, row, 1, b["from"], number=n)
            put(sheet, row, 2, b["to"], number=n)
            put(sheet, row, 3, b["count"], number="#,##0")
        if row >= first:
            _chart(sheet, "bar", words("histogram"), first, row, 1, 3, "F3")
        return row + 2
    if kind == "correlation":
        _header(sheet, row, [words("pairs"), words("correlation"), words("pair_rows")])
        for p in view["pairs"]:
            row += 1
            put(sheet, row, 1, f"{p['a']} / {p['b']}")
            put(sheet, row, 2, p["r"], number="0.000")
            put(sheet, row, 3, p["n"], number="#,##0")
        return row + 2
    if kind == "average_day":
        for label, value in (("average_day", view["average"]), ("days_with_sales", view["days"])):
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, value, number=n)
            row += 1
        return row + 1
    if kind == "quality":
        for label, value in (("q_rows", view["rows"]), ("q_duplicates", view["duplicate_rows"]),
                             ("q_duplicates_percent", view["duplicate_percent"])):  # fmt: skip
            put(sheet, row, 1, words(label))
            put(sheet, row, 2, value, number=n)
            row += 1
        return row + 1
    return row


def render(content: dict, report_id: str) -> bytes:
    words = Words(content["language"])
    workbook = Workbook()
    workbook.properties.title = clean(content["title"])[:120]
    workbook.properties.creator = "DATAANALIX"
    sheet = workbook.active
    sheet.title = words("x_summary")
    _widths(sheet, {1: 42, 2: 60})
    row = 1
    put(sheet, row, 1, content["title"], bold=True)
    sheet["A1"].font = Font(bold=True, size=16)
    row += 1
    put(sheet, row, 1, words(f"kind_{content['kind']}"))
    row += 2
    verification = content["verification"]
    overall = verification["overall"] or "unverified"
    put(sheet, row, 1, words("trust_title"), bold=True)
    put(sheet, row, 2, words.status(overall), bold=True, fill=STATUS_FILL[overall])
    row += 1
    put(sheet, row, 1, words.trust(verification))
    row += 1
    put(sheet, row, 1, words("trust_counts", **verification["counts"]))
    row += 2
    ds = content["dataset"]
    info = [
        (words("dataset"), ds["name"]), (words("file"), ds.get("filename") or ""),
        (words("rows"), ds.get("rows")), (words("columns"), ds.get("columns")),
        (words("fingerprint"), (ds.get("sha256") or "")[:12]), (words("report_id"), report_id),
        (words("generated"), content["generated_at"][:16].replace("T", " ") + " UTC"),
    ]  # fmt: skip
    for role, name in content.get("columns_used", {}).items():
        if name:
            info.append((words(f"role_{role}"), name))
    for label, value in info:
        put(sheet, row, 1, label, bold=True)
        put(sheet, row, 2, value, number="#,##0")
        row += 1
    row += 1
    if content.get("reading"):
        put(sheet, row, 1, words("reading_title"), bold=True)
        row += 1
        for text, doubtful in words.how_read(content):
            put(sheet, row, 1, text)
            if doubtful:
                put(sheet, row, 2, words("reading_check"), fill=STATUS_FILL["partially_verified"])
            row += 1
        row += 1
    if content["kind"] == "sales":
        put(sheet, row, 1, words("key_findings"), bold=True)
        row += 1
        put(sheet, row, 1, words("findings_note"))
        row += 1
        for item in content["findings"] or []:
            put(sheet, row, 1, findings.text(item, words))
            put(sheet, row, 2, words.status(item["status"]), fill=STATUS_FILL[item["status"]])
            row += 1
        if not content["findings"]:
            put(sheet, row, 1, words("no_findings"))
            row += 1
        row += 1
    ai = content["ai"]
    put(sheet, row, 1, words("ai_title"), bold=True)
    row += 1
    if ai["state"] == "written":
        put(sheet, row, 1, words("ai_note"))
        row += 1
        put(sheet, row, 1, words("ai_summary"), bold=True)
        put(sheet, row, 2, ai["summary"])
        row += 1
        for key, title in (("recommendations", "ai_recommendations"), ("caveats", "ai_caveats")):
            for text in ai.get(key) or []:
                put(sheet, row, 1, words(title), bold=True)
                put(sheet, row, 2, text)
                row += 1
    else:
        note = {"off": "ai_off", "unavailable": "ai_unavailable", "withheld": "ai_withheld",
                "disabled": "ai_disabled"}[ai["state"]]  # fmt: skip
        put(sheet, row, 1, words(note))
        row += 1
    row += 1
    put(sheet, row, 1, words("limitations"), bold=True)
    row += 1
    for code in content["limitations"]:
        text = words("l_section_cap", rows=20, points=24) if code == "section_cap" \
            else words(f"l_{code}")  # fmt: skip
        put(sheet, row, 1, text)
        row += 1
    row += 1
    put(sheet, row, 1, words("privacy"))

    for section in content["sections"]:
        title = _title_of(words, section)
        data = workbook.create_sheet(_sheet_name(workbook, title))
        _widths(data, {1: 34, 2: 18, 3: 18, 4: 18, 5: 16, 6: 16, 7: 16, 8: 16})
        put(data, 1, 1, title, bold=True)
        data["A1"].font = Font(bold=True, size=14)
        position = _status_line(data, 2, words, section)
        if section["state"] == "ok":
            _body(data, position, words, section["view"], title)

    methods = workbook.create_sheet(words("x_methods"))
    _widths(methods, {1: 38, 2: 38, 3: 14, 4: 26, 5: 40})
    put(methods, 1, 1, words("method_text"))
    heads = ("method_operation", "method_columns", "method_rows", "method_status", "method_run")
    _header(methods, 3, [words(key) for key in heads])
    for index, section in enumerate(content["sections"], start=4):
        status = (
            section["verification"]["status"] if "verification" in section else section["state"]
        )
        put(methods, index, 1, _title_of(words, section))
        put(methods, index, 2, ", ".join(section.get("columns", [])))
        put(methods, index, 3, section.get("rows_used"), number="#,##0")
        put(methods, index, 4, words.status(status), fill=STATUS_FILL.get(status))
        put(methods, index, 5, section.get("run_id") or "")
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

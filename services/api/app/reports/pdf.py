"""The PDF of a report. Every figure comes from the stored content; nothing is calculated here
except page numbers and bar lengths.

All text that comes from the user's file (labels, names) is escaped before it reaches
ReportLab's paragraph markup, which would otherwise read tags in it (images, links, fonts).
Text is drawn with a bundled Roboto font (Apache 2.0) that covers Latin, Uzbek apostrophes and
Cyrillic; a character the font lacks is drawn as "?" rather than as an empty box.
"""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.reports import findings, fmt
from app.reports.text import Words

FONTS = Path(__file__).parent / "fonts"
PDF_ROWS = 20  # a table in the PDF; the Excel file holds all
PDF_BARS = 10
PDF_POINTS = 24  # up to this many periods as bars, more as a line

INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#4b5563")
LINE = colors.HexColor("#d1d5db")
HEAD = colors.HexColor("#f3f4f6")
BAR = colors.HexColor("#2563eb")
STATUS_COLORS = {
    "verified": ("#166534", "#dcfce7"),
    "partially_verified": ("#92400e", "#fef3c7"),
    "unverified": ("#9a3412", "#ffedd5"),
    "failed": ("#991b1b", "#fee2e2"),
    "error": ("#374151", "#e5e7eb"),
    "skipped": ("#374151", "#e5e7eb"),
}

_registered = False


def _fonts() -> None:
    global _registered
    if _registered:
        return
    for name, file in (
        ("Roboto", "Roboto-Regular.ttf"),
        ("Roboto-Bold", "Roboto-Bold.ttf"),
        ("Roboto-Italic", "Roboto-Italic.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))
    pdfmetrics.registerFontFamily(
        "Roboto",
        normal="Roboto",
        bold="Roboto-Bold",
        italic="Roboto-Italic",
        boldItalic="Roboto-Bold",
    )
    _registered = True


def safe(value) -> str:
    """Text the font can draw: no control characters, and "?" for what it lacks."""
    glyphs = pdfmetrics.getFont("Roboto").face.charToGlyph
    text = "".join(
        c if c in "\n \u00a0" or (c.isprintable() and ord(c) in glyphs) else "?" for c in str(value)
    )
    return text.replace("\n", " ")


def esc(value) -> str:
    return escape(safe(value))


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Roboto", fontSize=9, leading=12.5, textColor=INK,
                          alignment=TA_LEFT)  # fmt: skip
    return {
        "base": base,
        "small": ParagraphStyle("small", parent=base, fontSize=7.5, leading=10, textColor=MUTED),
        "cell": ParagraphStyle("cell", parent=base, fontSize=8, leading=10),
        "cellr": ParagraphStyle("cellr", parent=base, fontSize=8, leading=10, alignment=2),
        "head": ParagraphStyle("head", parent=base, fontName="Roboto-Bold", fontSize=8, leading=10),
        "headr": ParagraphStyle(
            "headr", parent=base, fontName="Roboto-Bold", fontSize=8, leading=10, alignment=2
        ),  # fmt: skip
        "title": ParagraphStyle(
            "title", parent=base, fontName="Roboto-Bold", fontSize=22, leading=27, spaceAfter=4
        ),  # fmt: skip
        "kicker": ParagraphStyle("kicker", parent=base, fontSize=9, textColor=MUTED, leading=12),
        "h1": ParagraphStyle(
            "h1",
            parent=base,
            fontName="Roboto-Bold",
            fontSize=13,
            leading=17,
            spaceBefore=12,
            spaceAfter=4,
        ),  # fmt: skip
        "h2": ParagraphStyle(
            "h2",
            parent=base,
            fontName="Roboto-Bold",
            fontSize=10,
            leading=14,
            spaceBefore=6,
            spaceAfter=2,
        ),  # fmt: skip
        "bullet": ParagraphStyle(
            "bullet", parent=base, leftIndent=10, bulletIndent=0, spaceAfter=2
        ),  # fmt: skip
    }


class _Numbered(canvas.Canvas):
    """Page "n of N": the total is known only after every page was made."""

    def __init__(self, *args, footer="", header="", words=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []
        self.footer, self.header, self.words = footer, header, words

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int) -> None:
        width, height = A4
        self.setFont("Roboto", 7.5)
        self.setFillColor(MUTED)
        self.drawString(18 * mm, height - 11 * mm, self.header)
        self.drawString(18 * mm, 10 * mm, self.footer)
        label = f"{self.words('page')} {self._pageNumber} {self.words('of')} {total}"
        self.drawRightString(width - 18 * mm, 10 * mm, label)
        self.setStrokeColor(LINE)
        self.line(18 * mm, height - 13 * mm, width - 18 * mm, height - 13 * mm)


def _p(text, style) -> Paragraph:
    return Paragraph(esc(text), style)


def _pill(status: str, words: Words, styles) -> Table:
    ink, fill = STATUS_COLORS.get(status, STATUS_COLORS["error"])
    label = words.status(status)
    style = ParagraphStyle("pill", parent=styles["head"], textColor=colors.HexColor(ink))
    width = pdfmetrics.stringWidth(safe(label), "Roboto-Bold", 8) + 16
    table = Table([[Paragraph(esc(label), style)]], colWidths=[width])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fill)),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(ink)),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    table.hAlign = "LEFT"
    return table


def _table(rows, widths, styles, numeric=(), header=True) -> Table:
    """`rows`: lists of plain values. The first row is the header."""
    built = []
    for position, row in enumerate(rows):
        head = header and position == 0
        built.append(
            [
                Paragraph(
                    esc("" if cell is None else cell),
                    styles[
                        ("headr" if head else "cellr")
                        if index in numeric
                        else ("head" if head else "cell")
                    ],
                )
                for index, cell in enumerate(row)
            ]
        )
    table = Table(built, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.25, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    table.setStyle(TableStyle(style))
    return table


def _bars(labels: list[str], values: list[float], width: float, horizontal: bool) -> Drawing:
    """One-series bar chart. Labels are drawn as plain text by ReportLab (no markup)."""
    cleaned = [safe(label)[:28] for label in labels]
    if horizontal:
        height = 14 * len(values) + 28
        drawing = Drawing(width, height)
        chart = HorizontalBarChart()
        chart.x, chart.y = 120, 14
        chart.width, chart.height = width - 140, height - 24
        chart.categoryAxis.categoryNames = list(reversed(cleaned))
        chart.data = [list(reversed(values))]
    else:
        drawing = Drawing(width, 170)
        chart = VerticalBarChart()
        chart.x, chart.y = 38, 38
        chart.width, chart.height = width - 52, 120
        chart.categoryAxis.categoryNames = cleaned
        chart.data = [values]
        chart.categoryAxis.labels.angle = 40 if len(values) > 6 else 0
        chart.categoryAxis.labels.boxAnchor = "ne" if len(values) > 6 else "n"
        chart.categoryAxis.labels.dy = -2
    # Bars start at zero: a bar chart whose axis starts higher exaggerates every difference.
    chart.valueAxis.valueMin = min(0, *values) if values else 0
    chart.valueAxis.valueMax = max(0, *values) * 1.05 if values and max(values) > 0 else None
    chart.bars[0].fillColor = BAR
    chart.bars[0].strokeColor = None
    chart.categoryAxis.labels.fontName = "Roboto"
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontName = "Roboto"
    chart.valueAxis.labels.fontSize = 7
    chart.valueAxis.strokeColor = LINE
    chart.categoryAxis.strokeColor = LINE
    chart.valueAxis.labelTextFormat = lambda v: fmt.number(v, "en", 2)
    drawing.add(chart)
    return drawing


def _line(labels: list[str], values: list[float], width: float) -> Drawing:
    drawing = Drawing(width, 170)
    chart = LinePlot()
    chart.x, chart.y = 44, 28
    chart.width, chart.height = width - 60, 125
    chart.data = [[(i, v) for i, v in enumerate(values)]]
    chart.lines[0].strokeColor = BAR
    chart.lines[0].strokeWidth = 1.6
    last = len(values) - 1
    steps = sorted({round(last * k / 5) for k in range(6)})
    chart.xValueAxis.valueSteps = steps
    chart.xValueAxis.labelTextFormat = lambda v: safe(labels[int(round(v))])[:12]
    chart.xValueAxis.valueMin, chart.xValueAxis.valueMax = 0, max(last, 1)
    for axis in (chart.xValueAxis, chart.yValueAxis):
        axis.labels.fontName = "Roboto"
        axis.labels.fontSize = 7
        axis.strokeColor = LINE
    chart.yValueAxis.labelTextFormat = lambda v: fmt.number(v, "en", 2)
    drawing.add(chart)
    return drawing


class _Writer:
    def __init__(self, content: dict, report_id: str):
        _fonts()
        self.c = content
        self.words = Words(content["language"])
        self.styles = _styles()
        self.id = report_id
        self.width = A4[0] - 36 * mm
        self.story: list = []

    def n(self, value, digits=2) -> str:
        return fmt.number(value, self.words.language, digits)

    # --- parts ------------------------------------------------------------------------------

    def head(self) -> None:
        w, s, c = self.words, self.styles, self.c
        self.story += [
            _p(w(f"kind_{c['kind']}"), s["kicker"]),
            _p(c["title"], s["title"]),
        ]
        ds = c["dataset"]
        version = w("version_cleaned" if ds["version"] == "cleaned" else "version_original")
        sheet = f" · {w('sheet')} {ds['sheet_name']}" if ds.get("sheet_name") else ""
        self.story.append(_p(f"{ds['name']} · {version}{sheet}", s["kicker"]))
        self.story.append(_p(f"{w('generated')}: {c['generated_at'][:16].replace('T', ' ')} UTC",
                             s["kicker"]))  # fmt: skip
        self.story.append(Spacer(1, 8))
        self.trust()
        self.dataset_table()

    def trust(self) -> None:
        w, s, v = self.words, self.styles, self.c["verification"]
        overall = v["overall"] or "unverified"
        counts = v["counts"]
        message = w.trust(v)
        body = [
            [_pill(overall, w, s)],
            [_p(w("trust_title"), s["h2"])],
            [_p(message, s["base"])],
            [_p(w("trust_counts", **counts), s["small"])],
        ]
        table = Table(body, colWidths=[self.width])
        ink, fill = STATUS_COLORS.get(overall, STATUS_COLORS["error"])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fill)),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(ink)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        self.story += [table, Spacer(1, 8)]

    def dataset_table(self) -> None:
        w, s, c = self.words, self.styles, self.c
        ds = c["dataset"]
        rows = [
            [w("file"), ds.get("filename") or ds["name"]],
            [w("rows"), self.n(ds.get("rows"), 0)],
            [w("columns"), self.n(ds.get("columns"), 0)],
            [w("fingerprint"), (ds.get("sha256") or "")[:12]],
            [w("report_id"), self.id],
        ]
        for role, name in c.get("columns_used", {}).items():
            if name:
                rows.append([w(f"role_{role}"), name])
        table = _table(rows, [self.width * 0.35, self.width * 0.65], s, header=False)
        self.story += [_p(w("dataset"), s["h2"]), table, Spacer(1, 4)]
        if c.get("reading"):
            self.story.append(_p(w("reading_title"), s["h2"]))
            for text, doubtful in w.how_read(c):
                line = f"{w('reading_check')}: {text}" if doubtful else text
                self.story.append(Paragraph(esc(line), s["bullet"], bulletText="•"))
            self.story.append(Spacer(1, 4))

    def findings(self) -> None:
        w, s = self.words, self.styles
        self.story += [_p(w("key_findings"), s["h1"]), _p(w("findings_note"), s["small"])]
        shown = self.c["findings"]
        if not shown:
            self.story.append(_p(w("no_findings"), s["base"]))
            return
        for item in shown:
            tag = w.status(item["status"])
            line = f"{findings.text(item, w)}  [{tag}]"
            self.story.append(Paragraph(esc(line), s["bullet"], bulletText="•"))

    def ai(self) -> None:
        w, s, a = self.words, self.styles, self.c["ai"]
        if a["state"] != "written":
            note = {
                "off": "ai_off", "unavailable": "ai_unavailable", "withheld": "ai_withheld",
                "disabled": "ai_disabled",
            }  # fmt: skip
            self.story += [_p(w("ai_title"), s["h1"]), _p(w(note[a["state"]]), s["small"])]
            return
        block = [_p(w("ai_title"), s["h1"]), _p(w("ai_note"), s["small"]), Spacer(1, 3)]
        block += [_p(w("ai_summary"), s["h2"]), _p(a["summary"], s["base"])]
        self.story.append(KeepTogether(block))
        for key, title in (("recommendations", "ai_recommendations"), ("caveats", "ai_caveats")):
            if a.get(key):
                self.story.append(_p(w(title), s["h2"]))
                for text in a[key]:
                    self.story.append(Paragraph(esc(text), s["bullet"], bulletText="•"))

    def title_of(self, section: dict) -> str:
        w = self.words
        if section["title"] == "s_run":
            columns = ", ".join(section.get("columns", []))
            return w.operation(section["operation"]) + (f": {columns}" if columns else "")
        return w(section["title"])

    def section(self, section: dict) -> list:
        w, s = self.words, self.styles
        state = section["state"]
        status = section["verification"]["status"] if "verification" in section else state
        head: list = [_p(self.title_of(section), s["h1"]), _pill(status, w, s), Spacer(1, 3)]
        if state == "withheld":
            return [KeepTogether([*head, _p(w("withheld"), s["base"])])]
        if state in ("error", "skipped"):
            key = "not_calculated" if state == "error" else "skipped"
            reason = w.reason(section.get("reason"))
            return [KeepTogether([*head, _p(w(key, reason=reason), s["base"])])]
        notes = self.notes(section)
        body = self.body(section["view"])
        # The heading, status, notes and the first part (a chart or a table) stay together;
        # a long table may then run over pages.
        return [KeepTogether([*head, *notes, *body[:2]]), *body[2:]]

    def notes(self, section: dict) -> list:
        w, s = self.words, self.styles
        out = []
        if doubt := w.doubt(section["verification"]):
            out.append(_p(doubt, s["small"]))
        if section.get("reused"):
            out.append(_p(w("reused"), s["small"]))
        notes = [t for x in section.get("warnings", []) if (t := w.warning(x["code"], x["count"]))]
        if notes:
            text = "; ".join(notes)
            out.append(_p(text[:1].upper() + text[1:] + ".", s["small"]))
        return out

    # --- bodies by kind ------------------------------------------------------------------------

    def body(self, v: dict) -> list:
        return getattr(self, f"body_{v['kind']}")(v)

    def measure(self, measure: dict) -> str:
        w = self.words
        if measure["column"] is None:
            return w("records")
        return w("of_column", fn=w.function(measure["fn"]), column=measure["column"])

    def edge(self, col: dict, key: str) -> str:
        """The smallest or largest value of a column: a number, or a date shortened to the day."""
        if col["type"] == "number":
            return self.n(col.get(key))
        return str(col.get(key, "-"))[:10]

    def body_stats(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [[w("column"), w("count"), w("missing"), w("total"), w("mean"), w("median"),
                 w("min"), w("max")]]  # fmt: skip
        for col in v["columns"]:
            rows.append([
                col["name"], self.n(col.get("count"), 0), self.n(col.get("missing"), 0),
                self.n(col.get("sum")), self.n(col.get("mean")), self.n(col.get("median")),
                self.edge(col, "min"),
                self.edge(col, "max"),
            ])  # fmt: skip
        widths = [self.width * f for f in (0.2, 0.08, 0.09, 0.15, 0.12, 0.12, 0.12, 0.12)]
        return [_table(rows, widths, s, numeric=range(1, 8))]

    def body_series(self, v: dict) -> list:
        w, s = self.words, self.styles
        points = v["points"]
        labels = [p["label"] or "" for p in points]
        values = [p["value"] if p["value"] is not None else 0 for p in points]
        out: list = [_p(self.measure(v["measure"]), s["small"])]
        if len(points) >= 2:
            if len(points) <= PDF_POINTS:
                out.append(_bars(labels, values, self.width, horizontal=False))
            else:
                out.append(_line(labels, values, self.width))
        rows = [[w("period"), w("value"), w("rows_in_period"), w("change_percent")]]
        for p in points[:PDF_ROWS]:
            rows.append([p["label"], self.n(p["value"]), self.n(p["rows"], 0),
                         fmt.percent(p["percent_change"], w.language)])  # fmt: skip
        out.append(_table(rows, [self.width * f for f in (0.3, 0.25, 0.2, 0.25)], s,
                          numeric=(1, 2, 3)))  # fmt: skip
        if v["total_points"] > PDF_ROWS:
            out.append(_p(w("all_in_excel", shown=PDF_ROWS, total=v["total_points"]), s["small"]))
        return out

    def body_ranking(self, v: dict) -> list:
        w, s = self.words, self.styles
        top = v["top"]
        out: list = [_p(f"{self.measure(v['measure'])} · {v['category']}", s["small"])]
        if top:
            shown = top[:PDF_BARS]
            labels = [t["label"] or "-" for t in shown]
            out.append(_bars(labels, [t["value"] or 0 for t in shown], self.width, True))
        for key in ("top", "bottom"):
            if key == "bottom" and v["categories"] <= len(v["top"]):
                continue
            rows = [[w(key), w("value"), w("share")]]
            for item in v[key]:
                rows.append([item["label"] or "-", self.n(item["value"]),
                             self.n(item["share"], 1)])  # fmt: skip
            out.append(_table(rows, [self.width * f for f in (0.5, 0.3, 0.2)], s, numeric=(1, 2)))
            out.append(Spacer(1, 4))
        return out

    def body_groups(self, v: dict) -> list:
        w, s = self.words, self.styles
        measures = [self.measure(m) for m in v["measures"]]
        rows = [[" / ".join(v["group_by"]), *measures, w("share")]]
        for g in v["rows"][:PDF_ROWS]:
            key = " / ".join(k if k is not None else "-" for k in g["key"])
            rows.append([key, *[self.n(x) for x in g["values"]], self.n(g["shares"][0], 1)])
        out: list = []
        bars = [(" / ".join(k or "-" for k in g["key"]), g["values"][0] or 0) for g in v["rows"]]
        if bars:
            out.append(_bars([b[0] for b in bars[:PDF_BARS]], [b[1] for b in bars[:PDF_BARS]],
                             self.width, True))  # fmt: skip
        widths = [self.width * 0.4] + [self.width * 0.6 / (len(rows[0]) - 1)] * (len(rows[0]) - 1)
        out.append(_table(rows, widths, s, numeric=range(1, len(rows[0]))))
        if v["group_count"] > len(rows) - 1:
            out.append(_p(w("all_in_excel", shown=len(rows) - 1, total=v["group_count"]),
                          s["small"]))  # fmt: skip
        return out

    def body_comparison(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [
            [self.measure(v["measure"]), w("value"), w("rows_in_period")],
            [
                f"{w('first')}: {v['first']['label']}",
                self.n(v["first"]["value"]),
                self.n(v["first"]["rows"], 0),
            ],  # fmt: skip
            [
                f"{w('second')}: {v['second']['label']}",
                self.n(v["second"]["value"]),
                self.n(v["second"]["rows"], 0),
            ],  # fmt: skip
            [w("difference"), self.n(v["difference"]), ""],
            [w("change_percent"), fmt.percent(v["percent_change"], w.language), ""],
            [w("ratio"), self.n(v["ratio"]), ""],
        ]
        return [_table(rows, [self.width * f for f in (0.5, 0.3, 0.2)], s, numeric=(1, 2))]

    def body_frequency(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [[v["column"], w("count"), w("share")]]
        for item in v["values"][:PDF_ROWS]:
            rows.append(
                [item["label"] or "-", self.n(item["count"], 0), self.n(item["percent"], 1)]
            )
        out: list = [_p(f"{w('distinct')}: {self.n(v['distinct'], 0)}", s["small"])]
        if v["values"]:
            shown = v["values"][:PDF_BARS]
            labels = [i["label"] or "-" for i in shown]
            out.append(_bars(labels, [i["count"] for i in shown], self.width, True))
        out.append(_table(rows, [self.width * f for f in (0.5, 0.25, 0.25)], s, numeric=(1, 2)))
        return out

    def body_distribution(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [
            [v["column"], w("value")],
            [w("count"), self.n(v["count"], 0)],
            [w("min"), self.n(v["min"])], [w("max"), self.n(v["max"])],
            [w("mean"), self.n(v["mean"])], [w("std_dev"), self.n(v["std_dev"])],
        ]  # fmt: skip
        for q in v["quantiles"]:
            rows.append([f"{w('quantile')} {self.n(q['q'] * 100, 0)}", self.n(q["value"])])
        out: list = []
        if v["histogram"]:
            out.append(_bars([f"{self.n(b['from'], 1)}" for b in v["histogram"]],
                             [b["count"] for b in v["histogram"]], self.width, False))  # fmt: skip
        out.append(_table(rows, [self.width * 0.5, self.width * 0.5], s, numeric=(1,)))
        return out

    def body_correlation(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [[w("pairs"), w("correlation"), w("pair_rows")]]
        for p in v["pairs"]:
            rows.append([f"{p['a']} / {p['b']}", self.n(p["r"], 3), self.n(p["n"], 0)])
        return [_table(rows, [self.width * f for f in (0.6, 0.2, 0.2)], s, numeric=(1, 2))]

    def body_average_day(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [
            [w("average_day"), self.n(v["average"])],
            [w("days_with_sales"), self.n(v["days"], 0)],
        ]
        return [_table(rows, [self.width * 0.6, self.width * 0.4], s, numeric=(1,), header=False)]

    def body_quality(self, v: dict) -> list:
        w, s = self.words, self.styles
        rows = [
            [w("q_rows"), self.n(v["rows"], 0)],
            [w("q_duplicates"), self.n(v["duplicate_rows"], 0)],
            [w("q_duplicates_percent"), self.n(v["duplicate_percent"], 2)],
        ]
        return [_table(rows, [self.width * 0.6, self.width * 0.4], s, numeric=(1,), header=False)]

    def methods(self) -> None:
        w, s = self.words, self.styles
        self.story += [_p(w("methods"), s["h1"]), _p(w("method_text"), s["base"]), Spacer(1, 4)]
        rows = [[w("method_operation"), w("method_columns"), w("method_rows"), w("method_status")]]
        for section in self.c["sections"]:
            status = (
                section["verification"]["status"] if "verification" in section else section["state"]
            )
            rows.append([
                self.title_of(section),
                ", ".join(section.get("columns", [])), self.n(section.get("rows_used"), 0),
                w.status(status),
            ])  # fmt: skip
        self.story.append(_table(rows, [self.width * f for f in (0.3, 0.35, 0.12, 0.23)], s,
                                 numeric=(2,)))  # fmt: skip
        self.story.append(Spacer(1, 4))

    def limitations(self) -> None:
        w, s = self.words, self.styles
        self.story.append(_p(w("limitations"), s["h1"]))
        for code in self.c["limitations"]:
            text = w("l_section_cap", rows=PDF_ROWS, points=PDF_POINTS) if code == "section_cap" \
                else w(f"l_{code}")  # fmt: skip
            self.story.append(Paragraph(esc(text), s["bullet"], bulletText="•"))
        self.story += [Spacer(1, 6), _p(w("privacy"), s["small"])]


def build_story(content: dict, report_id: str) -> tuple[list, Words]:
    """The flowables of a report, before they are laid out on pages."""
    writer = _Writer(content, report_id)
    writer.head()
    if content["kind"] == "sales":  # a report of chosen calculations has no fixed findings
        writer.findings()
    writer.ai()
    for section in content["sections"]:
        writer.story += writer.section(section)
    writer.methods()
    writer.limitations()
    return writer.story, writer.words


def render(content: dict, report_id: str) -> bytes:
    story, words = build_story(content, report_id)
    buffer = BytesIO()
    short = report_id[:8]
    title = safe(content["title"])[:60]

    overall = content["verification"]["overall"] or "unverified"
    footer = f"{words('report_id')} {short} · {words.status(overall)}"

    def make(*args, **kwargs):
        return _Numbered(
            *args, footer=footer, header=f"{words('app')} · {title}", words=words, **kwargs
        )

    document = BaseDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
        bottomMargin=16 * mm, title=safe(content["title"]), author="DATAANALIX",
        subject=words(f"kind_{content['kind']}"),
    )  # fmt: skip
    frame = Frame(
        document.leftMargin, document.bottomMargin, document.width, document.height,
        id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )  # fmt: skip
    document.addPageTemplates([PageTemplate(id="page", frames=[frame])])
    document.build(story, canvasmaker=make)
    return buffer.getvalue()

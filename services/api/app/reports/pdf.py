"""The PDF of a report: first what a shop owner looks for, last how it was calculated.

Every figure comes from the stored content; nothing is calculated here except page numbers and
the lengths of bars. All text that comes from the user's file (labels, names) is escaped before it
reaches ReportLab's paragraph markup, which would otherwise read tags in it (images, links,
fonts). Text is drawn with a bundled Roboto font (Apache 2.0) that covers Latin, Uzbek apostrophes
and Cyrillic; a character the font lacks is drawn as "?" rather than as an empty box.
"""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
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

from app.reports import findings, fmt, view
from app.reports import why as explanation
from app.reports.text import Words

FONTS = Path(__file__).parent / "fonts"
PDF_ROWS = 20  # a table in the PDF; the Excel file holds all
PDF_POINTS = 45  # up to this many periods as bars, more as a line
PDF_LISTED = 14  # up to this many periods are also listed in a table under the chart

INK = colors.HexColor("#14232b")
MUTED = colors.HexColor("#52646d")
LINE = colors.HexColor("#d5dfe2")
HEAD = colors.HexColor("#eef5f5")
BAR = colors.HexColor("#0c8387")
STATUS_COLORS = {
    "verified": ("#075558", "#e3f3f2"),
    "partially_verified": ("#92400e", "#fef3c7"),
    "unverified": ("#9a3412", "#ffedd5"),
    "failed": ("#991b1b", "#fee2e2"),
    "error": ("#374151", "#e5e7eb"),
    "skipped": ("#374151", "#e5e7eb"),
}
MARGIN = 18 * mm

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
    base = ParagraphStyle("base", fontName="Roboto", fontSize=10, leading=14.5, textColor=INK,
                          alignment=TA_LEFT)  # fmt: skip

    def style(name: str, **changes) -> ParagraphStyle:
        return ParagraphStyle(name, parent=base, **changes)

    bold = {"fontName": "Roboto-Bold"}
    return {
        "base": base,
        "small": style("small", fontSize=8.5, leading=11.5, textColor=MUTED),
        "cell": style("cell", fontSize=9, leading=12),
        "cellr": style("cellr", fontSize=9, leading=12, alignment=TA_RIGHT),
        "head": style("head", fontSize=8.5, leading=11, textColor=MUTED),
        "headr": style("headr", fontSize=8.5, leading=11, textColor=MUTED, alignment=TA_RIGHT),
        "title": style("title", **bold, fontSize=20, leading=25, spaceBefore=2, spaceAfter=3),
        "days": style("days", fontSize=11.5, leading=16),
        "figure": style("figure", **bold, fontSize=16, leading=20),
        "h1": style(
            "h1", **bold, fontSize=14, leading=18, spaceBefore=16, spaceAfter=5, keepWithNext=1
        ),
        "h2": style(
            "h2", **bold, fontSize=10.5, leading=15, spaceBefore=8, spaceAfter=2, keepWithNext=1
        ),
        "bullet": style("bullet", leftIndent=11, bulletIndent=0, spaceAfter=3.5),
        "fine": style("fine", fontSize=8.5, leading=12, leftIndent=10, spaceAfter=2),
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
        self.setFillColor(BAR)
        self.setFont("Roboto-Bold", 8)
        self.drawString(MARGIN, height - 11 * mm, self.words("app"))
        self.setFillColor(MUTED)
        self.setFont("Roboto", 8)
        if self._pageNumber > 1:
            self.drawRightString(width - MARGIN, height - 11 * mm, self.header)
        self.drawString(MARGIN, 10 * mm, self.footer)
        page = self.words("page", n=self._pageNumber, total=total)
        self.drawRightString(width - MARGIN, 10 * mm, page)


def _p(text, style) -> Paragraph:
    return Paragraph(esc(text), style)


def _pill(status: str, words: Words, styles) -> Table:
    ink, fill = STATUS_COLORS.get(status, STATUS_COLORS["error"])
    label = words.status(status)
    style = ParagraphStyle(
        "pill", parent=styles["head"], fontName="Roboto-Bold", textColor=colors.HexColor(ink)
    )
    width = pdfmetrics.stringWidth(safe(label), "Roboto-Bold", 8.5) + 20
    table = Table([[Paragraph(esc(label), style)]], colWidths=[width], cornerRadii=[8] * 4)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fill)),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    table.hAlign = "LEFT"
    return table


def _table(rows, widths, styles, numeric=(), header=True) -> Table:
    """`rows`: lists of plain values, or of things to draw. The first row is the header."""
    built = []
    for position, row in enumerate(rows):
        head = header and position == 0
        built.append(
            [
                cell
                if isinstance(cell, Drawing)
                else Paragraph(
                    esc("" if cell is None else cell),
                    styles[("head" if head else "cell") + ("r" if index in numeric else "")],
                )
                for index, cell in enumerate(row)
            ]
        )
    table = Table(built, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    table.setStyle(TableStyle(style))
    return table


def _bar(value: float | None, most: float, width: float) -> Drawing:
    """One bar of a list, as long as its value beside the largest one."""
    drawing = Drawing(width, 8)
    length = width * max(value or 0, 0) / most if most > 0 else 0
    if length > 0:
        drawing.add(Rect(0, 0, max(length, 1), 8, rx=2, ry=2, fillColor=BAR, strokeColor=None))
    return drawing


def _axes(chart, labels: list[str], write) -> None:
    """What both charts over time have in common: quiet axes and as many labels as there is room."""
    chart.valueAxis.valueMin = 0 if min(chart.data[0], default=0) >= 0 else None
    chart.valueAxis.visibleAxis = chart.valueAxis.visibleTicks = 0
    chart.valueAxis.visibleGrid, chart.valueAxis.gridStrokeColor = 1, LINE
    chart.valueAxis.gridStrokeWidth = 0.4
    chart.valueAxis.labelTextFormat = write
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.strokeColor, chart.categoryAxis.visibleTicks = LINE, 0
    for axis in (chart.valueAxis, chart.categoryAxis):
        axis.labels.fontName, axis.labels.fontSize = "Roboto", 7.5
        axis.labels.fillColor = MUTED


def _columns(labels: list[str], values: list[float], width: float, write) -> Drawing:
    """Values over time as columns. They start at zero: an axis that starts higher makes every
    difference look larger than it is."""
    drawing = Drawing(width, 150)
    chart = VerticalBarChart()
    chart.x, chart.y = 44, 24
    chart.width, chart.height = width - 48, 116
    chart.data = [values]
    chart.groupSpacing, chart.barSpacing = 3 if len(values) < 20 else 1.5, 0
    chart.bars[0].fillColor, chart.bars[0].strokeColor = BAR, None
    step = -(-len(labels) // 8)
    _axes(chart, [safe(x)[:16] if i % step == 0 else "" for i, x in enumerate(labels)], write)
    drawing.add(chart)
    return drawing


def _line(labels: list[str], values: list[float], width: float, write) -> Drawing:
    drawing = Drawing(width, 150)
    chart = LinePlot()
    chart.x, chart.y = 44, 24
    chart.width, chart.height = width - 60, 116
    chart.data = [[(i, v) for i, v in enumerate(values)]]
    chart.lines[0].strokeColor = BAR
    chart.lines[0].strokeWidth = 1.6
    last = len(values) - 1
    chart.xValueAxis.valueSteps = sorted({round(last * k / 6) for k in range(7)})
    chart.xValueAxis.labelTextFormat = lambda v: safe(labels[int(round(v))])[:16]
    chart.xValueAxis.valueMin, chart.xValueAxis.valueMax = 0, max(last, 1)
    chart.yValueAxis.valueMin = 0 if min(values, default=0) >= 0 else None
    chart.yValueAxis.labelTextFormat = write
    chart.yValueAxis.visibleGrid, chart.yValueAxis.gridStrokeColor = 1, LINE
    chart.yValueAxis.gridStrokeWidth = 0.4
    for axis in (chart.xValueAxis, chart.yValueAxis):
        axis.labels.fontName, axis.labels.fontSize = "Roboto", 7.5
        axis.labels.fillColor = MUTED
        axis.strokeColor = LINE
        axis.visibleTicks = 0
    drawing.add(chart)
    return drawing


class _Writer:
    def __init__(self, content: dict, report_id: str):
        _fonts()
        self.c = content
        self.words = Words(content["language"])
        self.styles = _styles()
        self.id = report_id
        self.width = A4[0] - 2 * MARGIN
        self.story: list = []
        self.overall = content["verification"]["overall"] or "unverified"

    def n(self, value, digits=2) -> str:
        return fmt.number(value, self.words.language, digits)

    def percent(self, value) -> str:
        return fmt.percent(value, self.words.language)

    def short(self, value) -> str:
        units = tuple(self.words(key) for key in ("thousand", "million", "billion"))
        return fmt.short(value, self.words.language, units)

    def share(self, *parts: float) -> list[float]:
        return [self.width * part for part in parts]

    # --- the first page ----------------------------------------------------------------------

    def head(self) -> None:
        w, s, c = self.words, self.styles, self.c
        ds, language = c["dataset"], w.language
        file = f"{w('file')}: {ds.get('filename') or ds['name']}"
        sheet = f", {w('sheet').lower()}: {ds['sheet_name']}" if ds.get("sheet_name") else ""
        self.story += [_p(c["title"], s["title"])]
        days = fmt.days(c.get("days"), language, w("whole_file"))
        if days and days not in c["title"]:
            self.story.append(_p(days[:1].upper() + days[1:], s["days"]))
        self.story += [
            _p(file + sheet, s["small"]),
            _p(f"{w('generated')}: {fmt.moment(c['generated_at'], language)}", s["small"]),
            Spacer(1, 10),
        ]
        self.figures()
        self.trust()

    def figures(self) -> None:
        shown = findings.figures(self.c["sections"], self.words) if self.sales else []
        if not shown:
            return
        s = self.styles
        cells = [
            [
                _p(item["label"], s["small"]),
                _p(item["value"], s["figure"]),
                _p(item["note"] or "", s["small"]),
            ]
            for item in shown
        ]
        across = 2 if len(cells) in (2, 4) else 3
        rows = [cells[at : at + across] for at in range(0, len(cells), across)]
        rows[-1] += [""] * (across - len(rows[-1]))
        table = Table(rows, colWidths=[self.width / across] * across, cornerRadii=[10] * 4)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), HEAD),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                    ("LINEBELOW", (0, 0), (-1, -2), 1.5, colors.white),
                    ("LINEAFTER", (0, 0), (-2, -1), 1.5, colors.white),
                ]
            )
        )
        self.story += [table, Spacer(1, 10)]

    @property
    def sales(self) -> bool:
        return self.c["kind"] == "sales"

    def trust(self) -> None:
        w, s, v = self.words, self.styles, self.c["verification"]
        self.story += [_pill(self.overall, w, s), Spacer(1, 3), _p(w.trust(v), s["small"])]
        for text, doubtful in w.how_read(self.c):
            if doubtful:
                line = f"{w('reading_check')}: {text}"
                self.story.append(Paragraph(esc(line), s["bullet"], bulletText="•"))

    def findings(self) -> None:
        w, s = self.words, self.styles
        shown = self.c["findings"]
        if not shown:
            self.story += [_p(w("key_findings"), s["h1"]), _p(w("no_findings"), s["base"])]
            return
        for title, some in (
            (w("key_findings"), shown[: findings.KEY]),
            (w("more_findings"), shown[findings.KEY :]),
        ):
            if not some:
                continue
            lines = []
            for item in some:
                unsure = "" if item["status"] == "verified" else f" ({w.status(item['status'])})"
                text = esc(findings.text(item, w) + unsure)
                lines.append(Paragraph(text, s["bullet"], bulletText="•"))
            self.story.append(KeepTogether([_p(title, s["h1"]), *lines]))

    def ai(self) -> None:
        w, s, a = self.words, self.styles, self.c["ai"]
        if a["state"] == "off":
            return
        if a["state"] != "written":
            self.story += [_p(w("ai_title"), s["h1"]), _p(w(f"ai_{a['state']}"), s["small"])]
            return
        block = [_p(w("ai_title"), s["h1"]), _p(w("ai_note"), s["small"]), Spacer(1, 3)]
        self.story.append(KeepTogether([*block, _p(a["summary"], s["base"])]))
        for key, title in (("recommendations", "ai_recommendations"), ("caveats", "ai_caveats")):
            if a.get(key):
                self.story.append(_p(w(title), s["h2"]))
                for text in a[key]:
                    self.story.append(Paragraph(esc(text), s["bullet"], bulletText="•"))

    def why(self) -> None:
        """Why the sales changed: each list with what it added or took away."""
        w, s = self.words, self.styles
        shown = explanation.told(self.c.get("why"), w)
        if not shown:
            return
        change = f"{shown['change']}. {shown['was']}"
        head = [_p(shown["title"], s["h1"]), _p(shown["times"], s["small"]), _p(change, s["base"])]
        if shown["summary"]:
            head += [Spacer(1, 3), _p(shown["summary"], s["base"]), Spacer(1, 5)]
        for at, part in enumerate(shown["lists"]):
            rows = [[part["title"], "", w("why_effect")]]
            rows += [[row["label"], row["note"] or "", row["effect"]] for row in part["rows"]]
            table = _table(rows, self.share(0.42, 0.38, 0.2), s, numeric=(2,))
            block = [*(head if at == 0 else []), table, Spacer(1, 6)]
            self.story.append(KeepTogether(block))
        lines = []
        for item in shown["beside"]:
            text = item["title"] + (f" ({item['time']})" if item["time"] else "")
            text += f". {item['note']}" if item["note"] else ""
            lines.append(Paragraph(esc(text), s["bullet"], bulletText="•"))
        if lines:
            self.story.append(KeepTogether([_p(shown["beside_title"], s["h2"]), *lines]))
        self.story.append(_p(shown["honest"], s["small"]))

    # --- the parts of the report ---------------------------------------------------------------

    def told(self, section: dict) -> bool:
        """The average day is one number, and the first page has it. If the check did not confirm
        it, the section is there to say so."""
        checked = section.get("verification", {}).get("status") == "verified"
        return self.sales and section["id"] == "daily" and section["state"] == "ok" and checked

    def section(self, section: dict) -> list:
        w, s = self.words, self.styles
        state = section["state"]
        status = section["verification"]["status"] if "verification" in section else state
        head: list = [_p(w.title(section), s["h1"])]
        # One word at the top says it for all of them, unless they differ.
        if status != "verified" or self.overall != "verified":
            head += [_pill(status, w, s), Spacer(1, 4)]
        if state == "withheld":
            return [KeepTogether([*head, _p(w("withheld"), s["base"])])]
        if state in ("error", "skipped"):
            key = "not_calculated" if state == "error" else "skipped"
            reason = w.reason(section.get("reason"))
            return [KeepTogether([*head, _p(w(key, reason=reason), s["base"])])]
        body = self.body(section["view"])
        # The heading, status, notes and the chart, or else the first table, stay together, with
        # the lines right below; a long table may then run over pages.
        end = next((at for at, part in enumerate(body) if isinstance(part, Drawing | Table)), 0) + 1
        while end < len(body) and isinstance(body[end], Paragraph):
            end += 1
        return [KeepTogether([*head, *self.notes(section), *body[:end]]), *body[end:]]

    def notes(self, section: dict) -> list:
        w, s = self.words, self.styles
        out = []
        if doubt := w.doubt(section["verification"]):
            out.append(_p(doubt, s["small"]))
        notes = [t for x in section.get("warnings", []) if (t := w.warning(x["code"], x["count"]))]
        if notes:
            text = "; ".join(notes)
            out.append(_p(text[:1].upper() + text[1:] + ".", s["small"]))
        return [*out, Spacer(1, 4)] if out else []

    def body(self, v: dict) -> list:
        return getattr(self, f"body_{v['kind']}")(v)

    def edge(self, col: dict, key: str, write) -> str:
        """The smallest or largest value of a column: a number, or a date shortened to the day."""
        if col["type"] == "number":
            return write(col.get(key))
        return fmt.period(str(col.get(key, "-"))[:10], "day", self.words.language)

    def body_stats(self, v: dict) -> list:
        """Many numbers side by side. If there is no room for them, the cents go first and then the
        size of the letters, so that no number is cut in two."""
        w, s = self.words, self.styles
        head = [w(key) for key in ("column", "total", "mean", "median", "min", "max", "count",
                                   "missing")]  # fmt: skip

        def about(value) -> str:
            return fmt.amount(value, w.language)

        beside = 11 * (len(head) - 1)  # the space around the numbers
        most = self.width * 0.85 - beside  # the rest is for the name
        for write in (self.n, about):
            rows = [head]
            for col in v["columns"]:
                rows.append([
                    col["name"], write(col.get("sum")), about(col.get("mean")),
                    about(col.get("median")), self.edge(col, "min", write),
                    self.edge(col, "max", write), self.n(col.get("count"), 0),
                    self.n(col.get("missing"), 0),
                ])  # fmt: skip
            long = [
                max(pdfmetrics.stringWidth(safe(row[at]), "Roboto", 9) for row in rows)
                for at in range(1, len(head))
            ]
            if sum(long) <= most:
                break
        smaller = min(most / sum(long), 1)
        spare = max(self.width * 0.78 - beside - sum(long), 0) / len(long)
        widths = [width * smaller + 11 + spare for width in long]
        cell = ParagraphStyle("stats", parent=s["cellr"], fontSize=9 * smaller)
        return [_table(rows, [self.width - sum(widths), *widths], s | {"cellr": cell}, range(1, 8))]

    def body_before(self, v: dict) -> list:
        w, language = self.words, self.words.language
        days = {"first": v["first"], "last": v["last"]}
        now = fmt.days(self.c.get("days") and self.c["days"] | {"whole": False}, language, "")
        rows = [
            ["", now or w("now"), fmt.days(days, language, ""), w("change_percent")],
            [w("sales"), self.n(v["now"]), self.n(v["value"]),
             fmt.percent(v["percent"], language, signed=True)],
            [w("records"), self.n(v["now_rows"], 0), self.n(v["rows"], 0), ""],
        ]  # fmt: skip
        return [_table(rows, self.share(0.2, 0.3, 0.3, 0.2), self.styles, numeric=(1, 2, 3))]

    def body_series(self, v: dict) -> list:
        w, s, language = self.words, self.styles, self.words.language
        points, kind = v["points"], v["period"]
        labels = [fmt.period(p["label"], kind, language, short=True) for p in points]
        values = [p["value"] if p["value"] is not None else 0 for p in points]
        out: list = [] if self.sales else [_p(w.measure(v["measure"]), s["small"])]
        if len(points) >= 2:
            draw = _columns if len(points) <= PDF_POINTS else _line
            out.append(draw(labels, values, self.width, self.short))
        if len(points) > PDF_LISTED:
            return [*out, _p(w("each_in_excel"), s["small"])]
        rows = [[w(f"period_{kind}"), w("sales" if self.sales else "value"), w("change_percent"),
                 w("rows_in_period")]]  # fmt: skip
        for p, changed in zip(points, view.changes(v), strict=True):
            rows.append([fmt.period(p["label"], kind, language), self.n(p["value"]),
                         fmt.percent(changed, language, signed=True),
                         self.n(p["rows"], 0)])  # fmt: skip
        out.append(_table(rows, self.share(0.4, 0.26, 0.2, 0.14), s, numeric=(1, 2, 3)))
        return out

    def listed(
        self, title: str, items: list[tuple], most: float, extra: str | None = None
    ) -> Table:
        """Names with their values as bars and numbers: (name, value, share, one more number)."""
        room = self.width * (0.22 if extra else 0.3)
        head = [title, "", self.words("sales" if self.sales else "value"), self.words("share")]
        rows = [[*head, extra] if extra else head]
        for name, value, share, more in items:
            row = [name if name is not None else "-", _bar(value, most, room - 10),
                   self.n(value), self.percent(share)]  # fmt: skip
            rows.append([*row, self.n(more, 0)] if extra else row)
        widths = (0.35, 0.22, 0.2, 0.12, 0.11) if extra else (0.38, 0.3, 0.2, 0.12)
        return _table(rows, self.share(*widths), self.styles, numeric=(2, 3, 4))

    def body_ranking(self, v: dict) -> list:
        w, s = self.words, self.styles
        out: list = []
        if not self.sales:
            out.append(_p(f"{w.measure(v['measure'])}, {v['category']}", s["small"]))
        most = max((item["value"] or 0 for item in v["top"]), default=0)
        for key, title, some in (
            ("top", "highest", v["top"]),
            ("bottom", "lowest", view.lowest(v)),
        ):
            if not some:
                continue
            items = [(i["label"], i["value"], i["share"], None) for i in some]
            table = self.listed(w(key if self.sales else title), items, most)
            out += [KeepTogether([table]) if key == "bottom" else table, Spacer(1, 8)]
        return out

    def body_groups(self, v: dict) -> list:
        w, s, language = self.words, self.styles, self.words.language
        periods = v.get("periods") or [None] * len(v["group_by"])

        def name(key) -> str:
            parts = zip(key, periods, strict=True)
            return ", ".join(fmt.period(k, kind, language) for k, kind in parts)

        shown = v["rows"][:PDF_ROWS]
        most = max((row["values"][0] or 0 for row in shown), default=0)
        counted = len(v["measures"]) == 2 and v["measures"][1]["fn"] == "count"
        if len(v["measures"]) == 1 or counted:
            items = [(name(row["key"]), row["values"][0], row["shares"][0],
                      row["values"][-1]) for row in shown]  # fmt: skip
            title = ", ".join(v["group_by"])
            out: list = [self.listed(title, items, most, w("records") if counted else None)]
        else:
            measures = [w.measure(m) for m in v["measures"]]
            rows = [[", ".join(v["group_by"]), *measures, w("share")]]
            for row in shown:
                values = [self.n(x) for x in row["values"]]
                rows.append([name(row["key"]), *values, self.percent(row["shares"][0])])
            count = len(rows[0]) - 1
            out = [_table(rows, self.share(0.35, *[0.65 / count] * count), s,
                          numeric=range(1, count + 1))]  # fmt: skip
        if v["group_count"] > len(shown):
            out.append(_p(w("all_in_excel", shown=len(shown), total=v["group_count"]), s["small"]))
        return out

    def body_comparison(self, v: dict) -> list:
        w, language, kind = self.words, self.words.language, v.get("period")
        rows = [
            [w.measure(v["measure"]), w("value"), w("rows_in_period")],
            *(
                [fmt.period(v[at]["label"], kind, language), self.n(v[at]["value"]),
                 self.n(v[at]["rows"], 0)]
                for at in ("first", "second")
            ),
            [w("difference"), self.n(v["difference"]), ""],
            [w("change_percent"), fmt.percent(v["percent_change"], language, signed=True), ""],
        ]  # fmt: skip
        return [_table(rows, self.share(0.5, 0.3, 0.2), self.styles, numeric=(1, 2))]

    def body_frequency(self, v: dict) -> list:
        w, s = self.words, self.styles
        shown = v["values"][:PDF_ROWS]
        most = max((item["count"] for item in shown), default=0)
        rows = [[v["column"], "", w("count"), w("share")]]
        for item in shown:
            rows.append([item["label"] or "-", _bar(item["count"], most, self.width * 0.3 - 10),
                         self.n(item["count"], 0), self.percent(item["percent"])])  # fmt: skip
        out: list = [_p(f"{w('distinct')}: {self.n(v['distinct'], 0)}", s["small"])]
        out.append(_table(rows, self.share(0.38, 0.3, 0.2, 0.12), s, numeric=(2, 3)))
        if v["distinct"] > len(shown):
            out.append(_p(w("all_in_excel", shown=len(shown), total=v["distinct"]), s["small"]))
        return out

    def body_distribution(self, v: dict) -> list:
        w = self.words
        rows = [[v["column"], w("value")]]
        rows += [[w(key), self.n(v[key], 0 if key == "count" else 2)]
                 for key in ("count", "min", "max", "mean", "std_dev")]  # fmt: skip
        rows += [[w("below", share=self.percent(q["q"] * 100)), self.n(q["value"])]
                 for q in v["quantiles"]]  # fmt: skip
        out: list = []
        if v["histogram"]:
            out.append(_columns([self.short(b["from"]) for b in v["histogram"]],
                                [b["count"] for b in v["histogram"]], self.width,
                                self.short))  # fmt: skip
        out.append(_table(rows, self.share(0.6, 0.4), self.styles, numeric=(1,)))
        return out

    def body_correlation(self, v: dict) -> list:
        w = self.words
        rows = [[w("pairs"), w("correlation"), w("pair_rows")]]
        rows += [[f"{p['a']} × {p['b']}", self.n(p["r"]), self.n(p["n"], 0)] for p in v["pairs"]]
        return [_table(rows, self.share(0.5, 0.3, 0.2), self.styles, numeric=(1, 2))]

    def pairs(self, rows: list[list]) -> list:
        return [_table(rows, self.share(0.6, 0.4), self.styles, numeric=(1,), header=False)]

    def body_average_day(self, v: dict) -> list:
        w = self.words
        return self.pairs([
            [w("average_day"), fmt.amount(v["average"], w.language)],
            [w("days_with_sales"), self.n(v["days"], 0)],
        ])  # fmt: skip

    def body_quality(self, v: dict) -> list:
        w = self.words
        return self.pairs([
            [w("q_rows"), self.n(v["rows"], 0)],
            [w("q_duplicates"), self.n(v["duplicate_rows"], 0)],
            [w("q_duplicates_percent"), self.percent(v["duplicate_percent"])],
        ])  # fmt: skip

    # --- how it was calculated -------------------------------------------------------------------

    def methods(self) -> None:
        w, s, c = self.words, self.styles, self.c
        self.story += [_p(w("methods"), s["h1"]), _p(w("method_text"), s["base"])]
        if self.overall != "verified":
            counts = c["verification"]["counts"]
            self.story.append(_p(w("trust_counts", **counts), s["small"]))
        self.story.append(Spacer(1, 5))
        rows = [[w("method_operation"), w("method_columns"), w("method_rows"), w("method_status")]]
        for section in c["sections"]:
            status = (
                section["verification"]["status"] if "verification" in section else section["state"]
            )
            rows.append([
                w.title(section), ", ".join(section.get("columns", [])),
                self.n(section.get("rows_used"), 0), w.status(status),
            ])  # fmt: skip
        self.story.append(_table(rows, self.share(0.32, 0.31, 0.14, 0.23), s, numeric=(2,)))
        read = [text for text, doubtful in w.how_read(c) if not doubtful]
        if c.get("reading"):
            self.story.append(_p(w("reading_title"), s["h2"]))
            self.story += [Paragraph(esc(text), s["fine"], bulletText="•") for text in read]
        self.about()

    def about(self) -> None:
        w, s, c = self.words, self.styles, self.c
        ds = c["dataset"]
        rows = [
            [w("file"), ds.get("filename") or ds["name"]],
            [w("version"), w(f"version_{ds['version']}")],
            [w("rows"), self.n(ds.get("rows"), 0)],
            [w("columns"), self.n(ds.get("columns"), 0)],
        ]
        for role, name in c.get("columns_used", {}).items():
            if name:
                rows.append([f"{w('column')}: {w(f'role_{role}').lower()}", name])
        rows += [[w("fingerprint"), (ds.get("sha256") or "")[:12]], [w("report_id"), self.id]]
        table = _table(rows, self.share(0.45, 0.55), s, header=False)
        self.story.append(KeepTogether([_p(w("dataset"), s["h2"]), table]))

    def limitations(self) -> None:
        w, s = self.words, self.styles
        lines = [_p(w("limitations"), s["h2"])]
        for code in self.c["limitations"]:
            text = w(f"l_{code}", rows=PDF_ROWS) if code == "section_cap" else w(f"l_{code}")
            lines.append(Paragraph(esc(text), s["fine"], bulletText="•"))
        self.story.append(KeepTogether([*lines, Spacer(1, 6), _p(w("privacy"), s["small"])]))


def build_story(content: dict, report_id: str) -> tuple[list, Words]:
    """The flowables of a report, before they are laid out on pages."""
    writer = _Writer(content, report_id)
    writer.head()
    if writer.sales:  # a report of chosen calculations has no fixed findings
        writer.findings()
        writer.why()
    writer.ai()
    for section in content["sections"]:
        if not writer.told(section):
            writer.story += writer.section(section)
    writer.methods()
    writer.limitations()
    return writer.story, writer.words


def render(content: dict, report_id: str) -> bytes:
    story, words = build_story(content, report_id)
    buffer = BytesIO()
    overall = content["verification"]["overall"] or "unverified"
    footer = f"{words('report_id')}: {report_id[:8]}, {words.status(overall).lower()}"

    def make(*args, **kwargs):
        header = safe(content["title"])[:90]
        return _Numbered(*args, footer=footer, header=header, words=words, **kwargs)

    document = BaseDocTemplate(
        buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=18 * mm,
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

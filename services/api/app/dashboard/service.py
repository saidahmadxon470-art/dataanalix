"""Makes the desk of a file: its main figures, charts, and what stands out.

A handful of questions are asked of the engine, each answer is checked by the independent
verifier, and the rest is read from those answers by fixed rules (`derive`). No AI takes part, and
nothing is stored: the same question about the same file is answered from memory for a while.

Texts are not written here. What stands out is a code with its numbers, so that the page can say it
in the language of the reader.
"""

import datetime as dt
import json
import threading
import time
from collections import OrderedDict

from dataanalix_engine import analytics
from dataanalix_engine.months import month

from app.analysis import service as analysis
from app.dashboard import choice, derive
from app.dashboard import columns as picking
from app.dashboard import why as reasons
from app.dashboard.source import ProfitSource, with_profit
from app.db.database import Row
from app.errors import AnalysisRejected
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed
from app.reports import change, detect, reading
from app.schemas.dashboard import DashboardRequest
from app.verification import service as verifying

SECONDS = 8.0  # for one request; what is left is calculated when the page asks again
MOST_GOODS = 1000  # what one question may list
MONTH = 30.4  # days
SHOWN = 10  # bars of a chart
TRUSTED = ("verified", "partially_verified")
DIMENSIONS = ("category", "location", "payment", "seller", "customer")


class Memory:
    """The newest answers of the engine, as text, which takes far less room than objects. The key
    names the file by its content and its owner's dataset, so nobody is ever shown the numbers of
    another file."""

    def __init__(self, room: int = 30_000_000):
        self._kept: OrderedDict[str, str] = OrderedDict()
        self._left, self._lock = room, threading.Lock()

    def get(self, key: str) -> dict | None:
        with self._lock:
            if key in self._kept:
                self._kept.move_to_end(key)
            text = self._kept.get(key)
        return None if text is None else json.loads(text)

    def put(self, key: str, found: dict) -> None:
        text = json.dumps(found, separators=(",", ":"))
        with self._lock:
            self._left += len(self._kept.pop(key, "")) - len(text)
            self._kept[key] = text
            while self._left < 0 and self._kept:
                self._left += len(self._kept.popitem(last=False)[1])


class _Asker:
    """Puts questions to one sheet, within the time of one request."""

    def __init__(self, path, sheet: int, source, key: str, memory: Memory, limits, seconds: float):
        self.path, self.sheet, self.source = path, sheet, source
        self.memory, self.limits, self._key = memory, limits, key
        self._end = time.monotonic() + seconds
        self.complete = True
        self.counts = {"verified": 0, "unverified": 0, "failed": 0}

    def __call__(self, operation: str, parameters: dict, filters: list[dict]) -> dict | None:
        """The engine's data, or None when there is none to show."""
        asked = json.dumps([self._key, operation, parameters, filters], sort_keys=True)
        found = self.memory.get(asked)
        if found is None:
            left = self._end - time.monotonic()
            if left <= 0:
                self.complete = False
                return None
            found = self._ask(operation, parameters, filters, left)
            if found is None:
                self.complete = False
                return None
            self.memory.put(asked, found)
        self.counts[found["check"]] += 1
        return None if found["check"] == "failed" else found["data"]

    def _ask(self, operation, parameters, filters, left: float) -> dict | None:
        try:
            outcome = analysis.execute(
                self.path, self.sheet, operation, parameters, filters, self.limits,
                source=self.source, wait=left,
            )  # fmt: skip
        except AnalysisRejected:  # others are calculating: the page asks again
            return None
        if outcome["status"] != "succeeded" or not outcome["rows_used"]:
            return {"data": None, "check": "unverified"}
        status = verifying.check_result(
            self.source, operation, parameters, filters, outcome,
            seconds=self.limits.seconds, wait=max(self._end - time.monotonic(), 0.1),
        )  # fmt: skip
        check = (
            "verified" if status in TRUSTED else "failed" if status == "failed" else "unverified"
        )
        return {"data": outcome["data"], "check": check}


def make(
    cache: PreviewCache, build, dataset: Row, body: DashboardRequest, limits: analytics.Limits,
    memory: Memory, seconds: float = SECONDS,
) -> dict:  # fmt: skip
    path, failure = indexed(cache, build, dataset)
    if failure:
        return {"status": "failed", "error_code": failure}
    if path is None:
        return {"status": "preparing"}
    sheets = index.read_meta(path)
    if body.remember is False:
        dataset = dataset | {"desk_choice": None}
    number, clear = (body.sheet, True) if body.sheet is not None else choice.sheet(dataset, sheets)
    if number >= len(sheets) or not sheets[number]["columns"] or not sheets[number]["rows"]:
        return {"status": "failed", "error_code": "dashboard_empty"}
    info = sheets[number]
    given = (
        body.columns.model_dump(exclude_unset=True)
        if body.columns
        else choice.columns(dataset, number, info)
    )
    roles, unsure = picking.find(info, given)
    if picking.bad(info["columns"], roles):
        return {"status": "failed", "error_code": "dashboard_bad_columns"}
    if any(not 0 <= f.column < len(info["columns"]) for f in body.filters):
        return {"status": "failed", "error_code": "dashboard_bad_columns"}

    source, profit = with_profit(path, number, info, roles)
    key = json.dumps([str(dataset["id"]), dataset["content_sha256"], number,
                      source.columns[profit].name if profit is not None else "",
                      roles if isinstance(source, ProfitSource) else None])  # fmt: skip
    ask = _Asker(path, number, source, key, memory, limits, seconds)
    desk = _Desk(ask, info, roles, profit, body, dataset.get("created_at"))
    desk.notes = dataset.get("day_notes") or []
    made = desk.make()
    used = {at for at in roles.values() if at is not None}
    return {
        "status": "ready",
        "complete": ask.complete,
        "sheet": number,
        "sheets": [
            {"index": i, "name": str(sheets[i]["name"])[:80]} for i in detect.shown(sheets, number)
        ],
        "columns": [
            {"index": i, "name": str(c["name"])[:80], "type": c["type"]}
            for i, c in enumerate(info["columns"])
        ],
        "roles": roles,
        "unsure": unsure,
        "chosen": [role for role in picking.ROLES if role in given],
        "notes": reading.notes(sheets, number, used, chosen=_reported(roles), guessed=[],
                               sheet_sure=clear),
        "rows": info["rows"],
        "checks": ask.counts,
        "day_notes": desk.notes,
    } | made  # fmt: skip


def _reported(roles: dict) -> dict:
    return {role: roles[role] for role in detect.ROLES}


class _Desk:
    def __init__(
        self, ask: _Asker, info: dict, roles: dict, profit, body: DashboardRequest,
        sent: dt.datetime | None = None,
    ):  # fmt: skip
        self.ask, self.info, self.roles, self.body = ask, info, roles, body
        self.sent = sent.date() if sent else None
        self.columns = info["columns"]
        self.clicked = [
            {"column": f.column, "op": "is_missing"}
            if f.value is None
            else {"column": f.column, "op": "eq", "value": f.value}
            for f in body.filters
        ]
        amount, quantity = roles["amount"], roles["quantity"]
        # Where the days stood side by side, a row is a good's day and not a sale: none are counted.
        self.unfolded = "each" in info
        self.money = amount is not None
        # A list of goods without prices still tells how many of each were sold.
        self.pieces = (
            not self.money and quantity is not None
            and (self.unfolded or roles["product"] is not None)
        )  # fmt: skip
        self.selling = self.money or self.pieces
        summed = amount if self.money else quantity
        self.total = {"fn": "sum", "column": summed} if self.selling else {"fn": "count"}
        self.monthly = False  # one date for each month
        wanted = [
            ("value", self.total),
            ("rows", {"fn": "count"}),
            ("quantity", quantity is not None and self.money
             and {"fn": "sum", "column": quantity}),
            ("profit", profit is not None and {"fn": "sum", "column": profit}),
            # Rows that have a sum: an average is not divided by those without one.
            ("priced", self.money and {"fn": "count", "column": amount}),
            ("costed", profit is not None and self.money and {"fn": "count", "column": profit}),
            ("receipts", roles["receipt"] is not None
             and {"fn": "unique", "column": roles["receipt"]}),
        ]  # fmt: skip
        self.names = [name for name, measure in wanted if measure]
        self.measures = [measure for _, measure in wanted if measure]
        self.told: list[dict] = []
        self.notes: list[dict] = []  # what the owner wrote about certain days

    # --- questions -------------------------------------------------------------------------

    def _in(self, window: tuple[dt.date, dt.date] | None) -> list[dict]:
        if window is None:
            return self.clicked
        first, last = (day.isoformat() for day in window)
        return [
            *self.clicked,
            {"column": self.roles["date"], "op": "between", "value": [first, last]},
        ]

    def by(self, column: int | None, window, limit: int = MOST_GOODS) -> dict | None:
        """Totals of all the measures, for each value of a column if one is given."""
        data = self.ask(
            "aggregate",
            {
                "group_by": [] if column is None else [column],
                "measures": self.measures,
                "sort_by": 0,
                "order": "desc",
                "limit": limit,
            },
            self._in(window),
        )
        if data is None:
            return None
        return {
            "totals": dict(zip(self.names, data["totals"], strict=True)),
            "count": data["group_count"],
            "rows": [
                {"label": _label(g["key"][0]), "share": g["shares"][0]}
                | dict(zip(self.names, g["values"], strict=True))
                for g in data["groups"]
            ],
        }

    # --- the desk --------------------------------------------------------------------------

    def make(self) -> dict:
        daily, span = self._daily()
        window, before = self._window(span)
        product = self.roles["product"]
        whole = self.by(product, window)
        # Beside the time that was picked, as much time before it; without one, the file's last
        # weeks beside those before them.
        late = early = moved = asleep = None
        times = (window, before) if window else self._lately(*span) if span else None
        if times and times[1]:
            late = whole if window else self.by(product, times[0])
            early = self.by(product, times[1])
            # A few days are too few to say that something is selling less or has stopped.
            if (times[0][1] - times[0][0]).days + 1 >= 7:
                moved = self._movers(late, early, times)
                # What sold since then, in a month not over yet too, did not stop selling.
                since = (times[0][0], window[1] if window else span[1])
                lately = late if since == times[0] else self.by(product, since)
                asleep = self._asleep(lately, early if window else whole, since)
        seen = derive.between(daily, *(window or span)) if daily and span else {}
        panels = [
            self._trend(seen),
            self._goods(whole),
            *(self._dimension(role, window) for role in DIMENSIONS),
            self._weekdays(seen),
            moved,
            asleep,
        ]
        if not self.selling or not any(self.roles[role] is not None for role in DIMENSIONS):
            panels += self._others(window)
        cards = self._cards(whole, early if before else None, seen)
        if span and window and not before and window[1] == span[1]:
            # Less time before it than was picked: the last weeks can still be explained, and the
            # answer says which days it is about.
            times = self._lately(*span)
            if self.body.why and times and times[1]:
                late, early = (self.by(product, time) for time in times)
        comparable = bool(times and times[1])
        self._insights(whole, moved, asleep, seen, daily, window)
        return {
            "measure": "money" if self.money else "pieces" if self.pieces else "count",
            "monthly": self.monthly,
            "span": _dates(span),
            "window": _dates(window or span),
            "before": _dates(before),
            "stretch": (span[1] - span[0]).days + 1 if span else None,
            "cards": cards,
            "panels": [panel for panel in panels if panel],
            "insights": self.told,
            "comparable": comparable,
            "why": self._why(late, early, times, daily) if self.body.why and comparable else None,
        }

    def _why(self, late, early, times, daily: derive.Daily) -> dict | None:
        if late is None or early is None:
            return None
        now, past = late["totals"], early["totals"]
        delta = (now["value"] or 0) - (past["value"] or 0)
        count = "receipts" if now.get("receipts") and past.get("receipts") else "rows"
        # Where a row is not a sale of its own, how many there are says nothing.
        parts = [] if self.unfolded or not self.money else reasons.split(now, past, count)
        goods, kinds = [], []
        if self.roles["product"] is not None:
            goods = reasons.changed(late["rows"], early["rows"], delta, reasons.MOST_GOODS)
            # Only when all the goods are known does what they brought add up to the change.
            if self.money and all(one["count"] <= len(one["rows"]) for one in (late, early)):
                kinds = reasons.by_goods(late["rows"], early["rows"])
        places = []
        for role in DIMENSIONS:
            if self.roles[role] is None:
                continue
            a, b = (self.by(self.roles[role], time) for time in times)
            if a and b and max(a["count"], b["count"]) > 1:
                rows = reasons.changed(a["rows"], b["rows"], delta, reasons.MOST_VALUES)
                if rows:
                    places.append({"role": role, "name": self._name(self.roles[role]),
                                   "rows": rows})  # fmt: skip
        # First where one branch or seller alone explains the most.
        places.sort(key=lambda place: -abs(place["rows"][0]["effect"]))
        shut = [0, 0] if self.monthly else reasons.closed(daily, *times)
        return {
            "late": _dates(times[0]),
            "early": _dates(times[1]),
            "value": now["value"] or 0,
            "before": past["value"] or 0,
            "parts": parts,
            "kinds": kinds,
            "goods": goods,
            "places": places[: reasons.MOST_PLACES],
            "events": reasons.beside(self.notes, *times, daily, self.monthly),
            "closed": shut[0],
            "closed_before": shut[1],
        }

    def _daily(self) -> tuple[derive.Daily, tuple[dt.date, dt.date] | None]:
        date = self.roles["date"]
        if date is None:
            return {}, None
        span = self.ask("summary", {"columns": [date]}, [])
        if span is None or not span["columns"][0].get("min"):
            return {}, None
        first, last = (
            dt.date.fromisoformat(str(span["columns"][0][key])[:10]) for key in ("min", "max")
        )
        asked = {"column": date, "period": "day", "measure": self.total}
        data = self.ask("trend", asked, self.clicked)
        daily = derive.days(data["series"]) if data else {}
        # One good may have been sold on a single day: what the dates are, the whole file tells.
        whole = self.ask("trend", asked, []) if self.clicked else data
        self.monthly = bool(whole) and derive.by_months(derive.days(whole["series"]))
        if self.monthly:
            first, last = month(first)[0], month(last)[1]
        if daily:  # the days before the first sale of what was picked count as days without sales
            for day in (first, last):
                daily.setdefault(day, (0.0, 0))
            at = first
            while at < last and len(daily) < 4000:
                daily.setdefault(at, (0.0, 0))
                at += derive.DAY
        return daily, (first, last)

    def _window(self, span):
        """The days to show, and as many before them if the file has them."""
        if span is None:
            return None, None
        first, last = span
        if self.body.first or self.body.last:
            window = (max(self.body.first or first, first), min(self.body.last or last, last))
            if self.monthly:  # of a month such a file knows only all of it
                window = month(window[0])[0], month(window[1])[1]
        elif self.body.days and self.monthly:
            months = max(round(self.body.days / MONTH), 1)
            window = (max(month(last, months - 1)[0], first), last)
        elif self.body.days:
            window = (max(last - (self.body.days - 1) * derive.DAY, first), last)
        else:
            return None, None
        if window[0] > window[1] or window == span:
            return None, None
        length = (window[1] - window[0]).days + 1
        before = (window[0] - length * derive.DAY, window[0] - derive.DAY)
        if self.monthly:
            before = (month(window[0], round(length / MONTH))[0], before[1])
        slack = 0
        asked = self.body.first, self.body.last
        if not self.monthly and asked[0] and asked == month(asked[0]):
            # A month is set beside the month before it, as in a report. A day off at its
            # start is not a lack of it.
            before = month(asked[0], 1)
            slack = ((before[1] - before[0]).days + 1) // 15
        fits = (first - before[0]).days <= slack and self._is_over(window[1])
        return window, before if fits else None

    def _lately(self, first: dt.date, last: dt.date):
        """The file's last weeks, or its last whole month, and as much time before."""
        if self.monthly:
            back = 0 if self._is_over(last) else 1
            parts = month(last, back), month(last, back + 1)
            return parts if parts[1][0] >= first else None
        if n := derive.stretch(first, last):
            middle = last - (n - 1) * derive.DAY
            return (middle, last), (middle - n * derive.DAY, middle - derive.DAY)
        return None

    def _is_over(self, last: dt.date) -> bool:
        """Half a month beside a whole one would only frighten. Whether the last one of a file by
        months had ended, the day tells on which the file was sent."""
        return not self.monthly or self.sent is None or last < self.sent

    # --- figures and charts ------------------------------------------------------------------

    def _cards(self, whole, before, seen: derive.Daily) -> list[dict]:
        if whole is None:
            return []
        now, past = whole["totals"], before["totals"] if before else {}
        cards = []

        def card(card_id: str, value, earlier=None, **more) -> None:
            if value is None:
                return
            percent = (value - earlier) / earlier * 100 if earlier and earlier > 0 else None
            found = {"id": card_id, "value": value, "before": earlier, "percent": percent}
            cards.append(found | more)

        def ratio(found: dict, below: str):
            if not found.get(below) or not self.money:
                return None
            count = found[below]
            # Where each row is a sale of its own, one without a sum is not part of the average.
            if count == found.get("rows") and found.get("priced"):
                count = found["priced"]
            return found["value"] / count

        if self.selling:
            card("sales" if self.money else "quantity", now["value"], past.get("value"))
        if now.get("profit") is not None:
            unknown, whole_past = _without_cost(now), not _without_cost(past)
            margin = now["profit"] / now["value"] * 100 if self.money and now["value"] else None
            card(
                "profit",
                now["profit"],
                past.get("profit") if whole_past and not unknown else None,
                share=None if unknown else margin,
                missing=unknown,
            )
        count = "receipts" if now.get("receipts") else "rows"
        if count == "receipts" or not (self.unfolded and self.selling):
            card(count, now[count], past.get(count))
            card("average", ratio(now, count), ratio(past, count) if past else None)
        if now.get("quantity") is not None:
            card("quantity", now["quantity"], past.get("quantity"))
        sold = [value for value, rows in seen.values() if rows]
        if self.selling and len(sold) > 1 and not self.monthly:
            card("day", sum(sold) / len(sold))
        if not self.selling and not self.unfolded:
            for at in picking.figures(self.columns, self.roles)[:2]:
                data = self.ask("summary", {"columns": [at]}, self._in(None))
                if data and data["columns"][0].get("mean") is not None:
                    card("mean", data["columns"][0]["mean"], name=self._name(at))
        return cards

    def _trend(self, seen: derive.Daily) -> dict | None:
        steps, usual = self._periods(seen)
        if len(seen) < 2 or not steps:
            return None
        return {
            "id": "trend", "kind": "line", "name": self._name(self.roles["date"]),
            "column": self.roles["date"], "period": usual,
            "series": {step: self._series(seen, step) for step in steps},
        }  # fmt: skip

    def _periods(self, seen: derive.Daily) -> tuple[list[str], str]:
        return (["month"], "month") if self.monthly else derive.periods(seen)

    def _series(self, seen: derive.Daily, step: str) -> list[dict]:
        points = derive.series(seen, step)
        if points and not self._is_over(max(seen)):
            points[-1]["partial"] = True
        return [point | {"rows": None} for point in points] if self.unfolded else points

    def _goods(self, whole) -> dict | None:
        product = self.roles["product"]
        if product is None or whole is None or whole["count"] < 2:
            return None
        return self._bars("product", product, whole)

    def _bars(self, role: str, column: int, found: dict) -> dict:
        rows = found["rows"][:SHOWN]
        if self.unfolded:
            rows = [row | {"rows": None} for row in rows]
        return {
            "id": role, "kind": "bars", "name": self._name(column), "column": column,
            "count": found["count"], "rows": rows,
        }  # fmt: skip

    def _dimension(self, role: str, window) -> dict | None:
        column = self.roles[role]
        if column is None:
            return None
        found = self.by(column, window, SHOWN)
        if found is None or found["count"] < 2:
            return None
        return self._bars(role, column, found)

    def _others(self, window) -> list[dict | None]:
        """For a file that is not about sales: its kinds of rows, the clearest few."""
        free = picking.others(self.info, self.roles)[:12]
        data = self.ask("summary", {"columns": free}, []) if free else None
        if data is None:
            return []
        few = []
        for told in data["columns"]:
            values, filled = told.get("unique") or 0, told["count"]
            if 2 <= values <= 60 and values <= filled / 2:
                few.append((values > 12, told["column"]))
        found = []
        for _, at in sorted(few)[: picking.MOST_OTHERS]:
            totals = self.by(at, window, SHOWN)
            if totals and totals["count"] > 1:
                found.append(self._bars(f"other{at}", at, totals))
        return found

    def _weekdays(self, seen: derive.Daily) -> dict | None:
        rows = [] if self.monthly else derive.weekdays(seen)
        return {"id": "weekdays", "kind": "weekdays", "rows": rows} if rows else None

    def _movers(self, late, early, times) -> dict | None:
        if self.roles["product"] is None or late is None or early is None:
            return None
        found = derive.movers(_values(late), _values(early))
        if not found["up"] and not found["down"]:
            return None
        late, early = (_dates(time) for time in times)
        return {"id": "movers", "kind": "movers", "late": late, "early": early, **found}

    def _asleep(self, lately, earlier, since) -> dict | None:
        """Goods that stopped selling. Only when the whole list is known, not its first part."""
        if self.roles["product"] is None or lately is None or earlier is None:
            return None
        if lately["count"] > len(lately["rows"]) or earlier["count"] > len(earlier["rows"]):
            return None
        rows = derive.asleep(_values(lately), _values(earlier))
        if not rows:
            return None
        return {"id": "asleep", "kind": "asleep", "late": _dates(since), "count": len(rows),
                "rows": rows[:SHOWN]}  # fmt: skip

    # --- what stands out ----------------------------------------------------------------------

    def _tell(self, code: str, tone: str = "info", **facts) -> None:
        self.told.append({"code": code, "tone": tone, "facts": facts})

    def _insights(self, whole, moved, asleep, seen, daily, window) -> None:
        if whole is None or not whole["totals"]["value"]:
            return
        self._tell_change(seen)
        self._tell_profit(whole)
        if self.roles["product"] is not None and self.selling:
            self._tell_goods(whole, moved, asleep)
        if self.monthly:
            return
        self._tell_days(seen)
        if window is None and not self.clicked and self.selling:
            if coming := derive.forecast(daily):
                self._tell("forecast" if self.money else "forecast_pieces", **coming)

    def _tell_change(self, seen: derive.Daily) -> None:
        steps, _ = self._periods(seen)
        for period in ("week", "month", "day"):
            if period not in steps:
                continue
            points = [p for p in self._series(seen, period) if not p["partial"]]
            if lately := change.lately(points, period):
                code = "same" if not lately.clear else "up" if lately.percent > 0 else "down"
                tone = {"up": "good", "down": "bad"}.get(code, "info")
                self._tell(code, tone, periods=lately.count, period=period,
                           percent=abs(lately.percent))  # fmt: skip
                return

    def _tell_profit(self, whole) -> None:
        totals = whole["totals"]
        if totals.get("profit") is None or not self.money:
            return
        if not _without_cost(totals):
            self._tell("margin", "good" if totals["profit"] > 0 else "bad", value=totals["profit"],
                       percent=totals["profit"] / totals["value"] * 100)  # fmt: skip
        if self.roles["product"] is None:
            return
        losing = [r for r in whole["rows"] if (r["profit"] or 0) < 0 and r["label"] is not None]
        if losing:
            losing.sort(key=lambda r: r["profit"])
            self._tell("loss", "bad", count=len(losing), label=losing[0]["label"],
                       value=sum(r["profit"] for r in losing))  # fmt: skip

    def _tell_goods(self, whole, moved, asleep) -> None:
        best = next((r for r in whole["rows"] if r["label"] is not None), None)
        if best and whole["count"] > 1 and best["share"] is not None:
            code = "best" if self.money else "best_pieces"
            self._tell(code, label=best["label"], value=best["value"], percent=best["share"])
        if whole["count"] <= len(whole["rows"]):
            split = derive.abc([r["value"] or 0 for r in whole["rows"]])
            if split and split["a"] <= split["goods"] / 2:
                self._tell("pareto", count=split["a"], goods=split["goods"])
        if asleep:
            first = [r["label"] for r in asleep["rows"][:3] if r["label"] is not None]
            self._tell("asleep", "bad", count=asleep["count"], labels=first,
                       value=sum(r["value"] for r in asleep["rows"]))  # fmt: skip
        for way, tone in (("up", "good"), ("down", "bad")):
            if moved and moved[way] and moved[way][0]["label"] is not None:
                self._tell(f"mover_{way}", tone, label=moved[way][0]["label"],
                           percent=abs(moved[way][0]["percent"]))  # fmt: skip

    def _tell_days(self, seen: derive.Daily) -> None:
        week = [d for d in derive.weekdays(seen) if d["days"] >= 3]
        if len(week) >= 5:
            strong, weak = max(week, key=_value), min(week, key=_value)
            if weak["value"] > 0 and strong["value"] >= 1.2 * weak["value"]:
                self._tell("weekday", strong=strong["weekday"], weak=weak["weekday"],
                           value=strong["value"], low=weak["value"])  # fmt: skip
        for found in derive.unusual(seen, 1):
            high = found["value"] > found["usual"]
            self._tell("unusual_high" if high else "unusual_low", "info", day=found["day"],
                       value=found["value"], usual=found["usual"])  # fmt: skip

    def _name(self, at: int) -> str:
        return str(self.columns[at]["name"])[:80]


def _value(row: dict) -> float:
    return row["value"]


def _without_cost(totals: dict) -> int:
    """Sales whose money is known and whose cost is not: they are in no profit."""
    return (totals.get("priced") or 0) - (totals.get("costed") or 0)


def _values(found: dict) -> dict[str, float]:
    return {r["label"]: float(r["value"] or 0) for r in found["rows"] if r["label"] is not None}


def _label(value) -> str | None:
    """As it is in the file, because a click on it asks for the rows with exactly this value."""
    return None if value is None else str(value)[:500]


def _dates(pair) -> dict | None:
    return {"first": pair[0].isoformat(), "last": pair[1].isoformat()} if pair else None

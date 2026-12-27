"""What stands out in a report, in sentences written by fixed rules from numbers that were verified
(or partly verified), the most telling first.

Nothing here uses AI. A section that was not independently verified, failed, or could not be
calculated contributes nothing, so a headline never rests on an unchecked number.
"""

import datetime as dt

from app.reports import change, fmt
from app.reports.text import Words

TRUSTED = ("verified", "partially_verified")
KEY = 6  # so many are told at once; the others stand apart from them
ORDER = (
    "total", "sum", "more", "less", "as_before", "trend_up", "trend_down", "trend_maybe_up",
    "trend_maybe_down", "trend_same", "best_period", "top_item", "average_day", "top3",
    "worst_period", "missing", "duplicates", "same_rows",
)  # fmt: skip
SAME = 1.0  # percent: a smaller difference from the time before is no difference


def _ok(section: dict | None) -> bool:
    return bool(section) and section["state"] == "ok" and (
        section["verification"]["status"] in TRUSTED
    )  # fmt: skip


def build(sections: list[dict]) -> list[dict]:
    by_id = {s["id"]: s for s in sections}
    found: list[dict] = []

    def add(code: str, section: dict, **params) -> None:
        found.append(
            {"code": code, "section": section["id"], "status": section["verification"]["status"],
             "params": params}
        )  # fmt: skip

    overview = by_id.get("overview")
    if _ok(overview):
        stat = overview["view"]["columns"][0]
        if stat.get("sum") is not None and overview["view"].get("each"):
            add("sum", overview, total=stat["sum"])  # how many sales it was, nobody knows
        elif stat.get("sum") is not None and stat.get("count"):
            add("total", overview, total=stat["sum"], rows=stat["count"], mean=stat.get("mean"))
        if stat.get("missing"):
            add("missing", overview, count=stat["missing"])

    before = by_id.get("before")
    if _ok(before) and _ok(overview) and before["view"]["percent"] is not None:
        percent = before["view"]["percent"]
        add("as_before" if abs(percent) < SAME else "more" if percent > 0 else "less", before,
            percent=round(abs(percent), 1), value=before["view"]["value"],
            first=before["view"]["first"], last=before["view"]["last"])  # fmt: skip

    daily = by_id.get("daily")
    if _ok(daily):
        add("average_day", daily, value=daily["view"]["average"], count=daily["view"]["days"])

    trend = by_id.get("trend")
    if _ok(trend):
        period, full = trend["view"]["period"], change.whole(trend["view"])
        sold = [p for p in trend["view"]["points"] if p["rows"] and p["value"] is not None]
        best = max(sold, key=lambda p: p["value"], default=None)
        # A week that the file covers only in part is always a weak one.
        worst = min((p for p in full if p in sold), key=lambda p: p["value"], default=None)
        if len(sold) > 1:
            add("best_period", trend, period=period, label=best["label"], value=best["value"])
        if len(full) > 2 and worst and worst["value"] < best["value"]:
            add("worst_period", trend, period=period, label=worst["label"],
                value=worst["value"])  # fmt: skip
        if lately := change.lately(full, period):
            sure = "" if lately.clear else "maybe_"
            told = f"trend_{sure}{'up' if lately.percent > 0 else 'down'}"
            add(told if abs(lately.percent) >= change.WORTH else "trend_same", trend, period=period,
                periods=lately.count, percent=round(abs(lately.percent), 1))  # fmt: skip

    for sid in ("products", "categories"):
        ranking = by_id.get(sid)
        if _ok(ranking):
            top = ranking["view"]["top"]
            if top and top[0]["label"] is not None:
                add("top_item", ranking, label=top[0]["label"], value=top[0]["value"],
                    share=top[0]["share"])  # fmt: skip
            if (
                len(top) >= 3
                and ranking["view"]["categories"] > 3
                and all(t["share"] is not None for t in top[:3])
            ):
                add("top3", ranking, share=round(sum(t["share"] for t in top[:3]), 1))

    locations = by_id.get("locations")
    if _ok(locations):
        rows = [r for r in locations["view"]["rows"] if r["key"][0] is not None]
        if (
            len(rows) > 1  # one store is always the first
            and rows[0]["values"][0] is not None
            and rows[0]["shares"][0] is not None
        ):
            add("top_item", locations, label=rows[0]["key"][0], value=rows[0]["values"][0],
                share=rows[0]["shares"][0])  # fmt: skip

    quality = by_id.get("quality")
    if _ok(quality) and quality["view"]["duplicate_rows"]:
        # Without a receipt number or the like, equal rows may well be separate sales.
        add("duplicates" if quality["view"].get("has_key") else "same_rows", quality,
            count=quality["view"]["duplicate_rows"],
            percent=quality["view"]["duplicate_percent"])  # fmt: skip
    return sorted(found, key=lambda finding: ORDER.index(finding["code"]))


def text(finding: dict, words: Words) -> str:
    p, code, language = dict(finding["params"]), finding["code"], words.language
    if code in ("top_item", "top3"):
        section = finding["section"]
        known = section if words.maybe(f"f_{code}_{section}") else "products"
        code = f"{code}_{known}"
    if "rows" in p:
        p["rows"] = words.many(int(p["rows"]), "row", fmt.number(p["rows"], language))
    if "periods" in p:
        p["periods"] = words.many(int(p["periods"]), p["period"])
    if "label" in p and "period" in p:
        p["label"] = fmt.period(p["label"], p["period"], language)
        code = f"{code}_{p['period']}"
    if "first" in p:
        first, last = (dt.date.fromisoformat(p[key]) for key in ("first", "last"))
        p["before"] = fmt.span(first, last, language)
    for key in ("total", "mean", "value"):
        if key in p:
            p[key] = fmt.amount(p[key], language)
    if "count" in p:
        p["count"] = fmt.number(p["count"], language)
    for key in ("share", "percent"):
        if key in p:
            p[key] = fmt.percent(p[key], language)
    return words(f"f_{code}", **p)


def figures(sections: list[dict], words: Words) -> list[dict]:
    """The few numbers to see first: a label, the number, and what makes it mean something."""
    by_id = {s["id"]: s for s in sections}
    language, shown = words.language, []

    def add(label: str, value, note: str | None = None) -> None:
        written = fmt.amount(value, language)
        shown.append({"label": label, "number": value, "value": written, "note": note})

    overview, before, daily = (by_id.get(sid) for sid in ("overview", "before", "daily"))
    stat = overview["view"]["columns"][0] if _ok(overview) else {}
    if stat.get("sum") is not None:
        percent = before["view"]["percent"] if _ok(before) else None
        compared = fmt.percent(percent, language, signed=True)
        add(words("sales"), stat["sum"],
            None if percent is None else words("than_before", percent=compared))  # fmt: skip
    if _ok(daily):
        count = fmt.number(daily["view"]["days"], language)
        add(words("average_day"), daily["view"]["average"], f"{words('days_with_sales')}: {count}")
    quantity = by_id.get("quantity")
    if _ok(quantity) and quantity["view"]["columns"][0].get("sum") is not None:
        add(words("s_quantity"), quantity["view"]["columns"][0]["sum"])
    if stat.get("count") and not overview["view"].get("each"):
        mean = stat.get("mean")
        add(words("records"), stat["count"],
            None if mean is None else words("each", value=fmt.amount(mean, language)))  # fmt: skip
    return shown

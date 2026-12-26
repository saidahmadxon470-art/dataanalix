"""Key findings, written by fixed rules from numbers that were verified (or partly verified).

Nothing here uses AI. A section that was not independently verified, failed, or could not be
calculated contributes nothing, so a headline never rests on an unchecked number.
"""

from app.reports import change, fmt
from app.reports.text import Words

TRUSTED = ("verified", "partially_verified")


def _ok(section: dict) -> bool:
    return section["state"] == "ok" and section["verification"]["status"] in TRUSTED


def build(sections: list[dict]) -> list[dict]:
    by_id = {s["id"]: s for s in sections}
    found: list[dict] = []

    def add(code: str, section: dict, **params) -> None:
        found.append(
            {"code": code, "section": section["id"], "status": section["verification"]["status"],
             "params": params}
        )  # fmt: skip

    overview = by_id.get("overview")
    if overview and _ok(overview):
        stat = overview["view"]["columns"][0]
        if stat.get("sum") is not None and stat.get("count"):
            add("total", overview, total=stat["sum"], rows=stat["count"], mean=stat.get("mean"))
        if stat.get("missing"):
            add("missing", overview, count=stat["missing"])

    daily = by_id.get("daily")
    if daily and _ok(daily):
        add("average_day", daily, value=daily["view"]["average"], count=daily["view"]["days"])

    trend = by_id.get("trend")
    if trend and _ok(trend):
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
            direction = "trend_up" if lately.percent > 0 else "trend_down"
            add(direction if lately.clear else "trend_same", trend, period=period,
                periods=lately.count, percent=round(abs(lately.percent), 1))  # fmt: skip

    for sid in ("products", "categories"):
        ranking = by_id.get(sid)
        if ranking and _ok(ranking):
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
    if locations and _ok(locations):
        rows = [r for r in locations["view"]["rows"] if r["key"][0] is not None]
        if rows and rows[0]["values"][0] is not None and rows[0]["shares"][0] is not None:
            add("top_item", locations, label=rows[0]["key"][0], value=rows[0]["values"][0],
                share=rows[0]["shares"][0])  # fmt: skip

    quality = by_id.get("quality")
    if quality and _ok(quality) and quality["view"]["duplicate_rows"]:
        # Without a receipt number or the like, equal rows may well be separate sales.
        add("duplicates" if quality["view"].get("has_key") else "same_rows", quality,
            count=quality["view"]["duplicate_rows"],
            percent=quality["view"]["duplicate_percent"])  # fmt: skip
    return found


def text(finding: dict, words: Words) -> str:
    p = dict(finding["params"])
    language = words.language
    if "periods" in p:
        p["count"], p["periods"] = p["periods"], words.period(p["period"], many=True)
    for key in ("total", "mean", "value", "count", "rows"):
        if key in p:
            p[key] = fmt.number(p[key], language)
    for key in ("share", "percent"):
        if key in p:
            p[key] = fmt.number(p[key], language, 1)
    if "period" in p:
        p["period"] = words.period(p["period"])
    return words(f"f_{finding['code']}", **p)

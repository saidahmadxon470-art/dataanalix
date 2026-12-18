"""Key findings, written by fixed rules from numbers that were verified (or partly verified).

Nothing here uses AI. A section that was not independently verified, failed, or could not be
calculated contributes nothing, so a headline never rests on an unchecked number.
"""

from app.reports import fmt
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

    trend = by_id.get("trend")
    if trend and _ok(trend):
        points = [p for p in trend["view"]["points"] if p["rows"] and p["value"] is not None]
        period = trend["view"]["period"]
        if points:
            best = max(points, key=lambda p: p["value"])
            worst = min(points, key=lambda p: p["value"])
            if best is not worst:
                add("best_period", trend, period=period, label=best["label"], value=best["value"])
                add("worst_period", trend, period=period, label=worst["label"],
                    value=worst["value"])  # fmt: skip
        inner = trend["view"]["points"][1:-1]  # the first and last period may be partial
        if len(inner) >= 2 and inner[0]["value"] and inner[-1]["value"] is not None:
            change = (inner[-1]["value"] - inner[0]["value"]) / abs(inner[0]["value"]) * 100
            if abs(change) >= 0.1:
                add("trend_up" if change > 0 else "trend_down", trend, period=period,
                    percent=round(abs(change), 1))  # fmt: skip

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
        add("duplicates", quality, count=quality["view"]["duplicate_rows"],
            percent=quality["view"]["duplicate_percent"])  # fmt: skip
    return found


def text(finding: dict, words: Words) -> str:
    p = dict(finding["params"])
    language = words.language
    for key in ("total", "mean", "value", "count", "rows"):
        if key in p:
            p[key] = fmt.number(p[key], language)
    for key in ("share", "percent"):
        if key in p:
            p[key] = fmt.number(p[key], language, 1)
    if "period" in p:
        p["period"] = words.period(p["period"])
    return words(f"f_{finding['code']}", **p)

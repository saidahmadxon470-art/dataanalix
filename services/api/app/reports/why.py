"""Why the sales changed, in a report: the desk's own explanation, worded for paper.

The numbers are those the desk shows for the same days, asked and checked the same way. They are
put into a report only when the independent verifier agreed with every answer behind them. The
page, the PDF and the Excel file all word them here, so that they cannot say different things.
"""

import datetime as dt

from app.dashboard import service as desk
from app.db.database import Row
from app.reports import fmt
from app.reports.text import Words
from app.schemas.dashboard import DashboardColumns, DashboardRequest

# A report names no people: of the desk's lists only these go into it.
PLACES = ("category", "location")


def build(
    cache, build_index, dataset: Row, sheet: int, chosen: dict, days: tuple, limits, budget
) -> tuple[dict | None, bool]:
    """The explanation to store, and whether one had to be left out. `days` are the first and the
    last day that were picked for the report, or two None."""
    body = DashboardRequest(
        sheet=sheet, columns=DashboardColumns(**chosen), first=days[0], last=days[1],
        why=True,
    )  # fmt: skip
    memory = desk.Memory()
    while True:
        if budget.over:
            return None, True
        made = desk.make(
            cache, build_index, dataset, body, limits, memory,
            seconds=min(desk.SECONDS, budget.left()),
        )  # fmt: skip
        if made["status"] != "ready":
            return None, True
        if made["complete"]:
            break
    found = made["why"]
    if not found:
        return None, False  # there is no time before to compare with
    if made["checks"]["failed"] or made["checks"]["unverified"]:
        return None, True
    found["places"] = [place for place in found["places"] if place["role"] in PLACES]
    return _plain(found) | {"monthly": made["monthly"]}, False


def _plain(value):
    """Without dates, which a stored report keeps as text, and without the tails that splitting a
    change leaves behind: 299.99999999999997."""
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dict):
        return {key: _plain(each) for key, each in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(each) for each in value]
    return value.isoformat() if isinstance(value, dt.date) else value


def told(why: dict | None, words: Words) -> dict | None:
    """The explanation in the words of one language."""
    if not why:
        return None
    language = words.language

    # Where the sums are in thousands, their hundredths only get in the way.
    large = max(abs(why["value"]), abs(why["before"])) >= 1000

    def number(value) -> str:
        return fmt.number(value, language, 0 if large or abs(value) >= 1000 else 2)

    def signed(value) -> str:
        return ("−" if value < 0 else "+") + number(abs(value))

    def time(span: dict) -> str:
        return fmt.span(*(dt.date.fromisoformat(span[k]) for k in ("first", "last")), language)

    def was(before, now) -> str:
        return words("why_was", before=number(before), now=number(now))

    def part(one: dict) -> dict:
        code, note = one["code"], None
        if code in ("receipts", "rows", "average"):
            note = was(one["before"], one["value"])
        label = words(f"why_{code}")
        if code in ("new", "gone"):
            label = f"{label}: {number(one['value'])}"
        return {"label": label, "note": note, "effect": one["effect"]}

    def line(row: dict) -> dict:
        note = was(row["before"], row["value"])
        if row["is_new"] or row["is_gone"]:
            note = words("why_is_new" if row["is_new"] else "why_is_gone")
        return {"label": row["label"] or words("why_empty"), "note": note, "effect": row["effect"]}

    lists = [
        (words("why_parts"), [part(one) for one in why["parts"]]),
        (words("why_kinds"), [part(one) for one in why["kinds"]]),
        (words("why_goods"), [line(row) for row in why["goods"]]),
        *(
            (words(f"why_by_{place['role']}"), [line(row) for row in place["rows"]])
            for place in why["places"]
        ),
    ]
    beside = []
    if why["closed"] != why["closed_before"]:
        text = words("why_closed", now=why["closed"], before=why["closed_before"])
        beside.append({"title": text, "time": None, "note": None})
    for event in why["events"]:
        note = None
        if event["inside"] is not None and event["outside"] is not None:
            inside, outside = number(event["inside"]), number(event["outside"])
            note = words("why_day_then", inside=inside, outside=outside)
        title = event["text"] if event["code"] == "note" else words(f"why_event_{event['code']}")
        when = time(event) + (f" {words('why_about')}" if event["about"] else "")
        beside.append({"title": title, "time": when, "note": note})

    value, before = why["value"], why["before"]
    way = "changed" if abs(value - before) < 0.01 * abs(before) else None
    way = way or ("fell" if value < before else "rose")
    return {
        "title": words(f"why_{way}"),
        "times": words("why_times", late=time(why["late"]), early=time(why["early"])),
        "change": signed(value - before),
        "was": was(before, value),
        "down": value < before,
        "lists": [
            {
                "title": title,
                "rows": [
                    row | {"effect": signed(row["effect"]), "down": row["effect"] < 0}
                    for row in rows
                ],
            }
            for title, rows in lists
            if rows
        ],  # fmt: skip
        "beside_title": words("why_beside"),
        "beside": beside,
        "honest": words("why_honest"),
    }

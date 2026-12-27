"""Why the sales of one time differ from those of the time before it, by arithmetic only.

The change is split into parts that add up to it exactly: how many sales there were and how large
one was; the prices, the quantities, the new goods and those no longer sold; and what each branch,
seller or kind of goods brought. Each is a fact of the file. Beside them stands what no file tells:
the calendar, and what the owner wrote about certain days, with what a day sold in them and in the
others. That is what went on then, never proof of a cause.
"""

import datetime as dt

from app.dashboard import calendar, derive

MOST_GOODS = 6
MOST_VALUES = 4
MOST_PLACES = 3
LEAST_DAYS = 3  # to speak of a usual day


def split(now: dict, before: dict, count: str) -> list[dict]:
    """The change as "more sales" and "larger sales": the two add up to it exactly."""
    n1, n0 = now.get(count) or 0, before.get(count) or 0
    if n1 <= 0 or n0 <= 0:
        return []
    a1, a0 = (now["value"] or 0) / n1, (before["value"] or 0) / n0
    return [
        {"code": count, "effect": (n1 - n0) * (a1 + a0) / 2, "value": n1, "before": n0},
        {"code": "average", "effect": (a1 - a0) * (n1 + n0) / 2, "value": a1, "before": a0},
    ]


def by_goods(now: list[dict], before: list[dict]) -> list[dict]:
    """The change as dearer goods, more pieces, new goods and goods that are gone. For goods whose
    pieces are not known, only that they brought more or less."""
    late, early = ({row["label"]: row for row in rows} for rows in (now, before))
    effect = dict.fromkeys(("price", "pieces", "new", "gone", "other"), 0.0)
    count = dict.fromkeys(("new", "gone"), 0)
    for label in late.keys() | early.keys():
        a, b = early.get(label), late.get(label)
        v0, v1 = ((row or {}).get("value") or 0 for row in (a, b))
        q0, q1 = ((row or {}).get("quantity") or 0 for row in (a, b))
        if a is None or b is None:
            code = "new" if a is None else "gone"
            effect[code] += v1 - v0
            count[code] += 1
        elif q0 > 0 and q1 > 0:
            effect["price"] += (v1 / q1 - v0 / q0) * (q0 + q1) / 2
            effect["pieces"] += (q1 - q0) * (v1 / q1 + v0 / q0) / 2
        else:
            effect["other"] += v1 - v0
    return [
        {"code": code, "effect": value} | ({"value": count[code]} if code in count else {})
        for code, value in effect.items()
        if abs(value) > 1e-9
    ]


def changed(now: list[dict], before: list[dict], delta: float, most: int) -> list[dict]:
    """What changed the most, those that pulled the way the whole went first."""
    late, early = ({r["label"]: r.get("value") or 0 for r in rows} for rows in (now, before))
    rows = [
        {"label": label, "value": late.get(label, 0), "before": early.get(label, 0)}
        | {"effect": late.get(label, 0) - early.get(label, 0)}
        | {"is_new": label not in early, "is_gone": label not in late}
        for label in late.keys() | early.keys()
    ]
    way = 1 if delta >= 0 else -1
    rows.sort(key=lambda row: (-way * row["effect"], row["label"] or ""))
    # Too small to be a reason for anything.
    least = 0.02 * max(abs(delta), 1e-9)
    along = [row for row in rows if way * row["effect"] > least][:most]
    against = [row for row in reversed(rows) if -way * row["effect"] > least][: most // 2]
    return along + against


def beside(
    notes: list[dict], late: tuple, early: tuple, daily: derive.Daily, monthly: bool
) -> list[dict]:
    """The calendar and the owner's own notes that fall into one of the two times."""
    found = []
    events = [event | {"text": None} for event in calendar.known(early[0], late[1])]
    events += [
        {"code": "note", "first": _day(n["first"]), "last": _day(n["last"]), "about": False}
        | {"text": n["text"]}
        for n in notes
    ]
    for event in events:
        days = [_overlap(event, time) for time in (late, early)]
        if not any(days):
            continue
        inside = [v for day, (v, _) in daily.items() if event["first"] <= day <= event["last"]
                  and early[0] <= day <= late[1]]  # fmt: skip
        outside = [v for day, (v, _) in daily.items() if early[0] <= day <= late[1]
                   and not event["first"] <= day <= event["last"]]  # fmt: skip
        enough = not monthly and min(len(inside), len(outside)) >= LEAST_DAYS
        found.append(
            event
            | {
                "days": days[0],
                "days_before": days[1],
                "inside": sum(inside) / len(inside) if enough else None,
                "outside": sum(outside) / len(outside) if enough else None,
            }
        )
    return found


def closed(daily: derive.Daily, late: tuple, early: tuple) -> list[int]:
    """Days without a single sale in each of the two times."""
    return [
        sum(1 for day, (_, rows) in daily.items() if time[0] <= day <= time[1] and not rows)
        for time in (late, early)
    ]


def _overlap(event: dict, time: tuple) -> int:
    return max((min(event["last"], time[1]) - max(event["first"], time[0])).days + 1, 0)


def _day(value) -> dt.date:
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(value)

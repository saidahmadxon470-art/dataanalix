"""Days of Uzbekistan's calendar that change what people buy, whatever the file says.

The holidays with a fixed date are those of the Labour Code. Ramazon and the two hayits follow the
moon: the dates are as announced for the country, and those not yet announced are marked `about`,
because they can move by a day. Nothing here is a cause: it is what was going on in those days.
"""

import datetime as dt

_FIXED = {
    "new_year": (1, 1),
    "women": (3, 8),
    "navruz": (3, 21),
    "memory": (5, 9),
    "independence": (9, 1),
    "teachers": (10, 1),
    "constitution": (12, 8),
}
# People buy for a holiday in the days before it.
_BEFORE = {"new_year": 7, "women": 3, "navruz": 3, "teachers": 1}

# The first day of Ramazon, Ramazon hayiti, Qurbon hayiti, and whether all were announced.
_MOON = {
    2024: ("2024-03-11", "2024-04-10", "2024-06-16", True),
    2025: ("2025-03-01", "2025-03-30", "2025-06-06", True),
    2026: ("2026-02-19", "2026-03-20", "2026-05-27", True),
    2027: ("2027-02-08", "2027-03-10", "2027-05-16", False),
}
_HAYIT = 3  # days


def _day(text: str) -> dt.date:
    return dt.date.fromisoformat(text)


def known(first: dt.date, last: dt.date) -> list[dict]:
    """What falls into these days: `{code, first, last, about}`, in order of time."""
    found = []

    def add(code: str, a: dt.date, b: dt.date, about: bool = False) -> None:
        if a <= last and b >= first:
            found.append({"code": code, "first": a, "last": b, "about": about})

    for year in range(first.year, last.year + 2):
        for code, (month, day) in _FIXED.items():
            at = dt.date(year, month, day)
            add(code, at - dt.timedelta(_BEFORE.get(code, 0)), at)
        if year in _MOON:
            *days, announced = _MOON[year]
            ramadan, eid, sacrifice = map(_day, days)
            long = dt.timedelta(_HAYIT - 1)
            add("ramadan", ramadan, eid - dt.timedelta(1), not announced)
            add("eid", eid, eid + long, not announced)
            add("sacrifice", sacrifice, sacrifice + long, not announced)
    return sorted(found, key=lambda one: (one["first"], one["code"]))

"""What is said of several columns, or of several sheets, when their rows stand in one."""

from itertools import chain

MAX_WRITTEN = 40
# Notes that count something: on several sheets there is more of it.
_COUNTED = ("title", "totals", "not_number", "carried", "unfolded", "repeated", "skipped")


def kind(kinds: list[str]) -> str:
    """One type for a column that has a type on each sheet."""
    found = set(kinds) - {"empty"}
    if len(found) <= 1:
        return found.pop() if found else "empty"
    if found == {"integer", "decimal"}:
        return "decimal"
    return "datetime" if found == {"date", "datetime"} else "text"


def notes(several: list[list[dict]]) -> list[dict]:
    """What was concluded on several sheets, told once."""
    found: dict[tuple, dict] = {}
    for note in chain.from_iterable(several):
        key = note["code"], note.get("column")
        if key not in found:
            found[key] = dict(note)
            continue
        kept = found[key]
        kept["sure"] = kept["sure"] and note["sure"]
        if note["code"] in _COUNTED:
            kept["count"] += note["count"]
            if note.get("agrees") is not None:
                kept["agrees"] = note["agrees"] and kept.get("agrees") is not False
        if note["code"] == "unfolded":  # from the first day of the first to the last of the last
            kept["read"] = note["read"]
    return list(found.values())

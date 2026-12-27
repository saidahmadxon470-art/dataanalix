"""What a report was made from: how its file was read, and what was only the likeliest choice.

The independent check proves the arithmetic. It cannot tell whether "52.000" was fifty-two or
fifty-two thousand, or which of two columns holds the sales. Where that was a guess, the numbers
that rest on it are shown as partly verified, and the report says what to look at. The user can
look at it before the report is made and say that it is right.
"""

from app.reports import view

# Why a section whose arithmetic was verified is shown as partly verified.
GUESSED = "reading"
MAX_SHEETS = 12


def notes(
    sheets: list[dict],
    number: int,
    used: set[int],
    *,
    chosen: dict | None = None,
    guessed: list[str] = (),
    sheet_sure: bool = True,
) -> list[dict]:
    """What to tell about a sheet and the `used` columns of it. For a sales report `chosen` is the
    column of each role, and `guessed` are the roles whose column is only the likeliest one."""
    info = sheets[number]
    made = info.get("made")
    if made in used:
        used = used | set(info["made_of"])
    found = [
        dict(note)
        for note in info.get("notes", ())
        if note.get("column") is None or note["column"] in used
    ]
    if chosen is not None:
        for note in found:
            if note["code"] == "multiplied" and "amount" not in guessed:
                note["sure"] = True  # the user chose this column
        found += [
            {"code": "chosen", "sure": False, "role": role, "column": chosen[role]}
            for role in guessed
            if chosen[role] != made  # its own note says more
        ]
        if left_out := _others(sheets, number):
            found.append(
                {"code": "sheet", "sure": sheet_sure, "count": len(left_out),
                 "names": left_out[:MAX_SHEETS]}
            )  # fmt: skip
    for note in found:
        name = info["name"]
        if (at := note.get("column")) is not None:
            name = str(info["columns"][at]["name"]).strip() or f"#{at + 1}"
        note["name"] = view.label(name)
    return found


def _others(sheets: list[dict], number: int) -> list[str]:
    """The filled sheets of the file that are not in this one, by their names in the file."""
    inside = {sheets[at].get("source", at) for at in (number, *sheets[number].get("sheets", ()))}
    return [
        view.label(info["name"])
        for at, info in enumerate(sheets)
        if info["rows"] and at not in inside and not info.keys() & {"sheets", "source"}
    ]


def mark(sections: list[dict], found: list[dict], info: dict) -> None:
    """Shows the verified sections that rest on a guess as partly verified."""
    unsure = [note for note in found if not note["sure"]]
    everywhere = any(note.get("column") is None for note in unsure)
    columns = {note.get("column") for note in unsure}
    for section in sections:
        check, used = section.get("verification"), set(section.get("positions", ()))
        if info.get("made") in used:
            used |= set(info["made_of"])
        if check and check["status"] == "verified" and (everywhere or used & columns):
            section["verification"] = check | {"status": "partially_verified", "reason": GUESSED}


def only_guessed(sections: list[dict]) -> bool:
    """Whether every number was confirmed, and only the reading of the file was not."""
    checks = [section["verification"] for section in sections if "verification" in section]
    lowered = [check for check in checks if check.get("reason") == GUESSED]
    rest = [check for check in checks if check.get("reason") != GUESSED]
    return bool(lowered) and all(check["status"] == "verified" for check in rest)

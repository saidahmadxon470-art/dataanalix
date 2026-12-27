"""What the owner set right on the desk of a file: which sheet it is about and which column is what.
It is kept with the file, so that the desk, the reports and the assistant all go by it."""

import json

from app.dashboard import columns as picking
from app.db.database import Database, Row
from app.models import Principal
from app.reports import detect

MAX_NAME = 80  # as the desk shows them


def sheet(dataset: Row, sheets: list[dict]) -> tuple[int, bool]:
    """The sheet that was chosen, else the likeliest one, and whether that is clear."""
    at = _kept(dataset).get("sheet")
    if at is not None and at < len(sheets) and sheets[at]["columns"] and sheets[at]["rows"]:
        return at, True
    return detect.best_sheet(sheets)


def columns(dataset: Row, sheet: int, info: dict) -> dict[str, int | None]:
    """The column that was chosen for each role, None for "there is no such column". A file may be
    read by newer rules than on that day: a column that is no longer there is left out."""
    found = {}
    for role, chosen in (_kept(dataset).get("columns") or {}).get(str(sheet), {}).items():
        at = None if chosen is None else _place(chosen, info["columns"])
        if chosen is None or (at is not None and not picking.bad(info["columns"], {role: at})):
            found[role] = at
    return found


def keep(database: Database, principal: Principal, dataset: Row, desk: dict, given) -> None:
    """The sheet of a desk and the columns `given` for it, beside those of the other sheets."""
    kept = _kept(dataset)
    choice = {"sheet": desk["sheet"], "columns": dict(kept.get("columns") or {})}
    if given is not None:
        names = {column["index"]: column["name"] for column in desk["columns"]}
        choice["columns"][str(desk["sheet"])] = {
            role: None if at is None else {"at": at, "name": names[at]}
            for role, at in given.model_dump(exclude_unset=True).items()
        }
    if choice != kept:
        _write(database, principal, dataset, choice)


def forget(database: Database, principal: Principal, dataset: Row) -> None:
    if dataset.get("desk_choice") is not None:
        _write(database, principal, dataset, None)


def hand_on(database: Database, principal: Principal, dataset: Row, sheet: int, copy: Row) -> None:
    """To a copy made of one sheet, what was chosen for that sheet and written about its days."""
    if dataset.get("day_notes"):
        note(database, principal, copy, dataset["day_notes"])
    if columns := (_kept(dataset).get("columns") or {}).get(str(sheet)):
        _write(database, principal, copy, {"sheet": 0, "columns": {"0": columns}})


def note(database: Database, principal: Principal, dataset: Row, notes: list[dict]) -> None:
    """Keeps what the owner wrote about certain days of the file."""
    with database.session(principal) as db, db.writer():
        db.all(
            "update public.datasets set day_notes = cast(:notes as jsonb) where id = :id",
            id=dataset["id"],
            notes=json.dumps(notes, ensure_ascii=False) if notes else None,
        )


def _kept(dataset: Row) -> dict:
    return dataset.get("desk_choice") or {}


def _place(chosen: dict, columns: list[dict]) -> int | None:
    names = [str(column["name"])[:MAX_NAME] for column in columns]
    at = chosen["at"]
    if at < len(names) and names[at] == chosen["name"]:
        return at
    return names.index(chosen["name"]) if chosen["name"] in names else None


def _write(database: Database, principal: Principal, dataset: Row, choice: dict | None) -> None:
    with database.session(principal) as db, db.writer():
        db.all(
            "update public.datasets set desk_choice = cast(:choice as jsonb) where id = :id",
            id=dataset["id"],
            choice=None if choice is None else json.dumps(choice),
        )

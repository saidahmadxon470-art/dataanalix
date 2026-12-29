"""From a dataset row to one page of its file."""

import json
import logging
import tempfile
from pathlib import Path
from uuid import UUID

from app.dashboard import choice
from app.db.database import Database, Row
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.uploads import packing
from app.uploads.storage import Storage, StorageError

logger = logging.getLogger("dataanalix.api")


class SourceUnavailable(RuntimeError):
    preview_code = "unavailable"


def file_id(storage_path: str) -> str:
    """The folder of `<owner>/<project>/<file>/original.<ext>`: one per stored file."""
    return storage_path.split("/")[2]


def builder(database: Database, principal: Principal, token: str, storage: Storage, dataset: Row):
    """What the cache runs: fetch the original with the owner's token and index it."""

    def build(target: Path) -> None:
        with tempfile.TemporaryDirectory(prefix="dataanalix-preview-") as folder:
            source = Path(folder) / "original"
            try:
                digest = storage.fetch(token, dataset["storage_path"], source)
            except StorageError as exc:
                raise SourceUnavailable(str(exc)) from exc
            if digest != dataset["content_sha256"]:
                raise SourceUnavailable("The stored file does not match its checksum.")
            if dataset["source_format"] == "csv":
                packing.unpack(source)
            # A cleaned or combined file was written by us, in the standard form already.
            standard = dataset["parent_id"] is not None or bool(dataset.get("combined_from"))
            sent = dataset.get("created_at")
            meta = index.build(
                source, dataset["source_format"], target, standard=standard,
                name=dataset.get("original_filename") or "", sent=sent and sent.date(),
            )  # fmt: skip
        _record(database, principal, dataset["id"], meta["sheets"][0])

    return build


def _record(database: Database, principal: Principal, dataset_id: UUID, sheet: dict) -> None:
    """Keeps the counted size of the first sheet with the dataset, for lists and details."""
    columns = index.own_columns(sheet)
    try:
        with database.session(principal) as db, db.writer():
            db.all(
                "update public.datasets set row_count = :rows, column_count = :columns,"
                " column_names = cast(:names as jsonb) where id = :id",
                rows=sheet["rows"],
                columns=len(columns),
                names=json.dumps([column["name"] for column in columns]),
                id=dataset_id,
            )
    except Exception:
        logger.exception("Could not record a dataset's size")  # the preview still works


def indexed(
    cache: PreviewCache, build, dataset: Row, seconds: float = 0
) -> tuple[Path | None, str | None]:
    """The preview index if ready; otherwise starts it, waits for it up to `seconds` and says why
    it failed, if it did."""
    path = cache.path(file_id(dataset["storage_path"]), dataset["content_sha256"])
    if cache.get(path) is not None:
        return path, None
    failure = cache.request(path, build, seconds)
    return cache.get(path), failure


def page(
    cache: PreviewCache,
    build,
    dataset: Row,
    *,
    sheet: int,
    number: int,
    limit: int,
    search: str,
    sort: int | None,
    descending: bool,
) -> dict:
    path, failure = indexed(cache, build, dataset)
    if failure:
        return {"status": "failed", "error_code": failure}
    if path is None:
        return {"status": "preparing"}

    sheets = index.read_meta(path)
    if sheet >= len(sheets):
        raise InvalidView("sheet")
    info = sheets[sheet]
    width = len(info["columns"])
    if sort is not None and sort >= width:
        raise InvalidView("sort")

    # A very wide table gets fewer rows and shorter cells, so a page stays a few megabytes.
    limit = max(1, min(limit, 40_000 // max(width, 1)))
    rows, matched = index.read_page(
        path,
        sheet,
        info,
        offset=(number - 1) * limit,
        limit=limit,
        search=search,
        sort=sort,
        descending=descending,
        max_cell=1000 if width <= 50 else 200,
    )
    return {
        "status": "ready",
        "sheets": [s["name"] for s in sheets],
        "sheet": sheet,
        "best": choice.sheet(dataset, sheets)[0],
        "columns": info["columns"],
        "made": info.get("made"),
        "amount": index.money(info).at,
        "notes": info.get("notes", []),
        "rows": rows,
        "total_rows": info["rows"],
        "matched_rows": matched,
        "page": number,
        "limit": limit,
    }


class InvalidView(ValueError):
    """A sheet or column that this file does not have."""

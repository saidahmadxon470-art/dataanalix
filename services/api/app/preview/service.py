"""From a dataset row to one page of its file."""

import hashlib
import json
import logging
import tempfile
from pathlib import Path
from uuid import UUID

from app.db.database import Database, Row
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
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
            digest = hashlib.sha256()
            try:
                with source.open("wb") as file:
                    for chunk in storage.download(token, dataset["storage_path"]):
                        digest.update(chunk)
                        file.write(chunk)
            except StorageError as exc:
                raise SourceUnavailable(str(exc)) from exc
            if digest.hexdigest() != dataset["content_sha256"]:
                raise SourceUnavailable("The stored file does not match its checksum.")
            meta = index.build(source, dataset["source_format"], target)
        _record(database, principal, dataset["id"], meta["sheets"][0])

    return build


def _record(database: Database, principal: Principal, dataset_id: UUID, sheet: dict) -> None:
    """Keeps the counted size of the first sheet with the dataset, for lists and details."""
    try:
        with database.session(principal) as db, db.writer():
            db.all(
                "update public.datasets set row_count = :rows, column_count = :columns,"
                " column_names = cast(:names as jsonb) where id = :id",
                rows=sheet["rows"],
                columns=len(sheet["columns"]),
                names=json.dumps([column["name"] for column in sheet["columns"]]),
                id=dataset_id,
            )
    except Exception:
        logger.exception("Could not record a dataset's size")  # the preview still works


def indexed(cache: PreviewCache, build, dataset: Row) -> tuple[Path | None, str | None]:
    """The preview index if ready; otherwise starts it and says why it failed, if it did."""
    path = cache.path(file_id(dataset["storage_path"]), dataset["content_sha256"])
    if cache.get(path) is not None:
        return path, None
    return None, cache.request(path, build)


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
    path = cache.path(file_id(dataset["storage_path"]), dataset["content_sha256"])
    if cache.get(path) is None:
        failure = cache.request(path, build)
        if failure:
            return {"status": "failed", "error_code": failure}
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
        "columns": info["columns"],
        "rows": rows,
        "total_rows": info["rows"],
        "matched_rows": matched,
        "page": number,
        "limit": limit,
    }


class InvalidView(ValueError):
    """A sheet or column that this file does not have."""

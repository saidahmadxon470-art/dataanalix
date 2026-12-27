"""Shows what several files would be as one, and saves it as a new file. The others stay."""

import hashlib
import json
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.combining import engine
from app.dashboard import choice
from app.db.database import Database, Row
from app.errors import CombineRejected
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed
from app.uploads import service as uploads
from app.uploads import validation
from app.uploads.storage import Storage

# Each rewrites whole files: two at a time are enough for one server.
_slots = threading.BoundedSemaphore(2)


@contextmanager
def _working() -> Iterator[Path]:
    if not _slots.acquire(blocking=False):
        raise CombineRejected("combine_busy")
    try:
        with tempfile.TemporaryDirectory(prefix="dataanalix-combine-") as folder:
            yield Path(folder)
    finally:
        _slots.release()


def _parts(cache: PreviewCache, files: list[tuple[Row, object]]) -> list[engine.Part] | dict:
    """The sheet of each file that its desk is about, or why they cannot be read yet."""
    # All are asked for before any is waited for: they are read beside each other.
    ready = [indexed(cache, build, dataset) for dataset, build in files]
    if failure := next((code for _, code in ready if code), None):
        return {"status": "failed", "error_code": failure}
    if any(path is None for path, _ in ready):
        return {"status": "preparing"}
    parts = []
    for (dataset, _), (path, _) in zip(files, ready, strict=True):
        sheets = index.read_meta(path)
        number, _ = choice.sheet(dataset, sheets)
        if number >= len(sheets) or not sheets[number]["columns"]:
            return {"status": "failed", "error_code": "combine_empty"}
        chosen = choice.columns(dataset, number, sheets[number])
        parts.append(engine.Part(path, number, dataset["name"], chosen))
    return parts


def preview(cache: PreviewCache, files, options: dict) -> dict:
    try:
        parts = _parts(cache, files)
        if isinstance(parts, dict):
            return parts
        with _working() as folder:
            made = engine.combine(parts, folder / "work.sqlite", options)
    except CombineRejected as exc:
        if exc.code == "combine_busy":
            raise
        return {"status": "failed", "error_code": exc.code}
    return {"status": "ready", "summary": made}


def apply(
    database: Database, principal: Principal, token: str, storage: Storage, cache: PreviewCache,
    files, options: dict, *, name: str, max_bytes: int, quota_bytes: int,
) -> dict:  # fmt: skip
    parts = _parts(cache, files)
    if isinstance(parts, dict):
        raise CombineRejected("combine_not_ready")
    with _working() as folder:
        output = folder / "combined.csv"
        made = engine.combine(parts, folder / "work.sqlite", options, output)
        size = output.stat().st_size
        if size > max_bytes:
            raise CombineRejected("combine_too_large")
        with output.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        used = [files[at][0] for at in made["order"]]
        filename = f"{validation.clean_filename(name.replace('/', '-'))[:200]}.csv"
        created = uploads.store(
            database, principal, token, storage, used[0]["project_id"],
            uploads.Received(output, filename, "csv", size, digest), quota_bytes,
            name=name,
            combined_from=json.dumps(
                [{"id": str(one["id"]), "name": one["name"]} for one in used], ensure_ascii=False
            ),
        )  # fmt: skip
        # What was set right on the desk of the first file is so for its columns here too.
        first = made["order"][0]
        choice.hand_on(database, principal, used[0], parts[first].sheet, created)
    return {"dataset": created, "summary": made}

"""Builds preview indexes in the background and keeps a bounded number of them.

The folder holds copies of users' data, so entries are named by stored file, reachable only after
the database has confirmed ownership, removed with their file, and dropped when unused.
The state is per process: several API workers would each build their own copy.
"""

import logging
import shutil
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

from app.errors import FileRejected
from app.preview import index

logger = logging.getLogger("dataanalix.api")

MAX_AGE_SECONDS = 24 * 3600
# With less free than this, only what is being built is kept.
ROOM_BYTES = 350 * 1024 * 1024


class PreviewCache:
    def __init__(self, folder: Path, max_bytes: int, workers: int = 2, wait_seconds: float = 0):
        self.folder = folder
        self._max_bytes = max_bytes
        self._wait_seconds = wait_seconds
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="preview")
        self._lock = threading.Lock()
        self._running: dict[str, Future] = {}
        self._failed: dict[str, str] = {}

    def close(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)

    def path(self, file_id: str, sha256: str) -> Path:
        return self.folder / f"{file_id}-{sha256[:16]}-v{index.VERSION}.sqlite"

    def get(self, path: Path) -> Path | None:
        """The index if it is ready; using it keeps it from being dropped."""
        try:
            path.touch(exist_ok=True) if path.is_file() else None
        except OSError:
            pass
        return path if path.is_file() else None

    def request(self, path: Path, build: Callable[[Path], None], seconds: float = 0) -> str | None:
        """Starts building unless it already is. Returns why the last attempt failed."""
        return self.submit(path.name, lambda: self._build(path, build), seconds)

    def submit(self, key: str, work: Callable[[], None], seconds: float = 0) -> str | None:
        """Runs `work` in the background, once at a time per key, like `request`. Waits for it up
        to `seconds`, or as long as this server is set to if that is more: some stop between
        requests, and their background with them.
        """
        with self._lock:
            failure = self._failure(key)
            if failure:
                return failure
            if key not in self._running:
                self._running[key] = self._pool.submit(self._run, key, work)
            running = self._running[key]
        wait([running], max(seconds, self._wait_seconds))
        with self._lock:
            return self._failure(key)

    @property
    def goes_on(self) -> bool:
        """Whether work started now goes on after the answer is out."""
        return not self._wait_seconds

    def discard(self, file_id: str) -> None:
        for path in self.folder.glob(f"{file_id}-*"):
            _unlink(path)

    def _run(self, key: str, work: Callable[[], None]) -> None:
        try:
            work()
        except FileRejected as exc:
            self._fail(key, exc.code)
        except OSError:
            logger.exception("Background work on a file failed")
            self._fail(key, "unavailable")
        except Exception as exc:
            logger.exception("Background work on a file failed")
            self._fail(key, getattr(exc, "preview_code", "failed"))
        finally:
            with self._lock:
                del self._running[key]

    def _build(self, path: Path, build: Callable[[Path], None]) -> None:
        if self.get(path) is not None:
            return  # finished between the caller's look and its request
        partial = path.with_name(f"{path.name}.{uuid4().hex}.part")
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self._sweep()
            free = shutil.disk_usage(self.folder).free
            if free < ROOM_BYTES:
                self._sweep(limit=0)
                free = shutil.disk_usage(self.folder).free
            logger.info("Scratch disk before an index: %d MB free", free // (1024 * 1024))
            build(partial)
            partial.replace(path)  # readers only ever see a finished index
            self._sweep(keep=path)
        finally:
            _unlink(partial)

    def _fail(self, key: str, code: str) -> None:
        with self._lock:
            self._failed[key] = code

    def _failure(self, key: str) -> str | None:
        code = self._failed.get(key)
        # A file that cannot be read stays so; an outage is worth another try.
        if code in ("unavailable", "failed"):
            del self._failed[key]
        return code

    def _sweep(self, keep: Path | None = None, limit: int | None = None) -> None:
        """Drops what has not been used for a day, then the oldest until within the limit."""
        entries = []
        for path in self.folder.glob("*.sqlite"):
            with suppress(OSError):
                stat = path.stat()
                entries.append((stat.st_mtime, stat.st_size, path))
        total = sum(size for _, size, _ in entries)
        for used, size, path in sorted(entries):
            expired = time.time() - used > MAX_AGE_SECONDS
            if path != keep and (expired or total > (self._max_bytes if limit is None else limit)):
                _unlink(path)
                total -= size


def _unlink(path: Path) -> None:
    with suppress(OSError):  # on Windows a file being read cannot be removed yet
        path.unlink(missing_ok=True)

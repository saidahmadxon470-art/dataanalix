"""A large CSV file is kept compressed: the storage takes no more than 50 MB of one file, and text
shrinks to a fraction. The browser compresses what its owner sends, the API what it makes itself.
Everything that reads a stored CSV unpacks it here, so the rest of the API sees the file itself.

The size and the checksum of a dataset are those of what is stored.
"""

import gzip
import hashlib
import zlib
from collections.abc import Iterable, Iterator
from pathlib import Path

from app.errors import FileRejected

MB = 1024 * 1024
# The largest CSV that is unpacked: with its index it must fit a small scratch disk.
MAX_CSV_BYTES = 100 * MB
# The API keeps what it made as it is up to this size.
PACK_OVER_BYTES = 20 * MB
_GZIP = b"\x1f\x8b"
_PIECE = 64 * 1024


def unpacked(chunks: Iterable[bytes], limit: int = MAX_CSV_BYTES) -> Iterator[bytes]:
    """The bytes of a stored CSV file, whether it is compressed or not."""
    chunks = iter(chunks)
    head = b""
    while len(head) < len(_GZIP) and (chunk := next(chunks, b"")):
        head += chunk
    if not head.startswith(_GZIP):
        if head:
            yield head
        yield from chunks
        return

    out = 0
    inflate = zlib.decompressobj(wbits=31)
    pending = head
    try:
        while True:
            while pending:
                # In pieces, so that a small file cannot grow without end in memory.
                piece = inflate.decompress(pending, _PIECE)
                out += len(piece)
                if out > limit:
                    raise FileRejected("file_too_large")
                if piece:
                    yield piece
                pending = inflate.unconsumed_tail
                if inflate.eof:
                    if inflate.unused_data:  # one file, nothing after it
                        raise FileRejected("unsupported_type")
                    break
            pending = next(chunks, b"")
            if not pending:
                break
    except zlib.error:
        raise FileRejected("unsupported_type") from None
    if not inflate.eof:
        raise FileRejected("unsupported_type")


def unpack(path: Path, limit: int = MAX_CSV_BYTES) -> None:
    """Replaces a compressed file with what is in it. Another file is left as it is."""
    with path.open("rb") as file:
        if file.read(len(_GZIP)) != _GZIP:
            return
    plain = path.with_name(f"{path.name}.plain")
    with path.open("rb") as file, plain.open("wb") as out:
        for piece in unpacked(iter(lambda: file.read(_PIECE), b""), limit):
            out.write(piece)
    plain.replace(path)


def pack(path: Path) -> tuple[Path, int, str]:
    """A compressed copy beside the file, with its size and SHA-256."""
    packed = path.with_name(f"{path.name}.gz")
    with path.open("rb") as file, gzip.open(packed, "wb", compresslevel=6) as out:
        while piece := file.read(_PIECE):
            out.write(piece)
    digest = hashlib.sha256()
    with packed.open("rb") as file:
        while piece := file.read(_PIECE):
            digest.update(piece)
    return packed, packed.stat().st_size, digest.hexdigest()

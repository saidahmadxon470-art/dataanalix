"""The client of the file storage when a connection is cut, without a storage."""

import httpx2
import pytest

from app.uploads.storage import Storage, StorageError


@pytest.fixture
def storage():
    """A client whose connection is cut `cuts` times before it is answered."""
    made = Storage("http://storage.test", "key")
    made.asked, made.cuts = [], 0

    def answer(request: httpx2.Request) -> httpx2.Response:
        made.asked.append(request.method)
        request.read()
        if len(made.asked) <= made.cuts:
            raise httpx2.ReadError("cut", request=request)
        return httpx2.Response(200, json={"url": "/object/upload/sign/x?token=t"})

    made._client.close()
    made._client = httpx2.Client(
        base_url="http://storage.test/storage/v1/object", transport=httpx2.MockTransport(answer)
    )
    yield made
    made.close()


CALLS = {
    "address": lambda storage: storage.address_for("t", "a.csv"),
    "bytes": lambda storage: storage.upload_bytes("t", "a.pdf", b"%PDF", "application/pdf"),
    "remove": lambda storage: storage.remove("t", "a.csv"),
    "download": lambda storage: list(storage.download("t", "a.csv")),
}


@pytest.mark.parametrize("call", CALLS.values(), ids=CALLS)
def test_a_cut_connection_is_tried_once_more(storage, call):
    storage.cuts = 1
    call(storage)
    assert len(storage.asked) == 2


@pytest.mark.parametrize("call", CALLS.values(), ids=CALLS)
def test_a_storage_that_stays_away_is_said_to_be_away(storage, call):
    storage.cuts = 9
    with pytest.raises(StorageError, match="could not be reached: ReadError"):
        call(storage)
    assert len(storage.asked) == 2


def test_a_file_that_was_read_in_part_is_not_sent_again(storage, tmp_path):
    file = tmp_path / "a.csv"
    file.write_bytes(b"a,b\n1,2\n")
    storage.cuts = 1
    with pytest.raises(StorageError):
        storage.upload("t", "a.csv", file, "text/csv")
    assert len(storage.asked) == 1

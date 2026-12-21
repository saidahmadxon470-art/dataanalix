"""Pieces of account handling that need no database."""

import pytest

from app.errors import ServiceUnavailable
from app.services import account

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"x" * 20
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"x" * 20


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (PNG, "image/png"),
        (JPEG, "image/jpeg"),
        (WEBP, "image/webp"),
        (b"RIFF\x24\x00\x00\x00WAVEfmt " + b"x" * 20, None),  # same container, not an image
        (b"GIF89a" + b"x" * 20, None),
        (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", None),
        (b"%PDF-1.7", None),
        (b"MZ\x90\x00", None),
        (b"", None),
        (b"\x89PNG", None),  # a signature that is cut short
    ],
)
def test_the_type_of_a_picture_comes_from_its_first_bytes(data, expected):
    assert account.sniff_image(data) == expected


def test_without_storage_the_picture_features_say_so_instead_of_failing():
    with pytest.raises(ServiceUnavailable):
        account._storage(None)

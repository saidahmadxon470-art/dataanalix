"""Supabase Storage, used with the signed-in user's own token.

The API holds no key that bypasses security: the bucket's policies decide what each request
may do. The publishable key only identifies the project.
"""

from collections.abc import Iterator
from pathlib import Path

import httpx2

BUCKET = "datasets"
REPORTS = "reports"


class StorageError(RuntimeError):
    pass


class Storage:
    def __init__(self, supabase_url: str, publishable_key: str):
        self._client = httpx2.Client(
            base_url=f"{supabase_url.rstrip('/')}/storage/v1/object",
            headers={"apikey": publishable_key},
            timeout=httpx2.Timeout(120, connect=5),
        )

    def close(self) -> None:
        self._client.close()

    def upload_bytes(
        self, token: str, path: str, data: bytes, content_type: str, bucket: str = BUCKET
    ) -> None:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
            "x-upsert": "false",
        }
        self._send("POST", f"/{bucket}/{path}", headers=headers, content=data)

    def upload(self, token: str, path: str, source: Path, content_type: str) -> None:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
            "Content-Length": str(source.stat().st_size),
            "x-upsert": "false",
        }
        with source.open("rb") as file:
            chunks = iter(lambda: file.read(64 * 1024), b"")
            self._send("POST", f"/{BUCKET}/{path}", headers=headers, content=chunks)

    def download(self, token: str, path: str, bucket: str = BUCKET) -> Iterator[bytes]:
        """The file in pieces. Fails here, before anything is sent on, if it cannot be read."""
        request = self._client.build_request(
            "GET",
            f"/authenticated/{bucket}/{path}",
            headers={"Authorization": f"Bearer {token}"},
        )
        try:
            response = self._client.send(request, stream=True)
        except httpx2.HTTPError as exc:
            raise StorageError(f"Storage could not be reached: {type(exc).__name__}") from exc
        if response.is_error:
            response.close()
            raise StorageError(f"Storage answered {response.status_code}")

        def chunks():
            try:
                yield from response.iter_bytes(64 * 1024)
            finally:
                response.close()

        return chunks()

    def remove(self, token: str, path: str, bucket: str = BUCKET) -> None:
        """Succeeds if the file is gone, including when it never arrived."""
        headers = {"Authorization": f"Bearer {token}"}
        self._send("DELETE", f"/{bucket}", headers=headers, json={"prefixes": [path]})

    def _send(self, method: str, url: str, **request) -> None:
        try:
            response = self._client.request(method, url, **request)
        except httpx2.HTTPError as exc:
            raise StorageError(f"Storage could not be reached: {type(exc).__name__}") from exc
        if response.is_error:
            raise StorageError(f"Storage answered {response.status_code}")

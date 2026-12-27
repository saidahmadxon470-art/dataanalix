"""Supabase Storage, used with the signed-in user's own token.

The API holds no key that bypasses security: the bucket's policies decide what each request
may do. The publishable key only identifies the project.
"""

import hashlib
from collections.abc import Iterator
from pathlib import Path

import httpx2

BUCKET = "datasets"
REPORTS = "reports"
# A connection that was kept open had been closed on the other side: worth a second try.
_CUT = (httpx2.NetworkError, httpx2.RemoteProtocolError)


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

    def address_for(self, token: str, path: str) -> str:
        """Where one file can be sent without a token, under the address of the project."""
        answer = self._send(
            "POST",
            f"/upload/sign/{BUCKET}/{path}",
            headers={"Authorization": f"Bearer {token}"},
            json={},
        )
        return f"/storage/v1{answer.json()['url']}"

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
            try:
                response = self._client.send(request, stream=True)
            except _CUT:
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

    def fetch(self, token: str, path: str, target: Path) -> str:
        """Downloads a file to this disk. Returns its SHA-256."""
        digest = hashlib.sha256()
        with target.open("wb") as file:
            try:
                for chunk in self.download(token, path):
                    digest.update(chunk)
                    file.write(chunk)
            except httpx2.HTTPError as exc:
                raise StorageError(f"Storage stopped answering: {type(exc).__name__}") from exc
        return digest.hexdigest()

    def remove(self, token: str, path: str, bucket: str = BUCKET) -> None:
        """Succeeds if the file is gone, including when it never arrived."""
        headers = {"Authorization": f"Bearer {token}"}
        self._send("DELETE", f"/{bucket}", headers=headers, json={"prefixes": [path]})

    def _send(self, method: str, url: str, **request) -> httpx2.Response:
        try:
            try:
                response = self._client.request(method, url, **request)
            except _CUT:
                if isinstance(request.get("content"), Iterator):  # a file, read in part already
                    raise
                response = self._client.request(method, url, **request)
        except httpx2.HTTPError as exc:
            raise StorageError(f"Storage could not be reached: {type(exc).__name__}") from exc
        if response.is_error:
            raise StorageError(f"Storage answered {response.status_code}")
        return response

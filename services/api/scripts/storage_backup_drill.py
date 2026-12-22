# ruff: noqa: E501, B023
"""Storage backup and restore drill on the LOCAL Supabase stack (never a hosted project).

    .venv/Scripts/python.exe scripts/storage_backup_drill.py --api http://127.0.0.1:8000

A throwaway user uploads a synthetic file through the API. The drill then (1) copies every object
under that user's folder out of the private `datasets` bucket, checking each by SHA-256, and
(2) restores the copy into a scratch bucket (`restore-drill`, created and removed here) and
checks the bytes again. It reports the seconds each part took. The throwaway user is removed.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from helpers import SUPABASE_URL  # noqa: E402

sha = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", required=True)
    parser.add_argument("--rows", type=int, default=100_000)
    args = parser.parse_args()
    out = subprocess.run(
        ["npx", "supabase", "status", "-o", "json"], cwd=Path(__file__).resolve().parents[3],
        capture_output=True, text=True, shell=sys.platform == "win32",
    ).stdout  # fmt: skip
    keys = json.loads(out[out.index("{") :])
    admin = {"apikey": keys["SECRET_KEY"], "Authorization": f"Bearer {keys['SECRET_KEY']}"}
    creds = {"email": f"test-drill-{uuid4().hex[:8]}@example.test", "password": uuid4().hex}
    user = httpx2.post(
        f"{SUPABASE_URL}/auth/v1/admin/users", headers=admin,
        json=creds | {"email_confirm": True}, timeout=20,
    ).raise_for_status().json()  # fmt: skip
    storage = f"{SUPABASE_URL}/storage/v1"
    ok = True
    try:
        token = httpx2.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
            headers={"apikey": keys["PUBLISHABLE_KEY"]}, json=creds, timeout=20,
        ).raise_for_status().json()["access_token"]  # fmt: skip
        api = httpx2.Client(
            base_url=args.api.rstrip("/") + "/api/v1", timeout=120,
            headers={"Authorization": f"Bearer {token}"},
        )  # fmt: skip
        ws = api.post("/workspaces", json={"name": "Drill"}).json()
        pr = api.post(f"/workspaces/{ws['id']}/projects", json={"name": "Drill"}).json()
        rows = ["id,city,qty"] + [f"{i},City{i % 9},{i % 7}" for i in range(args.rows)]
        original = ("\n".join(rows) + "\n").encode()
        up = api.post(
            f"/projects/{pr['id']}/uploads", content=original,
            headers={"X-File-Name": "drill.csv", "Content-Type": "text/csv"},
        )  # fmt: skip
        up.raise_for_status()
        print(f"uploaded {len(original):,} bytes, sha256 {sha(original)[:12]}…")

        # 1. backup: list and copy out every object of this user
        started = time.perf_counter()
        listing = httpx2.post(
            f"{storage}/object/list/datasets", headers=admin, timeout=60,
            json={"prefix": f"{user['id']}/{pr['id']}", "limit": 1000},
        ).json()  # fmt: skip
        # one more level down: the dataset folder, then the file
        copies: dict[str, bytes] = {}
        for folder in listing:
            sub = f"{user['id']}/{pr['id']}/{folder['name']}"
            for item in httpx2.post(
                f"{storage}/object/list/datasets", headers=admin, json={"prefix": sub, "limit": 1000}, timeout=60,
            ).json():  # fmt: skip
                path = f"{sub}/{item['name']}"
                copies[path] = httpx2.get(
                    f"{storage}/object/authenticated/datasets/{path}", headers=admin, timeout=120
                ).raise_for_status().content  # fmt: skip
        backup_seconds = time.perf_counter() - started
        same = len(copies) == 1 and sha(next(iter(copies.values()))) == sha(original)
        print(f"backup: {len(copies)} object(s) in {backup_seconds:.2f} s, bytes identical: {same}")
        ok &= same

        # 2. restore into a scratch bucket and compare again
        httpx2.post(
            f"{storage}/bucket", headers=admin, timeout=20,
            json={"id": "restore-drill", "name": "restore-drill", "public": False},
        ).raise_for_status()  # fmt: skip
        try:
            started = time.perf_counter()
            for path, data in copies.items():
                httpx2.post(
                    f"{storage}/object/restore-drill/{path}",
                    headers=admin | {"Content-Type": "text/csv"}, content=data, timeout=120,
                ).raise_for_status()  # fmt: skip
            restore_seconds = time.perf_counter() - started
            back = {
                path: httpx2.get(
                    f"{storage}/object/authenticated/restore-drill/{path}", headers=admin, timeout=120
                ).raise_for_status().content
                for path in copies
            }  # fmt: skip
            same = all(sha(back[p]) == sha(copies[p]) for p in copies)
            print(
                f"restore: {len(back)} object(s) in {restore_seconds:.2f} s, bytes identical: {same}"
            )
            ok &= same
        finally:
            for path in copies:
                httpx2.request(
                    "DELETE", f"{storage}/object/restore-drill", headers=admin,
                    json={"prefixes": [path]}, timeout=20,
                )  # fmt: skip
            httpx2.delete(f"{storage}/bucket/restore-drill", headers=admin, timeout=20)
        api.post("/me/deletion", json={"confirm_email": creds["email"]})
    finally:
        httpx2.delete(f"{SUPABASE_URL}/auth/v1/admin/users/{user['id']}", headers=admin, timeout=20)
    print("DRILL " + ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

# ruff: noqa: E501
"""Black-box security probe of a RUNNING API (and, with --web, the web app), as an outsider.

    .venv/Scripts/python.exe scripts/security_probe.py --api http://127.0.0.1:8000 --web http://localhost:3000

Creates two throwaway users in the LOCAL Supabase stack (test-probe-...@example.test), uses
synthetic data only, and removes both users afterwards. It never sends a destructive request
to anything but those users' own data. Exit code 1 if any check fails.
"""

import argparse
import base64
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from helpers import SUPABASE_URL, create_account, send_file, sign_in  # noqa: E402

CSV = b"city,sales,sold_on\nTashkent,100,2026-01-05\nSamarkand,200,2026-02-03\n"
results: list[tuple[bool, str]] = []


def check(ok: bool, name: str, detail: str = "") -> None:
    results.append((ok, name))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not detail else f": {detail}"))


def b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", required=True)
    parser.add_argument("--web")
    args = parser.parse_args()
    import subprocess

    out = subprocess.run(
        ["npx", "supabase", "status", "-o", "json"], cwd=Path(__file__).resolve().parents[3],
        capture_output=True, text=True, shell=sys.platform == "win32",
    ).stdout  # fmt: skip
    keys = json.loads(out[out.index("{") :])
    secret, publishable = keys["SECRET_KEY"], keys["PUBLISHABLE_KEY"]
    admin = {"apikey": secret, "Authorization": f"Bearer {secret}"}
    users = {}
    for who in ("a", "b"):
        email = f"test-probe-{who}-{uuid4().hex[:8]}@example.test"
        user_id = create_account(keys, email)
        users[who] = {"id": user_id, "token": sign_in(keys, email)["access_token"], "email": email}
    api = args.api.rstrip("/") + "/api/v1"
    try:
        probe(api, users, args.web, publishable)
    finally:
        for user in users.values():
            httpx2.delete(
                f"{SUPABASE_URL}/auth/v1/admin/users/{user['id']}", headers=admin, timeout=20
            )
    failed = [name for ok, name in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


def probe(api: str, users: dict, web: str | None, publishable: str) -> None:
    def call(who: str | None, method: str, path: str, **kw):
        headers = kw.pop("headers", {})
        if who:
            headers["Authorization"] = f"Bearer {users[who]['token']}"
        return httpx2.request(method, api + path, headers=headers, timeout=60, **kw)

    def send(name: str, content: bytes):
        """A file of A's, as a browser sends it: straight to Storage, then checked by the API."""
        return send_file(
            lambda path, json: call("a", "POST", path, json=json), pr["id"], name, content
        )

    # --- setup: A owns a workspace, project and dataset
    ws = call("a", "POST", "/workspaces", json={"name": "Probe"}).json()
    pr = call("a", "POST", f"/workspaces/{ws['id']}/projects", json={"name": "Probe"}).json()
    up = send("probe.csv", CSV)
    ds = up.json()
    check(up.status_code == 200, "setup: the owner can upload", up.text[:120])
    for _ in range(60):  # the file is read on first request
        pv = call("a", "GET", f"/datasets/{ds['id']}/preview").json()
        if pv.get("status") == "ready":
            break
        time.sleep(0.5)

    # --- authentication
    for path in ("/me", "/datasets", "/workspaces", "/usage", f"/datasets/{ds['id']}"):
        check(call(None, "GET", path).status_code == 401, f"no token: GET {path} is 401")
    real = users["a"]["token"]
    head, body, sig = real.split(".")
    forged = {
        "alg none": f"{b64({'alg': 'none', 'typ': 'JWT'})}.{body}.",
        "signature cut": f"{head}.{body}.{sig[:-4]}AAAA",
        "payload swapped to user b": f"{head}.{real.split('.')[1]}.{sig}"[:-1] + "x",
        "garbage": "not.a.jwt",
    }
    for name, token in forged.items():
        r = httpx2.get(api + "/me", headers={"Authorization": f"Bearer {token}"}, timeout=20)
        check(r.status_code == 401, f"forged token ({name}) is refused", str(r.status_code))
    expired = {"sub": users["a"]["id"], "role": "authenticated", "exp": int(time.time()) - 3600,
               "aud": "authenticated", "iss": f"{SUPABASE_URL}/auth/v1"}  # fmt: skip
    r = httpx2.get(
        api + "/me", timeout=20,
        headers={"Authorization": f"Bearer {b64({'alg': 'HS256', 'typ': 'JWT'})}.{b64(expired)}.{sig}"},
    )  # fmt: skip
    check(r.status_code == 401, "an expired, unsigned token is refused", str(r.status_code))
    r = call(None, "GET", "/me", headers={"Authorization": "Basic abc"})
    check(r.status_code == 401, "a Basic authorization header is refused", str(r.status_code))

    # --- who signed in with a Telegram code is for Supabase only (404: no bot is set up here)
    services = {"API": f"{api}/auth/telegram"}
    if web:
        services["web"] = web.rstrip("/") + "/auth/telegram/protocol/openid-connect"
    wrong = "Basic " + base64.b64encode(b"dataanalix:wrong").decode()
    for name, address in services.items():
        r = httpx2.post(
            f"{address}/token",
            headers={"Authorization": wrong},
            data={"code": "x" * 43},
            timeout=20,
        )
        check(r.status_code in (401, 404), f"{name}: /token needs the secret", str(r.status_code))
        r = httpx2.get(
            f"{address}/userinfo", headers={"Authorization": f"Bearer {real}"}, timeout=20
        )
        check(
            r.status_code in (401, 404),
            f"{name}: a user's token opens no /userinfo",
            str(r.status_code),
        )

    # --- cross-user access: B must see nothing of A's, and never a 200 or 403 that confirms existence
    mine = {
        "workspace": f"/workspaces/{ws['id']}",
        "project": f"/projects/{pr['id']}",
        "dataset": f"/datasets/{ds['id']}",
        "preview": f"/datasets/{ds['id']}/preview",
        "profile": f"/datasets/{ds['id']}/profile",
        "file": f"/datasets/{ds['id']}/file",
        "analysis runs": f"/datasets/{ds['id']}/analysis-runs",
        "charts": f"/datasets/{ds['id']}/charts",
        "cleaning": f"/datasets/{ds['id']}/cleaning-versions",
        "report columns": f"/datasets/{ds['id']}/report-columns",
    }
    for name, path in mine.items():
        r = call("b", "GET", path)
        check(
            r.status_code in (404, 405),
            f"user B cannot read A's {name}",
            f"{r.status_code} {r.text[:80]}",
        )
    for method, path, body in (
        ("PATCH", mine["dataset"], {"name": "hijacked"}),
        ("DELETE", mine["dataset"], None),
        ("PATCH", mine["project"], {"name": "hijacked"}),
        ("DELETE", mine["workspace"], None),
        (
            "POST",
            f"/datasets/{ds['id']}/analysis",
            {"operation": "aggregate", "group_by": [0], "measures": [{"fn": "sum", "column": 1}]},
        ),
        ("POST", f"/datasets/{ds['id']}/reports", {"language": "en"}),
        ("POST", f"/projects/{pr['id']}/uploads", {"filename": "x.csv", "size_bytes": 8}),
        ("POST", f"/datasets/{ds['id']}/upload", None),
        ("DELETE", f"/datasets/{ds['id']}/upload", None),
    ):
        r = call("b", method, path, json=body)
        check(
            r.status_code in (404, 405),
            f"user B cannot {method} A's {path.split('/')[1]}",
            f"{r.status_code}",
        )
    for path in ("/datasets", "/workspaces", "/analysis-runs", "/reports"):
        r = call("b", "GET", path)
        body_text = r.text
        check(
            r.status_code == 200 and ds["id"] not in body_text and ws["id"] not in body_text,
            f"B's list {path} does not contain A's data", str(r.status_code),
        )  # fmt: skip
    still = call("a", "GET", mine["dataset"])
    check(
        still.status_code == 200 and still.json()["name"] != "hijacked",
        "A's data is untouched after B's attempts",
    )

    # --- storage isolation (private bucket, A's object path)
    path = f"{users['a']['id']}/{pr['id']}"
    for label, url, headers in (
        ("anonymous public URL", f"{SUPABASE_URL}/storage/v1/object/public/datasets/{path}/x", {}),
        ("B's token, authenticated URL", f"{SUPABASE_URL}/storage/v1/object/authenticated/datasets/{path}/x",
         {"Authorization": f"Bearer {users['b']['token']}", "apikey": publishable}),
        ("B lists A's folder", f"{SUPABASE_URL}/storage/v1/object/list/datasets", {}),
    ):  # fmt: skip
        if "list" in url:
            r = httpx2.post(
                url,
                json={"prefix": path},
                headers={"Authorization": f"Bearer {users['b']['token']}", "apikey": publishable},
                timeout=20,
            )
            ok = r.status_code == 200 and r.json() == []
        else:
            r = httpx2.get(url, headers=headers, timeout=20)
            ok = r.status_code in (400, 401, 403, 404)
        check(ok, f"storage: {label} cannot read A's files", f"{r.status_code} {r.text[:80]}")
    for who, label in (("a", "a file nobody announced"), ("b", "a file in A's folder")):
        for action in ("object", "object/upload/sign"):
            r = httpx2.post(
                f"{SUPABASE_URL}/storage/v1/{action}/datasets/{path}/{uuid4()}/original.csv",
                headers={"Authorization": f"Bearer {users[who]['token']}", "apikey": publishable,
                         "Content-Type": "text/csv" if action == "object" else "application/json"},
                content=CSV if action == "object" else b"{}", timeout=20,
            )  # fmt: skip
            check(
                r.status_code in (400, 401, 403),
                f"storage: {action} refuses {label}",
                f"{r.status_code} {r.text[:80]}",
            )

    # --- input abuse: never a 500, never a stack trace
    abuse = [
        ("invalid uuid in path", "GET", "/datasets/not-a-uuid", {}),
        ("sql in search", "GET", f"/datasets/{ds['id']}/preview?search=%27%3B%20drop%20table%20datasets%3B--", {}),
        ("sql in sort", "GET", f"/datasets/{ds['id']}/preview?sort=%22%3B%20select%20pg_sleep%2810%29--", {}),
        ("huge page number", "GET", f"/datasets/{ds['id']}/preview?page=99999999999999999999", {}),
        ("negative limit", "GET", f"/datasets/{ds['id']}/preview?limit=-5", {}),
        ("unicode null in name", "POST", "/workspaces", {"json": {"name": "a\u0000b"}}),
        ("name of 100k chars", "POST", "/workspaces", {"json": {"name": "x" * 100_000}}),
        ("json array as body", "POST", "/workspaces", {"json": [1, 2, 3]}),
        ("wrong content type", "POST", "/workspaces", {"content": "name=x", "headers": {"Content-Type": "text/plain"}}),
        ("deeply nested json", "POST", "/workspaces", {"content": '{"name":' + "[" * 5000 + "]" * 5000 + "}", "headers": {"Content-Type": "application/json"}}),
        ("analysis with unknown operation", "POST", f"/datasets/{ds['id']}/analysis", {"json": {"operation": "drop_everything"}}),
        ("analysis with column out of range", "POST", f"/datasets/{ds['id']}/analysis", {"json": {"operation": "aggregate", "group_by": [999], "measures": [{"fn": "sum", "column": -1}]}}),
        ("upload of a negative size", "POST", f"/projects/{pr['id']}/uploads", {"json": {"filename": "a.csv", "size_bytes": -1}}),
        ("upload sent the old way", "POST", f"/projects/{pr['id']}/uploads", {"content": CSV, "headers": {"X-File-Name": "a.csv", "Content-Type": "text/csv"}}),
    ]  # fmt: skip
    answers = [(name, call("a", method, path, **kw)) for name, method, path, kw in abuse]
    answers += [
        ("upload with path traversal name", send("../../etc/passwd.csv", CSV)),
        ("upload with empty body", send("e.csv", b"")),
        ("upload that is an executable", send("a.csv", b"MZ\x90\x00" + b"\x00" * 200)),
        ("upload xlsx with wrong bytes", send("a.xlsx", b"PK\x03\x04garbage")),
        ("upload html disguised as csv", send("a.csv", b"<script>alert(1)</script>\n<b>1</b>\n")),
    ]
    for name, r in answers:
        leaked = any(
            w in r.text for w in ("Traceback", "pg8000", "psycopg", "/srv/", "site-packages")
        )
        check(
            r.status_code < 500 and not leaked,
            f"abuse: {name} is refused cleanly",
            f"{r.status_code} {r.text[:100]}",
        )
    after = call("a", "GET", mine["dataset"])
    check(after.status_code == 200, "the API still works after the abuse")

    # --- origin / CORS / headers
    r = httpx2.options(
        api + "/me", timeout=20,
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET",
                 "Access-Control-Request-Headers": "authorization"},
    )  # fmt: skip
    check(
        "access-control-allow-origin" not in r.headers,
        "CORS: a cross-origin preflight gets no allow-origin",
        str(dict(r.headers)),
    )
    r = call("a", "GET", "/me", headers={"Origin": "https://evil.example"})
    check(
        "access-control-allow-origin" not in r.headers,
        "CORS: a cross-origin request gets no allow-origin",
    )
    for header in (
        "x-content-type-options",
        "x-frame-options",
        "content-security-policy",
        "cache-control",
    ):
        check(header in r.headers, f"API sends {header}")
    r = httpx2.get(api.replace("/api/v1", "") + "/docs", timeout=20)
    print(f"INFO  /docs status {r.status_code} (404 expected only with APP_ENV=production)")

    # --- web app
    if web:
        w = web.rstrip("/")
        for path in ("/dashboard", "/datasets", "/settings", "/reports", f"/datasets/{ds['id']}"):
            r = httpx2.get(w + path, follow_redirects=False, timeout=20)
            check(
                r.status_code in (302, 303, 307, 308) and "/login" in r.headers.get("location", ""),
                f"web: signed-out {path} goes to login",
                str(r.status_code),
            )
        r = httpx2.get(w + "/api/datasets/" + ds["id"] + "/preview", timeout=20)
        check(r.status_code == 401, "web: the preview route needs a session", str(r.status_code))
        r = httpx2.get(w + "/.env", timeout=20)
        check(r.status_code == 404, "web: /.env is not served")
        r = httpx2.get(w + "/_next/static/../../package.json", timeout=20)
        check(
            r.status_code in (400, 404),
            "web: path traversal under /_next is refused",
            str(r.status_code),
        )
        r = httpx2.post(
            w + "/login",
            headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"},
            content=b"x",
            timeout=20,
        )
        # A plain POST to a page (no Next-Action header) just shows the page; what must hold is
        # that it changes nothing: no cookie is set and nothing fails.
        check(
            r.status_code < 500 and "set-cookie" not in r.headers,
            "web: a cross-site POST to a page sets no cookie and does not fail",
            str(r.status_code),
        )
        r = httpx2.post(
            w + "/api/uploads/" + ds["id"],
            headers={"Sec-Fetch-Site": "cross-site"},
            json={"filename": "a.csv", "size_bytes": len(CSV)}, timeout=20,
        )  # fmt: skip
        check(r.status_code == 403, "web: a cross-site upload is refused", str(r.status_code))


if __name__ == "__main__":
    raise SystemExit(main())

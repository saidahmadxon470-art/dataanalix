"""Latency and load of a real API process against the local Supabase stack.

    python benchmarks/bench_api.py                        # this checkout
    python benchmarks/bench_api.py --code <folder>        # another copy, for a before/after
    python benchmarks/bench_api.py --json out.json

Needs `npx supabase start`. It starts its own server on a free port with AI turned off, makes a
throwaway user with synthetic files, and removes both afterwards. The per-user request limit of
that server is raised so that latency is measured, not the limiter (which has its own tests).
"""

import argparse
import ctypes
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx2

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "tests"))

import bench_files  # noqa: E402
from helpers import ADMIN_DB_URL, API_DB_URL, SUPABASE_URL  # noqa: E402

REPO = HERE.parents[3]


def keys() -> dict:
    out = subprocess.run(
        [shutil.which("npx"), "supabase", "status", "-o", "json"],
        cwd=REPO, capture_output=True, text=True, timeout=120, check=True,
    ).stdout  # fmt: skip
    return json.loads(out[out.index("{") :])


def raise_upload_limits(user_id: str) -> None:
    """The free plan stops files above 25 MiB and 200 MiB a day: lifted for this throwaway user,
    as an administrator's override would, so that the 50 MiB maximum can be measured."""
    from pg8000.native import Connection

    from app.db.database import connection_arguments

    admin = Connection(**connection_arguments(ADMIN_DB_URL))
    try:
        for metric, period, value in (
            ("file_bytes", "each", 52428800),
            ("upload_bytes", "day", 2 * 1024**3),
            ("uploads", "day", 200),
        ):
            admin.run(
                "insert into public.user_limit_overrides (user_id, metric, period, limit_value,"
                " reason, set_by) values (:u, :m, :p, :v, 'benchmark', :u)",
                u=user_id, m=metric, p=period, v=value,
            )  # fmt: skip
    finally:
        admin.close()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(code: Path, port: int, key: str, cache: Path) -> subprocess.Popen:
    env = os.environ | {
        "AI_PROVIDER": "none",
        "APP_ENV": "test",
        "LOG_LEVEL": "WARNING",
        "DATABASE_URL": API_DB_URL,
        "SUPABASE_URL": SUPABASE_URL,
        "SUPABASE_PUBLISHABLE_KEY": key,
        "API_REQUESTS_PER_MINUTE": "100000",
        "PREVIEW_CACHE_DIR": str(cache),
        "PYTHONPATH": str(code / "analysis-engine" / "src"),
    }
    command = [
        sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port),
        "--app-dir", str(code / "services" / "api"), "--no-access-log",
    ]  # fmt: skip
    server = subprocess.Popen(command, env=env, cwd=code / "services" / "api")
    for _ in range(200):
        try:
            httpx2.get(f"http://127.0.0.1:{port}/api/v1/health", timeout=1)
            return server
        except httpx2.HTTPError:
            time.sleep(0.1)
    server.kill()
    raise SystemExit("The server did not start")


def process_usage(port: int) -> dict:
    """Peak memory and CPU seconds of the process that listens on the port (Windows)."""
    if sys.platform != "win32":
        return {}
    lines = subprocess.run(["netstat", "-ano"], capture_output=True, text=True).stdout.split("\n")
    pid = next(
        int(parts[-1])
        for parts in (line.split() for line in lines)
        if len(parts) > 4 and parts[1].endswith(f":{port}") and parts[3] == "LISTENING"
    )
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000 | 0x0010, False, pid)
    times = [ctypes.c_ulonglong() for _ in range(4)]
    kernel.GetProcessTimes.argtypes = [ctypes.c_void_p] * 5
    kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times))
    memory = bench_files._memory(handle)
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle(handle)
    return {
        "peak_mb": round(memory.peak / 1024 / 1024, 1),
        "cpu_seconds": round((times[2].value + times[3].value) / 1e7, 1),
    }


def watch(server: subprocess.Popen, port: int, max_mb: int) -> None:
    """Stops the server, and so the run, if it grows past `max_mb` of memory."""

    def look() -> None:
        while server.poll() is None:
            time.sleep(0.5)
            try:
                if process_usage(port).get("peak_mb", 0) > max_mb:
                    print(f"STOPPED: the server passed {max_mb} MB", flush=True)
                    server.kill()
                    return
            except StopIteration:
                continue

    threading.Thread(target=look, daemon=True).start()


STATS_FORMAT = "{{.MemUsage}}|{{.CPUPerc}}"


class ContainerStats:
    """Peak memory and busiest CPU of a running container, sampled once a second."""

    def __init__(self, name: str):
        self.name, self.peak_mb, self.max_cpu, self._stop = name, 0.0, 0.0, threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(1):
            out = subprocess.run(
                ["docker", "stats", "--no-stream", "--format", STATS_FORMAT, self.name],
                capture_output=True, text=True,
            ).stdout.strip()  # fmt: skip
            try:
                memory, cpu = out.split("|")
                used = memory.split("/")[0].strip()
                scale = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
                number = float(used.rstrip("KMGiB"))
                self.peak_mb = max(self.peak_mb, number * scale[used[-3:]])
                self.max_cpu = max(self.max_cpu, float(cpu.rstrip("%")))
            except (ValueError, KeyError):
                continue

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> dict:
        self._stop.set()
        self._thread.join(5)
        killed = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.OOMKilled}} {{.RestartCount}}", self.name],
            capture_output=True, text=True,
        ).stdout.split()  # fmt: skip
        return {
            "peak_mb": round(self.peak_mb, 1),
            "max_cpu_percent": self.max_cpu,
            "oom_killed": killed[0] if killed else None,
            "restarts": killed[1] if killed else None,
        }


def timed(call) -> tuple[float, httpx2.Response]:
    started = time.perf_counter()
    response = call()
    return (time.perf_counter() - started) * 1000, response


def summary(samples: list[float]) -> dict:
    ordered = sorted(samples)
    return {
        "p50_ms": round(statistics.median(ordered), 1),
        "p95_ms": round(ordered[int(0.95 * (len(ordered) - 1))], 1),
    }


def until_ready(client: httpx2.Client, url: str) -> tuple[float, dict]:
    started = time.perf_counter()
    while True:
        body = client.get(url).raise_for_status().json()
        if body.get("status") != "preparing":
            return time.perf_counter() - started, body
        time.sleep(0.05)


def load(client: httpx2.Client, path: str, clients: int, total: int) -> dict:
    """`total` requests, `clients` at a time."""
    started = time.perf_counter()
    with ThreadPoolExecutor(clients) as pool:
        found = list(pool.map(lambda _: timed(lambda: client.get(path)), range(total)))
    elapsed = time.perf_counter() - started
    codes: dict[str, int] = {}
    for _, response in found:
        codes[str(response.status_code)] = codes.get(str(response.status_code), 0) + 1
    return summary([ms for ms, _ in found]) | {
        "requests_per_second": round(total / elapsed, 1),
        "codes": codes,
    }


def measure_file(client: httpx2.Client, project_id: str, source: Path) -> tuple[str, dict]:
    """One file from upload to report, as a user would wait for it."""
    ms, response = timed(
        lambda: client.post(
            f"/projects/{project_id}/uploads",
            content=source.read_bytes(),
            headers={"X-File-Name": source.name, "Content-Type": "text/csv"},
        )
    )
    dataset = response.raise_for_status().json()["id"]
    base = f"/datasets/{dataset}"
    found = {"upload_s": round(ms / 1000, 2)}
    found["preview_ready_s"] = round(until_ready(client, f"{base}/preview")[0], 2)
    found["profile_ready_s"] = round(until_ready(client, f"{base}/profile")[0], 2)
    for name, path, body in (
        ("analysis_s", f"{base}/analysis", {"operation": "aggregate", "group_by": [2],
                                            "measures": [{"fn": "sum", "column": 4}]}),
        ("report_s", f"{base}/reports", {"language": "en"}),
    ):  # fmt: skip
        ms, response = timed(lambda p=path, b=body: client.post(p, json=b))
        response.raise_for_status()
        found[name] = round(ms / 1000, 2)
    return dataset, found


def measure(client: httpx2.Client, sizes: list[str], folder: Path, repeats: int) -> dict:
    results: dict = {"files": {}, "latency": {}, "load": {}}
    project = client.post("/workspaces", json={"name": "Bench"}).raise_for_status().json()
    project = (
        client.post(f"/workspaces/{project['id']}/projects", json={"name": "Bench"})
        .raise_for_status()
        .json()
    )
    datasets = {}
    for size in sizes:
        source = bench_files.generate(folder, size)
        datasets[size], results["files"][size] = measure_file(client, project["id"], source)
        print(size, json.dumps(results["files"][size]), flush=True)

    small = f"/datasets/{datasets[sizes[0]]}"
    last = f"/datasets/{datasets[sizes[-1]]}"
    paths = {
        "me": "/me",
        "workspaces": "/workspaces",
        "datasets": "/datasets",
        "dataset": small,
        "overview": "/overview",
        "usage": "/usage",
        "history": "/analysis-runs",
        "preview_small": f"{small}/preview",
        "preview_sorted_large": f"{last}/preview?sort=4&order=desc",
        "profile_large": f"{last}/profile",
    }
    for label, path in paths.items():
        client.get(path).raise_for_status()  # warm: connections and caches as in a live server
        samples = [timed(lambda p=path: client.get(p)) for _ in range(repeats)]
        bad = {r.status_code for _, r in samples if r.status_code != 200}
        results["latency"][label] = summary([ms for ms, _ in samples]) | (
            {"unexpected": sorted(bad)} if bad else {}
        )
        print(label, json.dumps(results["latency"][label]), flush=True)

    for label, path in (("datasets", "/datasets"), ("preview", f"{last}/preview")):
        for clients in (1, 8, 32):
            found = load(client, path, clients, 300)
            results["load"][f"{label}_x{clients}"] = found
            print(label, clients, json.dumps(found), flush=True)
    body = {"operation": "summary", "columns": [4]}
    with ThreadPoolExecutor(8) as pool:
        burst = list(pool.map(lambda _: client.post(f"{last}/analysis", json=body), range(8)))
    codes = sorted(r.status_code for r in burst)
    results["load"]["analysis_burst_of_8"] = {str(c): codes.count(c) for c in set(codes)}
    print("analysis burst", results["load"]["analysis_burst_of_8"], flush=True)
    upload = bench_files.generate(folder, sizes[-1])
    content = upload.read_bytes()

    def send(_):
        return client.post(
            f"/projects/{project['id']}/uploads",
            content=content,
            headers={"X-File-Name": upload.name, "Content-Type": "text/csv"},
        )

    with ThreadPoolExecutor(8) as pool:
        burst = list(pool.map(send, range(8)))
    codes = sorted(r.status_code for r in burst)
    results["load"]["upload_burst_of_8"] = {str(c): codes.count(c) for c in set(codes)}
    print("upload burst", results["load"]["upload_burst_of_8"], flush=True)
    for response in burst:
        if response.status_code == 201:
            datasets[response.json()["id"]] = response.json()["id"]
    for dataset_id in datasets.values():
        client.delete(f"/datasets/{dataset_id}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--code", type=Path, default=REPO)
    parser.add_argument("--sizes", default="small,medium,large")
    parser.add_argument("--repeats", type=int, default=60)
    parser.add_argument("--max-mb", type=int, default=1500, help="stop the server above this")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--url", help="measure an API that is already running, e.g. a container")
    parser.add_argument("--container", help="with --url: the container whose memory is sampled")
    args = parser.parse_args()

    found = keys()
    secret, publishable = found["SECRET_KEY"], found["PUBLISHABLE_KEY"]
    admin_headers = {"apikey": secret, "Authorization": f"Bearer {secret}"}
    credentials = {"email": f"test-bench-{uuid4().hex}@example.test", "password": uuid4().hex}
    created = httpx2.post(
        f"{SUPABASE_URL}/auth/v1/admin/users",
        headers=admin_headers,
        json=credentials | {"email_confirm": True},
        timeout=20,
    ).raise_for_status()
    server = None
    with tempfile.TemporaryDirectory(prefix="dataanalix-bench-") as folder:
        try:
            token = httpx2.post(
                f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
                headers={"apikey": publishable},
                json=credentials,
                timeout=20,
            ).raise_for_status().json()["access_token"]  # fmt: skip
            raise_upload_limits(created.json()["id"])
            stats = None
            if args.url:
                base = args.url.rstrip("/")
                port = 0
                if args.container:
                    stats = ContainerStats(args.container)
                    stats.start()
            else:
                port = free_port()
                server = start_server(
                    args.code.resolve(), port, publishable, Path(folder) / "cache"
                )
                watch(server, port, args.max_mb)
                base = f"http://127.0.0.1:{port}"
            with httpx2.Client(
                base_url=f"{base}/api/v1",
                headers={"Authorization": f"Bearer {token}"},
                timeout=300,
                limits=httpx2.Limits(max_connections=64, max_keepalive_connections=64),
            ) as client:
                results = measure(client, args.sizes.split(","), Path(folder), args.repeats)
                results["server"] = stats.stop() if stats else process_usage(port)
                print("server", results["server"])
                client.post("/me/deletion", json={"confirm_email": credentials["email"]})
        finally:
            if server:
                server.terminate()
                server.wait(10)
            # A no-op when the account was already deleted through the API.
            httpx2.delete(
                f"{SUPABASE_URL}/auth/v1/admin/users/{created.json()['id']}",
                headers=admin_headers,
                timeout=20,
            )
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

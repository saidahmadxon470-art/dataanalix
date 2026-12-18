"""What a run cost in machine resources: peak memory of the model server, peak GPU memory,
hardware. Standard library only, sampled once a second; a figure that cannot be read is None."""

import ctypes
import os
import platform
import re
import shutil
import subprocess
import threading


def process_memory_mb(pid: int) -> float | None:
    """Current resident memory of one process (Windows working set, or Linux VmRSS)."""
    if os.name != "nt":
        try:
            with open(f"/proc/{pid}/status", encoding="utf-8") as status:
                for line in status:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1]) / 1024
        except OSError:
            return None
        return None

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peak_working_set",
                "working_set",
                "qpp",
                "qp",
                "qnpp",
                "qnp",
                "pagefile",
                "peak_pagefile",
            )  # fmt: skip
        ]

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)  # query limited information
    if not handle:
        return None
    try:
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        read = ctypes.windll.psapi.GetProcessMemoryInfo
        read.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        ok = read(handle, ctypes.byref(counters), counters.cb)
        return counters.working_set / 1024**2 if ok else None
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def parse_size_mb(text: str) -> float | None:
    """'1.5GiB' or '812.4MiB', as `docker stats` prints it."""
    units = {"B": 1 / 1024**2, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
    found = re.fullmatch(r"\s*([\d.]+)\s*([KMG]?i?B)\s*", text)
    if not found or found[2] not in units:
        return None
    return float(found[1]) * units[found[2]]


def container_memory_mb(name: str) -> float | None:
    """Memory a running container uses now."""
    try:
        out = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name],
            capture_output=True, text=True, timeout=15, check=True,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_size_mb(out.split("/")[0]) if out.strip() else None


def gpus() -> list[dict]:
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, check=True,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in out.strip().splitlines():
        name, total, used, driver = (part.strip() for part in line.split(","))
        found.append(
            {"name": name, "memory_mb": int(total), "used_mb": int(used), "driver": driver}
        )
    return found


def total_memory_mb() -> int | None:
    if os.name != "nt":
        try:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 1024**2
        except (ValueError, OSError):
            return None
    kilobytes = ctypes.c_ulonglong()
    ok = ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kilobytes))
    return kilobytes.value // 1024 if ok else None


def hardware() -> dict:
    return {
        "system": f"{platform.system()} {platform.release()}",
        "cpu": platform.processor() or platform.machine(),
        "logical_cpus": os.cpu_count(),
        "memory_mb": total_memory_mb(),
        "gpus": [{k: g[k] for k in ("name", "memory_mb", "driver")} for g in gpus()],
        "python": platform.python_version(),
    }


class Watch:
    """`with Watch(read) as seen:` then `seen.peak_memory_mb`, `seen.peak_gpu_memory_mb`.
    `read` returns the model's memory now; without it, this process is measured."""

    def __init__(self, read=None, every: float = 1.0):
        self.read = read or (lambda: process_memory_mb(os.getpid()))
        self.every = every
        self.peak_memory_mb: float | None = None
        self.peak_gpu_memory_mb: int | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def sample(self) -> None:
        memory = self.read()
        if memory is not None:
            self.peak_memory_mb = round(max(self.peak_memory_mb or 0, memory), 1)
        used = [g["used_mb"] for g in gpus()]
        if used:  # the whole card, including other programs on it
            self.peak_gpu_memory_mb = max(self.peak_gpu_memory_mb or 0, sum(used))

    def _loop(self) -> None:
        while not self._stop.wait(self.every):
            self.sample()

    def __enter__(self):
        self.sample()
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=15)
        self.sample()

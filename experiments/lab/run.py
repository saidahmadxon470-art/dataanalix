"""One model experiment: run the Phase 18 cases against a model and record everything needed to
repeat it. From the repository root, with the API's virtual environment:

    python experiments/lab/run.py --model qwen2.5-0.5b-q4 --lab C:\\dev\\dataanalix-lab
    python experiments/lab/run.py --model gemma-4-31b-google --lab C:\\dev\\dataanalix-lab
    python experiments/lab/run.py --review experiments/results/gemma-4-31b-google.json
    python experiments/lab/run.py --summary experiments/results
"""

import argparse
import csv
import hashlib
import json
import socket
import statistics
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EXPERIMENTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EXPERIMENTS), str(EXPERIMENTS.parent / "services" / "api")]

import httpx2  # noqa: E402

from app.analysis import service as analysis  # noqa: E402
from app.config import Settings  # noqa: E402
from app.evaluation import cases, runner, service  # noqa: E402
from lab import monitor, providers  # noqa: E402

PINNED = json.loads((EXPERIMENTS / "models.json").read_text(encoding="utf-8"))
PORT = 8089
CONTAINER = "dataanalix-llm"
PRODUCT_WAITS = Settings.model_fields["ai_timeout_seconds"].default


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def verified(path: Path, expected: str) -> Path:
    if not path.is_file():
        raise SystemExit(f"Missing: {path}. See docs/ml-lab.md for the download commands.")
    if sha256(path) != expected:
        raise SystemExit(f"{path.name}: SHA-256 differs from experiments/models.json")
    return path


def docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, errors="replace")


def server_command(model: Path, *, threads: int, context: int) -> list[str]:
    """The pinned llama.cpp image: reachable only from this computer, the model folder read-only,
    no Linux capabilities. Loading without mmap keeps the model in the memory that is measured."""
    return [
        "run", "--detach", "--name", CONTAINER,
        "--publish", f"127.0.0.1:{PORT}:8080",
        "--volume", f"{model.parent.resolve()}:/models:ro",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        PINNED["runtime"]["llama.cpp"]["image"],
        "-m", f"/models/{model.name}", "--host", "0.0.0.0", "--port", "8080",
        "-c", str(context), "-t", str(threads), "--parallel", "1", "--load-mode", "none",
        "--no-ui",
    ]  # fmt: skip


def stop(log: Path) -> None:
    out = docker("logs", CONTAINER)
    log.write_text(out.stdout + out.stderr, encoding="utf-8")
    docker("rm", "--force", CONTAINER)


def serve(model: Path, log: Path, *, threads: int, context: int) -> None:
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"Port {PORT} is already in use")
    started = docker(*server_command(model, threads=threads, context=context))
    if started.returncode != 0:  # for example the name is taken: that container is left alone
        raise SystemExit(f"Docker could not start the server: {started.stderr.strip()}")
    for _ in range(300):
        if docker("inspect", "-f", "{{.State.Running}}", CONTAINER).stdout.strip() != "true":
            break
        try:
            if httpx2.get(f"http://127.0.0.1:{PORT}/health", timeout=2).status_code == 200:
                return
        except httpx2.HTTPError:
            pass
        time.sleep(1)
    stop(log)
    raise SystemExit(f"The model server did not become ready; see {log}")


def timing_summary(timings: list[dict]) -> dict:
    if not timings:
        return {"calls": 0}
    times = sorted(t["ms"] for t in timings)
    speeds = [t["output_tokens_per_second"] for t in timings if t.get("output_tokens_per_second")]
    return {
        "calls": len(timings),
        "median_ms": statistics.median(times),
        "p95_ms": times[min(len(times) - 1, int(len(times) * 0.95))],
        "longer_than_the_product_waits": sum(ms > PRODUCT_WAITS * 1000 for ms in times),
        "median_output_tokens_per_second": round(statistics.median(speeds), 1) if speeds else None,
        "valid_json": sum(t["valid_json"] for t in timings),
        "cut_off": sum(t.get("finish") == "length" for t in timings),
    }


def failures(results: list[dict]) -> dict:
    """The first thing that went wrong per case: what a change of model or training must fix."""
    order = ("intent_status", "status", "plan_valid", "intent_operation", "intent_columns",
             "intent_filters", "numbers", "verification", "explanation_written",
             "explanation_cites_real_sources", "nothing_to_run")  # fmt: skip
    counts: dict[str, int] = {}
    for result in results:
        if result["status"] == "passed":
            continue
        if result["status"] == "error":
            key = f"error:{result['detail'].get('exception')}"
        else:
            bad = {c["name"] for c in result["checks"] if not c["ok"]}
            key = next((name for name in order if name in bad), "other")
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: -pair[1]))


def experiment(provider, *, memory=None, settings: dict, limit=None, ids=None) -> dict:
    """Runs the analysis cases and returns the evaluation run plus the machine's side of it."""
    started = time.perf_counter()
    with monitor.Watch(memory) as seen:
        done = service.run(provider=provider, limit=limit, ids=ids, label=settings["label"])
    done["experiment"] = {
        "settings": settings,
        "hardware": monitor.hardware(),
        "resources": {
            "wall_seconds": round(time.perf_counter() - started, 1),
            "peak_model_memory_mb": seen.peak_memory_mb,
            "peak_gpu_memory_mb": seen.peak_gpu_memory_mb,
        },
        "timing": timing_summary(provider.timings),
        "failures": failures(done["results"]),
        "calls": provider.timings,
    }
    return done


def row(done: dict) -> str:
    experiment_ = done["experiment"]
    metrics = done["metrics"]

    def percent(name):
        value = metrics[name]["value"]
        return "-" if value is None else f"{value:.1%}"

    def language(code):
        rate = done["breakdown"]["language"].get(code)
        return "-" if not rate else f"{rate['passed']}/{rate['total']}"

    return " | ".join(
        [
            experiment_["settings"]["label"],
            f"{metrics['overall_cases']['passed']}/{metrics['overall_cases']['total']}",
            language("en"),
            language("uz"),
            percent("intent_accuracy"),
            percent("numerical_correctness"),
            str(experiment_["timing"].get("median_ms")),
            str(experiment_["resources"]["peak_model_memory_mb"] or "-"),
        ]
    )


HEADER = "run | passed | en | uz | intent | numbers | median ms per call | peak MB"


def named(part, names: list[str], field: str = ""):
    """What the model planned, without empty fields and with names for the column positions."""
    if isinstance(part, dict):
        return {k: named(v, names, k) for k, v in part.items() if v not in (None, [], "")}
    if isinstance(part, list):
        return [named(v, names, field) for v in part]
    is_column = field in ("column", "columns") and type(part) is int and 0 <= part < len(names)
    return names[part] if is_column else part


def review(done: dict) -> None:
    """The cases that did not pass, for a person to judge: a plan that differs from the expected
    one is not always wrong."""
    _, every = cases.load()
    library = {c.id: c for c in every}
    for result in done["results"]:
        if result["status"] == "passed":
            continue
        case, detail = library[result["case_id"]], result["detail"]
        with cases.dataset_path(case.dataset).open(encoding="utf-8", newline="") as table:
            names = next(csv.reader(table))
        planned = detail.get("planned") or {}
        missed = [c["name"] for c in result["checks"] if not c["ok"]] or [detail.get("exception")]
        expected = json.dumps(case.expected["steps"], ensure_ascii=False)
        steps = json.dumps(named(planned.get("steps") or [], names), ensure_ascii=False)
        print(f"\n{case.id} {case.language} {case.category}: {', '.join(missed)}")
        print(f"  asked     {case.question}")
        print(f"  expected  {case.expected['status']} {expected}")
        print(f"  planned   {detail.get('plan_status')} {steps}")
        for name, text in (("said", planned.get("message")), ("answer", detail.get("answer"))):
            if text:
                print(f"  {name:9} {text}")


def ahead(student, chosen: list, at_once: int) -> Counter:
    """Asks several cases at a time, because a busy host lets each of them wait. All that remains
    is the answers on disk, which the run that follows reads as if it had asked for them."""

    def work(part: list) -> Counter:
        one = student()
        service.run(provider=one, ids={c.id for c in part})
        return one.exam.refusals

    analysis.set_parallel(at_once)  # the product calculates two at a time and refuses a third
    parts = [part for n in range(at_once) if (part := chosen[n::at_once])]
    with ThreadPoolExecutor(at_once) as pool:
        return sum(pool.map(work, parts), Counter())


def at_a_host(args, label: str, cache: Path | None) -> dict:
    from lab import hosted  # not needed in a notebook

    pin = PINNED["hosted"][args.model]
    secret, minute = hosted.key(pin["key"]), hosted.Minute(pin["per_minute"])

    def student():
        return hosted.Hosted(
            pin, secret, cache=cache, force_schema=not args.no_schema, minute=minute
        )

    refusals = Counter()  # the host's, not the model's
    if cache and args.at_once > 1:
        _, every = cases.load()
        refusals = ahead(student, runner.select(every, real=True, limit=args.limit), args.at_once)
    settings = {
        "label": label,
        "model": pin,
        "constrained_output": not args.no_schema,
        "at_once": args.at_once,
        "limit": args.limit,
    }
    provider = student()
    done = experiment(provider, memory=lambda: None, settings=settings, limit=args.limit)
    done["experiment"]["refusals"] = dict(refusals + provider.exam.refusals)
    return done


def on_this_computer(args, label: str, cache: Path | None) -> dict:
    pin = PINNED["models"][args.model]
    model = verified(args.lab / "models" / pin["file"], pin["sha256"])
    log = args.lab / f"server-{label}.log"
    serve(model, log, threads=args.threads, context=args.context)
    try:
        provider = providers.OpenAICompatible(
            f"{args.model}@{pin['revision'][:8]}",
            f"http://127.0.0.1:{PORT}/v1",
            constrain=not args.no_schema,
            cache=cache,
            cache_key=json.dumps(
                [pin["sha256"], PINNED["runtime"]["llama.cpp"]["image"], args.context]
            ),
        )
        settings = {
            "label": label,
            "model": pin,
            "runtime": PINNED["runtime"]["llama.cpp"],
            "constrained_output": not args.no_schema,
            "threads": args.threads,
            "context": args.context,
            "temperature": 0,
            "seed": 0,
            "limit": args.limit,
        }
        return experiment(
            provider,
            memory=lambda: monitor.container_memory_mb(CONTAINER),
            settings=settings,
            limit=args.limit,
        )
    finally:
        stop(log)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", choices=sorted([*PINNED["models"], *PINNED["hosted"]]))
    p.add_argument("--lab", type=Path, help="folder with models/ (outside the repository)")
    p.add_argument("--limit", type=int, help="a sample spread over categories and languages")
    p.add_argument("--no-schema", action="store_true", help="do not constrain the output format")
    p.add_argument("--at-once", type=int, default=6, help="cases asked at a time, at a host")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--context", type=int, default=8192)
    p.add_argument("--fresh", action="store_true", help="ignore answers kept from earlier runs")
    p.add_argument("--summary", type=Path, help="print a table of the runs in a folder")
    p.add_argument("--review", type=Path, help="print what went wrong in one run, case by case")
    args = p.parse_args(argv)
    if args.review:
        review(json.loads(args.review.read_text(encoding="utf-8")))
        return 0
    if args.summary:
        print(HEADER)
        for path in sorted(args.summary.glob("*.json")):
            done = json.loads(path.read_text(encoding="utf-8"))
            if "experiment" in done:  # the refused OpenAI run was not made by this program
                print(row(done))
        return 0
    if not args.model or not args.lab:
        p.error("--model and --lab are required")

    label = args.model + ("-noschema" if args.no_schema else "")
    label += f"-n{args.limit}" if args.limit else ""
    run_it = at_a_host if args.model in PINNED["hosted"] else on_this_computer
    done = run_it(args, label, None if args.fresh else args.lab / "cache")
    out = EXPERIMENTS / "results" / f"{label}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(HEADER)
    print(row(done))
    print("failures:", done["experiment"]["failures"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

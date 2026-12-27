"""The second exam: what the owners of shops ask, about tables like theirs (`experiments/shops`).

    python experiments/lab/shop_exam.py --model gemma-4-31b-google --lab C:\\dev\\dataanalix-lab
    python experiments/lab/shop_exam.py --model gemma-4-31b-google --lab ... --practice
    python experiments/lab/shop_exam.py --read experiments/results/shops-gemma-4-31b-google.json

The product answers as it would answer a person: its instructions, its search for names, its engine
and its checks. Where it asks which name is meant, the one who asked picks it. The shops are
invented, so a host that is free of charge may see them.
"""

import argparse
import asyncio
import hashlib
import json
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path

EXPERIMENTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EXPERIMENTS), str(EXPERIMENTS.parent / "services" / "api")]

from shops import judge  # noqa: E402

from app.ai.base import AIBadResponse, AIProviderError  # noqa: E402
from app.analysis import service as analysis  # noqa: E402
from app.analyst import matching, narrative, plan, planner, prompts  # noqa: E402
from app.analyst.service import _for_model, check_explanation  # noqa: E402
from app.evaluation import runner  # noqa: E402
from app.knowledge import context as knowledge  # noqa: E402
from lab import run  # noqa: E402

SHOPS = EXPERIMENTS / "shops"
CHECKS = ("passed", "numbers", "words", "letters")


class Exam:
    """The questions, and their tables read as an upload is."""

    def __init__(self, part: str, folder: Path):
        text = (SHOPS / f"{part}.json").read_text(encoding="utf-8")
        body = json.loads(text)
        self.part, self.version, self.questions = part, body["version"], body["questions"]
        self.today = date.fromisoformat(body["today"])
        self.setups = {
            shop: runner.Setup(title, folder, SHOPS / "tables" / f"{shop}.csv")
            for shop, title in body["shops"].items()
        }
        self.names = {shop: names_in(setup) for shop, setup in self.setups.items()}
        self.corpus = runner.starter_corpus()
        digest = hashlib.sha256(text.encode())
        for setup in self.setups.values():
            digest.update(setup.dataset["content_sha256"].encode())
        self.hash = digest.hexdigest()[:16]


def names_in(setup: runner.Setup) -> list[str]:
    """The names of the columns, and those in the cells."""
    tables = [table for at in range(len(setup.columns)) if (table := setup.look(at))]
    return [*setup.names, *(v for t in tables for values in t.names.values() for v in values)]


def answer(exam: Exam, ctx: runner.Context, question: dict) -> dict:
    """What the person sees, and how it came about: from the question to the words, as in
    `app.analyst.service`."""
    setup, asked_in = exam.setups[question["shop"]], question["question"]
    guidance = ctx.guidance(asked_in)
    raw = ctx.meter.ask(
        prompts.PLAN_SYSTEM,
        prompts.plan_user(setup.context, question.get("after", []), asked_in,
                          knowledge.for_prompt(guidance), exam.today),
        plan.PLAN_SCHEMA,
        "analysis_plan",
    )  # fmt: skip
    chosen = plan.parse(raw)
    built = planner.build(
        question=asked_in, chosen=chosen, dataset=setup.dataset, version="original", sheet=0,
        columns=setup.columns, stats=setup.stats, profile=bool(setup.profile), review=False,
        look=setup.look,
    )  # fmt: skip
    planned = run.named({k: v for k, v in raw.items() if k != "message"}, setup.names)
    seen = {"status": built["status"], "message": chosen.message, "planned": planned}
    if built["status"] != "ready":
        return seen
    steps, asked = built["steps"], built["choices"]
    if asked:
        others = matching.others_of(built["synonyms"])
        picks = [judge.pick(question, choice, setup.look, others) for choice in asked]
        seen["asked"] = [
            {"written": choice["written"], "offered": [o["label"] for o in choice["options"]],
             "picked": None if at is None else choice["options"][at]["label"]}
            for at, choice in zip(picks, asked, strict=True)
        ]  # fmt: skip
        if None in picks:
            return seen | {"status": "not offered"}
        steps = planner.confirmed(
            built, picks, sheet=0, columns=setup.columns, stats=setup.stats,
            profile=bool(setup.profile), look=setup.look,
        )  # fmt: skip
    seen["read"] = [
        {"written": name["written"], "found": name["found"]} for s in steps for name in s["names"]
    ]
    done = [runner.run_step(setup, step) for step in steps]
    seen["failed"] = [s["error_code"] for s in done if s["status"] != "succeeded"]
    seen["results"] = judge.shown(done)
    if not any(
        s["status"] == "succeeded" and s["verification"]["status"] != "failed" for s in done
    ):
        return seen | {"status": "no result"}
    results = [_for_model(s, told["counted"]) for s, told in zip(done, steps, strict=True)]
    try:
        raw = ctx.meter.ask(
            prompts.EXPLAIN_SYSTEM,
            prompts.explain_user(setup.context, asked_in, narrative.for_model(results),
                                 knowledge.for_prompt(guidance), built["objective"]),
            prompts.EXPLAIN_SCHEMA,
            "explanation",
        )  # fmt: skip
    except (AIBadResponse, ValueError):
        return seen | {"state": "unavailable"}
    told = [setup.context["dataset"], *results]
    parts, seen["state"] = check_explanation(raw, guidance, told, asked_in)
    if parts:
        return seen | {"text": f"{parts['answer']}\n{parts['method']}",
                       "assumptions": parts["assumptions"]}  # fmt: skip
    texts = [raw.get("answer"), raw.get("method"), *(raw.get("assumptions") or [])]
    seen["withheld"] = raw.get("answer")
    seen["not_in_results"] = narrative.unverified([str(t) for t in texts], told, asked_in)
    return seen


def one(exam: Exam, ctx: runner.Context, question: dict) -> dict:
    """One question, judged. `no answer` is the host's fault and is asked again next time; every
    other bad end is what a person would have got."""
    seen = {"message": "", "results": [], "text": None, "state": None}
    try:
        seen |= answer(exam, ctx, question)
    except (AIBadResponse, ValueError) as exc:
        seen |= {"status": "unreadable", "exception": type(exc).__name__}
    except AIProviderError as exc:
        seen |= {"status": "no answer", "exception": type(exc).__name__}
    except Exception as exc:  # one broken question never stops the others
        seen |= {"status": "broken", "exception": f"{type(exc).__name__}: {exc}"[:300]}
    kept = {k: question[k] for k in ("id", "shop", "about", "way", "question")}
    return kept | judge.judged(question, seen, exam.names[question["shop"]]) | seen


def sit(exam: Exam, student, *, at_once: int = 1, ids=None) -> tuple[list[dict], list]:
    """All the questions, several at a time: a busy host lets each of them wait. `student` makes one
    model for each who asks. Returns the results in the order of the exam, and the models."""
    chosen = [q for q in exam.questions if not ids or q["id"] in ids]
    analysis.set_parallel(at_once)  # the product calculates two at a time and refuses a third

    def work(part: list[dict]):
        model = student()
        with asyncio.Runner() as loop:
            meter = runner.Meter(model, loop.run)
            ctx = runner.Context(Path(), meter, None, exam.corpus)
            return [one(exam, ctx, question) for question in part], model

    parts = [part for n in range(at_once) if (part := chosen[n::at_once])]
    with ThreadPoolExecutor(max(1, len(parts))) as pool:
        done = list(pool.map(work, parts))
    order = {q["id"]: at for at, q in enumerate(chosen)}
    results = sorted((r for part, _ in done for r in part), key=lambda r: order[r["id"]])
    return results, [model for _, model in done]


def totals(results: list[dict]) -> dict:
    """Out of the questions that the host answered."""
    out = {}
    for way in (*judge.WAYS, None):
        some = [r for r in results if way in (None, r["way"]) and r["status"] != "no answer"]
        out[way or "all"] = {"of": len(some)} | {k: sum(r[k] for r in some) for k in CHECKS}
        out[way or "all"]["asked_for_a_name"] = sum(bool(r.get("asked")) for r in some)
    return out


def table(done: dict) -> str:
    lines = [f"{'':17} passed  numbers  words  letters  asked for a name"]
    for way, found in done["totals"].items():
        label = judge.WAYS.get(way, "together")
        lines.append(
            f"{label:17} {found['passed']:3}/{found['of']:<3} {found['numbers']:6}"
            f" {found['words']:7} {found['letters']:7} {found['asked_for_a_name']:8}"
        )
    return "\n".join(lines)


def written(done: dict) -> str:
    """One question a line below the totals: a run is read with --read, and compared with git."""
    lines = [json.dumps(r, ensure_ascii=False) for r in done["results"]]
    head = json.dumps(done | {"results": []}, ensure_ascii=False, indent=1)
    return head.replace('"results": []', '"results": [\n' + ",\n".join(lines) + "\n ]") + "\n"


def read(done: dict, missed: bool) -> None:
    """Every answer as the person got it, for reading one by one."""
    for r in done["results"]:
        if missed and r["passed"]:
            continue
        bad = [k for k in CHECKS[1:] if not r[k]]
        print(f"\n{r['id']} [{r['about']}] {'OK' if r['passed'] else 'MISSED: ' + ', '.join(bad)}")
        print(f"  asked      {r['question']}")
        steps = (r.get("planned") or {}).get("steps") or []
        for step in steps:
            shown = {k: v for k, v in step.items() if k not in ("title", "why")}
            print(f"  planned    {json.dumps(shown, ensure_ascii=False)}")
        for name in ("status", "exception", "failed", "message", "asked", "read", "state",
                     "not_in_results", "withheld", "text"):  # fmt: skip
            value = r.get(name)
            if value and value not in ("ready", "written"):
                print(f"  {name:10} {str(value).replace(chr(10), chr(10) + ' ' * 13)}")
        if r["results"]:
            few = ", ".join(f"{name or 'total'}: {number:,}" for name, number in r["results"][:6])
            print(f"  results    {few}")


def again(done: dict, exam: Exam) -> dict:
    """The kept answers of a run, judged by the rules as they are now."""
    asked = {q["id"]: q for q in exam.questions}
    for r in done["results"]:
        r |= judge.judged(asked[r["id"]], r, exam.names[r["shop"]])
    return done | {"totals": totals(done["results"])}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", choices=sorted(run.PINNED["hosted"]))
    p.add_argument("--lab", type=Path, help="where answers are kept (outside the repository)")
    p.add_argument("--practice", action="store_true", help="the questions for trying things out")
    p.add_argument("--no-schema", action="store_true", help="do not constrain the output format")
    p.add_argument("--at-once", type=int, default=6, help="questions asked at a time")
    p.add_argument("--label", default="", help="added to the name of the results")
    p.add_argument("--read", type=Path, help="print the answers of one run")
    p.add_argument("--missed", action="store_true", help="with --read: only those not passed")
    p.add_argument("--again", action="store_true", help="with --read: judge the answers again")
    args = p.parse_args(argv)
    if args.read:
        done = json.loads(args.read.read_text(encoding="utf-8"))
        if args.again:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                done = again(done, Exam(done["meta"]["exam"], Path(folder)))
            args.read.write_text(written(done), encoding="utf-8")
        print(table(done))
        read(done, args.missed)
        return 0
    if not args.model or not args.lab:
        p.error("--model and --lab are required")

    from lab import hosted

    pin = run.PINNED["hosted"][args.model]
    secret, minute = hosted.key(pin["key"]), hosted.Minute(pin["per_minute"])

    def student():
        return hosted.Hosted(
            pin, secret, cache=args.lab / "cache", force_schema=not args.no_schema, minute=minute
        )

    started = datetime.now(UTC)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        exam = Exam("practice" if args.practice else "exam", Path(folder))
        results, models = sit(exam, student, at_once=args.at_once)
    calls = [call for model in models for call in model.timings]
    done = {
        "meta": {
            "exam": exam.part, "version": exam.version, "hash": exam.hash,
            "today": exam.today.isoformat(), "model": pin, "constrained_output": not args.no_schema,
            "prompt_version": runner.prompt_version(), "engine_versions": runner.engine_versions(),
            "started_at": started.isoformat(), "finished_at": datetime.now(UTC).isoformat(),
        },
        "totals": totals(results),
        "timing": run.timing_summary(calls),
        "refusals": dict(sum((model.exam.refusals for model in models), Counter())),
        "results": results,
    }  # fmt: skip
    label = f"shops{'-practice' if args.practice else ''}-{args.model}"
    label += ("-noschema" if args.no_schema else "") + (f"-{args.label}" if args.label else "")
    out = EXPERIMENTS / "results" / f"{label}.json"
    out.write_text(written(done), encoding="utf-8")
    print(table(done))
    if left := sum(r["status"] == "no answer" for r in results):
        print(f"{left} questions got no answer from the host. The same command asks them again.")
    print(f"Written to {out}. Read the answers with --read.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

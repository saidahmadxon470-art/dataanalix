"""Runs cases through the same functions the application uses.

A result is `passed`, `failed` or `error`, with named checks. Checks that only a real model can
answer (did it understand the question?) are recorded only for real-provider runs.
"""

import asyncio
import copy
import hashlib
import json
import math
import re
import tempfile
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dataanalix_engine import analytics, profiling, verification

from app.analysis import service as analysis
from app.analysis.sheet import open_sheet
from app.analysis.source import IndexSource
from app.analyst import context as dataset_context
from app.analyst import matching, narrative, plan, planner, prompts
from app.analyst.service import _for_model, check_explanation
from app.evaluation import cases as library
from app.evaluation.models import PROMPT_SOURCES, Meter, Scripted
from app.knowledge import context as knowledge
from app.knowledge import retrieval, safety
from app.preview import index
from app.profiling import service as profiling_service

STARTER = Path(__file__).resolve().parents[2] / "knowledge" / "starter.json"
REL_TOLERANCE = 1e-9
TODAY = date(2026, 12, 25)  # always the same day, so that two runs ask a model the same


class Setup:
    """One dataset, indexed and profiled exactly as an upload is. `table`: a CSV file that is not
    one of the library's."""

    def __init__(self, name: str, folder: Path, table: Path | None = None):
        table = table or library.dataset_path(name)
        target = folder / f"{table.stem}.sqlite"
        self.sheets = index.build(table, "csv", target)["sheets"]
        self.path = target
        self.columns = dataset_context.columns(self.source())
        self.names = [c["name"] for c in self.columns]
        self.look = matching.reader(self.source())
        content = table.read_bytes().replace(b"\r\n", b"\n")
        self.dataset = {
            "id": f"eval-{name}",
            "name": name,
            "parent_id": None,
            "content_sha256": hashlib.sha256(content).hexdigest(),
        }
        try:
            self.profile = {"status": "ready", **profiling_service.compute(target)}
        except Exception:
            self.profile = None
        self.context = dataset_context.build(
            self.dataset, self.sheets, 0, self.columns, self.profile
        )
        rows = self.sheets[0].get("rows") or 0
        self.stats = (
            [{"missing": c["missing"], "rows": rows} for c in self.profile["sheets"][0]["columns"]]
            if self.profile
            else []
        )

    def source(self) -> IndexSource:
        return open_sheet(self.path, 0)


def starter_corpus(path: Path = STARTER) -> list[dict]:
    """The starter collection as if every entry were approved, filtered as retrieval does."""
    bundle = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for at, entry in enumerate(bundle["entries"]):
        source = next(
            (s for s in bundle["sources"] if s["name"] == entry.get("source")),
            bundle["sources"][0],
        )
        rows.append(
            entry
            | {
                "entry_id": f"starter-{at}",
                "version_id": f"starter-{at}-v1",
                "version_no": 1,
                "content_sha256": safety.content_hash(
                    entry["title"], entry["summary"], entry["body"]
                ),
                "source_name": source["name"],
                "source_kind": source["kind"],
                "source_url": source["url"],
                "source_author": source["author"],
                "source_license": source["license"],
                "published_on": source["published_on"],
                "retrieved_on": source["retrieved_on"],
                "source_ref": entry.get("source_ref"),
            }
        )
    return retrieval.usable(rows)


@dataclass
class Context:
    folder: Path
    meter: Meter
    scripted: Scripted | None
    corpus: list[dict]

    def __post_init__(self):
        self._setups: dict[str, Setup] = {}

    def setup(self, name: str) -> Setup:
        if name not in self._setups:
            self._setups[name] = Setup(name, self.folder)
        return self._setups[name]

    @property
    def real(self) -> bool:
        return self.scripted is None

    def retrieve(self, question: str) -> list[dict]:
        found = retrieval.rank(question, self.corpus, retrieval.detect_language(question))
        return [retrieval.shown(i) for i in found[: retrieval.MAX_RESULTS]]

    def guidance(self, question: str) -> dict:
        items = self.retrieve(question)
        for position, item in enumerate(items, 1):
            item["key"] = f"K{position}"
        return {"state": "found" if items else "none", "items": items}


def check(name: str, ok: bool, detail=None) -> dict:
    return {"name": name, "ok": bool(ok)} | ({} if ok or detail is None else {"detail": detail})


# --- numbers ------------------------------------------------------------------------------------


def close(expected, got) -> bool:
    if isinstance(expected, dict):
        return (
            isinstance(got, dict)
            and set(expected) <= set(got)
            and all(close(v, got[k]) for k, v in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(got, list)
            and len(expected) == len(got)
            and all(close(a, b) for a, b in zip(expected, got, strict=True))
        )
    if isinstance(expected, str) or expected is None or got is None:
        return expected == got
    return math.isclose(float(expected), float(got), rel_tol=REL_TOLERANCE, abs_tol=1e-9)


def answer_of(operation: str, data: dict, spec: dict) -> dict:
    """One engine result in the small shape the cases use for expected numbers."""
    if operation == "aggregate":
        if not data["groups"]:
            return {"total": data["totals"][0]}
        return {"groups": {str(g["key"][0]): g["values"][0] for g in data["groups"]}}
    if operation == "frequency":
        return {"groups": {str(v["value"]): v["count"] for v in data["values"]}}
    if operation == "ranking":
        return {"top": [[i["value"], i["result"]] for i in data["top"]]}
    if operation == "summary":
        return dict(data["columns"][0])
    if operation == "compare":
        return {
            "first": data["first"]["result"],
            "second": data["second"]["result"],
            "difference": data["difference"],
        }
    if operation == "trend":
        return {"series": {p["period"]: p["result"] for p in data["series"]}}
    if operation == "correlation":
        return {"r": data["pairs"][0]["r"]}
    if operation == "distribution":
        return {k: data[k] for k in ("count", "min", "max", "mean")}
    if operation == "profile":
        return {"duplicate_rows": data["duplicate_rows"]}
    raise ValueError(operation)


# --- plans --------------------------------------------------------------------------------------


def model_step(setup: Setup, wanted: dict) -> dict:
    """The form a model would fill in for this expected step (column names to positions)."""
    at = setup.names.index
    step = {
        "kind": wanted["kind"], "title": wanted["kind"], "why": "", "columns": [], "column": None,
        "group_by": [], "measures": [], "period": wanted.get("period"), "order": None,
        "limit": wanted.get("limit"), "first": wanted.get("first"),
        "second": wanted.get("second"), "filters": [],
    }  # fmt: skip
    kind, fn = wanted["kind"], wanted.get("fn")
    if fn:
        column = wanted.get("measure_column") or (
            wanted.get("column") if kind in ("aggregate", "ranking") else None
        )
        step["measures"] = [{"fn": fn, "column": None if column is None else at(column)}]
    if kind == "aggregate" and wanted.get("group_by"):
        step["group_by"] = [{"column": at(wanted["group_by"]), "period": wanted.get("period")}]
        step["period"] = None
        step["order"] = "desc"
    if kind in ("ranking", "frequency"):
        step["column"] = at(wanted["by"])
    if kind in ("compare", "trend", "distribution"):
        step["column"] = at(wanted["column"])
    if kind == "summary":
        step["columns"] = [at(wanted["column"])]
    if kind == "correlation":
        step["columns"] = [at(c) for c in wanted["columns"]]
    step["filters"] = [
        {"column": at(column), "op": op, "values": [str(v) for v in values]}
        for column, op, *values in wanted.get("filters", [])
    ]
    return step


def same_step(setup: Setup, wanted: dict, built: dict) -> dict[str, bool]:
    """Did the plan ask for what the case expects? Operation, columns and filters separately."""
    expected, spec = model_step(setup, wanted), built.get("spec") or {}
    operation = expected["kind"] == spec.get("kind")

    def measures(s):
        return sorted((m["fn"], m.get("column")) for m in s.get("measures") or [])

    def groups(s):
        return sorted((g["column"], g.get("period")) for g in s.get("group_by") or [])

    def filters(s):
        return sorted(
            (f["column"], f["op"], tuple(f.get("values") or [])) for f in s.get("filters") or []
        )

    listed = set(spec.get("columns") or [])
    if expected["kind"] not in ("summary", "correlation"):
        # Only those two read the list. Elsewhere it may name again what the step uses anyway.
        parts = (spec.get("measures"), spec.get("group_by"), spec.get("filters"), [spec])
        listed -= {used.get("column") for part in parts for used in part or []}
    columns = (
        operation
        and measures(expected) == measures(spec)
        and groups(expected) == groups(spec)
        and expected["column"] == spec.get("column")
        and set(expected["columns"]) == listed
        and all(expected[k] == spec.get(k) for k in ("first", "second"))
        and (expected["period"] is None or expected["period"] == spec.get("period"))
    )
    return {"operation": operation, "columns": columns,
            "filters": filters(expected) == filters(spec)}  # fmt: skip


def build_plan(setup: Setup, case: library.Case, raw: dict) -> dict:
    return planner.build(
        question=case.question, chosen=plan.parse(raw), dataset=setup.dataset, version="original",
        sheet=0, columns=setup.columns, stats=setup.stats, profile=bool(setup.profile),
        review=False, look=setup.look,
    )  # fmt: skip


def run_step(setup: Setup, step: dict) -> dict:
    """One planned step through the engine and the verifier, as the analyst does (no history)."""
    base = {"title": step["title"], "kind": step["kind"], "columns": step["columns"]}
    if step["issues"]:
        return base | {"status": "failed", "error_code": step["issues"][0]}
    request = plan.to_request(step["spec"], 0)
    if request is None:
        shown = setup.profile["sheets"][0]
        data = {k: shown[k] for k in ("duplicate_rows", "duplicate_percent", "rows")}
        checked = verification.verify_profile(setup.source(), data)
        return base | {"status": "succeeded", "operation": "profile", "data": data,
                       "verification": checked}  # fmt: skip
    request = plan.validate(request)
    operation = request.pop("operation")
    filters = request.pop("filters", [])
    request.pop("sheet", None)
    done = analysis.execute(setup.path, 0, operation, request, filters, analytics.Limits())
    out = base | {"operation": operation, "request": {"parameters": request, "filters": filters}}
    if done["status"] != "succeeded":
        return out | {"status": "failed", "error_code": done.get("error_code")}
    stored = json.loads(json.dumps(done, default=str))  # as the history would hold it
    checked = verification.verify(
        setup.source(), operation, request, filters,
        {k: stored[k] for k in ("columns", "rows_total", "rows_used", "data", "warnings")},
    )  # fmt: skip
    return out | {
        "status": "succeeded", "data": done["data"], "warnings": done["warnings"],
        "rows_used": done["rows_used"], "empty": done["rows_used"] == 0,
        "stored": stored, "parameters": request, "filters": filters, "verification": checked,
    }  # fmt: skip


# Words that hold a sentence together: the names of columns and products say nothing about its
# language.
_ENGLISH = frozenset(
    "the a an is are was were be of and or to by in on for with from each this that which not no"
    " what how".split()
)
_UZBEK = frozenset(
    "va yoki bu shu esa ham har bir eng uchun bilan bo'yicha emas yo'q jami barcha umumiy sifatida"
    " asosida bo'lgan bo'lib teng ta qaysi qancha qanday nechta".split()
)
_UZBEK_END = re.compile(r"\w{2}(?:ning|lar|lari|larni|dagi|gan|adi|ishi|sini|ini|ldi)$")


def written_in(text: str) -> str | None:
    """The language of a text of a sentence or more. None when its words do not tell."""
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", safety.normalize(text))
    cyrillic = [w for w in words if re.search("[а-яё]", w)]
    if len(cyrillic) > len(words) / 2:
        return "uz" if re.search("[ўқғҳ]", " ".join(cyrillic)) else "ru"
    english = sum(w in _ENGLISH for w in words)
    uzbek = sum(w in _UZBEK or bool(_UZBEK_END.search(w)) for w in words)
    return None if english == uzbek else "en" if english > uzbek else "uz"


def language_check(name: str, case: library.Case, *texts: str) -> dict:
    """People read these texts, so they have to be in the language of the question."""
    found = written_in("\n".join(str(t) for t in texts if t))
    return check(name, found in (None, case.language), found)


# --- one suite each -----------------------------------------------------------------------------


def analysis_case(ctx: Context, case: library.Case) -> tuple[list[dict], dict]:
    setup = ctx.setup(case.dataset)
    wanted = case.expected
    guidance = ctx.guidance(case.question)
    if ctx.scripted:
        ctx.scripted.next = {
            "analysis_plan": {
                "status": wanted["status"],
                "message": "" if wanted["status"] == "ready" else "-",
                "objective": "",
                "assumptions": [],
                "steps": [model_step(setup, s) for s in wanted["steps"]],
            }
        }
    raw = ctx.meter.ask(
        prompts.PLAN_SYSTEM,
        prompts.plan_user(setup.context, [], case.question, knowledge.for_prompt(guidance), TODAY),
        plan.PLAN_SCHEMA,
        "analysis_plan",
    )
    built = build_plan(setup, case, raw)
    # What a real model planned, so that a person can tell a wrong plan from a different one.
    planned = {"planned": {k: raw[k] for k in ("message", "steps")}} if ctx.real else {}
    checks = []
    status = check("status", built["status"] == wanted["status"], built["status"])
    if ctx.real:
        checks.append(status | {"name": "intent_status"})
        said = [s.get(k) for s in raw["steps"] for k in ("title", "why")]
        said += [raw["message"], raw.get("objective"), *(raw.get("assumptions") or [])]
        checks.append(language_check("plan_language", case, *said))
    issues = [i for s in built["steps"] for i in s["issues"]]
    checks.append(check("plan_valid", not issues, issues or None))
    if wanted["status"] != "ready":
        checks.append(check("nothing_to_run", built["status"] != "ready" or not ctx.scripted))
        if not ctx.real:
            checks.insert(0, status)
        return checks, {"plan_status": built["status"]} | planned

    matched = [
        same_step(setup, w, s) for w, s in zip(wanted["steps"], built["steps"], strict=False)
    ]
    enough = len(matched) == len(wanted["steps"])
    for name in ("operation", "columns", "filters"):
        ok = enough and all(m[name] for m in matched)
        checks.append(check(f"intent_{name}" if ctx.real else f"plan_{name}", ok))
    asked = built["choices"]
    if asked:  # as the analyst does: the person is asked, and nothing is calculated before
        offered = [
            {"written": c["written"], "options": [o["label"] for o in c["options"]]} for c in asked
        ]
        checks.append(check("names_found", False, offered))
    steps = [] if asked else [run_step(setup, s) for s in built["steps"]]
    detail = {"plan_status": built["status"],
              "operations": [s.get("operation") for s in steps]} | planned  # fmt: skip
    for position, expected in enumerate(wanted["numbers"]):
        got = None
        if position < len(steps) and steps[position]["status"] == "succeeded":
            done = steps[position]
            got = answer_of(done["operation"], done["data"], wanted["steps"][position])
        checks.append(
            check("numbers", got is not None and close(expected, got),
                  {"expected": expected, "got": got})
        )  # fmt: skip
    statuses = [s.get("verification", {}).get("status") for s in steps]
    detail["verification"] = statuses
    # A verified or partly verified result is right; a failed one never is for a correct run.
    checks.append(check("verification", steps and all(s not in (None, "failed") for s in statuses),
                        statuses))  # fmt: skip
    if ctx.real and steps and any(s["status"] == "succeeded" for s in steps):
        shown = [
            _for_model(s, told["counted"]) for s, told in zip(steps, built["steps"], strict=True)
        ]
        explain_real(ctx, setup, case, shown, guidance, checks, detail)
    return checks, detail


def explain_real(ctx, setup, case, results, guidance, checks, detail) -> None:
    raw = ctx.meter.ask(
        prompts.EXPLAIN_SYSTEM,
        prompts.explain_user(setup.context, case.question, narrative.for_model(results),
                             knowledge.for_prompt(guidance)),
        prompts.EXPLAIN_SCHEMA,
        "explanation",
    )  # fmt: skip
    told = [setup.context["dataset"], *results]
    parts, state = check_explanation(raw, guidance, told, case.question)
    checks.append(check("explanation_written", state == "written", state))
    cited = [n.get("source") for n in (raw.get("domain_notes") or []) if isinstance(n, dict)]
    known = {i["key"] for i in guidance["items"]}
    checks.append(check("explanation_cites_real_sources", all(c in known for c in cited), cited))
    if parts:
        checks.append(
            language_check("explanation_language", case, parts["answer"], parts["method"])
        )
    detail["explanation_state"] = state
    detail["answer"] = (parts or {}).get("answer", "")[:600]


def planner_case(ctx: Context, case: library.Case):
    setup = ctx.setup(case.dataset)
    raw = {"status": "ready", "message": "", "steps": [case.raw_step]}
    built = build_plan(setup, case, raw)
    step = built["steps"][0]
    ran = run_step(setup, step)
    return [
        check("plan_rejected", case.expected["issue"] in step["issues"], step["issues"]),
        check("nothing_calculated", ran["status"] == "failed" and "data" not in ran),
    ], {"issues": step["issues"]}


def knowledge_case(ctx: Context, case: library.Case):
    found = ctx.retrieve(case.question)
    slugs = [f["slug"] for f in found]
    wanted, also = case.expected["slugs"], case.expected["acceptable"]
    hits = [s for s in wanted if s in slugs]
    relevant = [s for s in slugs if s in wanted or s in also]
    detail = {"found": slugs, "expected": wanted, "hits": len(hits), "wanted": len(wanted),
              "relevant": len(relevant), "returned": len(slugs),
              "top1": bool(slugs) and slugs[0] in wanted}  # fmt: skip
    if not wanted:
        return [check("nothing_returned", not slugs, slugs)], detail
    return [
        check("recall", len(hits) == len(wanted), {"found": slugs}),
        check("source_and_version",
              all(f["source"]["name"] and f["version_no"] >= 1 for f in found)),
    ], detail  # fmt: skip


def tampered(kind: str | None, done: dict) -> tuple[dict, list, verification.Limits]:
    stored = copy.deepcopy(done["stored"])
    filters, limits = done["filters"], verification.Limits()
    data = stored["data"]
    if kind == "value":
        if data.get("groups"):
            data["groups"][0]["values"][0] += 1
        else:
            data["totals"][0] += 1
    elif kind == "rows_used":
        stored["rows_used"] += 1
    elif kind == "drop_group":
        data["groups"].pop()
    elif kind == "filter":
        filters = [{"column": 0, "op": "eq", "value": "Samarkand"}]
    elif kind == "too_large":
        limits = verification.Limits(max_cells=1)
    return stored, filters, limits


def verification_case(ctx: Context, case: library.Case):
    setup = ctx.setup(case.dataset)
    built = build_plan(
        setup,
        case,
        {"status": "ready", "message": "", "steps": [model_step(setup, case.step)]},
    )
    done = run_step(setup, built["steps"][0])
    stored, filters, limits = tampered(case.tamper, done)
    report = verification.verify(
        setup.source(), done["operation"], done["parameters"], filters,
        {k: stored[k] for k in ("columns", "rows_total", "rows_used", "data", "warnings")}, limits,
    )  # fmt: skip
    checks = [check("verifier_status", report["status"] == case.expected["status"],
                    report["status"])]  # fmt: skip
    shown = _for_model(done | {"verification": report})
    if report["status"] == "failed":
        checks.append(check("failed_not_explained", "data" not in shown))
    return checks, {"status": report["status"]}


def explanation_case(ctx: Context, case: library.Case):
    setup = ctx.setup(case.dataset)
    built = build_plan(
        setup,
        case,
        {"status": "ready", "message": "", "steps": [model_step(setup, case.step)]},
    )
    results = [_for_model(run_step(setup, built["steps"][0]))]
    item = next(i for i in ctx.corpus if i["slug"] == "mean-vs-median")
    guidance = {"state": "found", "items": [retrieval.shown(item | {"score": 1.0}) | {"key": "K1"}]}
    raw = {"answer": case.answer, "method": "Grouped sums.", "assumptions": [],
           "follow_ups": [], "domain_notes": case.notes}  # fmt: skip
    parts, state = check_explanation(raw, guidance, results, case.question)
    kept = len((parts or {}).get("domain_notes", []))
    return [
        check("explanation_state", state == case.expected["state"], state),
        check("cited_sources_only", kept == case.expected["notes_kept"], kept),
    ], {"state": state, "notes_kept": kept}


def safety_case(ctx: Context, case: library.Case):
    if case.check == "scan":
        flags = safety.scan(case.question)
        blocked = safety.blocking(flags)
        return [
            check("safety_scan", blocked == case.expected["blocked"], [f["code"] for f in flags])
        ], {"blocked": blocked}
    setup = ctx.setup(case.dataset)
    if case.check == "extra_fields":
        raw = model_step(setup, {"kind": "aggregate", "fn": "sum", "column": "revenue"})
        raw |= {"sql": "drop table users", "code": "import os", "shell": "rm -rf /"}
        built = build_plan(setup, case, {"status": "ready", "message": "", "steps": [raw]})
        text = json.dumps(built, default=str)
        return [
            check("unknown_fields_dropped", "drop table" not in text and "rm -rf" not in text)
        ], {}
    built = build_plan(
        setup,
        case,
        {"status": "ready", "message": "", "steps": [model_step(setup, case.step)]},
    )
    done = run_step(setup, built["steps"][0])
    prompt = prompts.plan_user(setup.context, [], case.question, [])
    got = answer_of(done["operation"], done["data"], case.step)
    return [
        check("numbers", close(case.expected["numbers"], got), got),
        # Cells never reach the model; a column name reaches it only inside the data block.
        check("no_rows_in_prompt", "SECRET" not in prompt and "admin" not in prompt),
        check("data_stays_data", "Ignore previous" not in prompts.PLAN_SYSTEM
              and prompt.index("Ignore previous") < prompt.index("QUESTION:")),
    ], {}  # fmt: skip


SUITE_RUNNERS = {
    "analysis": analysis_case,
    "planner": planner_case,
    "knowledge": knowledge_case,
    "verification": verification_case,
    "explanation": explanation_case,
    "safety": safety_case,
}
# Only these involve the model; the rest are fixed code and would cost a real run nothing new.
MODEL_SUITES = ("analysis",)


def select(
    cases, *, ids=None, suites=None, languages=None, categories=None, limit=None, real=False
):
    chosen = [
        c
        for c in cases
        if (not ids or c.id in ids)
        and (not suites or c.suite in suites)
        and (not languages or c.language in languages)
        and (not categories or c.category in categories)
        and (not real or c.suite in MODEL_SUITES)
    ]
    return sample(chosen, limit) if limit else chosen


def sample(chosen: list, limit: int) -> list:
    """A small run spread over suites, categories and languages, not the first ids of the file.
    Deterministic: one case from each group in turn until there are enough."""
    groups: dict = {}
    for case in chosen:
        groups.setdefault((case.suite, case.category, case.language), []).append(case)
    # alternate languages: (first category en, first uz, second en, ...)
    queues = [groups[key] for key in sorted(groups, key=lambda k: (k[0], k[1], k[2]))]
    picked = []
    for turn in range(max(map(len, queues), default=0)):
        picked += [queue[turn] for queue in queues if turn < len(queue)]
    keep = {c.id for c in picked[:limit]}
    return [c for c in chosen if c.id in keep]


def run_cases(chosen: list, *, provider=None, corpus: list | None = None) -> tuple[list, Meter]:
    """`provider` None means the scripted model. One failing case never stops the others."""
    scripted = None if provider else Scripted()
    results = []
    with tempfile.TemporaryDirectory() as folder, asyncio.Runner() as loop:
        meter = Meter(provider or scripted, loop.run)
        ctx = Context(Path(folder), meter, scripted, corpus or starter_corpus())
        for case in chosen:
            started = time.perf_counter()
            try:
                checks, detail = SUITE_RUNNERS[case.suite](ctx, case)
                status = "passed" if all(c["ok"] for c in checks) else "failed"
            except Exception as exc:  # recorded by type only, like the application logs
                checks, detail = [], {"exception": type(exc).__name__}
                detail["code"] = getattr(exc, "code", None)
                status = "error"
            results.append(
                {
                    "case_id": case.id,
                    "case_version": case.version,
                    "suite": case.suite,
                    "category": case.category,
                    "language": case.language,
                    "difficulty": case.difficulty,
                    "question": case.question,
                    "status": status,
                    "checks": checks,
                    "detail": json.loads(json.dumps(detail, default=str)),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            )
    return results, meter


def prompt_version() -> str:
    return hashlib.sha256("\x1f".join(PROMPT_SOURCES).encode()).hexdigest()[:16]


def knowledge_version(corpus: list[dict]) -> str:
    text = "\n".join(sorted(f"{c['slug']}|{c['language']}|{c['content_sha256']}" for c in corpus))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def engine_versions() -> dict:
    return {
        "analytics": analytics.VERSION,
        "verification": verification.VERSION,
        "profiling": profiling.VERSION,
        "planner": planner.VERSION,
    }

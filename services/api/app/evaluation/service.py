"""A whole run (with its provenance), and its storage for the administrators' screen."""

import hashlib
import json
from datetime import UTC, datetime

from app.ai.base import AIProvider
from app.db.database import Session
from app.errors import NotFound
from app.evaluation import cases as library
from app.evaluation import runner, scoring
from app.evaluation.models import estimated_cost
from app.knowledge import service as knowledge_service
from app.models import Principal


def run(
    *,
    provider: AIProvider | None = None,
    label: str = "",
    prices: tuple[float | None, float | None] = (None, None),
    corpus: list | None = None,
    **selection,
) -> dict:
    version, every = library.load()
    chosen = runner.select(every, real=provider is not None, **selection)
    if not chosen:
        raise ValueError("No case matches that selection")
    corpus = corpus or runner.starter_corpus()
    started = datetime.now(UTC)
    results, meter = runner.run_cases(chosen, provider=provider, corpus=corpus)
    meta = {
        "label": label,
        "mode": "real" if provider else "scripted",
        "provider": meter.provider.name,
        "model": meter.model,
        "prompt_version": runner.prompt_version(),
        "dataset_version": version,
        "dataset_hash": library.content_hash(),
        "knowledge_version": runner.knowledge_version(corpus),
        "engine_versions": runner.engine_versions(),
        "config": {k: sorted(v) if isinstance(v, set) else v for k, v in selection.items() if v},
        "usage": {
            "calls": meter.calls,
            "input_tokens": meter.input_tokens,
            "output_tokens": meter.output_tokens,
            "estimated_cost_usd": estimated_cost(meter, *prices) if provider else None,
        },
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "digest": hashlib.sha256(scoring.digest_input(results).encode()).hexdigest()[:16],
    }
    return {"meta": meta, "results": results} | scoring.report(results)


def store(db: Session, actor: Principal, done: dict):
    """Appends a run and its results. Nothing stored here is ever changed."""
    knowledge_service.require_admin(db)
    meta = done["meta"]
    summary = {k: done[k] for k in ("metrics", "breakdown", "errors", "performance", "thresholds")}
    totals = done["metrics"]["overall_cases"]
    with db.writer():
        row = db.one(
            "insert into public.evaluation_runs (created_by, label, mode, provider, model,"
            " dataset_version, passed, total, meta, summary, started_at, finished_at) values"
            " (:actor, :label, :mode, :provider, :model, :dataset, :passed, :total,"
            " cast(:meta as jsonb), cast(:summary as jsonb), :started, :finished) returning id",
            actor=actor.user_id,
            label=meta["label"][:120],
            mode=meta["mode"],
            provider=meta["provider"],
            model=meta["model"],
            dataset=meta["dataset_version"],
            passed=totals["passed"],
            total=totals["total"],
            meta=json.dumps(meta),
            summary=json.dumps(summary),
            started=meta["started_at"],
            finished=meta["finished_at"],
        )
        for r in done["results"]:
            db.all(
                "insert into public.evaluation_results (run_id, case_id, case_version, suite,"
                " category, language, difficulty, question, status, checks, detail,"
                " duration_ms) values (:run, :case, :version, :suite, :category, :language,"
                " :difficulty, :question, :status, cast(:checks as jsonb),"
                " cast(:detail as jsonb), :duration)",
                run=row["id"],
                case=r["case_id"],
                version=r["case_version"],
                suite=r["suite"],
                category=r["category"],
                language=r["language"],
                difficulty=r["difficulty"],
                question=r["question"][:1000],
                status=r["status"],
                checks=json.dumps(r["checks"], default=str),
                detail=json.dumps(r["detail"], default=str),
                duration=r["duration_ms"],
            )
    return row["id"]


RUN_COLUMNS = (
    "id, label, mode, provider, model, dataset_version, passed, total, started_at, finished_at"
)


def list_runs(db: Session, *, mode=None, model=None, limit=50, offset=0) -> dict:
    knowledge_service.require_admin(db)
    where, values = [], {}
    if mode:
        where.append("mode = :mode")
        values["mode"] = mode
    if model:
        where.append("model = :model")
        values["model"] = model
    clause = f" where {' and '.join(where)}" if where else ""
    total = db.one(f"select count(*) as n from public.evaluation_runs{clause}", **values)["n"]
    items = db.all(
        f"select {RUN_COLUMNS} from public.evaluation_runs{clause}"
        " order by started_at desc, id limit :limit offset :offset",
        **values,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def get_run(db: Session, run_id) -> dict:
    knowledge_service.require_admin(db)
    row = db.one(
        f"select {RUN_COLUMNS}, meta, summary from public.evaluation_runs where id = :id",
        id=run_id,
    )
    if row is None:
        raise NotFound("Evaluation run")
    return dict(row)


RESULT_COLUMNS = (
    "case_id, case_version, suite, category, language, difficulty, question, status, checks,"
    " detail, duration_ms"
)


def results(db: Session, run_id, **filters) -> list[dict]:
    """Filters: status, language, category, suite."""
    get_run(db, run_id)
    where, values = ["run_id = :run"], {"run": run_id}
    for name in ("status", "language", "category", "suite"):
        value = filters.get(name)
        if value == "not_passed" and name == "status":
            where.append("status <> 'passed'")
        elif value:
            where.append(f"{name} = :{name}")  # the name comes from this list, not the caller
            values[name] = value
    return [
        dict(r)
        for r in db.all(
            f"select {RESULT_COLUMNS} from public.evaluation_results"
            f" where {' and '.join(where)} order by case_id limit 1000",
            **values,
        )
    ]


def stored_run(db: Session, run_id) -> dict:
    """One stored run in the shape `scoring.compare` and the export read."""
    row = get_run(db, run_id)
    return {"meta": row["meta"], "results": results(db, run_id)} | row["summary"]

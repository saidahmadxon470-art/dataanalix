"""The evaluation command line (run from services/api).

python -m app.evaluation list
python -m app.evaluation run --out run.json
python -m app.evaluation run --suite knowledge --language uz
python -m app.evaluation run --case analysis-001
python -m app.evaluation compare base.json other.json
python -m app.evaluation run --store --user <admin user id>
python -m app.evaluation run --real --limit 5 --confirm-cost      (spends API credit)
"""

import argparse
import json
import sys
from pathlib import Path
from uuid import UUID

from app.ai.registry import create_provider
from app.config import get_settings
from app.db.database import Database
from app.evaluation import cases as library
from app.evaluation import scoring, service
from app.evaluation.models import Recorder
from app.models import Principal
from app.schemas.common import Language

REAL_DEFAULT, REAL_MAXIMUM = 5, 30


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.evaluation", description="AI evaluation")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("run", "list"):
        s = sub.add_parser(name)
        s.add_argument("--case", action="append", dest="ids")
        s.add_argument("--suite", action="append", dest="suites", choices=library.SUITES)
        s.add_argument("--language", action="append", dest="languages", choices=Language.__args__)
        s.add_argument("--category", action="append", dest="categories")
        s.add_argument("--limit", type=int)
    run = sub.choices["run"]
    run.add_argument("--label", default="")
    run.add_argument("--out", type=Path, help="write the whole run as JSON")
    run.add_argument("--store", action="store_true", help="save to the database")
    run.add_argument("--user", type=UUID, help="the knowledge administrator storing the run")
    run.add_argument("--real", action="store_true", help="use the configured AI provider")
    run.add_argument("--confirm-cost", action="store_true")
    run.add_argument(
        "--max-requests", type=int, help="hard limit on paid requests (default 2 per case)"
    )
    run.add_argument("--input-price", type=float, help="USD per million input tokens")
    run.add_argument("--output-price", type=float, help="USD per million output tokens")
    compare = sub.add_parser("compare")
    compare.add_argument("base", type=Path)
    compare.add_argument("other", type=Path)
    return p


def real_provider(args):
    """A real run is small and deliberate. The key is read from the server settings only."""
    if not args.confirm_cost:
        raise SystemExit("A real run costs money: add --confirm-cost.")
    args.limit = args.limit or REAL_DEFAULT
    if not 1 <= args.limit <= REAL_MAXIMUM:
        raise SystemExit(f"A real run takes 1 to {REAL_MAXIMUM} cases.")
    settings = get_settings()
    if settings.ai_provider == "none":
        raise SystemExit("Set AI_PROVIDER and what it needs first (docs/ai.md).")
    # No automatic retries: every paid request is one the operator approved and can count.
    settings = settings.model_copy(update={"ai_max_retries": 0})
    return Recorder(
        create_provider(settings.ai_provider, settings), args.max_requests or 2 * args.limit
    )


def show(done: dict) -> None:
    meta = done["meta"]
    print(f"{meta['mode']} run, model {meta['model']}, dataset {meta['dataset_version']}")
    for name, m in done["metrics"].items():
        value = "not measured" if m["value"] is None else f"{m['value']:.1%}"
        print(f"  {name:26} {value:>12}  ({m['passed']}/{m['total']})")
    for t in done["thresholds"]:
        if t["ok"] is False:
            print(f"  BELOW THRESHOLD: {t['metric']} {t['value']} < {t['minimum']}")
    for r in done["results"]:
        if r["status"] != "passed":
            failed = ", ".join(c["name"] for c in r["checks"] if not c["ok"])
            print(f"  {r['status']}: {r['case_id']} [{failed}] {r['question'][:70]}")
    if meta["mode"] == "scripted":
        print("Scripted model: this measures the product's own code, NOT a real model's accuracy.")
    else:
        usage = meta["usage"]
        cost = usage["estimated_cost_usd"]
        print(
            f"Calls {usage['calls']}, tokens {usage['input_tokens']} in /"
            f" {usage['output_tokens']} out, estimated cost"
            f" {'unknown (no prices given)' if cost is None else f'${cost}'}"
        )


def store(done: dict, user: UUID) -> None:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("DATABASE_URL is not set.")
    database = Database(settings.database_url.get_secret_value(), 1)
    actor = Principal(user_id=user)
    try:
        with database.session(actor) as db:
            print(f"stored run {service.store(db, actor, done)}")
    finally:
        database.close()


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    if args.command == "compare":
        base, other = (json.loads(p.read_text(encoding="utf-8")) for p in (args.base, args.other))
        result = scoring.compare(base, other)
        print(json.dumps(result, indent=1))
        return 1 if result["regressed"] else 0
    selection = {
        k: set(v) if (v := getattr(args, k)) else None
        for k in ("ids", "suites", "languages", "categories")
    } | {"limit": args.limit}
    if args.command == "list":
        _, every = library.load()
        for c in service.runner.select(every, **selection):
            print(f"{c.id:18} {c.language} {c.category:18} {c.question[:70]}")
        return 0
    if args.store and not args.user:
        raise SystemExit("--store needs --user <admin user id>")
    provider = None
    if args.real:
        provider = real_provider(args)
        selection["limit"] = args.limit
    done = service.run(
        provider=provider,
        label=args.label,
        prices=(args.input_price, args.output_price),
        **selection,
    )
    show(done)
    if isinstance(provider, Recorder):
        done["calls"] = provider.calls
    if args.out:
        args.out.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.store:
        store(done, args.user)
    return 1 if any(t["ok"] is False for t in done["thresholds"]) else 0


if __name__ == "__main__":
    sys.exit(main())

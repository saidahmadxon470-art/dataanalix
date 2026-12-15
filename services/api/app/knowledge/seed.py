"""Loads a knowledge file for review:  python -m app.knowledge.seed --user <admin user id>

The entries land as drafts, or as pending review when they pass the checks. They are NOT
approved: someone with a review role approves them in the management screen. `--approve` lets the
named administrator approve what was loaded in the same run (use it only after reading the file);
it records that person as the reviewer, and needs KNOWLEDGE_SELF_APPROVAL=true because the same
person is author and reviewer.
"""

import argparse
import json
import sys
from pathlib import Path
from uuid import UUID

from app.config import get_settings
from app.db.database import Database
from app.knowledge import service
from app.models import Principal
from app.schemas.knowledge import ImportBundle

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "knowledge" / "starter.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--user", required=True, type=UUID, help="id of a knowledge administrator")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--approve", action="store_true", help="also approve what was loaded")
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.database_url is None:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2
    if args.approve and not settings.knowledge_self_approval:
        print("--approve needs KNOWLEDGE_SELF_APPROVAL=true.", file=sys.stderr)
        return 2
    bundle = ImportBundle.model_validate(json.loads(args.file.read_text(encoding="utf-8")))
    principal = Principal(user_id=args.user)
    database = Database(settings.database_url.get_secret_value(), 2)
    try:
        with database.session(principal) as db, db.writer():
            service.require_admin(db)
            report = service.import_bundle(db, principal, bundle.model_dump(mode="json"))
            approved = 0
            if args.approve:
                pending = db.all(
                    "select v.id from public.knowledge_versions v where v.status = 'pending_review'"
                    " and v.created_by = :user order by v.created_at",
                    user=principal.user_id,
                )
                for row in pending:
                    service.approve(  # noqa: E501
                        db, principal, row["id"], "Starter collection read and approved"
                    )
                    approved += 1
    finally:
        database.close()
    print(f"created {report['created']}, skipped {len(report['skipped'])}, approved {approved}")
    for item in report["skipped"]:
        print(f"  skipped {item['slug']}: {item['code']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

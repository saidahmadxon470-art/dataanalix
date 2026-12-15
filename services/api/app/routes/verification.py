from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.dependencies import AccessToken, DbSession, get_database, get_principal
from app.models import Principal
from app.routes.preview import indexed_file
from app.schemas.common import Listing
from app.schemas.verification import Verification
from app.services import analysis_runs
from app.verification import service

router = APIRouter(tags=["verification"])
Caller = Annotated[Principal, Depends(get_principal)]


def shown(row: dict, changed: bool = False) -> dict:
    """A stored verification as the API shows it. A changed result is a failure, not a pass."""
    if changed and row["status"] != "failed":
        row = row | {"status": "failed", "reason": "result_changed_since_verification"}
    return row | {"changed_since": changed}


@router.post(
    "/analysis-runs/{run_id}/verify",
    response_model=Verification,
    status_code=201,
    operation_id="verifyAnalysisRun",
)
def verify_run(run_id: UUID, request: Request, principal: Caller, token: AccessToken):
    """Checks a stored run again, from the file, and records the outcome. Changes nothing else."""
    database = get_database(request)
    with database.session(principal) as db:
        run = analysis_runs.get(db, run_id)  # 404 for anyone else's
    database, dataset, build = indexed_file(request, principal, token, run["dataset_id"])
    report = service.verify_run(
        database, principal, request.app.state.previews, build, dataset, run_id,
        seconds=request.app.state.settings.analysis_max_seconds,
    )  # fmt: skip
    with database.session(principal) as db, db.writer():
        saved = service.store(
            db, dataset, report, run_id=run_id, message_id=None, plan_step=None,
            operation=run["operation"], subject="run",
        )  # fmt: skip
        row = service.get(db, saved["id"])
    return shown(row)


@router.get(
    "/analysis-runs/{run_id}/verifications",
    response_model=Listing[Verification],
    operation_id="listRunVerifications",
)
def list_verifications(run_id: UUID, db: DbSession):
    """Every verification of a run, newest first; the newest says if the result changed since."""
    analysis_runs.get(db, run_id)  # 404 for anyone else's
    rows = service.history(db, run_id)
    items = []
    for position, row in enumerate(rows):
        changed = position == 0 and service.integrity(db, run_id, row["result_sha256"]) is False
        items.append(shown(row, changed))
    return {"items": items, "limit": 20, "offset": 0, "total": len(items)}

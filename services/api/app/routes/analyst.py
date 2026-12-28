from typing import Annotated
from uuid import UUID

from dataanalix_engine import analytics
from fastapi import APIRouter, Depends, Query, Request, Response

from app.analyst import service as analyst
from app.dependencies import (
    AccessToken,
    DbSession,
    PageParams,
    get_database,
    get_meter,
    get_principal,
)
from app.errors import AnalystRejected
from app.models import Principal
from app.routes.preview import indexed_file
from app.routes.verification import shown
from app.schemas.analyst import (
    AskQuestion,
    AskResponse,
    Conversation,
    ConversationListItem,
    RunPlan,
    StartConversation,
)
from app.schemas.common import Listing
from app.services import conversations
from app.usage.meter import ANALYSIS
from app.verification import service as verifying

router = APIRouter(tags=["analyst"])
Caller = Annotated[Principal, Depends(get_principal)]


def _verification(step: dict, row: dict, run: dict | None, checked: dict) -> dict | None:
    """The newest verification of a step. A result stored differently since is not verified."""
    key = str(step["run_id"]) if step.get("run_id") else f"{row['id']}:{step.get('n')}"
    record = checked.get(key)
    if not record or step.get("status") != "succeeded":
        return None
    changed = bool(
        run
        and record["result_sha256"]
        and verifying.result_hash(run["result"]) != record["result_sha256"]
    )
    return shown(record, changed)


def _message(row: dict, runs: dict, checked: dict) -> dict:
    meta = row["metadata"] or {}
    answer = None
    if row["role"] == "assistant" and meta.get("status"):
        steps, statuses = [], []
        planned = {s.get("n"): s for s in (meta.get("plan") or {}).get("steps", [])}
        for step in meta.get("steps", []):
            run = runs.get(str(step.get("run_id")))
            verification = _verification(step, row, run, checked)
            if step.get("status") == "succeeded":  # an older answer has nothing checked
                statuses.append(verification["status"] if verification else "unverified")
            result = None
            if run and run["status"] == "succeeded" and run["result"]:
                result = {
                    "data": run["result"].get("data"),
                    "columns": run["result"].get("columns", []),  # the data has only positions
                    "warnings": run["warnings"],
                    "rows_used": run["result"].get("rows_used"),
                    "rows_total": run["result"].get("rows_total"),
                }
            if result and step.get("operation") == "rows" and step.get("data"):
                result["data"] = step["data"]
            elif step.get("operation") == "profile":
                result = {"data": step.get("data")}
            told = planned.get(step.get("n"), {})  # an older answer has its `names` itself
            steps.append(
                {"names": told.get("names", []), "counted": told.get("counted")}
                | {k: v for k, v in step.items() if k != "data"}
                | {"result": result, "verification": verification}
            )
        answer = meta | {"steps": steps, "verification_status": verifying.overall(statuses)}
    return {
        "id": row["id"],
        "role": row["role"],
        "content": row["content"],
        "created_at": row["created_at"],
        "answer": answer,
    }


def _plan_states(rows: list[dict]) -> dict[str, str]:
    """A plan waits only while it is the last thing said; once answered it is 'run'."""
    answered = {
        (r["metadata"] or {}).get("plan_message_id") for r in rows if r["role"] == "assistant"
    }
    states = {}
    for position, row in enumerate(rows):
        if row["role"] == "assistant" and (row["metadata"] or {}).get("status") == "plan":
            key = str(row["id"])
            last = position == len(rows) - 1
            states[key] = "run" if key in answered else "awaiting" if last else "skipped"
    return states


def _with_results(db, rows: list[dict], context: list[dict] | None = None) -> list[dict]:
    ids = [
        s["run_id"] for r in rows for s in (r["metadata"] or {}).get("steps", []) if s.get("run_id")
    ]
    runs = conversations.run_results(db, ids)
    checked = verifying.latest(
        db, run_ids=ids, message_ids=[r["id"] for r in rows if r["role"] == "assistant"]
    )
    states = _plan_states(context if context is not None else rows)
    out = [_message(r, runs, checked) for r in rows]
    for item in out:
        answer = item["answer"]
        if answer and answer.get("plan"):
            answer["plan"] = answer["plan"] | {"state": states.get(str(item["id"]))}
    return out


def _ask(
    request: Request, principal: Principal, token: str, dataset_id: UUID, conversation,
    sheet: int | None, question: str, review: bool = False,
) -> dict:  # fmt: skip
    database, dataset, build = indexed_file(request, principal, token, dataset_id)
    settings = request.app.state.settings
    # Counted as one analysis only if something was calculated (not a question back or a plan).
    with get_meter(request).charge(
        principal, ANALYSIS, workspace_id=dataset["workspace_id"], metadata={"via": "analyst"}
    ) as charge:
        done = analyst.ask(
            database=database,
            ai=request.app.state.ai,
            cache=request.app.state.previews,
            build=build,
            principal=principal,
            dataset=dataset,
            conversation=conversation,
            sheet=sheet,
            question=question,
            limits=analytics.Limits(
                seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
            ),
            explain=settings.ai_explain_results,
            review=review,
        )
        if (done["assistant"]["metadata"] or {}).get("status") not in ("answered", "no_result"):
            charge.release("nothing was calculated")
    with database.session(principal) as db:
        header = conversations.get(db, done["conversation_id"])
        pair = _with_results(db, [done["user"], done["assistant"]])
    return {"conversation": header, "user": pair[0], "assistant": pair[1]}


@router.post(
    "/conversations", response_model=AskResponse, status_code=201, operation_id="startConversation"
)
def start_conversation(
    body: StartConversation, request: Request, principal: Caller, token: AccessToken
):
    """Asks the first question about a dataset. Nothing is saved if the question fails."""
    get_database(request)
    return _ask(
        request, principal, token, body.dataset_id, None, body.sheet, body.question, body.review
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=AskResponse,
    operation_id="askInConversation",
)
def ask_in_conversation(
    conversation_id: UUID,
    body: AskQuestion,
    request: Request,
    principal: Caller,
    token: AccessToken,
):
    database = get_database(request)
    with database.session(principal) as db:
        conversation = conversations.get(db, conversation_id)  # 404 for anyone else's
    if conversation["dataset_id"] is None:
        raise AnalystRejected("analyst_no_dataset")
    return _ask(
        request, principal, token, conversation["dataset_id"], conversation,
        conversation["sheet"], body.question, body.review,
    )  # fmt: skip


@router.post(
    "/conversations/{conversation_id}/plans/{message_id}/run",
    response_model=AskResponse,
    operation_id="runPlan",
)
def run_plan(
    conversation_id: UUID,
    message_id: UUID,
    request: Request,
    principal: Caller,
    token: AccessToken,
    body: RunPlan | None = None,
):
    """Calculates a plan the user reviewed. It is checked again, and runs once. A plan with
    `choices` needs the user's pick for each of them."""
    database = get_database(request)
    with database.session(principal) as db:
        conversation = conversations.get(db, conversation_id)  # 404 for anyone else's
        pending = conversations.message(db, conversation_id, message_id)
        already = conversations.answered_plan(db, conversation_id, message_id)
    if conversation["dataset_id"] is None:
        raise AnalystRejected("analyst_no_dataset")
    database, dataset, build = indexed_file(request, principal, token, conversation["dataset_id"])
    settings = request.app.state.settings
    with get_meter(request).charge(
        principal, ANALYSIS, workspace_id=dataset["workspace_id"], metadata={"via": "analyst_plan"}
    ):
        done = analyst.confirm(
            database=database,
            ai=request.app.state.ai,
            cache=request.app.state.previews,
            build=build,
            principal=principal,
            dataset=dataset,
            conversation=conversation,
            pending=pending,
            picks=body.picks if body else [],
            already_run=already,
            limits=analytics.Limits(
                seconds=settings.analysis_max_seconds, memory_mb=settings.analysis_memory_mb
            ),
            explain=settings.ai_explain_results,
        )
    with database.session(principal) as db:
        header = conversations.get(db, conversation_id)
        pending_item = _with_results(db, [pending], conversations.messages(db, conversation_id))
        answer = _with_results(db, [done["assistant"]])
    return {"conversation": header, "user": pending_item[0], "assistant": answer[0]}


@router.get(
    "/conversations", response_model=Listing[ConversationListItem], operation_id="listConversations"
)
def list_conversations(
    db: DbSession,
    page: PageParams,
    q: Annotated[str | None, Query(max_length=100)] = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
):
    items, total = conversations.search(
        db, limit=page.limit, offset=page.offset, q=q, dataset_id=dataset_id, project_id=project_id
    )
    return {"items": items, "limit": page.limit, "offset": page.offset, "total": total}


@router.get(
    "/conversations/{conversation_id}", response_model=Conversation, operation_id="getConversation"
)
def get_conversation(conversation_id: UUID, db: DbSession):
    header = conversations.get(db, conversation_id)
    rows = conversations.messages(db, conversation_id)
    return header | {"messages": _with_results(db, rows)}


@router.delete(
    "/conversations/{conversation_id}", status_code=204, operation_id="deleteConversation"
)
def delete_conversation(conversation_id: UUID, db: DbSession):
    conversations.delete(db, conversation_id)
    return Response(status_code=204)

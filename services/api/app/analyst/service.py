"""Answers one question about one dataset.

1. The model sees the dataset's structure and summaries (no rows) and picks engine operations.
2. Each operation is validated against the engine's own request models and run by the same
   code as the public analysis endpoint, so every run is recorded in the analysis history.
3. The model explains the results; its text is dropped if it contains a number the engine did
   not produce.
4. Only then is the exchange saved. A failure before this point saves nothing.
"""

import json
import logging
from typing import Any

from anyio import from_thread
from dataanalix_engine import analytics

from app.ai.base import CompletionRequest, Message
from app.ai.service import AIService
from app.analysis import service as analysis
from app.analyst import context as dataset_context
from app.analyst import narrative, plan, planner, prompts
from app.db.database import Database, Row
from app.errors import AIRejected, AnalysisRejected, AnalystRejected
from app.knowledge import context as knowledge
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed
from app.services import conversations
from app.verification import service as verifying

logger = logging.getLogger("dataanalix.analyst")
MAX_QUESTION = 1000
HISTORY = 6
HISTORY_CHARS = 600
PLAN_TOKENS = 900
EXPLAIN_TOKENS = 700


def check_question(text: str) -> str:
    question = text.strip()
    if not question or len(question) > MAX_QUESTION or "\x00" in question:
        raise AnalystRejected("analyst_bad_question")
    return question


def _ask_model(ai, principal, dataset, purpose, system, user, schema, name, tokens) -> Any:
    request = CompletionRequest(
        messages=[Message(role="system", content=system), Message(role="user", content=user)],
        json_schema=schema,
        schema_name=name,
        max_output_tokens=tokens,
        temperature=0,
    )
    answer = from_thread.run(ai.complete, principal, dataset["workspace_id"], purpose, request)
    try:
        return json.loads(answer.text)
    except ValueError:
        raise AIRejected("ai_bad_response") from None


def _stored_profile(database: Database, principal: Principal, dataset: Row) -> dict | None:
    from app.profiling import service as profiling_service  # the stored copy only

    with database.session(principal) as db:
        row = db.one(
            "select profile from public.dataset_profiles where dataset_id = :id"
            " and version = :version and content_sha256 = :sha",
            id=dataset["id"],
            version=profiling_service.profiling.VERSION,
            sha=dataset["content_sha256"],
        )
    return {"status": "ready", **row["profile"]} if row else None


def _run_step(database, principal, cache, build, dataset, sheet, limits, step, profile):
    """Runs one planned step through the engine. A step with issues never reaches it."""
    base = {
        "n": step.get("n"),
        "kind": step["kind"],
        "title": step["title"],
        "why": step.get("why", ""),
    }
    seconds = limits.seconds
    if step["issues"] or step["spec"] is None:
        return base | {"status": "failed", "error_code": (step["issues"] or ["invalid_step"])[0]}
    try:
        request = plan.to_request(step["spec"], sheet)
        if request is None:  # duplicates come from the profile, which is calculated the same way
            if not profile or sheet >= len(profile["sheets"]):
                return base | {"status": "failed", "error_code": "profile_not_ready"}
            shown = profile["sheets"][sheet]
            data = {
                "duplicate_rows": shown["duplicate_rows"],
                "duplicate_percent": shown["duplicate_percent"],
                "rows": shown["rows"],
            }
            checked = verifying.verify_profile_step(
                cache, build, dataset, sheet, data, seconds=seconds
            )
            return base | {
                "status": "succeeded", "operation": "profile", "data": data,
                "verification": checked,
            }  # fmt: skip
        request = plan.validate(request)
        operation = request["operation"]
        parameters = {
            k: v for k, v in request.items() if k not in ("operation", "sheet", "filters")
        }
        done = analysis.run(
            database,
            principal,
            cache,
            build,
            dataset,
            operation=operation,
            parameters=parameters,
            filters=request.get("filters", []),
            sheet=sheet,
            limits=limits,
        )
    except plan.Rejected as exc:
        return base | {"status": "failed", "error_code": exc.reason}
    except AnalysisRejected as exc:
        return base | {"status": "failed", "error_code": exc.code}
    outcome = base | {
        "operation": operation,
        "columns": step["columns"],
        "request": {"parameters": parameters, "filters": request.get("filters", [])},
        "run_id": done.get("run_id"),
    }
    if done["status"] != "succeeded":
        return outcome | {"status": "failed", "error_code": done.get("error_code")}
    asked = {
        "operation": operation,
        "parameters": parameters,
        "filters": request.get("filters", []),
    }
    if done.get("run_id") is None:  # not in the history: the number cannot be traced
        checked = verifying.not_recorded(dataset)
    else:  # from the stored run, by an independent calculation: the model has no say in it
        checked = verifying.verify_run(
            database, principal, cache, build, dataset, done["run_id"],
            seconds=seconds, requested=asked,
        )  # fmt: skip
    return outcome | {
        "verification": checked,
        "status": "succeeded",
        "data": done["data"],
        "warnings": done["warnings"],
        "rows_used": done["rows_used"],
        "rows_total": done["rows_total"],
        "empty": done["rows_used"] == 0,  # nothing matched: no data, which is not a result of 0
    }


class Prepared:
    """What planning needs about one dataset sheet: structure and stored summaries, no rows."""

    def __init__(self, database, principal, cache, build, dataset, sheet):
        path, failure = indexed(cache, build, dataset)
        if failure:
            raise AnalystRejected("analyst_unreadable_file")
        if path is None:
            raise AnalystRejected("analyst_not_ready")
        sheets = index.read_meta(path)
        if sheet >= len(sheets) or not sheets[sheet]["columns"]:
            raise AnalystRejected("analyst_bad_sheet")
        self.sheet = sheet
        self.profile = _stored_profile(database, principal, dataset)
        self.context = dataset_context.build(dataset, sheets, sheet, self.profile)
        self.columns = sheets[sheet]["columns"]
        self.version = self.context["dataset"]["version"]
        rows = sheets[sheet].get("rows") or 0
        found = []
        if (
            self.profile
            and self.profile.get("status") == "ready"
            and sheet < len(self.profile.get("sheets", []))
        ):
            found = [
                {"missing": c["missing"], "rows": self.profile["sheets"][sheet]["rows"]}
                for c in self.profile["sheets"][sheet]["columns"]
            ]
        self.stats = found if rows or found else []
        self.has_profile = bool(found)


def make_plan(
    ai,
    principal,
    dataset,
    prepared: Prepared,
    history: list[dict],
    question: str,
    review: bool,
    guidance: dict | None = None,
) -> tuple[dict, plan.Plan]:
    """Asks the model for a plan and turns it into a checked `AnalysisPlan`. Calculates nothing."""
    raw = _ask_model(
        ai, principal, dataset, "analyst_plan", prompts.PLAN_SYSTEM,
        prompts.plan_user(prepared.context, history, question,
                          knowledge.for_prompt(guidance or {"items": []})), plan.PLAN_SCHEMA,
        "analysis_plan", PLAN_TOKENS,
    )  # fmt: skip
    try:
        chosen = plan.parse(raw)
    except ValueError:
        raise AIRejected("ai_bad_response") from None
    built = planner.build(
        question=question, chosen=chosen, dataset=dataset, version=prepared.version,
        sheet=prepared.sheet, columns=prepared.columns, stats=prepared.stats,
        profile=prepared.has_profile, review=review,
    )  # fmt: skip
    return built, chosen


def execute(
    database,
    ai,
    cache,
    build,
    principal,
    dataset,
    prepared,
    limits,
    planned: dict,
    explain: bool,
    guidance: dict | None = None,
) -> dict:
    """Runs the steps of a plan that is ready and has the results explained."""
    question = planned["question"]
    steps = [
        _run_step(database, principal, cache, build, dataset, prepared.sheet, limits, step,
                  prepared.profile)
        for step in planned["steps"]
    ]  # fmt: skip
    succeeded = [s for s in steps if s["status"] == "succeeded"]
    status = "answered" if succeeded else "no_result"
    explanation, state = None, "off"
    usable = [s for s in succeeded if s["verification"]["status"] != "failed"]
    if status == "answered" and explain and not usable:
        state = "blocked"  # every result failed verification: nothing is explained
    elif status == "answered" and explain:
        results = [_for_model(step) for step in steps]
        explanation, state = _explain(
            ai, principal, dataset, prepared.context, question, results, guidance
        )
    if explanation:
        content = explanation["answer"]
    else:
        content = "; ".join(s["title"] for s in steps if s["title"]) or "-"
    return {
        "status": status,
        "content": content,
        "steps": steps,
        "explanation": explanation,
        "explanation_state": state,
        "knowledge": knowledge.summary(
            guidance or {"state": "off", "items": []},
            (explanation or {}).get("domain_notes", []),
        ),
    }


def _metadata(dataset, prepared, planned, outcome, limitation: str) -> dict:
    return {
        "status": outcome["status"],
        "dataset": {
            "id": str(dataset["id"]),
            "name": dataset_context.clean(dataset["name"], 120),
            "version": prepared.version,
            "sheet": prepared.sheet,
        },
        "plan": planned,
        "steps": [
            {k: v for k, v in s.items() if k not in ("data", "warnings", "verification")}
            | ({"data": s["data"]} if s.get("operation") == "profile" else {})
            for s in outcome["steps"]
        ],  # fmt: skip
        "explanation": outcome["explanation"],
        "explanation_state": outcome["explanation_state"],
        "knowledge": outcome.get("knowledge"),
        "limitation": limitation,
    }


def _store_verifications(db, dataset, assistant, outcome) -> None:
    """One record per verified step, in the same transaction as the answer that shows it."""
    for position, step in enumerate(outcome["steps"], start=1):
        if "verification" not in step:
            continue
        verifying.store(
            db, dataset, step["verification"],
            run_id=step.get("run_id"), message_id=assistant["id"],
            plan_step=min(step.get("n") or position, 50), operation=step["operation"],
            subject="profile" if step["operation"] == "profile" else "run",
        )  # fmt: skip


def _history(database, principal, conversation) -> list[dict]:
    if conversation is None:
        return []
    with database.session(principal) as db:
        return [
            {"role": m["role"], "text": m["content"][:HISTORY_CHARS]}
            for m in conversations.recent(db, conversation["id"], HISTORY)
        ]


def ask(
    *,
    database: Database,
    ai: AIService,
    cache: PreviewCache,
    build,
    principal: Principal,
    dataset: Row,
    conversation: Row | None,
    sheet: int,
    question: str,
    limits: analytics.Limits,
    explain: bool,
    review: bool = False,
) -> dict:
    question = check_question(question)
    prepared = Prepared(database, principal, cache, build, dataset, sheet)
    history = _history(database, principal, conversation)
    guidance = knowledge.lookup(database, principal, question)
    planned, chosen = make_plan(
        ai, principal, dataset, prepared, history, question, review, guidance
    )
    message = dataset_context.clean(chosen.message, 2000)
    title = dataset_context.clean(question, 80) or "-"

    if planned["status"] != "ready":  # nothing to run: a question back, or what is not possible
        status = "clarification" if planned["status"] == "needs_clarification" else "unsupported"
        outcome = {"status": status, "content": message or "-", "steps": [],
                   "explanation": None, "explanation_state": "off"}  # fmt: skip
        limitation = message
    elif planned["needs_confirmation"]:  # shown first; calculated when the user confirms
        outcome = {"status": "plan", "content": planned["objective"] or title, "steps": [],
                   "explanation": None, "explanation_state": "off"}  # fmt: skip
        limitation = ""
    else:
        outcome = execute(database, ai, cache, build, principal, dataset, prepared, limits,
                          planned, explain, guidance)  # fmt: skip
        limitation = "" if outcome["status"] == "answered" else message
    metadata = _metadata(dataset, prepared, planned, outcome, limitation)
    with database.session(principal) as db, db.writer():
        conversation_id, user, assistant = conversations.save_exchange(
            db, conversation=conversation, dataset=dataset, sheet=sheet, title=title,
            question=question, answer=outcome["content"], metadata=metadata,
        )  # fmt: skip
        _store_verifications(db, dataset, assistant, outcome)
    return {"conversation_id": conversation_id, "user": user, "assistant": assistant}


def confirm(
    *,
    database: Database,
    ai: AIService,
    cache: PreviewCache,
    build,
    principal: Principal,
    dataset: Row,
    conversation: Row,
    pending: Row,
    already_run: bool,
    limits: analytics.Limits,
    explain: bool,
) -> dict:
    """Runs a plan the user reviewed. The plan is checked again against the dataset first."""
    meta = pending["metadata"] or {}
    saved = meta.get("plan")
    if pending["role"] != "assistant" or meta.get("status") != "plan" or not saved:
        raise AnalystRejected("analyst_plan_not_found")
    if already_run:
        raise AnalystRejected("analyst_plan_already_run")
    if (
        saved["dataset"]["sha"] != dataset["content_sha256"]
        or str(dataset["id"]) != (saved["dataset"]["id"])
    ):
        raise AnalystRejected("analyst_plan_stale")
    prepared = Prepared(database, principal, cache, build, dataset, conversation["sheet"])
    checked = [
        planner.step_from(s["spec"], s["n"], prepared.sheet, prepared.columns, prepared.stats,
                          prepared.has_profile) if s.get("spec") else s
        for s in saved["steps"]
    ]  # fmt: skip
    planned = saved | {"steps": checked, "needs_confirmation": False}
    guidance = knowledge.lookup(database, principal, planned["question"])
    outcome = execute(database, ai, cache, build, principal, dataset, prepared, limits, planned,
                      explain, guidance)  # fmt: skip
    metadata = _metadata(dataset, prepared, planned, outcome, "") | {
        "plan_message_id": str(pending["id"])
    }
    with database.session(principal) as db, db.writer():
        assistant = conversations.save_answer(
            db, conversation=conversation, dataset=dataset, answer=outcome["content"],
            metadata=metadata,
        )  # fmt: skip
        _store_verifications(db, dataset, assistant, outcome)
    return {"conversation_id": conversation["id"], "assistant": assistant}


def _for_model(step: dict) -> dict:
    if step["status"] != "succeeded":
        return {"title": step["title"], "failed": step.get("error_code")}
    checked = step["verification"]["status"]
    if checked == "failed":  # numbers that did not survive checking are not explained
        return {"title": step["title"], "failed": "verification_failed"}
    return {
        "title": step["title"],
        "verification": checked,
        "operation": step.get("operation"),
        "columns": step.get("columns", []),
        "request": step.get("request"),
        "data": step.get("data"),
        "warnings": step.get("warnings", []),
        "rows_used": step.get("rows_used"),
        "no_rows_matched": bool(step.get("empty")),
    }


def _explain(
    ai, principal, dataset, context, question, results, guidance=None
) -> tuple[dict | None, str]:
    guidance = guidance or {"state": "off", "items": []}
    try:
        raw = _ask_model(
            ai, principal, dataset, "analyst_explain", prompts.EXPLAIN_SYSTEM,
            prompts.explain_user(context, question, narrative.for_model(results),
                                 knowledge.for_prompt(guidance)),
            prompts.EXPLAIN_SCHEMA, "explanation", EXPLAIN_TOKENS,
        )  # fmt: skip
    except AIRejected:
        return None, "unavailable"
    return check_explanation(raw, guidance, results, question)


def check_explanation(raw, guidance: dict, results: list, question: str) -> tuple[dict | None, str]:
    """What is shown of a model's explanation: nothing unless its numbers come from the results."""
    try:
        answer = str(raw["answer"]).strip()[:4000]
        parts = {
            "answer": answer,
            "method": str(raw["method"]).strip()[:1000],
            "assumptions": [str(x).strip()[:500] for x in raw["assumptions"]][:6],
            "follow_ups": [str(x).strip()[:200] for x in raw["follow_ups"]][:3],
            "domain_notes": knowledge.notes(raw.get("domain_notes"), guidance, results, question),
        }
    except (KeyError, TypeError, AttributeError):
        return None, "unavailable"
    if not answer:
        return None, "unavailable"
    texts = [parts["answer"], parts["method"], *parts["assumptions"]]
    if narrative.unverified(texts, results, question):
        logger.warning("Explanation withheld: it held numbers that are not in the results")
        return None, "withheld"
    return parts, "written"

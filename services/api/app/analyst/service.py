"""Answers one question about one dataset.

1. The model sees the dataset's structure and summaries (no rows) and picks engine operations.
   The names in them are looked for in the table here; the person is asked about one that is
   not there, and nothing is calculated before.
2. Each operation is validated against the engine's own request models and run by the same
   code as the public analysis endpoint, so every run is recorded in the analysis history.
3. The model explains the results; its text is dropped if it contains a number the engine did
   not produce.
4. Only then is the exchange saved. A failure before this point saves nothing.
"""

import json
import logging
from datetime import datetime
from typing import Any

from anyio import from_thread
from dataanalix_engine import analytics
from dataanalix_engine.reading import HOME

from app.ai.base import CompletionRequest, Message
from app.ai.service import AIService
from app.analysis import service as analysis
from app.analysis.sheet import open_sheet
from app.analyst import (
    average,
    counted,
    language,
    matching,
    narrative,
    plan,
    planner,
    prompts,
    receipts,
)
from app.analyst import context as dataset_context
from app.dashboard import choice
from app.db.database import Database, Row
from app.errors import AIRejected, AnalysisRejected, AnalystRejected
from app.knowledge import context as knowledge
from app.models import Principal
from app.preview import index
from app.preview.cache import PreviewCache
from app.preview.service import indexed
from app.profiling import service as profiling
from app.reports import fmt
from app.services import conversations
from app.verification import service as verifying

logger = logging.getLogger("dataanalix.analyst")
MAX_QUESTION = 1000
HISTORY = 6
HISTORY_CHARS = 600
PLAN_TOKENS = 900
EXPLAIN_TOKENS = 700
# How long a question waits for its file to be read: a day after its last use it is read again.
# Most files take a second or two, and the largest allowed about five.
READING_SECONDS = 25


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
    data = done["data"]
    if operation == "rows":
        data = data | {"rows": [_shortened(row) for row in data["rows"]]}
    return outcome | {
        "verification": checked,
        "status": "succeeded",
        "data": data,
        "warnings": done["warnings"],
        "left_out": counted.left_out(request, done),
        "rows_used": done["rows_used"],
        "rows_total": done["rows_total"],
        "empty": done["rows_used"] == 0,  # nothing matched: no data, which is not a result of 0
    }


def _shortened(row: dict) -> dict:
    """A listed row with cells that are short enough to be kept with the answer."""
    cells = [None if v is None else dataset_context.clean(str(v), 40) for v in row["values"]]
    return row | {"values": cells}


class Prepared:
    """What planning needs about one dataset sheet: structure and stored summaries, no rows.

    Without a `sheet` it is the one that the desk is made from: the first sheet of a file may be a
    price list, or one month of twelve. `look` reads the names in a column, for this server only:
    the model is not shown them."""

    def __init__(self, database, principal, cache, build, dataset, sheet: int | None):
        path, failure = indexed(cache, build, dataset, READING_SECONDS)
        if failure:
            raise AnalystRejected("analyst_unreadable_file")
        if path is None:
            raise AnalystRejected("analyst_not_ready")
        sheets = index.read_meta(path)
        if sheet is None:
            sheet, _ = choice.sheet(dataset, sheets)
        elif sheet < len(sheets) and sheets[sheet].get("across"):
            sheet = sheets[sheet]["across"]  # the same days, one under another
        source = open_sheet(path, sheet, dataset)
        if source is None:
            raise AnalystRejected("analyst_bad_sheet")
        self.sheet = sheet
        self.look = matching.reader(source)
        self.profile = profiling.have(database, principal, cache, build, dataset)
        self.columns = dataset_context.columns(source)
        self.context = dataset_context.build(dataset, sheets, sheet, self.columns, self.profile)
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
                          knowledge.for_prompt(guidance or {"items": []}),
                          datetime.now(HOME).date()),
        plan.PLAN_SCHEMA, "analysis_plan", PLAN_TOKENS,
    )  # fmt: skip
    try:
        chosen = plan.parse(raw)
    except ValueError:
        raise AIRejected("ai_bad_response") from None
    built = planner.build(
        question=question, chosen=chosen, dataset=dataset, version=prepared.version,
        sheet=prepared.sheet, columns=prepared.columns, stats=prepared.stats,
        profile=prepared.has_profile, review=review, look=prepared.look,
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
        results = [
            _for_model(step, told["counted"])
            for step, told in zip(steps, planned["steps"], strict=True)
        ]
        explanation, state = _explain(
            ai, principal, dataset, prepared.context, question, results, guidance,
            planned["objective"],
        )  # fmt: skip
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
    """What is stored with an answer. A message has a limited size and names can be long, so nothing
    is in it twice: what a step read and counted is told by its plan, and `spec` is needed only
    until the plan has run."""
    if outcome["status"] != "plan":
        planned = planned | {
            "steps": [{k: v for k, v in s.items() if k != "spec"} for s in planned["steps"]]
        }
    return {
        "status": outcome["status"],
        "dataset": {
            "id": str(dataset["id"]),
            "name": dataset_context.clean(dataset["name"], 120),
            "version": prepared.version,
            "sheet": prepared.sheet,
            "sheet_name": prepared.context["dataset"]["sheet"],
        },
        "plan": planned,
        "steps": [
            {k: v for k, v in s.items() if k not in ("data", "warnings", "verification")}
            # The log of calculations keeps no rows, so a list of them is kept here.
            | ({"data": s["data"]} if s.get("operation") in ("profile", "rows") else {})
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


def _waiting(planned: dict, title: str) -> str:
    """The text of a plan that waits for the person. The model reads it with the next question, so
    it names what was asked about, and never what the table has."""
    asked = (
        f'Asked which value is meant: "{c["column"]}" has no "{c["written"]}".'
        for c in planned["choices"]
    )
    return " ".join([planned["objective"] or title, *asked])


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
    sheet: int | None,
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
    message = _plan_in_words(planned, message, prepared.columns)
    title = dataset_context.clean(question, 80) or "-"

    if planned["status"] != "ready":  # nothing to run: a question back, or what is not possible
        status = "clarification" if planned["status"] == "needs_clarification" else "unsupported"
        outcome = {"status": status, "content": message or "-", "steps": [],
                   "explanation": None, "explanation_state": "off"}  # fmt: skip
        limitation = message
    elif planned["needs_confirmation"]:  # shown first; calculated when the user confirms
        outcome = {"status": "plan", "content": _waiting(planned, title), "steps": [],
                   "explanation": None, "explanation_state": "off"}  # fmt: skip
        limitation = ""
    else:
        outcome = execute(database, ai, cache, build, principal, dataset, prepared, limits,
                          planned, explain, guidance)  # fmt: skip
        limitation = "" if outcome["status"] == "answered" else message
    metadata = _metadata(dataset, prepared, planned, outcome, limitation)
    with database.session(principal) as db, db.writer():
        conversation_id, user, assistant = conversations.save_exchange(
            db, conversation=conversation, dataset=dataset, sheet=prepared.sheet, title=title,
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
    picks: list[int],
    already_run: bool,
    limits: analytics.Limits,
    explain: bool,
) -> dict:
    """Runs a plan the user reviewed. The plan is checked again against the dataset first.

    `picks` are the positions of the options the user picked, one for each of the plan's `choices`.
    """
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
    choices = saved.get("choices", [])
    if len(picks) != len(choices) or any(
        position >= len(choice["options"]) for position, choice in zip(picks, choices, strict=True)
    ):
        raise AnalystRejected("analyst_pick_needed")
    prepared = Prepared(database, principal, cache, build, dataset, conversation["sheet"])
    steps = planner.confirmed(
        saved, picks, sheet=prepared.sheet, columns=prepared.columns, stats=prepared.stats,
        profile=prepared.has_profile, look=prepared.look,
    )  # fmt: skip
    if steps is None:  # the same file, read by newer rules
        raise AnalystRejected("analyst_plan_stale")
    planned = saved | {
        "steps": steps, "needs_confirmation": False, "choices": [], "synonyms": [],
    }  # fmt: skip
    _plan_in_words(planned, "", prepared.columns)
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


def _for_model(step: dict, counted: dict | None = None) -> dict:
    """What the model reads of a result. How it was checked is left out: the page says so, and a
    model told people that a verified result had not been checked. Asked for the average day of
    each branch it is not shown the hundreds of days: it wrote about those, or about nothing."""
    if step["status"] != "succeeded":
        return {"title": step["title"], "failed": step.get("error_code")}
    if step["verification"]["status"] == "failed":  # numbers that did not survive the check
        return {"title": step["title"], "failed": "verification_failed"}
    data = narrative.without_parts_of_a_loss(step.get("data"))
    if step.get("operation") == "rows":  # the rows of a file never go to the model
        data = {"matched": data["matched"]}
    if (counted or {}).get("average") == "receipt":
        data = receipts.for_model(data)
    if told := data.get("averages"):
        if not (counted or {}).get("average"):
            rows = average.of_a_row(data)
            data = data | {
                "averages": [a for a in told if a["fn"] != "sum" or a["column"] not in rows]
            }
        elif any("key" in a for a in told):
            data = {k: v for k, v in data.items() if k not in ("groups", "group_count")}
    return {
        "title": step["title"],
        "operation": step.get("operation"),
        "columns": step.get("columns", []),
        "request": step.get("request"),
        "data": data,
        "warnings": step.get("warnings", []),
        "rows_used": step.get("rows_used"),
        "no_rows_matched": bool(step.get("empty")),
    }


def _explain(
    ai, principal, dataset, context, question, results, guidance=None, objective=""
) -> tuple[dict | None, str]:
    guidance = guidance or {"state": "off", "items": []}
    try:
        raw = _ask_model(
            ai, principal, dataset, "analyst_explain", prompts.EXPLAIN_SYSTEM,
            prompts.explain_user(context, question, narrative.for_model(results),
                                 knowledge.for_prompt(guidance), objective),
            prompts.EXPLAIN_SCHEMA, "explanation", EXPLAIN_TOKENS,
        )  # fmt: skip
    except AIRejected:
        return None, "unavailable"
    return check_explanation(raw, guidance, [context["dataset"], *results], question)


def check_explanation(raw, guidance: dict, told: list, question: str) -> tuple[dict | None, str]:
    """What is shown of a model's explanation: nothing unless its numbers come from what it was
    told, which is the results, the name of the table and how many rows it has."""
    try:
        answer = str(raw["answer"]).strip()[:4000]
        parts = {
            "answer": answer,
            "method": str(raw["method"]).strip()[:1000],
            "assumptions": [str(x).strip()[:500] for x in raw["assumptions"]][:6],
            "follow_ups": [str(x).strip()[:200] for x in raw["follow_ups"]][:3],
            "domain_notes": knowledge.notes(raw.get("domain_notes"), guidance, told, question),
        }
    except (KeyError, TypeError, AttributeError):
        return None, "unavailable"
    if not answer:
        return None, "unavailable"
    texts = [parts["answer"], parts["method"], *parts["assumptions"]]
    mended = narrative.in_full(texts, told, question)
    if mended != texts:
        logger.info("Explanation mended: a word for thousand stood behind a whole number")
        parts["answer"], parts["method"], *parts["assumptions"] = texts = mended
    texts = _in_words(texts, question, told, dates=False)
    if narrative.unverified(texts, told, question):
        logger.warning("Explanation withheld: it held numbers that are not in the results")
        return None, "withheld"
    parts["answer"], parts["method"], *parts["assumptions"] = _in_words(texts, question, told)
    return parts, "written"


def _in_words(texts: list[str], question: str, known: Any, dates: bool = True) -> list[str]:
    """A model's sentences with numbers and dates as people write them in that language. `known`
    holds the names of the table, which stay as they are."""
    spoken = language.of(" ".join(texts)) or language.of(question)
    if spoken is None:
        return texts
    names = narrative.texts([known, question])
    latin = spoken != "uzc"
    return [fmt.sentence(text, spoken[:2], names, latin, dates) for text in texts]


def _plan_in_words(planned: dict, message: str, columns: list[dict]) -> str:
    """The same for what a plan tells the person, in place. Returns the message."""
    steps = planned["steps"]
    known = [
        [column["name"] for column in columns],
        [planned["dataset"], planned["choices"], planned["synonyms"]],
        [step.get("counted") for step in steps],
    ]
    told = [message, planned["objective"], *planned["assumptions"]]
    told += [step[key] for step in steps for key in ("title", "why")]
    texts = iter(_in_words(told, planned["question"], known))
    message, planned["objective"] = next(texts), next(texts)
    planned["assumptions"] = [next(texts) for _ in planned["assumptions"]]
    for step in steps:
        step["title"], step["why"] = next(texts), next(texts)
    return message

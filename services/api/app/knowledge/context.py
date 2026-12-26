"""Reviewed guidance for the AI, and the checks on what it says it took from it.

The model receives short excerpts as quoted data labelled K1, K2, ... It may cite a label next to
a sentence of domain guidance. A citation is kept only when its label was really given, and a
cited sentence may not contain a number that is in neither the guidance nor the results: guidance
explains methods, it never supplies a figure.
"""

import logging

from app.config import get_settings
from app.db.database import Database
from app.knowledge import retrieval
from app.models import Principal

logger = logging.getLogger("dataanalix.knowledge")

EXCERPT_CHARS = 700
NOTE_CHARS = 400
MAX_NOTES = 3


def lookup(database: Database, principal: Principal, question: str) -> dict:
    """Guidance for a question. Never raises: answering does not depend on the knowledge base.

    state: "off" (switched off), "none" (nothing reliable found), "found", "unavailable".
    """
    if not get_settings().knowledge_enabled:
        return {"state": "off", "items": []}
    try:
        with database.session(principal) as db:
            found = retrieval.retrieve(db, question, limit=retrieval.MAX_RESULTS)
    except Exception:
        logger.warning("Knowledge lookup failed; answering without it", exc_info=True)
        return {"state": "unavailable", "items": []}
    for position, item in enumerate(found, 1):
        item["key"] = f"K{position}"
    return {"state": "found" if found else "none", "items": found}


def for_prompt(guidance: dict) -> list[dict]:
    """The excerpts the model sees. Wording and where it came from, nothing else. The label (K1) is
    called `source`, as in the notes of an answer: with two names for it, models copied the
    publisher into their notes, and a note without a label that exists is dropped."""
    return [
        {
            "source": item["key"],
            "title": item["title"],
            "text": item["body"][:EXCERPT_CHARS],
            "publisher": item["source"]["name"],
            "version": item["version_no"],
        }
        for item in guidance["items"]
    ]


def reference(item: dict) -> dict:
    """What an answer stores about a piece of guidance it used: enough to find it again."""
    return {
        "key": item["key"],
        "entry_id": str(item["entry_id"]),
        "version_id": str(item["version_id"]),
        "version_no": item["version_no"],
        "title": item["title"],
        "language": item["language"],
        "source_name": item["source"]["name"],
        "source_url": item["source"]["url"],
        "source_license": item["source"]["license"],
        "source_reference": item["source"]["reference"],
    }


def notes(raw, guidance: dict, results: list, question: str) -> list[dict]:
    """The model's sourced statements that hold up: a real label, text, and no invented figure."""
    from app.analyst import narrative  # here: analyst imports this module

    by_key = {item["key"]: item for item in guidance["items"]}
    if not isinstance(raw, list) or not by_key:
        return []
    texts = [f"{i['title']} {i['summary']} {i['body']}" for i in by_key.values()]
    kept = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        text = str(entry.get("text", "")).strip()[:NOTE_CHARS]
        item = by_key.get(str(entry.get("source", "")).strip())
        if not text or item is None:
            continue
        if narrative.unverified([text], [*results, *texts], question):
            logger.warning("A sourced note was dropped: it held a number not in the sources")
            continue
        kept.append({"text": text, "source": reference(item)})
        if len(kept) == MAX_NOTES:
            break
    return kept


def summary(guidance: dict, notes_used: list[dict]) -> dict:
    """Stored with the answer: what was available and which pieces were relied on."""
    used = {n["source"]["key"] for n in notes_used}
    return {
        "state": guidance["state"],
        "available": [reference(i) for i in guidance["items"]],
        "used": sorted(used),
    }

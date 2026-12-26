"""Finds approved guidance for a question. No embeddings, no extension, no index service.

The corpus is small and reviewed, so every approved entry that the caller may read is loaded
(row level security decides what that is) and ranked here with a weighted keyword score. That
keeps the ranking testable and the same for every language; words are compared by their first
six letters, which matches most Uzbek endings (statistika, statistikada, statistikani) without a
stemmer. An embedding index can replace `rank` later if the corpus outgrows this; the functions
around it stay the same.
"""

import logging
import math
import re
from collections import Counter

from app.db.database import Session
from app.knowledge import safety

logger = logging.getLogger("dataanalix.knowledge")

POOL = 600  # approved entries read for one question
MAX_RESULTS = 3
BODY_CHARS = 1200
STEM = 6
MIN_SCORE = 1.2
# A result far weaker than the best one is noise in the prompt, not a second opinion.
RELATIVE_FLOOR = 0.4
W_TAGS, W_TITLE, W_TOPIC, W_SUMMARY, W_BODY = 3.0, 2.5, 2.0, 1.2, 0.6

_STOP = {
    # short English function words matched nearly every entry (found by the evaluation set)
    *"is in on of to a an it be do i my we or as at by me no if so".split(),
    "the",
    "and",
    "for",
    "with",
    "what",
    "which",
    "how",
    "does",
    "this",
    "that",
    "are",
    "was",
    "from",
    "into",
    "can",
    "should",
    "when",
    "why",
    "show",
    "tell",
    "give",
    "all",
    "any",
    "per",
    "has",
    "have",
    "about",
    "between",
    "your",
    "our",
    "its",
    "than",
    "then",
    "there",
    "their",
    "nima",
    "qanday",
    "uchun",
    "bilan",
    "va",
    "yoki",
    "bu",
    "shu",
    "u",
    "men",
    "biz",
    "siz",
    "bo'yicha",
    "haqida",
    "qaysi",
    "qancha",
    "kerak",
    "bor",
    "yo'q",
    "ham",
    "lekin",
    "agar",
    "bo'lsa",
    "bo'ladi",
    "mumkin",
    "qilish",
    "uni",
    "buni",
    "dan",
    "ni",
    "ga",
}
_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
_UZ_MARKERS = {
    "nima",
    "qanday",
    "uchun",
    "bilan",
    "bo'yicha",
    "haqida",
    "qaysi",
    "qancha",
    "jami",
    "o'rtacha",
    "yig'indisi",
    "tahlil",
    "ma'lumot",
    "ustun",
    "qator",
    "oylik",
    "savdo",
    "sotuv",
    "mijoz",
    "korrelyatsiya",
    "taqsimot",
    "grafik",
    "jadval",
    "kerak",
    "mumkin",
    "qiling",
    "ko'rsat",
}


def tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(safety.normalize(text)) if t not in _STOP and len(t) >= 2]


def stem(token: str) -> str:
    token = token.replace("'", "")
    return token[:STEM]


def stems(text: str) -> list[str]:
    return [stem(t) for t in tokens(text)]


def detect_language(text: str) -> str:
    """'uz' when the text carries Uzbek markers, 'ru' when it is in the letters of Russian, else
    'en'. Only used to prefer a language."""
    letters = safety.normalize(text)
    words = set(_TOKEN.findall(letters))
    if len(re.findall(r"[а-яёўқғҳ]", letters)) > len(letters) / 3:
        return "uz" if re.search(r"[ўқғҳ]", letters) else "ru"
    uzbek = len(words & _UZ_MARKERS) + (1 if re.search(r"o'|g'|sh\b|ch\b", letters) else 0)
    return "uz" if uzbek >= 2 or (uzbek == 1 and len(words) <= 3) else "en"


def rank(question: str, candidates: list[dict], prefer: str | None = None) -> list[dict]:
    """Candidates that fit the question, best first, each once. Pure: no database."""
    wanted = set(stems(question))
    if not wanted or not candidates:
        return []
    fields = []
    for c in candidates:
        fields.append(
            {
                W_TAGS: Counter(s for tag in c["tags"] for s in stems(tag)),
                W_TITLE: Counter(stems(c["title"])),
                W_TOPIC: Counter(stems(c["topic"])),
                W_SUMMARY: Counter(stems(c["summary"])),
                W_BODY: Counter(stems(c["body"])),
            }
        )
    n = len(candidates)
    document_frequency = {
        q: sum(any(q in f for f in doc.values()) for doc in fields) for q in wanted
    }
    scored = []
    for c, doc in zip(candidates, fields, strict=True):
        score, hit, strong = 0.0, set(), False
        for q in wanted:
            idf = math.log(1 + n / (1 + document_frequency[q]))
            for weight, counts in doc.items():
                if counts.get(q):
                    score += idf * weight * (1 + math.log(counts[q]))
                    hit.add(q)
                    strong = strong or weight >= W_TOPIC
        coverage = len(hit) / len(wanted)
        if score < MIN_SCORE or not hit or (not strong and coverage < 0.34):
            continue
        score *= 0.6 + 0.4 * coverage
        if prefer:
            score *= 1.25 if c["language"] == prefer else 0.85
        scored.append((score, c))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["slug"], pair[1]["language"]))
    if scored:
        floor = scored[0][0] * RELATIVE_FLOOR
        scored = [pair for pair in scored if pair[0] >= floor]
    return _distinct([c | {"score": round(score, 3)} for score, c in scored])


def _distinct(ranked: list[dict]) -> list[dict]:
    """One result per idea: translations share a slug, copies share wording."""
    seen_slugs, seen_hashes, kept = set(), set(), []
    for item in ranked:
        titles = set(stems(item["title"]))
        if item["slug"] in seen_slugs or item["content_sha256"] in seen_hashes:
            continue
        if any(
            titles and len(titles & other) / len(titles | other) >= 0.85
            for other in (set(stems(k["title"])) for k in kept)
        ):
            continue
        seen_slugs.add(item["slug"])
        seen_hashes.add(item["content_sha256"])
        kept.append(item)
    return kept


COLUMNS = (
    "e.id as entry_id, e.slug, e.language, e.scope, v.id as version_id, v.version_no,"
    " v.category, v.topic, v.tags, v.difficulty, v.title, v.summary, v.body, v.source_ref,"
    " v.content_sha256, s.name as source_name, s.url as source_url, s.author as source_author,"
    " s.license as source_license, s.kind as source_kind, s.published_on, s.retrieved_on"
)
FROM = (
    " from public.knowledge_entries e join public.knowledge_versions v on v.id = e.active_version_id"  # noqa: E501
    " left join public.knowledge_sources s on s.id = v.source_id"
    " where e.archived_at is null and v.status = 'approved'"
)


def candidates(db: Session, categories: list[str] | None = None) -> list[dict]:
    """Approved, live entries the caller may read. Row level security applies as well."""
    query = f"select {COLUMNS}{FROM}"
    values: dict = {"pool": POOL}
    if categories:
        query += " and v.category = any(cast(:categories as text[]))"
        values["categories"] = categories
    rows = db.all(query + " order by e.id limit :pool", **values)
    return usable(rows)


def usable(rows) -> list[dict]:
    """Drops empty tags and any entry whose wording fails the safety check."""
    kept = []
    for row in rows:
        row = dict(row)
        row["tags"] = [t for t in (row["tags"] or []) if t]
        if safety.blocking(safety.scan(row["title"], row["summary"], row["body"], *row["tags"])):
            logger.warning("Knowledge entry skipped: its text fails the safety check")
            continue
        kept.append(row)
    return kept


def shown(item: dict) -> dict:
    """What leaves the service for one result: the wording, and where it comes from."""
    return {
        "entry_id": item["entry_id"],
        "version_id": item["version_id"],
        "version_no": item["version_no"],
        "slug": item["slug"],
        "title": item["title"],
        "summary": item["summary"],
        "body": item["body"][:BODY_CHARS],
        "category": item["category"],
        "topic": item["topic"],
        "tags": item["tags"],
        "language": item["language"],
        "difficulty": item["difficulty"],
        "scope": item["scope"],
        "score": item["score"],
        "source": {
            "name": item["source_name"],
            "kind": item["source_kind"],
            "url": item["source_url"],
            "author": item["source_author"],
            "license": item["source_license"],
            "published_on": item["published_on"],
            "retrieved_on": item["retrieved_on"],
            "reference": item["source_ref"],
        },
    }


def retrieve(
    db: Session,
    question: str,
    *,
    limit: int = MAX_RESULTS,
    language: str | None = None,
    categories: list[str] | None = None,
) -> list[dict]:
    # An explicit language is a filter; a detected one only breaks ties between translations.
    prefer = language or detect_language(question)
    pool = candidates(db, categories)
    if language:
        pool = [c for c in pool if c["language"] == language]
    return [shown(i) for i in rank(question, pool, prefer)[:limit]]

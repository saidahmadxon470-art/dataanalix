"""Managing knowledge: sources, entries, versions and the review workflow.

Every function runs in the caller's database session. Reading is limited by row level security;
writing happens in the API's writer role, whose policies also require a knowledge administrator.
The checks here add the clear error messages (and the rules a policy cannot express).

Workflow of a version:  draft -> pending_review -> approved | rejected;  approved -> archived.
An approved version becomes the entry's active version and the one before it is archived.
Wording never changes: editing writes a new version.
"""

import json
from uuid import UUID

from app.config import get_settings
from app.db import crud
from app.db.database import Row, Session
from app.errors import KnowledgeRejected, NotFound
from app.knowledge import retrieval, safety
from app.models import Principal

NEAR_DUPLICATE = 0.8
VERSION_COLUMNS = (
    "id, entry_id, version_no, status, category, topic, tags, difficulty, title, summary, body,"
    " source_id, source_ref, flags, change_note, created_by, created_at, reviewed_by,"
    " reviewed_at, review_note"
)
SOURCE_COLUMNS = (
    "id, name, kind, url, author, license, usage_restrictions, published_on, retrieved_on,"
    " language, created_at"
)
ITEM_COLUMNS = """
  e.id, e.scope, e.workspace_id, e.slug, e.language, e.updated_at,
  case when e.archived_at is not null then 'archived' else v.status end as status,
  (select a.version_no from public.knowledge_versions a where a.id = e.active_version_id)
    as active_version_no,
  v.version_no, v.category, v.topic, v.tags, v.difficulty, v.title, s.name as source_name
"""
ITEM_SOURCE = """
  public.knowledge_entries e
  join lateral (select * from public.knowledge_versions x where x.entry_id = e.id
                order by x.version_no desc limit 1) v on true
  left join public.knowledge_sources s on s.id = v.source_id
"""


def require_admin(db: Session) -> None:
    row = db.one("select public.is_knowledge_admin() as ok")
    if not row or not row["ok"]:
        raise KnowledgeRejected("knowledge_forbidden")


def is_admin(db: Session) -> bool:
    row = db.one("select public.is_knowledge_admin() as ok")
    return bool(row and row["ok"])


# --- sources ---------------------------------------------------------------------------------


def create_source(db: Session, actor: Principal, data: dict) -> Row:
    return db.one(
        "insert into public.knowledge_sources (name, kind, url, author, license,"
        " usage_restrictions, published_on, retrieved_on, language, created_by)"
        " values (:name, :kind, :url, :author, :license, :usage_restrictions, :published_on,"
        f" :retrieved_on, :language, :actor) returning {SOURCE_COLUMNS}",
        actor=actor.user_id,
        **{k: data.get(k) for k in (
            "name", "kind", "url", "author", "license", "usage_restrictions",
            "published_on", "retrieved_on", "language",
        )},
    )  # fmt: skip


def list_sources(db: Session) -> list[Row]:
    return db.all(f"select {SOURCE_COLUMNS} from public.knowledge_sources order by name, id")


# --- checks on wording -------------------------------------------------------------------------


def _findings(db: Session, entry_id: UUID | None, language: str, content: dict) -> tuple[list, str]:
    """Flags for a new wording and its hash. An exact copy of other wording is refused."""
    texts = [content["title"], content["summary"], content["body"], content["topic"]]
    flags = safety.scan(*texts, *content["tags"], content.get("source_ref") or "")
    digest = safety.content_hash(content["title"], content["summary"], content["body"])
    same = db.one(
        "select entry_id from public.knowledge_versions where content_sha256 = :h limit 1", h=digest
    )
    if same:
        raise KnowledgeRejected("knowledge_duplicate")
    mine = set(retrieval.stems(content["title"] + " " + content["summary"]))
    others = db.all(
        "select distinct on (v.entry_id) v.entry_id, v.title, v.summary"
        " from public.knowledge_versions v join public.knowledge_entries e on e.id = v.entry_id"
        " where e.language = :language and v.category = :category and e.archived_at is null"
        " and v.status <> 'rejected' and (cast(:entry as uuid) is null or v.entry_id <> :entry)"
        " order by v.entry_id, v.version_no desc limit 500",
        language=language, category=content["category"], entry=entry_id,
    )  # fmt: skip
    for other in others:
        theirs = set(retrieval.stems(other["title"] + " " + other["summary"]))
        if mine and theirs and len(mine & theirs) / len(mine | theirs) >= NEAR_DUPLICATE:
            flags.append(
                {"code": "near_duplicate", "severity": "low", "entry_id": str(other["entry_id"])}
            )
            break
    return flags, digest


def _array(values: list[str]) -> str:
    """A text[] literal. Quoted, so a tag spelled `null` stays text instead of becoming NULL."""
    quoted = ('"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"' for v in values)
    return "{" + ",".join(quoted) + "}"


def _insert_version(
    db: Session, actor: Principal, entry_id: UUID, language: str, content: dict
) -> Row:
    flags, digest = _findings(db, entry_id, language, content)
    number = db.one(
        "select coalesce(max(version_no), 0) + 1 as n from public.knowledge_versions"
        " where entry_id = :id",
        id=entry_id,
    )["n"]
    return db.one(
        "insert into public.knowledge_versions (entry_id, version_no, category, topic, tags,"
        " difficulty, title, summary, body, source_id, source_ref, flags, content_sha256,"
        " change_note, created_by) values (:entry, :number, :category, :topic,"
        " cast(:tags as text[]), :difficulty, :title, :summary, :body, :source_id, :source_ref,"
        " cast(:flags as jsonb), :digest, :change_note, :actor)"
        f" returning {VERSION_COLUMNS}",
        entry=entry_id, number=number, tags=_array(content["tags"]), flags=json.dumps(flags),
        digest=digest, actor=actor.user_id,
        **{k: content.get(k) for k in (
            "category", "topic", "difficulty", "title", "summary", "body", "source_id",
            "source_ref", "change_note",
        )},
    )  # fmt: skip


# --- entries and versions ----------------------------------------------------------------------


def create_entry(db: Session, actor: Principal, data: dict) -> UUID:
    if data["scope"] == "workspace" and not data.get("workspace_id"):
        raise KnowledgeRejected("knowledge_workspace_required")
    taken = db.one(
        "select 1 as x from public.knowledge_entries where scope = :scope and slug = :slug"
        " and language = :language and coalesce(workspace_id, '00000000-0000-0000-0000-000000000000')"  # noqa: E501
        " = coalesce(cast(:workspace as uuid), '00000000-0000-0000-0000-000000000000')",
        scope=data["scope"], slug=data["slug"], language=data["language"],
        workspace=data.get("workspace_id") if data["scope"] == "workspace" else None,
    )  # fmt: skip
    if taken:
        raise KnowledgeRejected("knowledge_slug_taken")
    entry = db.one(
        "insert into public.knowledge_entries (scope, workspace_id, slug, language, created_by)"
        " values (:scope, :workspace, :slug, :language, :actor) returning id",
        scope=data["scope"],
        workspace=data.get("workspace_id") if data["scope"] == "workspace" else None,
        slug=data["slug"], language=data["language"], actor=actor.user_id,
    )  # fmt: skip
    _insert_version(db, actor, entry["id"], data["language"], data)
    return entry["id"]


def add_version(db: Session, actor: Principal, entry_id: UUID, data: dict) -> Row:
    entry = crud.found(
        db.one(
            "select id, language, archived_at from public.knowledge_entries where id = :id",
            id=entry_id,
        )
    )
    if entry["archived_at"] is not None:
        raise KnowledgeRejected("knowledge_entry_archived")
    return _insert_version(db, actor, entry_id, entry["language"], data)


def _version(db: Session, version_id: UUID) -> Row:
    return crud.found(
        db.one(
            f"select {VERSION_COLUMNS}, (select archived_at from public.knowledge_entries e"
            " where e.id = entry_id) as entry_archived from public.knowledge_versions"
            " where id = :id",
            id=version_id,
        )
    )


def submit(db: Session, version_id: UUID) -> Row:
    version = _version(db, version_id)
    if version["status"] != "draft" or version["entry_archived"] is not None:
        raise KnowledgeRejected("knowledge_bad_state")
    if version["source_id"] is None:
        raise KnowledgeRejected("knowledge_needs_source")
    if safety.blocking(version["flags"]) or safety.blocking(
        safety.scan(version["title"], version["summary"], version["body"], *version["tags"])
    ):
        raise KnowledgeRejected("knowledge_unsafe")
    return _set_status(db, version_id, "pending_review")


def withdraw(db: Session, version_id: UUID) -> Row:
    version = _version(db, version_id)
    if version["status"] != "pending_review":
        raise KnowledgeRejected("knowledge_not_pending")
    return _set_status(db, version_id, "draft")


def _set_status(
    db: Session,
    version_id: UUID,
    status: str,
    actor: Principal | None = None,
    note: str | None = None,
) -> Row:
    return db.one(
        "update public.knowledge_versions set status = :status,"
        " reviewed_by = coalesce(:reviewer, reviewed_by),"
        " reviewed_at = case when cast(:reviewer as uuid) is null then reviewed_at else now() end,"
        " review_note = coalesce(:note, review_note) where id = :id"
        f" returning {VERSION_COLUMNS}",
        id=version_id, status=status, reviewer=actor.user_id if actor else None, note=note,
    )  # fmt: skip


def approve(db: Session, actor: Principal, version_id: UUID, note: str | None) -> Row:
    version = _version(db, version_id)
    if version["status"] != "pending_review":
        raise KnowledgeRejected("knowledge_not_pending")
    if version["entry_archived"] is not None:
        raise KnowledgeRejected("knowledge_entry_archived")
    if version["created_by"] == actor.user_id and not get_settings().knowledge_self_approval:
        raise KnowledgeRejected("knowledge_self_review")
    if version["source_id"] is None:
        raise KnowledgeRejected("knowledge_needs_source")
    # Checked again: only text that passes now can ever become retrievable.
    if safety.blocking(
        safety.scan(version["title"], version["summary"], version["body"], *version["tags"])
    ):
        raise KnowledgeRejected("knowledge_unsafe")
    entry = db.one(
        "select active_version_id from public.knowledge_entries where id = :id",
        id=version["entry_id"],
    )
    if entry["active_version_id"]:
        _set_status(db, entry["active_version_id"], "archived", note="replaced by a newer version")
    approved = _set_status(db, version_id, "approved", actor, note)
    db.all(
        "update public.knowledge_entries set active_version_id = :v where id = :e",
        v=version_id,
        e=version["entry_id"],
    )
    return approved


def reject(db: Session, actor: Principal, version_id: UUID, note: str | None) -> Row:
    if not note or not note.strip():
        raise KnowledgeRejected("knowledge_note_required")
    version = _version(db, version_id)
    if version["status"] != "pending_review":
        raise KnowledgeRejected("knowledge_not_pending")
    return _set_status(db, version_id, "rejected", actor, note)


def archive_entry(db: Session, entry_id: UUID) -> None:
    entry = crud.found(
        db.one(
            "select active_version_id, archived_at from public.knowledge_entries where id = :id",
            id=entry_id,
        )
    )
    if entry["archived_at"] is not None:
        raise KnowledgeRejected("knowledge_bad_state")
    if entry["active_version_id"]:
        _set_status(db, entry["active_version_id"], "archived", note="entry archived")
    db.all(
        "update public.knowledge_entries set archived_at = now(), active_version_id = null"
        " where id = :id",
        id=entry_id,
    )


# --- reading ---------------------------------------------------------------------------------


def list_entries(
    db: Session,
    *,
    limit: int,
    offset: int,
    q: str | None,
    category: str | None,
    language: str | None,
    status: str | None,
    scope: str | None,
) -> tuple[list[Row], int]:
    from app.db.listing import Conditions, fetch

    conditions = Conditions()
    conditions.add_if(category, "v.category = :category", "category")
    conditions.add_if(language, "e.language = :language", "language")
    conditions.add_if(scope, "e.scope = :scope", "scope")
    if status == "archived":
        conditions.add("e.archived_at is not null")
    elif status:
        conditions.add("e.archived_at is null and v.status = :status", status=status)
    conditions.search(q, "v.title", "v.topic", "e.slug", "array_to_string(v.tags, ' ')")
    return fetch(
        db, columns=ITEM_COLUMNS, source=ITEM_SOURCE, conditions=conditions,
        order="e.updated_at desc, e.id", limit=limit, offset=offset,
    )  # fmt: skip


def get_entry(db: Session, entry_id: UUID) -> dict:
    items = db.all(f"select {ITEM_COLUMNS} from {ITEM_SOURCE} where e.id = :id", id=entry_id)
    if not items:
        raise NotFound()
    entry = db.one(
        "select active_version_id, archived_at from public.knowledge_entries where id = :id",
        id=entry_id,
    )
    versions = db.all(
        f"select {VERSION_COLUMNS} from public.knowledge_versions where entry_id = :id"
        " order by version_no desc",
        id=entry_id,
    )
    events = db.all(
        "select id, version_id, action, actor_id, note, created_at from public.knowledge_events"
        " where entry_id = :id order by created_at desc, id limit 200",
        id=entry_id,
    )
    ids = [v["source_id"] for v in versions if v["source_id"]]
    sources = [s for s in list_sources(db) if s["id"] in ids]
    return {
        "entry": items[0], "active_version_id": entry["active_version_id"],
        "archived_at": entry["archived_at"], "versions": versions, "events": events,
        "sources": sources,
    }  # fmt: skip


def search(db: Session, question: str, *, language: str | None, category: str | None, limit: int):
    return retrieval.retrieve(
        db, question, limit=limit, language=language, categories=[category] if category else None
    )


# --- import ----------------------------------------------------------------------------------


def import_bundle(db: Session, actor: Principal, bundle: dict) -> dict:
    """Sources and entries from a file. Each entry lands as a draft (or pending, when it passes)."""
    created, skipped = 0, []
    source_ids = [create_source(db, actor, s)["id"] for s in bundle["sources"]]
    for position, item in enumerate(bundle["entries"]):
        chosen = item.get("source")
        if chosen is not None and chosen >= len(source_ids):
            raise KnowledgeRejected("knowledge_import_invalid")
        data = item | {
            "source_id": source_ids[chosen] if chosen is not None else item.get("source_id")
        }
        try:
            with_savepoint(db, lambda d=data: _import_one(db, actor, d, bundle["submit"]))
        except KnowledgeRejected as exc:
            skipped.append({"position": position, "slug": item["slug"], "code": exc.code})
            continue
        created += 1
    return {"created": created, "skipped": skipped}


def _import_one(db: Session, actor: Principal, data: dict, submit_it: bool) -> None:
    entry_id = create_entry(db, actor, data)
    if submit_it:
        version = db.one(
            "select id from public.knowledge_versions where entry_id = :id", id=entry_id
        )
        try:
            submit(db, version["id"])
        except KnowledgeRejected:
            pass  # stays a draft with its flags, for the reviewer to see


def with_savepoint(db: Session, work) -> None:
    """A refused entry must not undo the ones before it."""
    db.all("savepoint knowledge_item")
    try:
        work()
    except KnowledgeRejected:
        db.all("rollback to savepoint knowledge_item")
        raise
    db.all("release savepoint knowledge_item")

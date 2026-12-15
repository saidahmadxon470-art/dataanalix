"""Analyst conversations: who owns them, which dataset they are about, and what was said.

Users read and delete their own through row level security. Conversations and answers are
written by the analyst (the API's writer role) after a question was answered, never half way.
"""

import json
from uuid import UUID

from app.db import crud
from app.db.database import Row, Session
from app.db.listing import Conditions, direction, fetch
from app.services import datasets

TABLE = "conversations"
LIST_COLUMNS = """
  c.id, c.workspace_id, c.project_id, c.dataset_id, d.name as dataset_name,
  d.parent_id is not null as dataset_is_cleaned, c.sheet, c.title, c.created_at, c.updated_at,
  (select count(*) from public.messages m where m.conversation_id = c.id and m.role = 'user')
    as questions
"""
SOURCE = "public.conversations c left join public.datasets d on d.id = c.dataset_id"


def search(
    db: Session,
    *,
    limit: int,
    offset: int,
    q: str | None = None,
    dataset_id: UUID | None = None,
    project_id: UUID | None = None,
) -> tuple[list[Row], int]:
    if dataset_id is not None:
        datasets.get(db, dataset_id)
    conditions = Conditions()
    conditions.add_if(dataset_id, "c.dataset_id = :dataset", "dataset")
    conditions.add_if(project_id, "c.project_id = :project", "project")
    conditions.search(q, "c.title", "d.name")
    return fetch(
        db,
        columns=LIST_COLUMNS,
        source=SOURCE,
        conditions=conditions,
        order=f"c.updated_at {direction(True)}, c.id",
        limit=limit,
        offset=offset,
    )


def get(db: Session, conversation_id: UUID) -> Row:
    return crud.found(
        db.one(
            f"select {LIST_COLUMNS} from {SOURCE} where c.id = :id",
            id=conversation_id,
        )
    )


def delete(db: Session, conversation_id: UUID) -> None:
    crud.delete(db, TABLE, conversation_id)


def messages(db: Session, conversation_id: UUID, limit: int = 200) -> list[Row]:
    return db.all(
        "select id, role, content, metadata, created_at from public.messages"
        " where conversation_id = :id order by created_at, id limit :limit",
        id=conversation_id,
        limit=limit,
    )


def recent(db: Session, conversation_id: UUID, count: int) -> list[Row]:
    rows = db.all(
        "select role, content from public.messages where conversation_id = :id"
        " order by created_at desc, id desc limit :count",
        id=conversation_id,
        count=count,
    )
    return rows[::-1]


def run_results(db: Session, run_ids: list[UUID]) -> dict[str, Row]:
    """The stored numbers of the runs an answer refers to (row level security applies)."""
    found: dict[str, Row] = {}
    for run_id in run_ids:
        row = db.one(
            "select id, operation, status, result, warnings, error_message"
            " from public.analysis_runs where id = :id",
            id=run_id,
        )
        if row:
            found[str(row["id"])] = row
    return found


def save_exchange(
    db: Session,
    *,
    conversation: Row | None,
    dataset: Row,
    sheet: int,
    title: str,
    question: str,
    answer: str,
    metadata: dict,
) -> tuple[UUID, Row, Row]:
    """Both messages together (and the conversation, if new), in the caller's transaction.

    The caller runs this in the writer role. If anything fails the whole exchange is
    rolled back, so the history never holds a question without its answer.
    """
    if conversation is None:
        created = db.one(
            "insert into public.conversations (workspace_id, project_id, dataset_id, sheet, title)"
            " values (:workspace, :project, :dataset, :sheet, :title) returning id",
            workspace=dataset["workspace_id"],
            project=dataset["project_id"],
            dataset=dataset["id"],
            sheet=sheet,
            title=title,
        )
        conversation_id = created["id"]
    else:
        conversation_id = conversation["id"]
    insert = (
        "insert into public.messages (workspace_id, conversation_id, role, content, metadata,"
        " created_at) values (:workspace, :conversation, :role, :content,"
        " cast(:metadata as jsonb), clock_timestamp())"
        " returning id, role, content, metadata, created_at"
    )
    user = db.one(
        insert,
        workspace=dataset["workspace_id"],
        conversation=conversation_id,
        role="user",
        content=question,
        metadata="{}",
    )
    assistant = db.one(
        insert,
        workspace=dataset["workspace_id"],
        conversation=conversation_id,
        role="assistant",
        content=answer,
        metadata=json.dumps(metadata, default=str),
    )
    db.all("update public.conversations set updated_at = now() where id = :id", id=conversation_id)
    return conversation_id, user, assistant


def save_answer(
    db: Session, *, conversation: Row, dataset: Row, answer: str, metadata: dict
) -> Row:
    """One assistant message in an existing conversation (the answer to a confirmed plan)."""
    row = db.one(
        "insert into public.messages (workspace_id, conversation_id, role, content, metadata,"
        " created_at) values (:workspace, :conversation, 'assistant', :content,"
        " cast(:metadata as jsonb), clock_timestamp())"
        " returning id, role, content, metadata, created_at",
        workspace=dataset["workspace_id"],
        conversation=conversation["id"],
        content=answer,
        metadata=json.dumps(metadata, default=str),
    )
    db.all(
        "update public.conversations set updated_at = now() where id = :id", id=conversation["id"]
    )
    return row


def message(db: Session, conversation_id: UUID, message_id: UUID) -> Row:
    """One message of the conversation (404 when it is not the caller's or not there)."""
    return crud.found(
        db.one(
            "select id, role, content, metadata, created_at from public.messages"
            " where id = :id and conversation_id = :conversation",
            id=message_id,
            conversation=conversation_id,
        )
    )


def answered_plan(db: Session, conversation_id: UUID, message_id: UUID) -> bool:
    """True when an answer already refers to this plan (it runs once)."""
    return (
        db.one(
            "select 1 as found from public.messages where conversation_id = :c"
            " and metadata->>'plan_message_id' = :m limit 1",
            c=conversation_id,
            m=str(message_id),
        )
        is not None
    )

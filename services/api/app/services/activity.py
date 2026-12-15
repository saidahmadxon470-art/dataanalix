"""What happened, newest first, read from the records that exist now.

Nothing is copied into a separate log: an entry is as accurate as the record it comes from,
belongs to its owner by the same row level security, and disappears with it when it is
deleted. The audit trail (who changed what, never the contents) is the permanent record.
"""

from uuid import UUID

from app.db.database import Row, Session
from app.services import projects

MAX_WINDOW = 1000

# Each branch is cut to the newest rows that could still be on the page before the branches
# are joined, so a long history is never sorted whole.
BRANCHES = {
    "project": """
        select 'project' as kind, p.created_at as at, 'succeeded' as status, p.name as title,
               p.id as id, p.id as project_id, p.name as project_name,
               null::uuid as dataset_id, null::text as dataset_name
        from public.projects p where {scope}
        order by p.created_at desc limit :window
    """,
    "upload": """
        select 'upload', d.uploaded_at, 'succeeded', d.name, d.id, p.id, p.name, d.id, d.name
        from public.datasets d join public.projects p on p.id = d.project_id
        where d.parent_id is null and d.uploaded_at is not null and {scope}
        order by d.uploaded_at desc limit :window
    """,
    # A cleaned version appears when it was made; a cleaning that failed, when it was tried.
    "cleaned": """
        select 'cleaning', d.created_at, 'succeeded', d.name, d.id, p.id, p.name,
               parent.id, parent.name
        from public.datasets d
        join public.datasets parent on parent.id = d.parent_id
        join public.projects p on p.id = d.project_id
        where {scope}
        order by d.created_at desc limit :window
    """,
    "cleaning_failed": """
        select 'cleaning', r.created_at, 'failed', d.name, r.id, p.id, p.name, d.id, d.name
        from public.analysis_runs r
        join public.datasets d on d.id = r.dataset_id
        join public.projects p on p.id = d.project_id
        where r.operation = 'clean' and r.status = 'failed' and {scope}
        order by r.created_at desc limit :window
    """,
    "analysis": """
        select 'analysis', r.created_at,
               case when r.status in ('queued', 'running') then 'unfinished' else r.status end,
               r.operation, r.id, p.id, p.name, d.id, d.name
        from public.analysis_runs r
        join public.datasets d on d.id = r.dataset_id
        join public.projects p on p.id = d.project_id
        where r.operation <> 'clean' and {scope}
        order by r.created_at desc limit :window
    """,
    "chart": """
        select 'chart', c.created_at, 'succeeded', c.name, c.id, p.id, p.name, d.id, d.name
        from public.charts c
        join public.datasets d on d.id = c.dataset_id
        join public.projects p on p.id = d.project_id
        where {scope}
        order by c.created_at desc limit :window
    """,
}


def recent(db: Session, *, limit: int, offset: int, project_id: UUID | None = None) -> list[Row]:
    if project_id is not None:
        projects.get(db, project_id)  # 404 for anyone else's
    window = min(limit + offset, MAX_WINDOW)
    parts = []
    for branch in BRANCHES.values():
        scope = "p.id = :project" if project_id is not None else "true"
        parts.append(f"({branch.format(scope=scope)})")
    params = {"window": window, "page_limit": limit, "page_offset": offset}
    if project_id is not None:
        params["project"] = project_id
    return db.all(
        f"select * from ({' union all '.join(parts)}) activity"
        " order by at desc, id limit :page_limit offset :page_offset",
        **params,
    )

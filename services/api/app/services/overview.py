from app.db.database import Row, Session

# Row level security limits every count to the caller's own rows.
QUERY = """
select (select count(*) from public.workspaces) as workspaces,
       (select count(*) from public.projects) as projects,
       (select count(*) from public.datasets) as datasets,
       (select count(*) from public.analysis_runs) as analysis_runs,
       (select count(*) from public.charts) as charts
"""


def get(db: Session) -> Row:
    return db.one(QUERY)

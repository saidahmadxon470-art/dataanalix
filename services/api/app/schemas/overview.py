from pydantic import BaseModel


class Overview(BaseModel):
    """How much the signed-in user has stored. Counted from their own rows."""

    workspaces: int
    projects: int
    datasets: int
    analysis_runs: int
    charts: int

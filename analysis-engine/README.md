# analysis-engine

Deterministic Python analytics, separate from the web API so it can be tested on its own and
later run in a worker. It holds value type detection (`values.py`), data profiling
(`profiling.py`), cleaning rules (`cleaning.py`) and the analysis operations (`analytics/`). It
never opens a file: the caller feeds it values. Only `analytics` needs Pandas, NumPy and DuckDB.
The calculation rules are in [docs/api.md](../docs/api.md#analysis).

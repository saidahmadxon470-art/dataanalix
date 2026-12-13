# analysis-engine

Deterministic Python analytics, separate from the web API so it can be tested on its own and
later run in a worker. Phase 1 contains the contracts only (`src/dataanalix_engine/contracts.py`).

Pandas, NumPy and DuckDB are added when the first real operation is written.

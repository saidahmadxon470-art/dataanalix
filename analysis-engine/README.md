# analysis-engine

Deterministic Python analytics, separate from the web API so it can be tested on its own and
later run in a worker. It holds the operation contracts (`src/dataanalix_engine/contracts.py`), value type detection
(`values.py`) and data profiling (`profiling.py`). It uses the standard library only and never
opens a file: the caller feeds it each column's distinct values with their counts.

Pandas, NumPy and DuckDB are added when the first real operation is written.

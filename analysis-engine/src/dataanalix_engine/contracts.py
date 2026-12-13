"""Contracts for analytics operations.

Rules every implementation follows:
- Same input and parameters give the same output (seed any randomness explicitly).
- No network calls and no AI calls. AI may choose operations and explain results;
  it never computes the numbers.
- Caveats (small sample, missing values, ...) are reported, not hidden.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class OperationResult:
    operation: str
    version: str
    values: Mapping[str, Any]
    warnings: tuple[str, ...] = field(default_factory=tuple)


@runtime_checkable
class Operation(Protocol):
    name: str
    version: str

    def run(self, data: Any, params: Mapping[str, Any]) -> OperationResult:
        """`data` is left open until Phase 3 chooses between DuckDB relations and DataFrames."""
        ...

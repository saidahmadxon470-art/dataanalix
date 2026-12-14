"""Runs one named operation and returns a structured result. No code is ever evaluated:
an operation is a fixed function, and its parameters are checked values."""

import time

from dataanalix_engine.analytics import aggregation, outliers, shapes, statistics, timeseries
from dataanalix_engine.analytics.context import Context, Limits
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.loading import compile_filters
from dataanalix_engine.analytics.results import clean
from dataanalix_engine.analytics.source import Source

VERSION = "1"

OPERATIONS = {
    "summary": statistics.summary,
    "distribution": statistics.distribution,
    "correlation": statistics.correlation,
    "crosstab": statistics.crosstab,
    "frequency": aggregation.frequency,
    "aggregate": aggregation.aggregate,
    "ratio": aggregation.ratio,
    "ranking": aggregation.ranking,
    "compare": aggregation.compare,
    "rows": aggregation.rows,
    "trend": timeseries.trend,
    "outliers": outliers.outliers,
    "series": shapes.series,
    "points": shapes.points,
    "boxplot": shapes.boxplot,
}


def run(
    source: Source, operation: str, parameters: dict, filters=(), limits: Limits | None = None
) -> dict:
    """Raises AnalyticsError. The same source and arguments always give the same `data`."""
    started = time.perf_counter()
    if operation not in OPERATIONS or not isinstance(parameters, dict):
        raise AnalyticsError("analysis_bad_parameter")
    filters = list(filters)
    context = Context(source, compile_filters(source, filters), limits or Limits())
    try:
        data = OPERATIONS[operation](context, parameters)
        backend = context.backend.name
        if not context.loaded.rows:
            context.warn("no_matching_rows")
    finally:
        context.close()
    return {
        "operation": operation,
        "version": VERSION,
        "status": "succeeded",
        "engine": backend,
        "parameters": parameters,
        "filters": filters,
        "columns": clean(
            [
                {"index": i, "name": source.columns[i].name, "type": source.columns[i].type}
                for i in context.used
            ]
        ),
        "rows_total": source.rows,
        "rows_used": context.loaded.rows,
        "data": clean(data),
        "warnings": context.warnings,
        "duration_ms": round((time.perf_counter() - started) * 1000),
    }

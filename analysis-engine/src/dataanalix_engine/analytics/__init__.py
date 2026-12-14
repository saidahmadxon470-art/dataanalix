"""Deterministic analytics over a table. Independent of the web app and of any AI provider."""

from dataanalix_engine.analytics.context import Limits
from dataanalix_engine.analytics.engine import OPERATIONS, VERSION, run
from dataanalix_engine.analytics.errors import AnalyticsError
from dataanalix_engine.analytics.source import Column, MemorySource, Source

__all__ = [
    "OPERATIONS",
    "VERSION",
    "AnalyticsError",
    "Column",
    "Limits",
    "MemorySource",
    "Source",
    "run",
]

"""Compact results for the model, and a check that its explanation invents no numbers."""

import json
import re
from typing import Any

MAX_ROWS = 25
MAX_CHARS = 8000
_NUMBER = re.compile(r"(?<![\w.])-?\d[\d,\s]*(?:\.\d+)?(?:e[+-]?\d+)?%?", re.IGNORECASE)
_SMALL = 20  # "top 3", "two periods": counting words are not statistics


def compact(value: Any, rows: int = MAX_ROWS) -> Any:
    """The same result with long lists cut, so the prompt stays bounded."""
    if isinstance(value, list):
        cut = [compact(item, rows) for item in value[:rows]]
        return cut + [{"omitted": len(value) - rows}] if len(value) > rows else cut
    if isinstance(value, dict):
        return {key: compact(item, rows) for key, item in value.items()}
    if isinstance(value, str):
        return value[:120]
    return value


def for_model(results: list[dict]) -> str:
    rows = MAX_ROWS
    while True:
        text = json.dumps(compact(results, rows), default=str, ensure_ascii=False)
        if len(text) <= MAX_CHARS or rows <= 3:
            return text[:MAX_CHARS]
        rows //= 2


def _numbers(value: Any, found: set[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        found.add(float(value))
    elif isinstance(value, str):
        for token in _NUMBER.findall(value):
            _add(token, found)
    elif isinstance(value, list):
        for item in value:
            _numbers(item, found)
    elif isinstance(value, dict):
        for item in value.values():
            _numbers(item, found)


def _add(token: str, found: set[float]) -> None:
    try:
        found.add(float(token.replace(",", "").replace(" ", "").rstrip("%")))
    except ValueError:
        pass


def _close(number: float, known: set[float]) -> bool:
    for value in known:
        # The text may round to what a reader needs: 12.3457 -> 12.35, 0.1234 -> 12.34%.
        for shown in (value, value * 100):
            if abs(number - shown) <= max(abs(shown) * 0.005, 0.0051):
                return True
    return False


def unverified(texts: list[str], results: list[Any], question: str) -> list[str]:
    """Numbers in the model's text that are in neither the results nor the question."""
    known: set[float] = set()
    _numbers(results, known)
    _numbers(question, known)
    bad = []
    for text in texts:
        for token in _NUMBER.findall(text):
            probe: set[float] = set()
            _add(token, probe)
            for number in probe:
                if abs(number) <= _SMALL and number == int(number):
                    continue
                if number == int(number) and 1900 <= number <= 2100:
                    continue  # a year
                if not _close(number, known):
                    bad.append(token.strip())
    return bad

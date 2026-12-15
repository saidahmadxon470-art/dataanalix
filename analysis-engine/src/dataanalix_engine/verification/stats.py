"""Plain-Python statistics for the verifier: standard library only, no NumPy or pandas.

Written from the definitions (not copied from the engine) so a mistake in one is not repeated
in the other: variance and standard deviation are of a sample, quantiles interpolate linearly,
skewness is the adjusted Fisher-Pearson coefficient.
"""

import math


def total(values: list[float]) -> float | None:
    return math.fsum(values) if values else None


def mean(values: list[float]) -> float | None:
    return math.fsum(values) / len(values) if values else None


def quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    below = math.floor(position)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (ordered[above] - ordered[below]) * (position - below)


def variance(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    centre = math.fsum(values) / len(values)
    return math.fsum((x - centre) ** 2 for x in values) / (len(values) - 1)


def std_dev(values: list[float]) -> float | None:
    spread = variance(values)
    return None if spread is None else math.sqrt(spread)


def skewness(values: list[float]) -> float | None:
    n = len(values)
    if n < 3:
        return None
    centre = math.fsum(values) / n
    m2 = math.fsum((x - centre) ** 2 for x in values) / n
    if m2 == 0:
        return None
    m3 = math.fsum((x - centre) ** 3 for x in values) / n
    return (m3 / m2**1.5) * math.sqrt(n * (n - 1)) / (n - 2)


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    at = 0
    while at < len(order):
        end = at
        while end + 1 < len(order) and values[order[end + 1]] == values[order[at]]:
            end += 1
        for i in order[at : end + 1]:
            ranks[i] = (at + end) / 2 + 1
        at = end + 1
    return ranks


def correlation(a: list[float], b: list[float], method: str = "pearson") -> float | None:
    """None when fewer than three pairs or when one side does not vary."""
    if len(a) < 3 or max(a) == min(a) or max(b) == min(b):
        return None
    if method == "spearman":
        a, b = _ranks(a), _ranks(b)
    ma, mb = math.fsum(a) / len(a), math.fsum(b) / len(b)
    covariance = math.fsum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    spread = math.sqrt(math.fsum((x - ma) ** 2 for x in a) * math.fsum((y - mb) ** 2 for y in b))
    return covariance / spread if spread else None

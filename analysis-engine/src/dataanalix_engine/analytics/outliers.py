"""Values far from the rest, by one of two documented rules. Nothing is removed."""

from dataanalix_engine.analytics.context import Context
from dataanalix_engine.analytics.results import percent
from dataanalix_engine.analytics.validation import choice, column, number

# Tukey's "far out" fence, the same as profiling uses; 1.5 is the usual looser one.
IQR_THRESHOLD = 3.0
# Iglewicz and Hoaglin's modified z-score.
MAD_THRESHOLD = 3.5
MAD_SCALE = 0.6744897501960817  # the 0.75 quantile of the normal distribution
EXAMPLES = 20


def outliers(context: Context, params: dict) -> dict:
    index = column(context.source, params.get("column"))
    method = choice(params.get("method", "iqr"), ("iqr", "mad"))
    default = IQR_THRESHOLD if method == "iqr" else MAD_THRESHOLD
    threshold = params.get("threshold")
    threshold = default if threshold is None else number(threshold, 0.5, 10)
    field = context.number(index)
    backend = context.load([field])
    context.require(field)
    name = field.name
    count, q1, median, q3 = backend.group(
        [], [("count", name), ("quantile", name, 0.25), ("median", name), ("quantile", name, 0.75)]
    )[0][0]

    low = high = None
    found, examples = 0, []
    if count < 4:
        context.warn("small_sample", index, count)
    else:
        if method == "iqr":
            spread = float(q3) - float(q1)
            low, high = float(q1) - threshold * spread, float(q3) + threshold * spread
        else:
            spread = backend.mad(name, float(median))
            reach = threshold * spread / MAD_SCALE
            low, high = float(median) - reach, float(median) + reach
        if spread == 0:
            # Over half the values are equal: every other value would be "far".
            context.warn("no_spread", index)
            low = high = None
        else:
            found, examples = backend.outside(name, low, high, EXAMPLES)
    return {
        "column": index,
        "method": method,
        "threshold": threshold,
        "values": count,
        "median": median,
        "q1": q1,
        "q3": q3,
        "lower": low,
        "upper": high,
        "count": found,
        "percent": percent(found, count),
        "examples": [{"row": int(row), "value": value} for row, value in examples],
    }

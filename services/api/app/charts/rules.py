"""Which charts make sense for which data, and which calculation each one needs.

A chart that would mislead is refused with a reason rather than drawn: a line through
unordered categories, a pie of averages or of negative amounts, stacked medians.
"""

from dataanalix_engine.analytics import AnalyticsError

ADDITIVE = ("count", "sum")  # only these add up to a whole
TIME = ("date", "datetime")
NUMBERS = ("integer", "decimal")


class NotSuitable(Exception):
    def __init__(self, code: str, column: int | None = None):
        super().__init__(code)
        self.code = code
        self.column = column


def plan(config: dict, types: list[str]) -> tuple[str, dict]:
    """The engine operation and parameters for a chart. `types` are the sheet's column types."""
    kind = config["type"]

    def type_of(column: int) -> str:
        if column >= len(types):
            raise AnalyticsError("analysis_bad_column", column)
        return types[column]

    if kind == "scatter":
        params = {"x": config["x"], "y": config["y"]}
        if config.get("split") is not None:
            params["split"] = config["split"]
        return "points", params
    if kind == "histogram":
        params = {"column": config["x"]}
        if config.get("bins") is not None:
            params["bins"] = config["bins"]
        return "distribution", params
    if kind == "box":
        params = {"column": config["y"]}
        if config.get("x") is not None:
            params["by"] = config["x"]
        return "boxplot", params
    if kind == "heatmap":
        return "correlation", {"columns": config["columns"], "method": config["method"]}

    x, measure = config["x"], config["y"]
    x_type = type_of(x)
    additive = measure["fn"] in ADDITIVE
    split = config.get("split")
    share = kind in ("pie", "donut")
    if share or kind == "stacked" or (kind == "area" and split is not None):
        if not additive:
            raise NotSuitable("chart_not_additive")
    if kind == "stacked" and split is None:
        raise NotSuitable("chart_needs_split")

    # A period makes any readable date column a date axis; without one, dates get months.
    period = config.get("period") or ("month" if x_type in TIME else None)
    line = kind in ("line", "area")
    if line and period is None and x_type not in NUMBERS:
        raise NotSuitable("chart_needs_order", x)
    ordered = not share and (line or period is not None or config.get("order") == "category")

    params = {
        "x": {"column": x} if period is None else {"column": x, "period": period},
        "measure": measure,
        "order": "category" if ordered else "value",
        # An axis in order shows every point; bars of categories show the largest.
        "limit": 1000 if ordered and (line or period is not None) else config["limit"],
    }
    if split is not None:
        params["split"] = split
    return "series", params


def check_result(config: dict, data: dict) -> None:
    """What can only be known from the values."""
    if config["type"] in ("pie", "donut"):
        lowest = data.get("minimum")
        if lowest is not None and lowest < 0:
            raise NotSuitable("chart_negative_values", config["y"].get("column"))

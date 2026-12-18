"""Numbers and dates as a reader of each language expects them."""

import math
from datetime import datetime


def number(value, language: str = "en", digits: int = 2) -> str:
    """12345.678 -> '12,345.68' (English) or '12 345,68' (Uzbek). None -> a dash."""
    if value is None:
        return "-"
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "-"
    if float(value).is_integer() and abs(value) < 1e15:
        text = f"{int(value):,}"
    else:
        text = f"{value:,.{digits}f}".rstrip("0").rstrip(".")
        if text in ("-0", ""):
            text = "0"
    if language == "uz":
        return text.replace(",", " ").replace(".", ",")
    return text


def percent(value, language: str = "en") -> str:
    return "-" if value is None else number(value, language, 1) + "%"


def timestamp(moment: datetime, language: str = "en") -> str:
    return moment.strftime("%Y-%m-%d %H:%M") + " UTC"

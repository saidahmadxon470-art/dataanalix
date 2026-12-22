"""Log setup. Text for a person at a terminal, one JSON object per line for a log service.

Nothing here adds request bodies, tokens, file names or cell values: loggers in this code base
already log identifiers and counts only, and this module keeps that way by writing just the
message, the level, the logger name and an exception's type and trace.
"""

import json
import logging
import sys
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def configure(level: str, log_format: str) -> None:
    """Replaces the root handlers, and makes uvicorn's own loggers use the same format."""
    root = logging.getLogger()
    # One handler of ours, however often the application is built; other handlers are left alone.
    handler = next((h for h in root.handlers if getattr(h, "_dataanalix", False)), None)
    if handler is None:
        handler = logging.StreamHandler(sys.stderr)
        handler._dataanalix = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    if log_format == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    root.setLevel(level)
    # The access log is left as uvicorn set it: the images switch it off (it would carry user and
    # file ids in addresses), and a person debugging locally may want it.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True

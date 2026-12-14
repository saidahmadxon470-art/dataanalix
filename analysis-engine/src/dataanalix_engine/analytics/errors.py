class AnalyticsError(Exception):
    """An analysis that cannot be run. `code` is stable; callers translate it."""

    def __init__(self, code: str, column: int | None = None):
        super().__init__(code if column is None else f"{code} (column {column})")
        self.code = code
        self.column = column

"""In-memory execution with pandas and NumPy, for tables that comfortably fit."""

import numpy as np
import pandas as pd

from dataanalix_engine.analytics.loading import ROW


class PandasBackend:
    name = "pandas"

    def __init__(self, fields: list[str], numeric: set[str]):
        self._batches: list[dict] = []
        self._fields = [ROW, *fields]
        self._numeric = numeric
        self._frame: pd.DataFrame | None = None

    def append(self, batch: dict) -> None:
        self._batches.append(batch)

    def close(self) -> None:
        self._batches, self._frame = [], None

    @property
    def frame(self) -> pd.DataFrame:
        if self._frame is None:
            data = {}
            for name in self._fields:
                parts = [batch[name] for batch in self._batches]
                if parts:
                    cells = np.concatenate(parts)
                else:
                    empty = np.int64 if name == ROW else object
                    cells = np.empty(0, dtype=np.float64 if name in self._numeric else empty)
                # Text stays `object`, so a missing value stays None.
                data[name] = pd.Series(cells, dtype=cells.dtype)
            self._frame = pd.DataFrame(data)
            self._batches = []
        return self._frame

    def group(self, keys, measures, order=None, limit=None):
        """Rows of (keys..., measures...), and how many groups there are."""
        frame = self.frame
        if not keys:
            return [tuple(_measure(frame, *m) for m in measures)], 1
        if frame.empty:
            return [], 0
        # One vectorised pass per measure: a key with very many groups must stay fast.
        grouped = frame.groupby(keys, sort=False, dropna=False)
        sizes = grouped.size()
        columns = [_grouped(grouped, sizes, *m) for m in measures]
        found = []
        for key, *results in zip(sizes.index.tolist(), *columns, strict=True):
            key = key if isinstance(key, tuple) else (key,)
            key = tuple(None if pd.isna(k) else k for k in key)
            found.append(key + tuple(None if pd.isna(r) else r for r in results))
        total = len(found)
        _sort(found, len(keys), order)
        return found[:limit], total

    def select(self, fields, sort, limit):
        frame = self.frame
        if sort:
            names = [name for name, _ in sort]
            frame = frame.sort_values(
                [*names, ROW],
                ascending=[not down for _, down in sort] + [True],
                na_position="last",
                kind="stable",
            )
        return [
            tuple(None if pd.isna(v) else v for v in row)
            for row in frame[list(fields)].head(limit).itertuples(index=False, name=None)
        ]

    def histogram(self, field, low, width, bins):
        cells = self.frame[field].dropna().to_numpy()
        at = np.minimum(((cells - low) / width).astype(np.int64), bins - 1)
        return np.bincount(at, minlength=bins).tolist()

    def mad(self, field, median):
        cells = self.frame[field].dropna().to_numpy()
        return float(np.median(np.abs(cells - median))) if cells.size else None

    def outside(self, field, low, high, examples):
        cells = self.frame[field]
        found = self.frame[(cells < low) | (cells > high)]
        first = found.sort_values(ROW).head(examples)
        return len(found), list(zip(first[ROW].tolist(), first[field].tolist(), strict=True))

    def sample(self, fields, filled, limit):
        """Rows with every `filled` value: how many, and an even selection of at most `limit`
        in row order, to which the rows holding each smallest and largest value are added."""
        frame = self.frame.dropna(subset=list(filled)).sort_values(ROW, kind="stable")
        total = len(frame)
        step = -(-total // limit) if total else 1
        keep = set(range(0, total, step))
        if step > 1:
            for name in filled:
                cells = frame[name].to_numpy()
                keep |= {int(cells.argmin()), int(cells.argmax())}  # the first of equals
        chosen = frame.iloc[sorted(keep)][list(fields)]
        return total, [
            tuple(None if pd.isna(v) else v for v in row)
            for row in chosen.itertuples(index=False, name=None)
        ]

    def whiskers(self, field, by, key, low, high, examples):
        frame = self.frame.dropna(subset=[field])
        if by is not None:
            frame = frame[frame[by].isna() if key is None else frame[by] == key]
        cells = frame[field]
        inside = cells[(cells >= low) & (cells <= high)]
        beyond = frame[(cells < low) | (cells > high)].sort_values(ROW)
        first = beyond.head(examples)
        return (
            inside.min(),
            inside.max(),
            len(beyond),
            list(zip(first[ROW].tolist(), first[field].tolist(), strict=True)),
        )

    def correlation(self, first, second, method):
        pair = self.frame[[first, second]].dropna()
        if method == "spearman":
            pair = pair.rank(method="average")
        a, b = pair[first].to_numpy(), pair[second].to_numpy()
        if len(pair) < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
            return None, len(pair)
        return float(np.corrcoef(a, b)[0, 1]), len(pair)


def _measure(frame: pd.DataFrame, function: str, field: str | None = None, argument=None):
    if field is None:
        return len(frame)
    series = frame[field].dropna()
    if function == "count":
        return len(series)
    if function == "unique":
        return int(series.nunique())
    if series.empty:
        return None
    if function == "min":
        return series.min()
    if function == "max":
        return series.max()
    if function == "sum":
        return series.sum()
    if function == "mean":
        return series.mean()
    if function == "median":
        return series.median()
    if function == "variance":
        return series.var()  # sample: divided by n - 1
    if function == "std_dev":
        return series.std()
    if function == "quantile":
        return series.quantile(argument)  # linear interpolation
    if function == "skewness":
        return series.skew()
    raise ValueError(function)


def _grouped(grouped, sizes, function: str, field: str | None = None, argument=None) -> list:
    """`_measure` for every group at once, in the order of `sizes`."""
    if field is None:
        return sizes.tolist()
    series = grouped[field]
    if function == "count":
        result = series.count()
    elif function == "unique":
        result = series.nunique()
    elif function == "sum":
        result = series.sum(min_count=1)  # nothing to add up is unknown, not zero
    elif function == "quantile":
        result = series.quantile(argument)
    elif function == "variance":
        result = series.var()
    elif function == "std_dev":
        result = series.std()
    else:  # min, max, mean, median
        result = getattr(series, function)()
    return result.tolist()


def _sort(rows: list[tuple], keys: int, order) -> None:
    """By one position if asked, ties and the rest by the keys. Missing values come last."""
    rows.sort(key=lambda row: tuple((k is None, "" if k is None else k) for k in row[:keys]))
    if order is None:
        return
    at, descending = order
    present = [row for row in rows if not _null(row[at])]
    present.sort(key=lambda row: row[at], reverse=descending)  # stable: keeps the key order
    rows[:] = present + [row for row in rows if _null(row[at])]


def _null(value) -> bool:
    return value is None or value != value  # NaN

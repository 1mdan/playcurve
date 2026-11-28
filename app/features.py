import math

import pandas as pd

FEATURES = ["log_ret1", "log_avg0", "log_peak_ratio0", "is_free"]  # порядок як у навчанні


def month_index(history: pd.DataFrame) -> pd.DataFrame:
    """Додає k: номер календарного місяця від першого місяця в даних."""
    h = history.sort_values("month").reset_index(drop=True).copy()
    first = h["month"].iloc[0]
    h["k"] = (h["month"].dt.year - first.year) * 12 + (h["month"].dt.month - first.month)
    return h


def gap_months(release_date, first_month) -> int | None:
    """Скільки місяців між релізом і першим місяцем історії (<0: історія починається раніше релізу)."""
    if release_date is None or pd.isna(release_date):
        return None
    return (first_month.year - release_date.year) * 12 + (first_month.month - release_date.month)


def _log_ratio(a: float, b: float) -> float:
    return math.log(max(a / b, 1e-3))


def build_features(history: pd.DataFrame, price_cents) -> dict | None:
    """Фічі за перші два місяці історії. None, якщо даних недостатньо."""
    h = month_index(history).set_index("k")
    if 0 not in h.index or 1 not in h.index:
        return None
    avg0 = float(h.loc[0, "avg_players"])
    peak0 = float(h.loc[0, "peak_players"])
    avg1 = float(h.loc[1, "avg_players"])
    if avg0 <= 0:
        return None
    return {
        "log_ret1": _log_ratio(avg1, avg0),
        "log_avg0": math.log1p(avg0),
        "log_peak_ratio0": _log_ratio(peak0, avg0),
        "is_free": int((price_cents or 0) == 0),
    }
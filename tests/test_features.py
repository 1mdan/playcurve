import math
from pathlib import Path

import joblib
import pandas as pd
import pytest

from app import features as F


def hist(rows):
    return pd.DataFrame({
        "month": pd.to_datetime([r[0] for r in rows]),
        "avg_players": [r[1] for r in rows],
        "peak_players": [r[2] for r in rows],
    })


def test_build_features_values():
    h = hist([("2022-03-01", 1000.0, 3000), ("2022-04-01", 500.0, 1200), ("2022-05-01", 250.0, 600)])
    f = F.build_features(h, 5999)
    assert math.isclose(f["log_ret1"], math.log(0.5))
    assert math.isclose(f["log_avg0"], math.log1p(1000.0))
    assert math.isclose(f["log_peak_ratio0"], math.log(3.0))
    assert f["is_free"] == 0


def test_free_game_flag():
    h = hist([("2022-03-01", 1000.0, 3000), ("2022-04-01", 500.0, 1200)])
    assert F.build_features(h, 0)["is_free"] == 1
    assert F.build_features(h, None)["is_free"] == 1


def test_missing_second_month_returns_none():
    h = hist([("2022-03-01", 1000.0, 3000), ("2022-05-01", 250.0, 600)])  # квітня немає
    assert F.build_features(h, 0) is None


def test_ratio_is_floored():
    h = hist([("2022-03-01", 1_000_000.0, 2_000_000), ("2022-04-01", 1.0, 2)])
    assert math.isclose(F.build_features(h, 100)["log_ret1"], math.log(1e-3))


def test_gap_months():
    assert F.gap_months(pd.Timestamp("2022-02-24"), pd.Timestamp("2022-03-01")) == 1
    assert F.gap_months(pd.Timestamp("2023-08-03"), pd.Timestamp("2020-10-01")) == -34
    assert F.gap_months(None, pd.Timestamp("2022-03-01")) is None


@pytest.mark.skipif(not Path("model/survival_lr.joblib").exists(), reason="модель ще не навчена")
def test_model_features_match_code():
    bundle = joblib.load("model/survival_lr.joblib")
    assert bundle["features"] == F.FEATURES
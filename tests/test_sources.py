import pandas as pd

from collector import sources

RAW = pd.DataFrame({
    "Month": ["Last 30 Days", "October 2026", "March 2022"],
    "Avg. Players": [19812.20, 23454.58, 522066.37],
    "Gain": [-3642.4, -7385.26, "-"],
    "% Gain": ["-15.53%", "-23.95%", "-"],
    "Peak Players": [33245, 41596, 952523],
})


def test_parse_owners():
    assert sources.parse_owners("200,000,000 .. 500,000,000") == (200000000, 500000000)
    assert sources.parse_owners("") == (None, None)
    assert sources.parse_owners(None) == (None, None)


def test_parse_release_date():
    assert sources.parse_release_date("Aug 3, 2023") == "2023-08-03"
    assert sources.parse_release_date("Coming soon") is None
    assert sources.parse_release_date(None) is None


def test_clean_history_drops_last_30_days_and_sorts():
    out = sources.clean_history(RAW)
    assert list(out.columns) == ["month", "avg_players", "peak_players"]
    assert len(out) == 2
    assert out["month"].iloc[0] == pd.Timestamp("2022-03-01")
    assert out["peak_players"].iloc[1] == 41596
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from . import features as F

DB_PATH = Path("data/playcurve.db")
MODEL_PATH = Path("model/survival_lr.joblib")


@lru_cache(maxsize=1)
def load_model() -> dict:
    bundle = joblib.load(MODEL_PATH)
    if bundle["features"] != F.FEATURES:
        raise RuntimeError(f"Ознаки моделі {bundle['features']} не збігаються з кодом {F.FEATURES}")
    return bundle


def predict(feat: dict) -> float:
    bundle = load_model()
    X = pd.DataFrame([feat], columns=bundle["features"])
    return float(bundle["model"].predict_proba(X)[0, 1])


def search(q: str, limit: int = 10) -> list[dict]:
    with closing(sqlite3.connect(DB_PATH)) as c:
        c.row_factory = sqlite3.Row
        rows = c.execute(
            """
            SELECT appid, name, release_date, price_cents FROM games
            WHERE history_status = 'ok' AND name LIKE ?
            ORDER BY owners_min DESC LIMIT ?
            """,
            (f"%{q}%", limit),
        ).fetchall()
    return [
        {
            "appid": r["appid"],
            "name": r["name"],
            "release_date": r["release_date"],
            "is_free": int((r["price_cents"] or 0) == 0),
        }
        for r in rows
    ]


def _load_tables():
    with closing(sqlite3.connect(DB_PATH)) as c:
        games = pd.read_sql(
            "SELECT appid, release_date, price_cents FROM games WHERE history_status = 'ok'",
            c,
            parse_dates=["release_date"],
        )
        monthly = pd.read_sql(
            "SELECT appid, month, avg_players FROM monthly", c, parse_dates=["month"]
        )
    first = monthly.groupby("appid")["month"].min().rename("first_month")
    m = monthly.merge(first.reset_index(), on="appid")
    m["k"] = (m["month"].dt.year - m["first_month"].dt.year) * 12 + (
        m["month"].dt.month - m["first_month"].dt.month
    )
    base = m[m["k"] == 0].set_index("appid")["avg_players"]
    m["retention"] = m["avg_players"] / m["appid"].map(base)
    g = games.set_index("appid").join(first)
    g["gap"] = (g["first_month"].dt.year - g["release_date"].dt.year) * 12 + (
        g["first_month"].dt.month - g["release_date"].dt.month
    )
    return g, m, monthly


@lru_cache(maxsize=1)
def cohort_curves() -> dict:
    g, m, _ = _load_tables()
    clean = g[g["gap"].between(0, 2)]
    free_ids = set(clean.index[clean["price_cents"].fillna(0) == 0])
    m = m[m["appid"].isin(clean.index)].copy()
    m["free"] = m["appid"].isin(free_ids)

    def curve(df):
        s = df[df["k"] <= 24].groupby("k")["retention"].median()
        return [{"k": int(k), "median": float(v)} for k, v in s.items()]

    r3 = m[m["k"] == 3]
    return {
        "all": curve(m),
        "free": curve(m[m["free"]]),
        "paid": curve(m[~m["free"]]),
        "n": {"all": len(clean), "free": len(free_ids), "paid": len(clean) - len(free_ids)},
        "median_ret3": {
            "free": float(r3[r3["free"]]["retention"].median()),
            "paid": float(r3[~r3["free"]]["retention"].median()),
        },
    }


@lru_cache(maxsize=1)
def early_access_uplift() -> dict:
    g, _, monthly = _load_tables()
    ups = []
    for appid, row in g[g["gap"] < -1].iterrows():
        s = monthly[monthly["appid"] == appid].set_index("month")["avg_players"]
        rm = row["release_date"].to_period("M").to_timestamp()
        prev = rm - pd.DateOffset(months=1)
        if rm in s.index and prev in s.index and s[prev] > 0:
            ups.append(s[rm] / s[prev])
    if not ups:
        return {"n": 0, "median_x": None, "share_up": None, "values": []}
    u = pd.Series(ups)
    return {
        "n": len(u),
        "median_x": float(u.median()),
        "share_up": float((u > 1).mean()),
        "values": [float(v) for v in u],
    }


def analyze(appid: int) -> dict | None:
    with closing(sqlite3.connect(DB_PATH)) as c:
        c.row_factory = sqlite3.Row
        game = c.execute("SELECT * FROM games WHERE appid = ?", (appid,)).fetchone()
        hist = pd.read_sql(
            "SELECT month, avg_players, peak_players FROM monthly WHERE appid = ? ORDER BY month",
            c,
            params=(appid,),
            parse_dates=["month"],
        )
    if game is None or hist.empty:
        return None

    h = F.month_index(hist)
    h["retention"] = h["avg_players"] / h.loc[h["k"] == 0, "avg_players"].iloc[0]
    release = pd.to_datetime(game["release_date"]) if game["release_date"] else None
    gap = F.gap_months(release, h["month"].iloc[0])

    warnings = []
    if gap is None:
        warnings.append("Невідома дата релізу: надійність прогнозу не оцінена.")
    elif gap < -1:
        warnings.append(
            "Історія починається задовго до релізу (імовірно, ранній доступ): "
            "«перший місяць» не є місяцем запуску, прогноз ненадійний."
        )

    bundle = load_model()
    feat = F.build_features(hist, game["price_cents"])
    prediction = None
    if feat is None:
        warnings.append("Недостатньо даних (потрібні перші два місяці) для прогнозу.")
    else:
        p = predict(feat)
        prediction = {
            "survive_probability": p,
            "label": "ймовірно втримає аудиторію" if p >= 0.5 else "ризик втратити аудиторію",
            "threshold": bundle["threshold"],
            "reliable": gap is not None and 0 <= gap <= 2,
            "features": feat,
        }

        r3 = h.loc[h["k"] == 3, "retention"]
    actual = None
    if gap is not None and 0 <= gap <= 2 and not r3.empty:
        actual = {
            "retention_m4": float(r3.iloc[0]),
            "survived": bool(r3.iloc[0] >= bundle["threshold"]),
        }

    launch_uplift = None
    if gap is not None and gap < -1:
        rm = release.to_period("M").to_timestamp()
        prev = rm - pd.DateOffset(months=1)
        s = h.set_index("month")["avg_players"]
        if rm in s.index and prev in s.index and s[prev] > 0:
            launch_uplift = {"x": float(s[rm] / s[prev]), "month": rm.strftime("%Y-%m")}

    return {
        "appid": appid,
        "name": game["name"],
        "release_date": game["release_date"],
        "genres": game["genres"],
        "is_free": int((game["price_cents"] or 0) == 0),
        "gap_months": gap,
        "warnings": warnings,
        "prediction": prediction,
        "actual": actual,
        "launch_uplift": launch_uplift,
        "series": [
            {
                "month": r.month.strftime("%Y-%m"),
                "k": int(r.k),
                "avg": float(r.avg_players),
                "peak": int(r.peak_players),
                "retention": float(r.retention),
            }
            for r in h.itertuples()
        ],
    }


def all_games() -> list[dict]:
    with closing(sqlite3.connect(DB_PATH)) as c:
        c.row_factory = sqlite3.Row
        rows = c.execute(
            """
            SELECT appid, name, release_date FROM games
            WHERE history_status = 'ok' ORDER BY owners_min DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]
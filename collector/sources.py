import re
from io import StringIO

import pandas as pd

UA = {"User-Agent": "playcurve-portfolio-project/0.1"}


def to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def parse_owners(text):
    """'200,000,000 .. 500,000,000' -> (200000000, 500000000)"""
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text or "")]
    return (nums[0], nums[1]) if len(nums) == 2 else (None, None)


def parse_release_date(text):
    """'Aug 3, 2023' -> '2023-08-03'; 'Coming soon' -> None"""
    if not text:
        return None
    ts = pd.to_datetime(text, format="%b %d, %Y", errors="coerce")
    return None if pd.isna(ts) else ts.strftime("%Y-%m-%d")


def clean_history(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(
        columns={"Month": "month", "Avg. Players": "avg_players", "Peak Players": "peak_players"}
    )
    df["month"] = pd.to_datetime(df["month"], format="%B %Y", errors="coerce")
    df = df.dropna(subset=["month"])  # прибирає рядок "Last 30 Days"
    df["avg_players"] = pd.to_numeric(df["avg_players"], errors="coerce")
    df["peak_players"] = pd.to_numeric(df["peak_players"], errors="coerce")
    df = df.dropna(subset=["avg_players", "peak_players"])
    out = df[["month", "avg_players", "peak_players"]].sort_values("month").reset_index(drop=True)
    out["peak_players"] = out["peak_players"].astype(int)
    return out


def fetch_steamspy_page(client, page):
    r = client.get("https://steamspy.com/api.php", params={"request": "all", "page": page})
    r.raise_for_status()
    return r.json()


def fetch_details(client, app_id):
    r = client.get(
        "https://store.steampowered.com/api/appdetails",
        params={"appids": app_id, "cc": "us", "l": "english"},
    )
    r.raise_for_status()
    entry = r.json().get(str(app_id), {})
    if not entry.get("success"):
        return None
    d = entry["data"]
    return {
        "app_type": d.get("type"),
        "release_date": parse_release_date(d.get("release_date", {}).get("date")),
        "genres": ", ".join(g["description"] for g in d.get("genres", [])),
    }


def fetch_history(client, app_id):
    r = client.get(f"https://steamcharts.com/app/{app_id}", headers=UA)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    try:
        raw = pd.read_html(StringIO(r.text))[0]
    except (ValueError, IndexError):  # на сторінці немає таблиць
        return None
    if "Month" not in raw.columns:
        return None
    return clean_history(raw)
from io import StringIO
from pathlib import Path

import httpx
import pandas as pd

UA = {"User-Agent": "playcurve-portfolio-project/0.1"}
DATA = Path("data")
DATA.mkdir(exist_ok=True)


def steamspy_page(client, page=0):
    r = client.get(
        "https://steamspy.com/api.php",
        params={"request": "all", "page": page},
    )
    r.raise_for_status()
    return r.json()  # словник {appid: {...}}


def steamcharts_history(client, app_id):
    r = client.get(f"https://steamcharts.com/app/{app_id}", headers=UA)
    r.raise_for_status()
    return pd.read_html(StringIO(r.text))[0]


if __name__ == "__main__":
    with httpx.Client(timeout=60, follow_redirects=True) as c:
        spy = pd.DataFrame.from_dict(steamspy_page(c, 0), orient="index")
        spy.to_json(DATA / "steamspy_p0.json", orient="records", force_ascii=False)
        print("SteamSpy, сторінка 0:", spy.shape)
        print("колонки:", spy.columns.tolist())
        cols = [x for x in ["appid", "name", "owners", "ccu", "price", "positive", "negative"] if x in spy.columns]
        print(spy[cols].head(5).to_string(index=False))

        hist = steamcharts_history(c, 1245620)  # Elden Ring
        print("\nSteamCharts, Elden Ring:", hist.shape)
        print(hist.head(4).to_string(index=False))
        print("...")
        print(hist.tail(3).to_string(index=False))
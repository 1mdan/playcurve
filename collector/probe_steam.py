import json

import httpx

APPS = {"Counter-Strike 2": 730, "Baldur's Gate 3": 1086940, "Elden Ring": 1245620}


def current_players(client, app_id):
    r = client.get(
        "https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/",
        params={"appid": app_id},
    )
    r.raise_for_status()
    return r.json()["response"]["player_count"]


def app_details(client, app_id):
    r = client.get(
        "https://store.steampowered.com/api/appdetails",
        params={"appids": app_id, "cc": "us", "l": "english"},
    )
    r.raise_for_status()
    entry = r.json()[str(app_id)]
    return entry["data"] if entry["success"] else None


def reviews(client, app_id):
    payload = {
        "appid": app_id,
        "filter": "recent",
        "languages": ["all"],
        "cursor": "*",
        "num_per_page": 5,
    }
    r = client.get(
        "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/",
        params={"input_json": json.dumps(payload)},
    )
    r.raise_for_status()
    data = r.json()
    return data.get("response", data)


def steamcharts_check(client, app_id):
    r = client.get(
        f"https://steamcharts.com/app/{app_id}",
        headers={"User-Agent": "playcurve-portfolio-project/0.1"},
    )
    return r.status_code, "Avg. Players" in r.text


if __name__ == "__main__":
    with httpx.Client(timeout=15, follow_redirects=True) as c:
        for name, app_id in APPS.items():
            print(f"\n=== {name} ({app_id}) ===")
            print("players now:", current_players(c, app_id))
            d = app_details(c, app_id)
            if d:
                genres = [g["description"] for g in d.get("genres", [])]
                price = d.get("price_overview", {}).get("final_formatted", "free")
                print("release:", d["release_date"]["date"], "| genres:", genres, "| price:", price)
            data = reviews(c, app_id)
            s = data.get("query_summary", {})
            print("review keys:", list(data.keys()))
            print("reviews:", s.get("total_positive"), "pos /", s.get("total_negative"), "neg |", s.get("review_score_desc"))
            first = (data.get("reviews") or [{}])[0]
            print("latest review:", first.get("timestamp_created"), "| voted_up:", first.get("voted_up"))
            print("steamcharts (status, has table):", steamcharts_check(c, app_id))
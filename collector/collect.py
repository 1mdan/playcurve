import argparse
import time

import httpx

from . import db, sources

MIN_APPID = 1_000_000  # грубий фільтр: нові ігри мають більші appid
RELEASE_FROM = "2019-01-01"
RELEASE_TO = "2026-06-30"
DELAY = 1.6  # секунд між запитами до одного сайту


def call(fn, client, app_id):
    """Повертає (результат, статус): ok | none | error. Один повтор при 429."""
    for attempt in range(2):
        try:
            res = fn(client, app_id)
            return res, ("ok" if res is not None else "none")
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429 and attempt == 0:
                print("  429: пауза 60 с")
                time.sleep(60)
                continue
            return None, "error"
        except (httpx.HTTPError, ValueError):
            return None, "error"
    return None, "error"


def fetch_page_with_retry(client, page, attempts=3):
    for attempt in range(1, attempts + 1):
        try:
            data = sources.fetch_steamspy_page(client, page)
            if data:
                return data
            print(f"  сторінка {page}: порожня відповідь")
        except (httpx.HTTPError, ValueError) as e:
            print(f"  сторінка {page}: {type(e).__name__}")
        if attempt < attempts:
            print("  пауза 90 с, повтор")
            time.sleep(90)
    return None


def stage_games(pages, start=0):
    conn = db.get_conn()
    with httpx.Client(timeout=60) as client:
        for page in range(start, start + pages):
            if page != start:
                time.sleep(65)  # SteamSpy: 1 запит `all` на хвилину
            data = fetch_page_with_retry(client, page)
            if data is None:
                print(f"сторінка {page}: не вдалося отримати, зупиняюсь. Повтори: --start {page}")
                break
            rows = []
            for g in data.values():
                appid = int(g["appid"])
                if appid < MIN_APPID:
                    continue
                lo, hi = sources.parse_owners(g.get("owners"))
                rows.append((
                    appid, g.get("name"), g.get("developer"), g.get("publisher"), lo, hi,
                    sources.to_int(g.get("price")), sources.to_int(g.get("positive")),
                    sources.to_int(g.get("negative")), sources.to_int(g.get("ccu")),
                ))
            conn.executemany(
                """
                INSERT INTO games (appid, name, developer, publisher, owners_min, owners_max,
                                   price_cents, positive, negative, ccu)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(appid) DO UPDATE SET
                    owners_min=excluded.owners_min, owners_max=excluded.owners_max,
                    positive=excluded.positive, negative=excluded.negative, ccu=excluded.ccu
                """,
                rows,
            )
            conn.commit()
            print(f"сторінка {page}: збережено {len(rows)} ігор (appid >= {MIN_APPID})")


def stage_details(limit):
    conn = db.get_conn()
    todo = conn.execute(
        """
        SELECT appid FROM games
        WHERE details_status IS NULL OR details_status = 'error'
        ORDER BY owners_min DESC LIMIT ?
        """,
        (limit,),
    ).fetchall()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        for i, row in enumerate(todo, 1):
            res, status = call(sources.fetch_details, client, row["appid"])
            if res:
                conn.execute(
                    "UPDATE games SET app_type=?, release_date=?, genres=?, details_status=? WHERE appid=?",
                    (res["app_type"], res["release_date"], res["genres"], status, row["appid"]),
                )
            else:
                conn.execute("UPDATE games SET details_status=? WHERE appid=?", (status, row["appid"]))
            conn.commit()
            if i % 25 == 0 or i == len(todo):
                print(f"деталі: {i}/{len(todo)}")
            time.sleep(DELAY)


def stage_history(limit):
    conn = db.get_conn()
    todo = conn.execute(
        """
        SELECT appid FROM games
        WHERE app_type = 'game' AND release_date BETWEEN ? AND ?
          AND (history_status IS NULL OR history_status = 'error')
        ORDER BY owners_min DESC LIMIT ?
        """,
        (RELEASE_FROM, RELEASE_TO, limit),
    ).fetchall()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        for i, row in enumerate(todo, 1):
            appid = row["appid"]
            res, status = call(sources.fetch_history, client, appid)
            if status == "ok" and len(res) == 0:
                status = "none"
            if status == "ok":
                conn.executemany(
                    "INSERT OR REPLACE INTO monthly VALUES (?,?,?,?)",
                    [
                        (appid, m.strftime("%Y-%m-%d"), float(a), int(p))
                        for m, a, p in res.itertuples(index=False)
                    ],
                )
            conn.execute("UPDATE games SET history_status=? WHERE appid=?", (status, appid))
            conn.commit()
            if i % 25 == 0 or i == len(todo):
                print(f"історія: {i}/{len(todo)}")
            time.sleep(DELAY)


def stage_status():
    conn = db.get_conn()

    def count(sql):
        return conn.execute(sql).fetchone()[0]

    print("ігор у базі:", count("SELECT COUNT(*) FROM games"))
    print("деталі отримано:", count("SELECT COUNT(*) FROM games WHERE details_status='ok'"))
    print(
        "підходять за типом і датою:",
        count(
            f"SELECT COUNT(*) FROM games WHERE app_type='game' "
            f"AND release_date BETWEEN '{RELEASE_FROM}' AND '{RELEASE_TO}'"
        ),
    )
    print("історія збережена:", count("SELECT COUNT(*) FROM games WHERE history_status='ok'"))
    print("рядків у monthly:", count("SELECT COUNT(*) FROM monthly"))


def main():
    p = argparse.ArgumentParser(prog="python -m collector.collect")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("games")
    g.add_argument("--pages", type=int, default=3)
    g.add_argument("--start", type=int, default=0)
    d = sub.add_parser("details")
    d.add_argument("--limit", type=int, default=100000)
    h = sub.add_parser("history")
    h.add_argument("--limit", type=int, default=100000)
    sub.add_parser("status")
    args = p.parse_args()

    if args.cmd == "games":
        stage_games(args.pages, args.start)
    elif args.cmd == "details":
        stage_details(args.limit)
    elif args.cmd == "history":
        stage_history(args.limit)
    else:
        stage_status()


if __name__ == "__main__":
    main()
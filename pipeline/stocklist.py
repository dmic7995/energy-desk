#!/usr/bin/env python3
"""T03: Rebuild data/stocks.json from data/coverage/coverage.json + queue.json.
Never touches data/lists/tradify247.json."""
import json, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def main():
    cov_path = "data/coverage/coverage.json"
    q_path = "data/coverage/queue.json"
    cov = json.load(open(cov_path, encoding="utf-8")) if os.path.exists(cov_path) else []
    q = json.load(open(q_path, encoding="utf-8")) if os.path.exists(q_path) else {"tickers": [], "names": {}}

    stocks = []
    seen = set()
    for row in cov:
        if row.get("action") == "Retire" or row.get("status") == "Deal closed":
            continue
        tk = str(row.get("ticker", "")).strip()
        if tk and tk not in seen:
            seen.add(tk)
            stocks.append({"ticker": tk, "name": row.get("name", ""), "group": "Coverage"})

    q_names = q.get("names", {}) or {}
    for tk in q.get("tickers", []):
        tk = str(tk).strip()
        if tk and tk not in seen:
            seen.add(tk)
            stocks.append({"ticker": tk, "name": q_names.get(tk, ""), "group": "Queue"})

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    out = {
        "source": {"built_from": cov_path, "queue": q_path, "read_at": today},
        "stocks": stocks,
    }
    os.makedirs("data", exist_ok=True)
    with open("data/stocks.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    os.makedirs("data/_ready/stocklist", exist_ok=True)
    flag = {
        "stage": "stocklist",
        "date": today,
        "tz": "America/New_York",
        "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions",
        "files": ["data/stocks.json"],
        "rows": {"stocks": len(stocks)},
        "unreachable": [],
        "notes": "",
    }
    with open(f"data/_ready/stocklist/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
    print(f"Wrote data/stocks.json ({len(stocks)} tickers)")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""T03: Rebuild data/stocks.json from data/coverage/coverage.json + queue.json,
falling back cleanly to data/summary.json (Coverage/Queue groups),
data/fincept/corporate_snapshot.json, and prepared briefs so data/stocks.json
is never wiped empty when coverage.json is absent.

Never touches data/lists/tradify247.json."""
from __future__ import annotations

import glob
import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def _load(path: str, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def main() -> None:
    cov_path = "data/coverage/coverage.json"
    q_path = "data/coverage/queue.json"
    cov = _load(cov_path, [])
    q = _load(q_path, {"tickers": [], "names": {}})

    stocks = []
    seen = set()
    sources = []

    if isinstance(cov, list) and cov:
        sources.append(cov_path)
        for row in cov:
            if not isinstance(row, dict):
                continue
            if row.get("action") == "Retire" or row.get("status") == "Deal closed":
                continue
            tk = str(row.get("ticker", "")).strip().upper()
            if tk and tk not in seen:
                seen.add(tk)
                stocks.append({"ticker": tk, "name": row.get("name", ""), "group": "Coverage"})

    q_names = (q.get("names") or {}) if isinstance(q, dict) else {}
    if isinstance(q, dict) and q.get("tickers"):
        sources.append(q_path)
        for tk in q.get("tickers", []):
            tk_u = str(tk).strip().upper()
            if tk_u and tk_u not in seen:
                seen.add(tk_u)
                stocks.append({"ticker": tk_u, "name": q_names.get(tk, q_names.get(tk_u, "")), "group": "Queue"})

    # Fallback 1: Tabula summary.json Coverage & Queue series
    summary = _load("data/summary.json", {})
    series = (summary.get("series") or {}) if isinstance(summary, dict) else {}
    if not stocks and series:
        sources.append("data/summary.json")
        for key, row in sorted(series.items()):
            if not isinstance(row, dict) or not key.startswith("S_"):
                continue
            grp = str(row.get("group") or "")
            if grp not in ("Coverage", "Queue"):
                continue
            tk = str(row.get("ticker") or key[2:]).strip().upper()
            if tk and tk not in seen:
                seen.add(tk)
                stocks.append({"ticker": tk, "name": row.get("name", ""), "group": grp})

    # Fallback 2: Fincept corporate_snapshot.json (captures full 32-stock energy desk)
    snap = _load("data/fincept/corporate_snapshot.json", {})
    snap_stocks = (snap.get("stocks") or {}) if isinstance(snap, dict) else {}
    if snap_stocks:
        added_snap = False
        for tk, row in sorted(snap_stocks.items()):
            tk_u = str(tk).strip().upper()
            if not tk_u or tk_u in seen or not isinstance(row, dict):
                continue
            grp = str(row.get("group") or "Coverage")
            if grp not in ("Coverage", "Queue"):
                grp = "Coverage"
            seen.add(tk_u)
            stocks.append({"ticker": tk_u, "name": row.get("name", ""), "group": grp})
            added_snap = True
        if added_snap:
            sources.append("data/fincept/corporate_snapshot.json")

    # Fallback 3: Any stock with a prepared Mensura brief HTML (e.g. XOM)
    for htm in sorted(glob.glob("data/briefs/html/*.html")):
        tk_u = os.path.splitext(os.path.basename(htm))[0].replace("_", ":").upper()
        if tk_u and tk_u not in seen:
            bdoc = _load(f"data/briefs/data/{tk_u.replace(':', '_')}.json", {})
            prof = ((bdoc.get("fincept") or {}).get("profile") or {}) if isinstance(bdoc, dict) else {}
            seen.add(tk_u)
            stocks.append({
                "ticker": tk_u,
                "name": str(prof.get("companyName") or tk_u),
                "group": "Coverage",
            })

    # Coverage first, in the brief priority order (data/lists/priority.json: the names the liquidity and
    # buyback calendar bears on most come first), then alphabetical; the futures contracts lead that list
    # but are not stocks, so they stay out of this file (data/liquidity/contracts/ holds their briefs).
    try:
        prio = json.load(open("data/lists/priority.json", encoding="utf-8")).get("order") or []
    except (OSError, ValueError):
        prio = []
    rank = {t: i for i, t in enumerate(prio)}
    stocks.sort(key=lambda x: (0 if x["group"] == "Coverage" else 1, rank.get(x["ticker"], len(rank)), x["ticker"]))
    for x in stocks:
        if x["ticker"] in rank:
            x["priority"] = rank[x["ticker"]] + 1

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    out = {
        "source": {"built_from": ", ".join(sources) or cov_path, "queue": q_path, "read_at": today},
        "stocks": stocks,
    }
    os.makedirs("data", exist_ok=True)
    with open("data/stocks.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")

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
        "notes": f"Sources: {', '.join(sources)}",
    }
    with open(f"data/_ready/stocklist/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
        f.write("\n")
    print(f"Wrote data/stocks.json ({len(stocks)} tickers from {', '.join(sources)})")


if __name__ == "__main__":
    main()

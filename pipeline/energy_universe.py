#!/usr/bin/env python3
"""Build the broad energy universe: every SEC-registered company with a listed ticker whose
SIC code is an energy industry, plus every ticker on the coverage list (data/stocks.json).

Sources (both SEC EDGAR, fetched with the SEC_USER_AGENT user agent):
  - https://www.sec.gov/files/company_tickers_exchange.json : listed tickers, CIK, exchange
  - https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&SIC=<code>&output=atom : companies by SIC

Output: data/universe/energy.json. A run that finds far fewer members than the last one keeps the
last good list and marks it stale (CONTRACTS.md §J), so a bad fetch never shrinks the universe.

Not covered: companies that do not file with the SEC (TSX- or LSE-only names) unless they are on
the coverage list; shipping and metal mining except names already covered.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "universe" / "energy.json"
STOCKS = ROOT / "data" / "stocks.json"

# SIC codes counted as energy, with the sector label shown on the site
SECTORS = {
    1311: "Exploration & production",
    1381: "Drilling",
    1382: "Oilfield services",
    1389: "Oilfield services",
    3533: "Oilfield equipment",
    2911: "Refining",
    2990: "Refining",
    4610: "Pipelines",
    4612: "Pipelines",
    4613: "Pipelines",
    4922: "Gas transmission",
    4923: "Gas transmission",
    5171: "Marketing & storage",
    5172: "Marketing & storage",
    1221: "Coal",
    1222: "Coal",
}
EXCHANGES = {"NYSE", "Nasdaq", "CBOE", "OTC", "TXSE"}
SHRINK_FLOOR = 0.8  # keep the last list if a run finds fewer than 80% of its members


def user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua:
        sys.exit("SEC_USER_AGENT is not set: SEC requires a name and contact in the user agent")
    return ua


def get(url: str, ua: str, tries: int = 4) -> str:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # network errors are retried, then raised
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def ciks_for_sic(sic: int, ua: str) -> list[int]:
    out, start = [], 0
    while True:
        x = get(f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&SIC={sic}&owner=include"
                f"&count=100&start={start}&output=atom", ua)
        page = [int(c) for c in re.findall(r"<cik>(\d+)</cik>", x)]
        out += page
        if 'rel="next"' not in x or not page:
            return out
        start += 100
        time.sleep(0.15)  # well under SEC's 10 requests a second


def yahoo_symbol(ticker: str) -> str:
    """Coverage tickers use TK:CA for Toronto listings; Yahoo uses TK.TO."""
    if ticker.endswith(":CA"):
        return ticker[:-3].replace(".", "-") + ".TO"
    return ticker.replace(".", "-")


def coverage() -> list[dict]:
    try:
        stocks = json.loads(STOCKS.read_text())["stocks"]
    except (OSError, KeyError, ValueError):
        return []
    out = []
    for s in stocks:
        tk = str(s.get("ticker") or s.get("tk") or "").strip().upper()
        if tk:
            out.append({"ticker": tk, "name": s.get("name") or s.get("company") or tk})
    return out


def build(ua: str) -> dict:
    listed = json.loads(get("https://www.sec.gov/files/company_tickers_exchange.json", ua))
    rows = [dict(zip(listed["fields"], r)) for r in listed["data"]]
    by_cik: dict[int, list[dict]] = {}
    for r in rows:
        tk = str(r.get("ticker") or "")
        if r.get("exchange") in EXCHANGES and tk and "-" not in tk:  # no preferreds, units or warrants
            by_cik.setdefault(int(r["cik"]), []).append(r)
    members: dict[str, dict] = {}
    counts = {}
    for sic, sector in SECTORS.items():
        found = 0
        for cik in ciks_for_sic(sic, ua):
            for r in by_cik.get(cik, []):
                tk = r["ticker"].upper()
                if tk not in members:
                    members[tk] = {"ticker": tk, "yahoo": yahoo_symbol(tk), "name": r["name"], "cik": cik,
                                   "exchange": r["exchange"], "sic": sic, "sector": sector, "coverage": False}
                    found += 1
        counts[str(sic)] = found
    for c in coverage():
        m = members.get(c["ticker"])
        if m:
            m["coverage"] = True
        else:
            members[c["ticker"]] = {"ticker": c["ticker"], "yahoo": yahoo_symbol(c["ticker"]), "name": c["name"],
                                    "cik": None, "exchange": None, "sic": None, "sector": "Coverage (other)",
                                    "coverage": True}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    return {
        "as_of": now,
        "stale": False,
        "provenance": {
            "tickers": "https://www.sec.gov/files/company_tickers_exchange.json",
            "industry": "SEC EDGAR company search by SIC code (browse-edgar, Atom output)",
            "coverage": "data/stocks.json",
            "accessed": now,
        },
        "sic_sectors": {str(k): v for k, v in SECTORS.items()},
        "counts_by_sic": counts,
        "members": sorted(members.values(), key=lambda m: m["ticker"]),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.out)
    new = build(user_agent())
    old = None
    if out.exists():
        try:
            old = json.loads(out.read_text())
        except ValueError:
            old = None
    if old and len(new["members"]) < SHRINK_FLOOR * len(old.get("members", [])):
        old["stale"] = True
        old["stale_reason"] = (f"{new['as_of']}: a run found {len(new['members'])} members against "
                               f"{len(old['members'])}; the last good list was kept")
        new = old
        print(old["stale_reason"], file=sys.stderr)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(new, indent=1) + "\n")
    cov = sum(m["coverage"] for m in new["members"])
    print(f"energy universe: {len(new['members'])} tickers ({cov} on the coverage list) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

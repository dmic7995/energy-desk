#!/usr/bin/env python3
"""Reported fundamentals for every SEC filer in the energy universe, from XBRL company facts.

For each member of data/universe/energy.json with a CIK, fetches
https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json (SEC_USER_AGENT required, under 8
requests a second) and keeps revenue, net income, operating cash flow, capital spending, long-term
debt and cash, in US dollars only. Writes data/universe/fundamentals.json (CONTRACTS.md §J):

  companies   per company: fiscal years since 2018, the last four quarters (TTM), free-cash-flow
              yield on the latest market value, and every check that failed
  sectors     per calendar year: sums over the companies that reported, the number of them, growth on
              the same companies in both years, capital spending as a share of operating cash flow,
              and revenue in 2018 dollars with the sector's industry-matched producer price index

Rules (energy-equity-research, sec-edgar-filings, brief-reconciliation):
- Values are as filed; when a period is reported more than once, the latest filing wins (restatements).
- Quarters not filed directly come from year-to-date figures (six months minus three, and so on); the
  fourth quarter is the fiscal year minus nine months. A year whose quarters don't add up to the
  annual figure within 2% is flagged and its derived quarters are dropped.
- A company reporting in another currency is listed with the currency and left out of the sums.
- A missing value stays missing: nothing is estimated.
- Deflators: see DEFLATOR. Revenue deflated by the sector's own output price is close to a volume
  measure; the R² of revenue growth on price growth is reported, and at 0.95 or more it must be said.

    SEC_USER_AGENT="Name contact@example.com" python3 pipeline/universe_fundamentals.py [--cache-dir DIR]
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
UNIVERSE = ROOT / "data" / "universe" / "energy.json"
METRICS = ROOT / "data" / "universe" / "metrics.json"
DEFLATORS = ROOT / "data" / "fincept" / "macro_deflators.json"
OUT = ROOT / "data" / "universe" / "fundamentals.json"
FROM_YEAR = 2018
FORMS = {"10-K", "10-Q", "20-F", "40-F", "10-K/A", "10-Q/A", "20-F/A", "40-F/A", "10-KT"}
SHRINK_FLOOR = 0.8

# First tag found for a period wins; filers switch tags over the years, so this is decided per period.
FLOW = {
    "revenue": [("us-gaap", "Revenues"), ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
                ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"), ("us-gaap", "SalesRevenueNet"),
                ("us-gaap", "OilAndGasRevenue"), ("ifrs-full", "Revenue"),
                ("ifrs-full", "RevenueFromContractsWithCustomers")],
    "net_income": [("us-gaap", "NetIncomeLoss"), ("us-gaap", "ProfitLoss"),
                   ("ifrs-full", "ProfitLossAttributableToOwnersOfParent"), ("ifrs-full", "ProfitLoss")],
    "ocf": [("us-gaap", "NetCashProvidedByUsedInOperatingActivities"),
            ("us-gaap", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
            ("ifrs-full", "CashFlowsFromUsedInOperatingActivities")],
    "capex": [("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
              ("us-gaap", "PaymentsToExploreAndDevelopOilAndGasProperties"),
              ("us-gaap", "PaymentsToAcquireOilAndGasPropertyAndEquipment"),
              ("us-gaap", "PaymentsToAcquireProductiveAssets"), ("us-gaap", "PaymentsToAcquireOilAndGasProperty"),
              ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities")],
}
INSTANT = {
    "debt": [("us-gaap", "LongTermDebt"), ("us-gaap", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"),
             ("us-gaap", "DebtLongtermAndShorttermCombinedAmount"), ("us-gaap", "DebtAndCapitalLeaseObligations"),
             ("us-gaap", "LongTermDebtNoncurrent"), ("us-gaap", "LongTermDebtAndCapitalLeaseObligations"),
             ("ifrs-full", "NoncurrentBorrowings")],
    "cash": [("us-gaap", "CashAndCashEquivalentsAtCarryingValue"), ("ifrs-full", "CashAndCashEquivalents")],
}
# Industry-matched price indices in data/fincept/macro_deflators.json; None: no matching index there.
DEFLATOR = {
    "Exploration & production": "PCU21112111",
    "Drilling": "PCU213111213111",
    "Oilfield services": "PCU213112213112",
    "Oilfield equipment": None,      # NAICS 333132 (oil and gas field machinery) isn't in the deflator file
    "Refining": "PCU324110324110",
    "Pipelines": "PCU486110486110",
    "Gas transmission": "CUSTOM_GAS_PIPE_SPLICED",
    "Marketing & storage": None,     # NAICS 4247 (petroleum wholesale) isn't in the deflator file
    "Coal": "PCU21212121",
}
DEFINITIONS = {
    "revenue": "Total revenue as tagged (Revenues, or revenue from contracts with customers), US dollars",
    "net_income": "Net income attributable to the company (NetIncomeLoss), or profit if that isn't tagged",
    "ocf": "Net cash from operating activities",
    "capex": "Payments for property, plant and equipment, or for exploring and developing oil and gas properties: the largest of these tags for the period, never a sum, so a filer that splits capital spending across tags is understated",
    "fcf": "Operating cash flow minus capex",
    "debt": "Total debt including the current portion (LongTermDebt and its equivalents, finance leases included where the filer combines them), or the non-current part alone when that is all that is tagged",
    "cash": "Cash and cash equivalents",
    "ttm": "Sum of the last four consecutive quarters, or the latest fiscal year when quarters aren't filed (20-F and 40-F filers)",
    "fcf_yield": "TTM free cash flow divided by market value (shares outstanding on the latest cover page × last close)",
    "calendar_year": "The calendar year holding the middle of the fiscal year (a year ending in June 2024 counts as 2023)",
    "growth_same_companies": "Change from the year before over companies that reported both years",
    "reinvestment": "Capex divided by operating cash flow, summed over the companies that report both that year (ocf_matched, capex_matched, matched_n)",
    "real_revenue": "Revenue divided by the sector's producer price index (annual average, 2018 = 100)",
    "r2_price": "R² of the sector's yearly revenue growth on its price index growth: near 1, real revenue is mostly volume",
}


# --------------------------------------------------------------------------------------------- fetch
def fetch(cik: int, ua: str, cache: Path | None, tries: int = 4) -> dict | None:
    f = cache / f"{cik:010d}.json.gz" if cache else None
    if f and f.exists():
        return json.loads(gzip.decompress(f.read_bytes()))
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                body = gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw
            if f:
                f.write_bytes(gzip.compress(body))
            time.sleep(0.15)
            return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1) ** 2)
        except Exception:
            time.sleep(2 * (i + 1) ** 2)
    raise RuntimeError(f"CIK {cik}: SEC company facts unreachable")


# ------------------------------------------------------------------------------------------- extract
def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def facts_for(cf: dict, tag: tuple[str, str]) -> tuple[list[dict], str | None]:
    units = (((cf.get("facts") or {}).get(tag[0]) or {}).get(tag[1]) or {}).get("units") or {}
    if "USD" in units:
        return units["USD"], "USD"
    other = next((u for u in units if len(u) == 3 and u.isupper()), None)
    return [], other


def latest_by(rows: list[dict], key) -> dict:
    out = {}
    for r in rows:
        if r.get("form") not in FORMS or r.get("val") is None:
            continue
        k = key(r)
        if k is None:
            continue
        if k not in out or (r.get("filed") or "") > (out[k].get("filed") or ""):
            out[k] = r
    return out


def flow_periods(rows: list[dict]) -> tuple[dict, dict]:
    """(annual {end: value}, quarterly {(start, end): (value, derived?)}) from duration facts."""
    by = latest_by(rows, lambda r: (r["start"], r["end"]) if r.get("start") else None)
    annual, quarters, cum = {}, {}, defaultdict(list)
    for (s, e), r in by.items():
        days = (d(e) - d(s)).days
        if 350 <= days <= 380:
            annual[e] = float(r["val"])
        if 80 <= days <= 100:
            quarters[(s, e)] = (float(r["val"]), False)
        if 80 <= days <= 380:
            cum[s].append((e, float(r["val"])))
    for s, pts in cum.items():
        pts.sort()
        for (e1, v1), (e2, v2) in zip(pts, pts[1:]):
            gap = (d(e2) - d(e1)).days
            if 80 <= gap <= 100:
                k = ((d(e1) + dt.timedelta(days=1)).isoformat(), e2)
                if not any(abs((d(qe) - d(e2)).days) <= 7 for (_, qe) in quarters):
                    quarters[k] = (v2 - v1, True)
    return annual, quarters


MAX_OF = {"capex"}   # several capex tags can each hold part of the spending: take the largest, never a sum


def pick(cf: dict, tags: list[tuple[str, str]], instant: bool = False, largest: bool = False):
    """Merge tags per period: the first tag with a value wins, or the largest value when `largest`.
    Returns (annual, quarterly or None, currency)."""
    annual, quarters, cur = {}, {}, None
    for t in tags:
        rows, c = facts_for(cf, t)
        if not rows:
            cur = cur or c
            continue
        cur = "USD"
        if instant:
            for e, r in latest_by(rows, lambda r: r.get("end") if not r.get("start") else None).items():
                annual.setdefault(e, float(r["val"]))
            continue
        a, q = flow_periods(rows)
        for e, v in a.items():
            near = next((x for x in annual if abs((d(e) - d(x)).days) <= 7), None)
            if near is None:
                annual[e] = v
            elif largest and v > annual[near]:
                annual[near] = v
        for k, v in q.items():
            near = next((x for x in quarters if abs((d(k[1]) - d(x[1])).days) <= 7), None)
            if near is None:
                quarters[k] = v
            elif largest and v[0] > quarters[near][0]:
                quarters[near] = v
    return annual, (None if instant else quarters), cur


def cal_year(end: str) -> int:
    return (d(end) - dt.timedelta(days=182)).year


def company(cf: dict, member: dict, close: float | None) -> dict:
    out: dict[str, Any] = {"ticker": member["ticker"], "name": member["name"], "sector": member["sector"],
                           "cik": member["cik"], "flags": []}
    series, quarterly, currency = {}, {}, None
    for k, tags in FLOW.items():
        a, q, c = pick(cf, tags, largest=k in MAX_OF)
        currency = currency or (c if c != "USD" else None)
        series[k], quarterly[k] = a, q
    for k, tags in INSTANT.items():
        a, _, c = pick(cf, tags, instant=True)
        series[k] = a
    if not series["revenue"] and currency:
        out["currency"] = currency
        out["flags"].append(f"reports in {currency}, not US dollars: left out of the sector sums")
        return out
    # capex is a payment: filed positive; a negative value is a sign convention, not a receipt
    for book in (series["capex"],):
        for e in list(book):
            if book[e] < 0 and d(e).year >= FROM_YEAR:
                book[e] = -book[e]
                out["flags"].append(f"capex filed negative for {e}; sign reversed")
    for e, v in list(series["revenue"].items()):
        if v <= 0:
            del series["revenue"][e]
            out["flags"].append(f"revenue {v:,.0f} for {e} is not positive: dropped")
    # check quarters against each fiscal year
    for k in FLOW:
        q = quarterly[k] or {}
        for e, fy in series[k].items():
            if d(e).year < FROM_YEAR:
                continue
            start = d(e) - dt.timedelta(days=370)
            inside = [v for (s, qe), (v, _) in q.items() if start < d(qe) <= d(e) + dt.timedelta(days=7)]
            if len(inside) == 4 and fy and abs(sum(inside) - fy) > max(0.02 * abs(fy), 1e6):
                out["flags"].append(f"{k}: quarters for the year ending {e} add to {sum(inside):,.0f}, not {fy:,.0f}; "
                                    "derived quarters dropped")
                for key in [x for x in q if start < d(x[1]) <= d(e) + dt.timedelta(days=7) and q[x][1]]:
                    del q[key]
    years = {}
    for e in sorted(series["revenue"]):
        if d(e).year < FROM_YEAR:
            continue
        row = {"fy_end": e, "cy": cal_year(e)}
        for k in ("revenue", "net_income", "ocf", "capex"):
            v = next((series[k][x] for x in series[k] if abs((d(x) - d(e)).days) <= 7), None)
            row[k] = v
        if row["ocf"] is not None and row["capex"] is not None:
            row["fcf"] = row["ocf"] - row["capex"]
        for k in ("debt", "cash"):
            row[k] = next((series[k][x] for x in series[k] if abs((d(x) - d(e)).days) <= 7), None)
        if row["cy"] < FROM_YEAR:
            continue
        years[row["cy"]] = row       # a later fiscal year in the same calendar year (a changed year-end) wins
    out["years"] = [years[y] for y in sorted(years)]
    # TTM
    ttm = {}
    for k in ("revenue", "net_income", "ocf", "capex"):
        q = sorted(((qe, v) for (s, qe), (v, _) in (quarterly[k] or {}).items()), reverse=True)[:4]
        ok = len(q) == 4 and all(75 <= (d(a[0]) - d(b[0])).days <= 105 for a, b in zip(q, q[1:]))
        if ok:
            ttm[k] = sum(v for _, v in q)
            ttm[f"{k}_through"] = q[0][0]
    basis = "quarters"
    if "revenue" not in ttm and out["years"]:
        y = out["years"][-1]
        if (dt.date.today() - d(y["fy_end"])).days <= 456:
            ttm = {k: y.get(k) for k in ("revenue", "net_income", "ocf", "capex")}
            ttm["revenue_through"] = y["fy_end"]
            basis = "fiscal year"
    if ttm:
        if ttm.get("ocf") is not None and ttm.get("capex") is not None:
            ttm["fcf"] = ttm["ocf"] - ttm["capex"]
        ttm["basis"] = basis
        out["ttm"] = ttm
    sh = latest_by(((cf.get("facts") or {}).get("dei") or {}).get("EntityCommonStockSharesOutstanding", {})
                   .get("units", {}).get("shares", []), lambda r: r.get("end"))
    if sh:
        e = max(sh)
        out["shares"], out["shares_date"] = float(sh[e]["val"]), e
        if close and (dt.date.today() - d(e)).days <= 280:
            out["market_value"] = out["shares"] * close
            if ttm.get("fcf") is not None and out["market_value"] > 0:
                out["fcf_yield"] = ttm["fcf"] / out["market_value"]
    if out["years"] and all(y.get("capex") is None for y in out["years"]):
        out["flags"].append("capital spending isn't under a standard tag (a company-specific one, not read): no capex or FCF")
    if not out["years"]:
        out["flags"].append("no annual revenue under a standard us-gaap or IFRS tag since 2018 (custom tags aren't read)")
    first = out["years"][0]["fy_end"] if out["years"] else None
    if first and d(first).year > FROM_YEAR:
        out["flags"].append(f"history starts with the fiscal year ending {first}")
    return out


# ------------------------------------------------------------------------------------------- sectors
def annual_index(series: dict) -> dict[int, float]:
    mo = series.get("monthly") or {}
    if isinstance(mo, str):
        return {}
    by = defaultdict(list)
    for k, v in mo.items():
        by[int(k[:4])].append(float(v))
    avg = {y: sum(v) / len(v) for y, v in by.items() if len(v) == 12}
    base = avg.get(FROM_YEAR)
    return {y: v / base * 100 for y, v in avg.items()} if base else {}


def r2(x: list[float], y: list[float]) -> float | None:
    if len(x) < 4:
        return None
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return round(sxy * sxy / (sxx * syy), 3) if sxx and syy else None


def sectors(companies: list[dict], deflators: dict) -> list[dict]:
    last_full = dt.date.today().year - 1
    out = []
    by_sec = defaultdict(list)
    for c in companies:
        if c.get("years") and not c.get("currency"):
            by_sec[c["sector"]].append(c)
    for sec, cs in sorted(by_sec.items(), key=lambda kv: -len(kv[1])):
        if sec not in DEFLATOR:
            continue
        sid = DEFLATOR[sec]
        idx = annual_index((deflators.get("series") or {}).get(sid) or {}) if sid else {}
        rows = []
        yr = {c["ticker"]: {y["cy"]: y for y in c["years"]} for c in cs}
        for y in range(FROM_YEAR, last_full + 1):
            have = [t for t in yr if y in yr[t]]
            row: dict[str, Any] = {"year": y, "companies": len(have)}
            for k in ("revenue", "ocf", "capex", "fcf", "net_income", "debt"):
                v = [yr[t][y].get(k) for t in have if yr[t][y].get(k) is not None]
                row[k] = sum(v) if v else None
                row[f"{k}_n"] = len(v)
            both_cf = [t for t in have if yr[t][y].get("ocf") is not None and yr[t][y].get("capex") is not None]
            row["ocf_matched"] = sum(yr[t][y]["ocf"] for t in both_cf) if both_cf else None
            row["capex_matched"] = sum(yr[t][y]["capex"] for t in both_cf) if both_cf else None
            row["matched_n"] = len(both_cf)
            for k in ("revenue", "capex", "ocf"):
                if y == FROM_YEAR:          # the year before isn't collected, so there is no like-for-like base
                    row[f"{k}_growth"], row[f"{k}_growth_n"] = None, 0
                    continue
                both = [t for t in have if y - 1 in yr[t] and yr[t][y].get(k) is not None
                        and yr[t][y - 1].get(k) is not None]
                prev = sum(yr[t][y - 1][k] for t in both)
                row[f"{k}_growth"] = (sum(yr[t][y][k] for t in both) / prev - 1) if both and prev > 0 else None
                row[f"{k}_growth_n"] = len(both)
            if row["capex_matched"] is not None and row["ocf_matched"] and row["ocf_matched"] > 0:
                row["reinvestment"] = row["capex_matched"] / row["ocf_matched"]
            if idx.get(y) and row["revenue"] is not None:
                row["price_index"] = round(idx[y], 2)
                row["real_revenue"] = row["revenue"] / idx[y] * 100
                if row.get("revenue_growth") is not None and idx.get(y - 1):
                    row["real_revenue_growth"] = (1 + row["revenue_growth"]) / (idx[y] / idx[y - 1]) - 1
            rows.append(row)
        g = [(r["revenue_growth"], idx[r["year"]] / idx[r["year"] - 1] - 1) for r in rows
             if r.get("revenue_growth") is not None and idx.get(r["year"]) and idx.get(r["year"] - 1)]
        fit = r2([b for _, b in g], [a for a, _ in g]) if g else None
        title = ((deflators.get("series") or {}).get(sid) or {}).get("title") if sid else None
        note = ("no industry-matched price index in the deflator file: nominal only" if not sid else
                "revenue growth tracks the price index closely (R² ≥ 0.95): real revenue here is mostly volume"
                if fit is not None and fit >= 0.95 else None)
        yields = sorted(c["fcf_yield"] for c in companies
                        if c["sector"] == sec and not c.get("currency") and c.get("fcf_yield") is not None)
        out.append({"sector": sec, "companies": len(cs), "deflator": sid, "deflator_title": title,
                    "r2_price": fit, "r2_n": len(g), "deflator_note": note, "years": rows,
                    "fcf_yield_median": yields[len(yields) // 2] if yields else None, "fcf_yield_n": len(yields)})
    return out


def rounded(o: Any) -> Any:
    if isinstance(o, float):
        return round(o, 4) if abs(o) < 100 else round(o)
    if isinstance(o, dict):
        return {k: rounded(v) for k, v in o.items()}
    if isinstance(o, list):
        return [rounded(v) for v in o]
    return o


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache-dir", help="keep the downloaded company facts here (local testing)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua:
        print("set SEC_USER_AGENT (a name and contact email, as SEC asks)", file=sys.stderr)
        return 2
    cache = Path(a.cache_dir) if a.cache_dir else None
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    uni = json.loads(UNIVERSE.read_text())
    met = json.loads(METRICS.read_text()) if METRICS.exists() else {"members": []}
    close = {m["ticker"]: m.get("close") for m in met.get("members", []) if not m.get("stale")}
    seen, members = set(), []
    for m in uni["members"]:          # one row per filer: warrants and second share classes share the CIK
        if m.get("cik") and m["cik"] not in seen:
            seen.add(m["cik"])
            members.append(m)
    if a.limit:
        members = members[: a.limit]
    t0 = time.time()
    comps, failed = [], []
    for i, m in enumerate(members):
        try:
            cf = fetch(int(m["cik"]), ua, cache)
        except RuntimeError as e:
            failed.append({"ticker": m["ticker"], "reason": str(e)})
            continue
        if not cf:
            failed.append({"ticker": m["ticker"], "reason": "no XBRL company facts at SEC"})
            continue
        comps.append(company(cf, m, close.get(m["ticker"])))
    with_data = [c for c in comps if c.get("years") and not c.get("currency")]
    out = Path(a.out)
    if out.exists() and not a.limit:
        old = json.loads(out.read_text())
        if len(with_data) < SHRINK_FLOOR * old["counts"]["with_data"]:
            print(f"only {len(with_data)} companies with data against {old['counts']['with_data']} last time: "
                  "keeping the last good file", file=sys.stderr)
            return 1
    defl = json.loads(DEFLATORS.read_text())
    result = {
        "as_of": dt.date.today().isoformat(),
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "provenance": {"source": "SEC EDGAR XBRL company facts (data.sec.gov/api/xbrl/companyfacts), forms "
                                 + ", ".join(sorted(FORMS)),
                       "universe": f"data/universe/energy.json built {uni.get('as_of')}: SEC filers only "
                                   f"({len(members)} with a CIK; coverage-only listings without one are left out)",
                       "prices": f"last close from data/universe/metrics.json ({met.get('as_of')})",
                       "deflators": f"data/fincept/macro_deflators.json (vintage {defl.get('vintage_date')})"},
        "definitions": DEFINITIONS,
        "counts": {"filers": len(members), "with_data": len(with_data),
                   "other_currency": sum(1 for c in comps if c.get("currency")),
                   "no_facts": len(failed), "flagged": sum(1 for c in with_data if c["flags"])},
        "sectors": sectors(comps, defl),
        "companies": comps,
        "missing": failed,
    }
    out.write_text(json.dumps(rounded(result), separators=(",", ":")) + "\n")
    print(f"fundamentals: {result['counts']} in {time.time() - t0:.0f}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

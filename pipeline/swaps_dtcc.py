#!/usr/bin/env python3
"""Dollar swap curve and energy swap prints from the DTCC swap data repository (CFTC public reports).

Source of record: DTCC Public Price Dissemination, Cumulative Reports, CFTC (pddata.dtcc.com), one zip per
asset class per day. DTCC keeps about a year of daily files, so the stored history starts there and grows.

Writes (CONTRACTS.md §K)
  data/rates/swaps_history.csv         date, tenor, trades, median / 25th / 75th percentile fixed rate, notional
  data/rates/energy_swaps_history.csv  date, family, trades, price unit, priced trades, median price, quantity
  data/rates/swaps.json                latest curve, swap spreads to the Treasury par curve, 10-year history,
                                       energy swap activity by family

Which trades make the curve (stated so it can be checked against the raw file)
  * product `NA/Swap OIS USD` with a SOFR underlier (Fed funds OIS left out)
  * new trades only: action NEWT, event TRAD; trades later cancelled in the same file (EROR) are removed
  * not part of a package (curve and spread packages print at prices that are not outright rates)
  * spot-starting: effective date no more than 7 days after execution
  * maturity within 0.08 years (about a month) of a standard tenor, fixed rate between 0 and 20 %
The median of what is left at each tenor is the day's rate. Nothing is interpolated or filled.

The history chart shows a tenor's daily median only when at least 5 trades back it.

Energy swaps: commodity rows whose contract subtype names crude, natural gas, distillates, gasoline or
NGLs (vegetable oils are excluded), grouped into families. Prices are summarised per price unit because a
family mixes units (USD/bbl, USD/MMBtu, EUR/MWh); trades without a price are counted but not priced.
A single trade quantity of 1e10 units or more is a reporting error: the trade is counted, its quantity
is not summed, and the count of such trades is kept (`qty_dropped`).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
import statistics as st
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "rates"
CURVE_CSV = DIR / "swaps_history.csv"
ENERGY_CSV = DIR / "energy_swaps_history.csv"
OUT = DIR / "swaps.json"
TREASURY = DIR / "curve.json"
UA = "energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"
URL = "https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/CFTC_CUMULATIVE_{kind}_{d}.zip"
TENORS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 50]
TENOR_TOL = 0.08
SPOT_DAYS = 7
CURVE_COLS = ["date", "tenor", "trades", "median", "p25", "p75", "notional_musd"]
ENERGY_COLS = ["date", "family", "trades", "price_unit", "priced", "median_price", "qty_unit", "qty", "qty_dropped"]
MAX_QTY = 1e10          # a single trade's quantity above this is a reporting error
MIN_TRADES_HISTORY = 5  # a tenor's daily median enters the history chart only with this many trades

FAMILIES: List[Tuple[str, str]] = [  # first match wins
    ("NGLs", r"\bNGL\b|propane|butane|ethane|natural gasoline"),
    ("Natural gas, Europe", r"natural gas.*(western europe|northern europe|ttf|nbp|ztp|peg|the\b)|(ttf|nbp|ztp)\b"),
    ("Natural gas, US & other", r"natural gas|henry hub|waha|\bhsc\b|houston ship|\bgas\b"),
    ("Gasoline", r"rbob|gasoline"),
    ("Distillates", r"\bho\b|heating oil|ulsd|diesel|gasoil|gas oil|jet|kerosene|fuel oil"),
    ("Crude oil", r"\bwti\b|brent|crude|\boil, |\boil-|^oil\b|dubai|oman|\bmars\b"),
]
EXCLUDE = re.compile(r"soy|palm|oilseed|canola|rapeseed|olive", re.I)


# ------------------------------------------------------------------------------------------ fetch
def fetch(kind: str, day: dt.date, tries: int = 3) -> Optional[List[dict]]:
    """Rows of one cumulative report, or None when DTCC has no file for that day (holiday, not yet out)."""
    url = URL.format(kind=kind, d=day.strftime("%Y_%m_%d"))
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = r.read()
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                text = z.read(name).decode("utf-8", "replace")
            return list(csv.DictReader(io.StringIO(text)))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except Exception as e:
            err = e
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{kind} {day}: {type(err).__name__}: {err}")


# ---------------------------------------------------------------------------------------- parsing
def _date(s: str) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def _num(s: str) -> Tuple[Optional[float], bool]:
    """'250,000,000+' -> (250000000.0, True): DTCC caps large notionals and marks them with '+'."""
    s = (s or "").strip()
    if not s:
        return None, False
    capped = s.endswith("+")
    try:
        return float(s.rstrip("+").replace(",", "")), capped
    except ValueError:
        return None, False


def live_new_trades(rows: Iterable[dict]) -> List[dict]:
    rows = list(rows)
    errored = {r.get("Original Dissemination Identifier") or r.get("Dissemination Identifier")
               for r in rows if r.get("Action type") == "EROR"}
    return [r for r in rows if r.get("Action type") == "NEWT" and r.get("Event type") == "TRAD"
            and r.get("Dissemination Identifier") not in errored]


def nearest_tenor(years: float) -> Optional[int]:
    t = min(TENORS, key=lambda k: abs(k - years))
    return t if abs(t - years) <= TENOR_TOL else None


def sofr_curve(rows: Iterable[dict]) -> Dict[int, dict]:
    buckets: Dict[int, List[float]] = defaultdict(list)
    notional: Dict[int, float] = defaultdict(float)
    capped: Dict[int, int] = defaultdict(int)
    for r in live_new_trades(rows):
        if r.get("UPI FISN") != "NA/Swap OIS USD" or "SOFR" not in (r.get("UPI Underlier Name") or "").upper():
            continue
        if r.get("Package indicator") != "FALSE":
            continue
        ex, ef, mt = _date(r.get("Execution Timestamp")), _date(r.get("Effective Date")), _date(r.get("Expiration Date"))
        if not (ex and ef and mt) or (ef - ex).days > SPOT_DAYS or (ef - ex).days < 0:
            continue
        fr = r.get("Fixed rate-Leg 1") or r.get("Fixed rate-Leg 2")
        try:
            rate = float(fr) * 100
        except (TypeError, ValueError):
            continue
        if not 0 < rate < 20:
            continue
        t = nearest_tenor((mt - ef).days / 365.25)
        if t is None:
            continue
        buckets[t].append(rate)
        n, cap = _num(r.get("Notional amount-Leg 1"))
        if n:
            notional[t] += n
            capped[t] += cap
    out = {}
    for t, v in sorted(buckets.items()):
        v.sort()
        q = st.quantiles(v, n=4, method="inclusive") if len(v) >= 2 else [v[0], v[0], v[0]]
        out[t] = {"trades": len(v), "median": round(st.median(v), 4), "p25": round(q[0], 4), "p75": round(q[2], 4),
                  "notional_musd": round(notional[t] / 1e6, 1), "capped": capped[t]}
    return out


def family_of(subtype: str) -> Optional[str]:
    if not subtype or EXCLUDE.search(subtype):
        return None
    for name, pat in FAMILIES:
        if re.search(pat, subtype, re.I):
            return name
    return None


def energy_swaps(rows: Iterable[dict]) -> List[dict]:
    groups: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    counts: Dict[str, int] = defaultdict(int)
    qty: Dict[Tuple[str, str], float] = defaultdict(float)
    dropped: Dict[str, int] = defaultdict(int)
    for r in live_new_trades(rows):
        fam = family_of(r.get("Underlying asset subtype or underlying contract subtype-Leg 1") or "")
        if not fam:
            continue
        counts[fam] += 1
        q, _ = _num(r.get("Total notional quantity-Leg 1"))
        qu = (r.get("Quantity unit of measure-Leg 1") or "").strip()
        if q and qu:
            if q >= MAX_QTY:  # a misreported quantity (one print of 2e20 MMBtu was seen): counted, not summed
                dropped[fam] += 1
            else:
                qty[(fam, qu)] += q
        p, _ = _num(r.get("Price"))
        pu = (r.get("Price unit of measure") or "").strip()
        cur = (r.get("Price currency") or "").strip()
        if p is not None and pu:
            groups[(fam, f"{cur}/{pu}" if cur else pu)].append(p)
    out = []
    for fam in sorted(counts):
        units = [(u, v) for (f, u), v in groups.items() if f == fam]
        qunits = sorted(((u, v) for (f, u), v in qty.items() if f == fam), key=lambda x: -x[1])
        qu, qv = (qunits[0] if qunits else ("", None))
        if not units:
            out.append({"family": fam, "trades": counts[fam], "price_unit": "", "priced": 0, "median_price": None,
                        "qty_unit": qu, "qty": qv, "qty_dropped": dropped[fam]})
        # the family's main price unit always; other units only with at least 3 priced trades
        units = sorted(units, key=lambda x: -len(x[1]))
        units = units[:1] + [x for x in units[1:] if len(x[1]) >= 3]
        for u, v in units:
            out.append({"family": fam, "trades": counts[fam], "price_unit": u, "priced": len(v),
                        "median_price": round(st.median(v), 4), "qty_unit": qu, "qty": qv, "qty_dropped": dropped[fam]})
    return out


# ------------------------------------------------------------------------------------------ store
def read_rows(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with path.open() as f:
        return list(csv.DictReader(f))


def write_rows(path: Path, cols: List[str], rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["date"], str(r.get("tenor") or r.get("family")), str(r.get("price_unit", "")))):
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})


def business_days(end: dt.date, back: int) -> List[dt.date]:
    out, d = [], end
    while len(out) < back:
        if d.weekday() < 5:
            out.append(d)
        d -= dt.timedelta(days=1)
    return sorted(out)


def treasury_par_at(par: Dict[str, float], years: float) -> Optional[float]:
    pts = sorted((float(k[:-1]) / (12 if k.endswith("M") else 1), v) for k, v in par.items()
                 if k.endswith(("M", "Y")) and not k.endswith("W"))
    if not pts or years < pts[0][0] or years > pts[-1][0]:
        return None
    for (t0, y0), (t1, y1) in zip(pts, pts[1:]):
        if t0 <= years <= t1:
            return y0 + (y1 - y0) * (years - t0) / (t1 - t0) if t1 > t0 else y0
    return None


def build(curve_rows: List[dict], energy_rows: List[dict], errors: Dict[str, str], now: str) -> dict:
    by_day: Dict[str, Dict[int, dict]] = defaultdict(dict)
    for r in curve_rows:
        by_day[r["date"]][int(r["tenor"])] = {k: float(r[k]) for k in ("trades", "median", "p25", "p75", "notional_musd") if r.get(k)}
    days = sorted(by_day)
    last = days[-1] if days else None
    latest = by_day.get(last, {})
    tre = json.loads(TREASURY.read_text()) if TREASURY.exists() else {}
    par = tre.get("par") or {}
    spreads = {}
    for t, v in latest.items():
        y = treasury_par_at(par, t)
        if y is not None:
            spreads[str(t)] = round((v["median"] - y) * 100, 1)  # basis points
    hist = {"date": [], "y2": [], "y5": [], "y10": [], "y30": [], "n10": []}
    for d in days:
        row = by_day[d]
        hist["date"].append(d)
        for t in (2, 5, 10, 30):
            v = row.get(t, {})
            hist[f"y{t}"].append(v.get("median") if v.get("trades", 0) >= MIN_TRADES_HISTORY else None)
        hist["n10"].append(int(row.get(10, {}).get("trades", 0)) or None)
    fam_hist: Dict[str, Dict[str, int]] = defaultdict(dict)
    for r in energy_rows:
        fam_hist[r["family"]][r["date"]] = int(float(r["trades"]))
    e_days = sorted({r["date"] for r in energy_rows})
    e_last = e_days[-1] if e_days else None
    return {
        "as_of": last,
        "generated_at": now,
        "errors": errors,
        "provenance": {"source": "DTCC Public Price Dissemination, CFTC cumulative reports (rates, commodities)",
                       "url": URL.format(kind="RATES", d=(last or "").replace("-", "_")),
                       "filters": f"USD SOFR OIS, new trades not cancelled, no packages, spot-starting (<= {SPOT_DAYS} days), "
                                  f"maturity within {TENOR_TOL} y of a standard tenor; median fixed rate per tenor",
                       "units": "percent (rates), basis points (spreads to Treasury par), USD millions (notional; capped prints count at the cap)",
                       "days_stored": len(days), "first_date": days[0] if days else None, "accessed": now},
        "curve": [{"tenor": t, **{k: (int(v) if k == "trades" else v) for k, v in latest[t].items()}} for t in sorted(latest)],
        "treasury_date": tre.get("as_of"),
        "spreads_bp": spreads,
        "history": hist,
        "energy": {"as_of": e_last,
                   "latest": [r for r in energy_rows if r["date"] == e_last],
                   "dates": e_days,
                   "trades_by_family": {f: [fam_hist[f].get(d) for d in e_days] for f in sorted(fam_hist)}},
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=10, help="business days back from today to check (default 10)")
    ap.add_argument("--max-fetch", type=int, default=40, help="most missing days to fetch in one run (default 40)")
    ap.add_argument("--offline", action="store_true", help="rebuild swaps.json from the stored CSVs only")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    curve_rows, energy_rows = read_rows(CURVE_CSV), read_rows(ENERGY_CSV)
    errors: Dict[str, str] = {}
    if not a.offline:
        have = {r["date"] for r in curve_rows}
        todo = [d for d in business_days(dt.date.today(), a.days) if d.isoformat() not in have][-a.max_fetch:]
        for d in todo:
            iso = d.isoformat()
            try:
                rates = fetch("RATES", d)
                if rates is None:
                    continue
                cur = sofr_curve(rates)
                com = fetch("COMMODITIES", d) or []
                en = energy_swaps(com)
            except Exception as e:
                errors[iso] = str(e)[:200]
                continue
            curve_rows = [r for r in curve_rows if r["date"] != iso] + [{"date": iso, "tenor": t, **v} for t, v in cur.items()]
            energy_rows = [r for r in energy_rows if r["date"] != iso] + [{"date": iso, **v} for v in en]
            print(f"dtcc {iso}: {sum(v['trades'] for v in cur.values())} curve trades, "
                  f"10y {cur.get(10, {}).get('median')}, {len(en)} energy rows", flush=True)
        write_rows(CURVE_CSV, CURVE_COLS, curve_rows)
        write_rows(ENERGY_CSV, ENERGY_COLS, energy_rows)
    out = build(curve_rows, energy_rows, errors, now)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    ten = next((c for c in out["curve"] if c["tenor"] == 10), None)
    print(f"swaps: {out['provenance']['days_stored']} days to {out['as_of']}; 10y median "
          f"{ten['median'] if ten else None} on {int(ten['trades']) if ten else 0} trades" + (f"; errors {errors}" if errors else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

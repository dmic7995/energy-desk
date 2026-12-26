#!/usr/bin/env python3
"""Volatility regimes (Cboe VIX since 1990, OVX since 2007) and the Fama-French daily factors.

Sources of record
  * Cboe Global Markets, VIX and OVX index history (cdn.cboe.com daily price files)
  * Kenneth R. French Data Library (Dartmouth): Fama-French 5 factors (2x3), momentum, and the
    49 industry portfolios (value-weighted; the `Oil` and `Coal` columns)

Writes (CONTRACTS.md §K)
  data/risk/vix_ovx.csv        date, VIX open/high/low/close, OVX close
  data/risk/factors_daily.csv  date, mkt_rf, smb, hml, rmw, cma, mom, rf, oil, coal (decimal daily returns, since 2015)
  data/risk/volatility.json    latest levels, lagged percentile ranks and regimes, history since 2018
  data/bars/VIX.csv, data/bars/OVX.csv   the same series in Tabula Mercatuum's bar format

Regimes follow the ml4t regime-features guardrails: a level is ranked against the previous five years
(1,260 trading days) with today left out, so the regime on a day uses only what was known before it.
Below the 33rd percentile is "calm", above the 67th "stressed", otherwise "normal". OVX/VIX is oil
volatility relative to equity volatility.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import sys
import time
import urllib.request
import zipfile
from bisect import bisect_left, insort
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "risk"
VOL_CSV = DIR / "vix_ovx.csv"
FACTORS_CSV = DIR / "factors_daily.csv"
OUT = DIR / "volatility.json"
BARS = ROOT / "data" / "bars"
UA = "energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{s}_History.csv"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{f}.zip"
FF5 = "F-F_Research_Data_5_Factors_2x3_daily_CSV"
MOM = "F-F_Momentum_Factor_daily_CSV"
IND = "49_Industry_Portfolios_daily_CSV"
FACTOR_START = "2015-01-01"
RANK_WINDOW = 1260
FACTOR_COLS = ["mkt_rf", "smb", "hml", "rmw", "cma", "mom", "rf", "oil", "coal"]


def _get(url: str, binary: bool = False, tries: int = 4):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            return b if binary else b.decode("utf-8-sig")
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{type(err).__name__}: {err}")


def _iso(mdy: str) -> str:
    m, d, y = mdy.strip().split("/")
    return f"{y}-{int(m):02d}-{int(d):02d}"


# --------------------------------------------------------------------------------------- Cboe
def parse_cboe(text: str, key: str) -> Dict[str, dict]:
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        r = {k.strip().upper(): (v or "").strip() for k, v in r.items() if k}
        if not r.get("DATE"):
            continue
        d = _iso(r["DATE"])
        try:
            if "CLOSE" in r:
                out[d] = {"open": float(r["OPEN"]), "high": float(r["HIGH"]), "low": float(r["LOW"]), "close": float(r["CLOSE"])}
            else:
                out[d] = {"close": float(r[key])}
        except (KeyError, ValueError):
            continue
    return out


# ------------------------------------------------------------------------------------- French
def parse_french(blob: bytes, wanted: Optional[Sequence[str]] = None) -> Dict[str, Dict[str, float]]:
    """First table of a French daily CSV zip: {iso date: {column: decimal return}}; -99.99 / -999 are missing."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    out: Dict[str, Dict[str, float]] = {}
    header = None
    for line in text.splitlines():
        cells = [c.strip() for c in line.split(",")]
        if header is None:
            if len(cells) > 1 and cells[0] == "" and any(cells[1:]):
                header = cells
            continue
        if not cells[0].isdigit() or len(cells[0]) != 8:
            if out:
                break  # the first table ends where the next heading starts
            continue
        d = f"{cells[0][:4]}-{cells[0][4:6]}-{cells[0][6:]}"
        row = {}
        for name, v in zip(header[1:], cells[1:]):
            if wanted and name not in wanted:
                continue
            try:
                x = float(v)
            except ValueError:
                continue
            if x <= -99.99:
                continue
            row[name] = round(x / 100, 6)
        out[d] = row
    return out


def factors() -> Dict[str, Dict[str, float]]:
    ff = parse_french(_get(FRENCH.format(f=FF5), binary=True))
    mom = parse_french(_get(FRENCH.format(f=MOM), binary=True))
    ind = parse_french(_get(FRENCH.format(f=IND), binary=True), wanted=["Oil", "Coal"])
    out = {}
    for d, r in ff.items():
        if d < FACTOR_START:
            continue
        m = mom.get(d, {})
        i = ind.get(d, {})
        mom_v = next(iter(m.values()), None) if m else None
        row = {"mkt_rf": r.get("Mkt-RF"), "smb": r.get("SMB"), "hml": r.get("HML"), "rmw": r.get("RMW"),
               "cma": r.get("CMA"), "mom": mom_v, "rf": r.get("RF"), "oil": i.get("Oil"), "coal": i.get("Coal")}
        out[d] = row
    return out


# ------------------------------------------------------------------------------------- regimes
def lagged_pctl(values: Sequence[Optional[float]], window: int = RANK_WINDOW, min_obs: int = 252) -> List[Optional[float]]:
    """Share of the previous `window` observations below today's value (today excluded)."""
    out: List[Optional[float]] = []
    hist: List[float] = []   # sorted window
    queue: List[float] = []
    for v in values:
        if v is None:
            out.append(None)
            continue
        out.append(bisect_left(hist, v) / len(hist) if len(hist) >= min_obs else None)
        insort(hist, v)
        queue.append(v)
        if len(queue) > window:
            old = queue.pop(0)
            hist.pop(bisect_left(hist, old))
    return out


def regime(p: Optional[float]) -> Optional[str]:
    if p is None:
        return None
    return "calm" if p < 1 / 3 else "stressed" if p > 2 / 3 else "normal"


# --------------------------------------------------------------------------------------- store
def write_csv(path: Path, cols: List[str], rows: Dict[str, dict], fmt="%.6g") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date"] + cols)
        for d in sorted(rows):
            w.writerow([d] + [(fmt % rows[d][c]) if rows[d].get(c) is not None else "" for c in cols])


def read_csv(path: Path) -> Dict[str, dict]:
    if not path.exists():
        return {}
    with path.open() as f:
        return {r["date"]: {k: float(v) for k, v in r.items() if k != "date" and v not in ("", None)} for r in csv.DictReader(f)}


def write_bars(key: str, rows: Dict[str, dict]) -> None:
    """Tabula Mercatuum bar format (pipeline/mercatus.py): date,open,high,low,close,volume,final,q,src."""
    BARS.mkdir(parents=True, exist_ok=True)
    with (BARS / f"{key}.csv").open("w", newline="") as f:
        f.write("date,open,high,low,close,volume,final,q,src\n")
        for d in sorted(rows):
            r = rows[d]
            c = r["close"]
            o, h, lo = r.get("open", c), r.get("high", c), r.get("low", c)
            q = 0 if "open" in r else 1
            f.write(f"{d},{o:.2f},{h:.2f},{lo:.2f},{c:.2f},0,1,{q},V\n")


def build(vol: Dict[str, dict], fac: Dict[str, dict], errors: Dict[str, str], now: str) -> dict:
    days = sorted(vol)
    vix = [vol[d].get("vix") for d in days]
    ovx = [vol[d].get("ovx") for d in days]
    ratio = [(o / v) if (o is not None and v) else None for o, v in zip(ovx, vix)]
    pv, po, pr = lagged_pctl(vix), lagged_pctl(ovx), lagged_pctl(ratio)
    keep = [i for i, d in enumerate(days) if d >= "2018-01-01"]
    hist = {"date": [days[i] for i in keep], "vix": [vix[i] for i in keep], "ovx": [ovx[i] for i in keep],
            "vix_pctl": [None if pv[i] is None else round(pv[i], 3) for i in keep],
            "ovx_pctl": [None if po[i] is None else round(po[i], 3) for i in keep],
            "ratio": [None if ratio[i] is None else round(ratio[i], 3) for i in keep]}
    li = len(days) - 1
    counts: Dict[str, Dict[str, int]] = {"vix": {}, "ovx": {}}
    for i in keep:
        for k, p in (("vix", pv[i]), ("ovx", po[i])):
            g = regime(p)
            if g:
                counts[k][g] = counts[k].get(g, 0) + 1
    fdays = sorted(fac)
    return {
        "as_of": days[li], "generated_at": now, "errors": errors,
        "provenance": {"vix": {"source": "Cboe VIX index history", "url": CBOE.format(s="VIX"), "first_date": days[0]},
                       "ovx": {"source": "Cboe Crude Oil Volatility Index (OVX) history", "url": CBOE.format(s="OVX"),
                               "first_date": next((d for d in days if vol[d].get("ovx") is not None), None)},
                       "factors": {"source": "Kenneth R. French Data Library: Fama-French 5 factors (2x3), momentum, 49 industries (Oil, Coal)",
                                   "url": FRENCH.format(f=FF5), "first_date": fdays[0] if fdays else None,
                                   "last_date": fdays[-1] if fdays else None,
                                   "note": "French updates monthly with a lag; betas end on the last published day"},
                       "method": f"percentile rank against the previous {RANK_WINDOW} trading days, today excluded; "
                                 "calm < 33rd, stressed > 67th", "accessed": now},
        "latest": {"vix": vix[li], "ovx": ovx[li], "ratio": ratio[li],
                   "vix_pctl": pv[li], "ovx_pctl": po[li], "ratio_pctl": pr[li],
                   "vix_regime": regime(pv[li]), "ovx_regime": regime(po[li])},
        "regime_days_since_2018": counts,
        "history": hist,
        "factors_last_date": fdays[-1] if fdays else None,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="rebuild from the stored CSVs")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    errors: Dict[str, str] = {}
    vol = read_csv(VOL_CSV)
    fac = read_csv(FACTORS_CSV)
    if not a.offline:
        new = {}
        for s, key in (("VIX", "vix"), ("OVX", "ovx")):
            try:
                got = parse_cboe(_get(CBOE.format(s=s)), s)
                old_n = sum(1 for r in vol.values() if r.get(key) is not None)
                if len(got) < old_n:
                    raise RuntimeError(f"{s} file has {len(got)} days, store has {old_n}: kept the store")
                new[key] = got
            except Exception as e:
                errors[s] = str(e)[:200]
        if "vix" in new:
            for d, r in new["vix"].items():
                vol.setdefault(d, {}).update({"vix_open": r["open"], "vix_high": r["high"], "vix_low": r["low"], "vix": r["close"]})
        if "ovx" in new:
            for d, r in new["ovx"].items():
                vol.setdefault(d, {})["ovx"] = r["close"]
        try:
            got = factors()
            if len(got) >= len(fac):
                fac = got
            else:
                errors["french"] = f"French files have {len(got)} days, store has {len(fac)}: kept the store"
        except Exception as e:
            errors["french"] = str(e)[:200]
        write_csv(VOL_CSV, ["vix_open", "vix_high", "vix_low", "vix", "ovx"], vol, "%.2f")
        write_csv(FACTORS_CSV, FACTOR_COLS, fac, "%.6f")
        write_bars("VIX", {d: {"open": r["vix_open"], "high": r["vix_high"], "low": r["vix_low"], "close": r["vix"]}
                           for d, r in vol.items() if r.get("vix") is not None and r.get("vix_open") is not None})
        write_bars("OVX", {d: {"close": r["ovx"]} for d, r in vol.items() if r.get("ovx") is not None})
    if not vol:
        print("no volatility data:", errors, file=sys.stderr)
        return 1
    out = build(vol, fac, errors, now)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    L = out["latest"]
    print(f"vol: to {out['as_of']}; VIX {L['vix']} ({L['vix_regime']}), OVX {L['ovx']} ({L['ovx_regime']}); "
          f"factors to {out['factors_last_date']}" + (f"; errors {errors}" if errors else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

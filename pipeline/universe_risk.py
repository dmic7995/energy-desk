#!/usr/bin/env python3
"""Risk figures for every company in the energy universe: factor betas, a 99 % VaR backtest and,
for foreign issuers, sensitivity to the home currency. Also writes the risk inputs the briefs cite.

Called from pipeline/universe_metrics.py with the prices it has already fetched (adjusted closes since
2018), so nothing is fetched twice. Reads:
  data/risk/factors_daily.csv  Fama-French 5 factors, momentum and the Oil industry (pipeline/vol_factors.py)
  data/risk/volatility.json    lagged OVX regimes (pipeline/vol_factors.py)
  data/fx/ecb_reference.csv    ECB reference rates (pipeline/fx_var.py)
  data/rates/curve.json        Treasury risk-free inputs (pipeline/rates_curve.py)
Writes data/risk/universe_risk.json (CONTRACTS.md §K).

Factor model (OLS, daily, over the last 3 years of overlap with the French data, at least 250 days):
  r - rf = a + b_mkt*MKT + b_smb*SMB + b_hml*HML + b_rmw*RMW + b_cma*CMA + b_mom*MOM + b_oil*OILX + e
  OILX = French Oil industry excess return minus the market's (the part of oil stocks the market doesn't
  explain), so b_oil is exposure to the oil industry beyond the market. t-statistics use ordinary
  standard errors and are shown with the sample size.
VaR: the same rolling 250-day historical 1-day 99 % VaR as pipeline/fx_var.py, on daily log returns.
FX: weekly (Wednesday to Wednesday) returns of the US listing on the S&P 500 and the dollar value of the
home currency, since 2018. Weekly returns are used because the ECB fixes at 16:00 CET, hours before the
New York close.
Thin series (stale, erratic, or under $1M traded a day, as in the Breve summary) stay in the file with
a `thin` reason but are left out of sector medians, regime averages and the site's tables.
OVX regimes: average daily return of each sector's median member on calm, normal and stressed OVX days
(same-day, descriptive; not a forecast).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import polars as pl

import fx_var

ROOT = Path(__file__).resolve().parents[1]
FACTORS = ROOT / "data" / "risk" / "factors_daily.csv"
VOL = ROOT / "data" / "risk" / "volatility.json"
FX = ROOT / "data" / "fx" / "ecb_reference.csv"
CURVE = ROOT / "data" / "rates" / "curve.json"
OUT = ROOT / "data" / "risk" / "universe_risk.json"
FACTOR_YEARS = 3
MIN_DAYS = 250
X_COLS = ["mkt_rf", "smb", "hml", "rmw", "cma", "mom", "oilx"]
# Home listing currency of foreign issuers in the universe (country of the primary listing).
HOME_CCY = {"BP": "GBP", "SHEL": "GBP", "E": "EUR", "TTE": "EUR", "EQNR": "NOK", "CNQ": "CAD", "CVE": "CAD",
            "SU": "CAD", "IMO": "CAD", "ENB": "CAD", "TRP": "CAD", "PBR": "BRL", "PBR-A": "BRL", "WDS": "AUD",
            "EC": "COP", "YPF": "ARS", "CCJ": "CAD", "OVV": "CAD", "TS": "EUR", "SBR": None}


def _read_csv(path: Path) -> Dict[str, Dict[str, float]]:
    if not path.exists():
        return {}
    with path.open() as f:
        return {r["date"]: {k: float(v) for k, v in r.items() if k != "date" and v} for r in csv.DictReader(f)}


def ols(y: np.ndarray, X: np.ndarray) -> Optional[dict]:
    n, k = X.shape
    if n <= k + 10:
        return None
    Xc = np.column_stack([np.ones(n), X])
    beta, *_ = np.linalg.lstsq(Xc, y, rcond=None)
    resid = y - Xc @ beta
    dof = n - k - 1
    s2 = float(resid @ resid) / dof
    try:
        cov = s2 * np.linalg.inv(Xc.T @ Xc)
    except np.linalg.LinAlgError:
        return None
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    tss = float(((y - y.mean()) ** 2).sum())
    return {"beta": beta, "t": np.divide(beta, se, out=np.zeros_like(beta), where=se > 0),
            "r2": 1 - float(resid @ resid) / tss if tss > 0 else None, "n": n}


def factor_betas(dates: List[str], r: np.ndarray, fac: Dict[str, Dict[str, float]]) -> Optional[dict]:
    rows = [(d, x) for d, x in zip(dates, r) if d in fac and all(k in fac[d] for k in ("mkt_rf", "smb", "hml", "rmw", "cma", "mom", "rf", "oil"))]
    if not rows:
        return None
    end = rows[-1][0]
    start = f"{int(end[:4]) - FACTOR_YEARS}{end[4:]}"
    rows = [(d, x) for d, x in rows if d > start]
    if len(rows) < MIN_DAYS:
        return None
    y = np.array([x - fac[d]["rf"] for d, x in rows])
    X = np.array([[fac[d]["mkt_rf"], fac[d]["smb"], fac[d]["hml"], fac[d]["rmw"], fac[d]["cma"], fac[d]["mom"],
                   (fac[d]["oil"] - fac[d]["rf"]) - fac[d]["mkt_rf"]] for d, _ in rows])
    res = ols(y, X)
    if not res:
        return None
    b, t = res["beta"], res["t"]
    out = {"window": [rows[0][0], rows[-1][0]], "n": res["n"], "r2": round(res["r2"], 3) if res["r2"] is not None else None,
           "alpha_ann_pct": round(b[0] * 252 * 100, 2), "alpha_t": round(float(t[0]), 2)}
    for i, c in enumerate(X_COLS, start=1):
        out[c] = round(float(b[i]), 3)
        out[c + "_t"] = round(float(t[i]), 2)
    return out


def weekly(dates: List[str], prices: List[float]) -> Dict[str, float]:
    """Wednesday closes (or the last day before) keyed by ISO week; returns {week: log return}."""
    import datetime as dt
    last: Dict[str, float] = {}
    for d, p in zip(dates, prices):
        day = dt.date.fromisoformat(d)
        # Thursday-to-Wednesday weeks, labelled by the Wednesday they end on
        end = day + dt.timedelta(days=(2 - day.weekday()) % 7)
        last[end.isoformat()] = p
    ks = sorted(k for k in last if k <= dates[-1])  # drop the week still in progress
    return {k: math.log(last[k] / last[j]) for j, k in zip(ks, ks[1:]) if last[j] > 0 and last[k] > 0}


def fx_exposure(tk: str, dates: List[str], adj: List[float], spx: Dict[str, float], fx: Dict[str, Dict[str, float]]) -> Optional[dict]:
    ccy = HOME_CCY.get(tk)
    if not ccy:
        return None
    px = fx_var.usd_per_unit(fx, ccy)
    if len(px) < 200:
        return {"ccy": ccy, "available": False, "reason": f"no ECB reference rate for {ccy}"}
    wf = weekly([p[0] for p in px], [p[1] for p in px])
    ws = weekly(dates, adj)
    weeks = sorted(set(wf) & set(ws) & set(spx))
    if len(weeks) < 100:
        return {"ccy": ccy, "available": False, "reason": "fewer than 100 overlapping weeks"}
    y = np.array([ws[w] for w in weeks])
    X = np.array([[spx[w], wf[w]] for w in weeks])
    res = ols(y, X)
    if not res:
        return None
    return {"ccy": ccy, "available": True, "weeks": len(weeks), "window": [weeks[0], weeks[-1]],
            "beta_fx": round(float(res["beta"][2]), 3), "beta_fx_t": round(float(res["t"][2]), 2),
            "beta_spx": round(float(res["beta"][1]), 3), "r2": round(res["r2"], 3)}


MIN_ADV = 1e6  # same liquidity floor as the Breve summary (pipeline/universe_metrics.py)


def thin_reasons(metrics: Optional[dict]) -> Dict[str, str]:
    """Tickers the universe metrics flag as stale or erratic, or that trade under $1M a day."""
    out = {}
    for m in (metrics or {}).get("members") or []:
        if m.get("stale"):
            out[m["ticker"]] = "stale price series"
        elif m.get("erratic"):
            out[m["ticker"]] = "erratic price series"
        elif (m.get("adv_20") or 0) < MIN_ADV:
            out[m["ticker"]] = "trades under $1M a day"
    return out


def build(prices: pl.DataFrame, members: List[dict], now: str, spx_symbol: str = "^GSPC",
          metrics: Optional[dict] = None) -> dict:
    fac = _read_csv(FACTORS)
    fx = _read_csv(FX)
    vol = json.loads(VOL.read_text()) if VOL.exists() else {}
    curve = json.loads(CURVE.read_text()) if CURVE.exists() else {}
    vh = vol.get("history") or {}
    ovx_reg = {d: fx_regime(p) for d, p in zip(vh.get("date", []), vh.get("ovx_pctl", []))}
    by_sym = {s: g.sort("date") for s, g in prices.partition_by("symbol", as_dict=True, include_key=True).items()} \
        if prices.height else {}
    by_sym = {(k[0] if isinstance(k, tuple) else k): v for k, v in by_sym.items()}
    spx = by_sym.get(spx_symbol)
    spx_w = weekly([d.isoformat() for d in spx["date"].to_list()], spx["adj"].to_list()) if spx is not None else {}
    thin = thin_reasons(metrics)
    rows, daily_by_sector = [], {}
    for m in members:
        g = by_sym.get(m["yahoo"])
        if g is None or g.height < 300:
            continue
        dates = [d.isoformat() for d in g["date"].to_list()]
        adj = g["adj"].to_list()
        lr = np.diff(np.log(np.asarray(adj, dtype=float)))
        rdates = dates[1:]
        simple = np.expm1(lr)
        rec = {"ticker": m["ticker"], "name": m.get("name"), "sector": m.get("sector"), "coverage": bool(m.get("coverage"))}
        if m["ticker"] in thin:
            rec["thin"] = thin[m["ticker"]]
        fb = factor_betas(rdates, simple, fac)
        if fb:
            rec["factors"] = fb
        vb = fx_var.var_backtest(rdates, lr)
        if vb:
            vb.pop("breaks_by_year", None)
            rec["var"] = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in vb.items()}
        fe = fx_exposure(m["ticker"], dates, adj, spx_w, fx)
        if fe:
            rec["fx"] = fe
        rows.append(rec)
        if rec.get("thin"):
            continue  # kept in the file, left out of sector medians and regime averages
        sec = daily_by_sector.setdefault(m.get("sector"), {})
        for d, x in zip(rdates, simple):
            sec.setdefault(d, []).append(float(x))
    sectors = []
    for sec, days in sorted(daily_by_sector.items(), key=lambda kv: str(kv[0])):
        members_sec = [r for r in rows if r["sector"] == sec and not r.get("thin")]
        med = lambda k: _median([r["factors"][k] for r in members_sec if "factors" in r])
        by_reg: Dict[str, List[float]] = {}
        for d, xs in days.items():
            g = ovx_reg.get(d)
            if g and len(xs) >= 3:
                by_reg.setdefault(g, []).append(float(np.median(xs)))
        sectors.append({"sector": sec, "n": len(members_sec),
                        "n_thin": sum(1 for r in rows if r["sector"] == sec and r.get("thin")),
                        "median_betas": {k: med(k) for k in X_COLS},
                        "median_r2": med("r2"),
                        "var_breaks_rate_median": _median([r["var"]["break_rate"] for r in members_sec if "var" in r]),
                        "ovx_regime_mean_daily_pct": {g: {"mean": round(float(np.mean(v)) * 100, 3), "days": len(v)}
                                                      for g, v in by_reg.items()}})
    return {
        "as_of": max((r["var"]["last_day"] for r in rows if "var" in r), default=None),
        "generated_at": now,
        "factors_last_date": max(fac) if fac else None,
        "provenance": {"prices": "Yahoo Finance adjusted closes since 2018 (pipeline/universe_metrics.py)",
                       "factors": "Kenneth R. French Data Library (data/risk/factors_daily.csv)",
                       "fx": "ECB euro reference rates (data/fx/ecb_reference.csv)",
                       "regimes": "Cboe OVX, lagged 5-year percentile (data/risk/volatility.json)",
                       "method": f"OLS on {FACTOR_YEARS} years of daily excess returns (FF5 + momentum + oil industry over market); "
                                 "rolling 250-day 99% historical VaR; weekly FX regression on S&P 500 and home currency"},
        "rf": curve.get("brief_inputs"),
        "members": rows,
        "sectors": sectors,
    }


def fx_regime(p):
    if p is None:
        return None
    return "calm" if p < 1 / 3 else "stressed" if p > 2 / 3 else "normal"


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    v = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
    return round(v, 4)


def write(out: dict, path: Path = OUT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, separators=(",", ":")) + "\n")

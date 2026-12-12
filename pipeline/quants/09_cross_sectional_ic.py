"""09 — Cross-Sectional IC Study (Cross-Sectional Return Prediction Literature).

Computes monthly rank/Spearman Information Coefficient (IC) across energy
universe symbols only (excluding non-energy macro/index/metals series) and
reports IC mean, standard deviation, and IC Information Ratio (ICIR).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

NON_ENERGY_SYMBOLS = {
    "SPX", "DJI", "RUT", "NDX", "VIX", "DXY",
    "EURUSD", "USDJPY", "GBPUSD", "USDCAD",
    "GOLD", "SILVER", "PALLADIUM", "XAU", "XAG",
    "US3M", "US2Y", "US5Y", "US10Y", "US30Y",
    "UK5Y", "UK10Y", "UK20Y",
    "JP2Y", "JP5Y", "JP10Y", "JP30Y",
    "EA2Y", "EA5Y", "EA10Y", "EA30Y",
}


def _ranks(vals: List[float]) -> List[float]:
    indexed = sorted((v, i) for i, v in enumerate(vals))
    out = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][0] == indexed[i][0]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            out[indexed[k][1]] = avg_r
        i = j + 1
    return out


def _spearman(x: List[float], y: List[float]) -> Optional[float]:
    if len(x) != len(y) or len(x) < 4:
        return None
    rx = _ranks(x)
    ry = _ranks(y)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx <= 1e-18 or vy <= 1e-18:
        return None
    return cov / math.sqrt(vx * vy)


def run_cross_sectional_ic(
    universe_bars: Dict[str, List[Dict[str, Any]]],
    subsectors: Optional[Dict[str, str]] = None,
    lookback_days: int = 21,
    fwd_days: int = 21,
    max_months: int = 24,
) -> Dict[str, Any]:
    """Compute monthly cross-sectional Spearman IC across energy symbols only."""
    sub_map = {k.upper(): str(v).lower() for k, v in (subsectors or {}).items()}
    energy_series: Dict[str, List[tuple[str, float]]] = {}

    for raw_sym, bars in sorted(universe_bars.items()):
        tk = raw_sym.upper()
        if tk in NON_ENERGY_SYMBOLS:
            continue
        if sub_map.get(tk) == "non_energy":
            continue
        clean_pts = [
            (str(b["date"])[:10], float(b["close"]))
            for b in bars
            if b.get("date") and b.get("close") is not None and float(b["close"]) > 0
        ]
        if len(clean_pts) >= lookback_days + fwd_days + 5:
            energy_series[tk] = clean_pts

    if len(energy_series) < 4:
        return {
            "quant": "cross_sectional_ic",
            "paper": "Cross-Sectional Return Prediction & Time-Varying IC Literature",
            "universe_type": "energy_only",
            "universe_size": len(energy_series),
            "status": "insufficient_energy_universe",
            "monthly_ics": [],
            "mean_ic": None,
            "std_ic": None,
            "icir": None,
            "brief_summary": f"Cross-sectional IC: fewer than 4 energy symbols ({len(energy_series)}) available.",
        }

    # Build monthly month-end dates from the union of dates
    all_dates = sorted({d for pts in energy_series.values() for d, _ in pts})
    by_month: Dict[str, str] = {}
    for d in all_dates:
        if len(d) >= 7:
            by_month[d[:7]] = d
    month_ends = sorted(by_month.values())[-(max_months + 1) :]

    # Map each symbol's date -> close
    sym_date_close: Dict[str, Dict[str, float]] = {
        tk: dict(pts) for tk, pts in energy_series.items()
    }
    sym_dates_sorted: Dict[str, List[str]] = {
        tk: [d for d, _ in pts] for tk, pts in energy_series.items()
    }

    monthly_ics: List[Dict[str, Any]] = []
    for anchor_d in month_ends:
        sigs: List[float] = []
        fwds: List[float] = []
        for tk, d_list in sym_dates_sorted.items():
            # Find index on or before anchor_d
            idx = -1
            for i, d_val in enumerate(d_list):
                if d_val <= anchor_d:
                    idx = i
                else:
                    break
            if idx < lookback_days or idx + fwd_days >= len(d_list):
                continue
            c_back = d_list[idx - lookback_days]
            c_now = d_list[idx]
            c_fwd = d_list[idx + fwd_days]
            dm = sym_date_close[tk]
            if dm[c_back] > 0 and dm[c_now] > 0 and dm[c_fwd] > 0:
                sigs.append((dm[c_now] / dm[c_back]) - 1.0)
                fwds.append((dm[c_fwd] / dm[c_now]) - 1.0)
        ic_val = _spearman(sigs, fwds)
        if ic_val is not None:
            monthly_ics.append({
                "month": anchor_d[:7],
                "date": anchor_d,
                "n": len(sigs),
                "ic": round(ic_val, 4),
            })

    if not monthly_ics:
        return {
            "quant": "cross_sectional_ic",
            "paper": "Cross-Sectional Return Prediction & Time-Varying IC Literature",
            "universe_type": "energy_only",
            "universe_size": len(energy_series),
            "status": "no_monthly_windows",
            "monthly_ics": [],
            "mean_ic": None,
            "std_ic": None,
            "icir": None,
            "brief_summary": "Cross-sectional IC: no monthly windows with sufficient forward bars.",
        }

    vals = [m["ic"] for m in monthly_ics]
    mean_ic = sum(vals) / len(vals)
    std_ic = math.sqrt(sum((v - mean_ic) ** 2 for v in vals) / max(1, len(vals) - 1))
    icir = (mean_ic / std_ic) if std_ic > 1e-12 else None

    return {
        "quant": "cross_sectional_ic",
        "paper": "Cross-Sectional Return Prediction & Time-Varying IC Literature",
        "universe_type": "energy_only",
        "universe_size": len(energy_series),
        "energy_tickers": sorted(energy_series.keys()),
        "months_evaluated": len(monthly_ics),
        "monthly_ics": monthly_ics,
        "mean_ic": round(mean_ic, 4),
        "std_ic": round(std_ic, 4),
        "icir": round(icir, 3) if icir is not None else None,
        "status": "ok",
        "brief_summary": (
            f"Monthly Cross-Sectional IC (energy n={len(energy_series)}, {len(monthly_ics)}m): "
            f"mean {mean_ic:+.4f}, std {std_ic:.4f}, ICIR {f'{icir:+.2f}' if icir is not None else 'n/a'}."
        ),
    }

"""01 — Volatility Clustering Detector (Cont, 2001).

Measures whether large price moves cluster over time via rolling realized
volatility, absolute/squared return autocorrelation, and variance quantiles
against Tabula Mercatuum daily bars (`data/bars/*.csv`), with brief-ready
framing tailored for energy equities and commodities.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _log_returns(closes: List[float]) -> List[float]:
    out: List[float] = []
    for i in range(1, len(closes)):
        c0, c1 = closes[i - 1], closes[i]
        if c0 > 0 and c1 > 0:
            out.append(math.log(c1 / c0))
        else:
            out.append(0.0)
    return out


def _autocorr(vals: List[float], lag: int) -> Optional[float]:
    n = len(vals)
    if lag <= 0 or n <= lag + 5:
        return None
    mean = sum(vals) / n
    num = sum((vals[i] - mean) * (vals[i - lag] - mean) for i in range(lag, n))
    den = sum((v - mean) ** 2 for v in vals)
    if den <= 1e-18:
        return None
    return num / den


def _percentile_rank(series: List[float], current: Optional[float]) -> Optional[float]:
    if current is None or not series:
        return None
    below = sum(1 for v in series if v <= current)
    return round(100.0 * below / len(series), 2)


def run_volatility_clustering(
    bars: List[Dict[str, Any]],
    symbol: str,
    window: int = 20,
    annualization_days: int = 252,
    brief_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute volatility clustering diagnostics and brief payload for a single series."""
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    ctx = brief_context or {}
    sub_group = ctx.get("group") or ctx.get("sector_group") or "Energy / Tabula"
    catalyst_days = ctx.get("days_to_catalyst")

    if len(closes) < window + 10:
        return {
            "quant": "volatility_clustering",
            "section_id": "vol_clustering_01",
            "brief_section": "Technical & Regime Diagnostics",
            "paper": "Cont (2001), Volatility Clustering in Financial Markets",
            "symbol": symbol,
            "group": sub_group,
            "status": "insufficient_history",
            "bars_count": len(closes),
            "brief_card": {
                "title": f"{symbol} — Volatility Clustering",
                "status": "insufficient_history",
                "summary": f"{symbol}: insufficient daily bars ({len(closes)}) for {window}d clustering window.",
            },
        }

    rets = _log_returns(closes)
    abs_rets = [abs(r) for r in rets]
    sq_rets = [r * r for r in rets]

    rolling_vol: List[Optional[float]] = []
    for i in range(len(rets)):
        if i + 1 < window:
            rolling_vol.append(None)
        else:
            seg = rets[i + 1 - window : i + 1]
            m = sum(seg) / len(seg)
            var = sum((x - m) ** 2 for x in seg) / max(1, len(seg) - 1)
            rolling_vol.append(math.sqrt(max(0.0, var)) * math.sqrt(annualization_days))

    valid_vols = [v for v in rolling_vol if v is not None]
    cur_vol = valid_vols[-1] if valid_vols else None
    vol_pct = _percentile_rank(valid_vols, cur_vol)

    ac1_raw = _autocorr(rets, 1)
    ac1_abs = _autocorr(abs_rets, 1)
    ac5_abs = _autocorr(abs_rets, 5)
    ac1_sq = _autocorr(sq_rets, 1)
    ac5_sq = _autocorr(sq_rets, 5)

    clustering_ratio = None
    if ac1_abs is not None:
        clustering_ratio = round(ac1_abs - (ac1_raw if ac1_raw is not None else 0.0), 4)

    if vol_pct is None:
        regime = "unknown"
    elif vol_pct >= 80.0:
        regime = "high_vol_cluster"
    elif vol_pct <= 25.0:
        regime = "low_vol_compression"
    else:
        regime = "normal_vol"

    catalyst_note = ""
    if catalyst_days is not None:
        try:
            d_int = int(catalyst_days)
            if d_int <= 14 and regime == "low_vol_compression":
                catalyst_note = f" Coiled ahead of near-term catalyst ({d_int}d)."
            elif regime == "high_vol_cluster":
                catalyst_note = f" Active shock/expansion regime (catalyst in {d_int}d)."
        except (TypeError, ValueError):
            pass

    vol_str = f"{round(cur_vol * 100.0, 2)}%" if cur_vol is not None else "n/a"
    ac1_str = f"{round(ac1_abs, 4)}" if ac1_abs is not None else "n/a"
    summary_text = (
        f"{symbol} [{sub_group}] ({dates[-1]}): {regime} — realized vol {vol_str} "
        f"({vol_pct}th pct over {len(valid_vols)} windows), |r| lag-1 autocorr {ac1_str}.{catalyst_note}"
    )

    return {
        "quant": "volatility_clustering",
        "section_id": "vol_clustering_01",
        "brief_section": "Technical & Regime Diagnostics",
        "paper": "Cont (2001), Volatility Clustering in Financial Markets",
        "symbol": symbol,
        "group": sub_group,
        "status": "ok",
        "as_of": dates[-1] if dates else None,
        "bars_count": len(closes),
        "window": window,
        "regime": regime,
        "annualized_vol_pct": round(cur_vol * 100.0, 2) if cur_vol is not None else None,
        "vol_percentile": vol_pct,
        "autocorr_raw_lag1": round(ac1_raw, 4) if ac1_raw is not None else None,
        "autocorr_abs_lag1": round(ac1_abs, 4) if ac1_abs is not None else None,
        "autocorr_abs_lag5": round(ac5_abs, 4) if ac5_abs is not None else None,
        "autocorr_sq_lag1": round(ac1_sq, 4) if ac1_sq is not None else None,
        "autocorr_sq_lag5": round(ac5_sq, 4) if ac5_sq is not None else None,
        "abs_minus_raw_lag1": clustering_ratio,
        "brief_summary": summary_text,
        "brief_card": {
            "title": f"{symbol} — Volatility Clustering ({regime})",
            "status": "ok",
            "metric_primary": f"{vol_str} ({vol_pct}th pct)",
            "metric_secondary": f"|r| ac1={ac1_str}",
            "summary": summary_text,
        },
    }

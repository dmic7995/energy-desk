"""04 — Factor Neutrality Check (Fama & French, 1993).

Tests how much of a series' return variation is explained by market (SPX) and
commodity/energy benchmark returns versus residual (idiosyncratic) return.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _daily_ret_map(bars: List[Dict[str, Any]]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    prev_d: Optional[str] = None
    prev_c: Optional[float] = None
    for b in bars:
        d = str(b.get("date", ""))
        c_raw = b.get("close")
        if not d or c_raw is None:
            continue
        c = float(c_raw)
        if prev_c is not None and prev_c > 0 and c > 0:
            out[d] = (c - prev_c) / prev_c
        prev_d, prev_c = d, c
    return out


def _ols_two_factor(y: List[float], x1: List[float], x2: List[float]) -> Optional[Dict[str, float]]:
    n = len(y)
    if n < 30:
        return None
    my = sum(y) / n
    m1 = sum(x1) / n
    m2 = sum(x2) / n

    s11 = sum((a - m1) ** 2 for a in x1)
    s22 = sum((b - m2) ** 2 for b in x2)
    s12 = sum((a - m1) * (b - m2) for a, b in zip(x1, x2))
    s1y = sum((a - m1) * (c - my) for a, c in zip(x1, y))
    s2y = sum((b - m2) * (c - my) for b, c in zip(x2, y))

    det = s11 * s22 - s12 * s12
    if abs(det) <= 1e-18:
        return None

    b1 = (s22 * s1y - s12 * s2y) / det
    b2 = (s11 * s2y - s12 * s1y) / det
    a0 = my - b1 * m1 - b2 * m2

    preds = [a0 + b1 * a + b2 * b for a, b in zip(x1, x2)]
    res = [yi - pi for yi, pi in zip(y, preds)]
    sst = sum((yi - my) ** 2 for yi in y)
    sse = sum(e * e for e in res)
    r2 = max(0.0, min(1.0, 1.0 - (sse / sst))) if sst > 1e-18 else 0.0
    res_vol = math.sqrt(sse / max(1, n - 3)) * math.sqrt(252.0)

    return {
        "beta_mkt": b1,
        "beta_cmd": b2,
        "r2": r2,
        "idiosyncratic_share": 1.0 - r2,
        "residual_ann_vol_pct": res_vol * 100.0,
    }


def run_factor_neutrality(
    target_bars: List[Dict[str, Any]],
    mkt_bars: List[Dict[str, Any]],
    cmd_bars: List[Dict[str, Any]],
    symbol: str,
    mkt_label: str = "SPX",
    cmd_label: str = "WTI",
    lookback: int = 252,
) -> Dict[str, Any]:
    """Run rolling two-factor regression (market + commodity benchmark) for neutrality check."""
    ry = _daily_ret_map(target_bars)
    r1 = _daily_ret_map(mkt_bars)
    r2 = _daily_ret_map(cmd_bars)

    common_dates = sorted(set(ry.keys()) & set(r1.keys()) & set(r2.keys()))
    if len(common_dates) > lookback:
        common_dates = common_dates[-lookback:]

    y = [ry[d] for d in common_dates]
    x1 = [r1[d] for d in common_dates]
    x2 = [r2[d] for d in common_dates]
    fit = _ols_two_factor(y, x1, x2)

    if fit is None:
        return {
            "quant": "factor_neutrality",
            "paper": "Fama & French (1993), Common Risk Factors in the Returns on Stocks and Bonds",
            "symbol": symbol,
            "status": "insufficient_overlap",
            "overlap_obs": len(common_dates),
        }

    neutrality_flag = "high_idiosyncratic" if fit["idiosyncratic_share"] >= 0.65 else "factor_driven"
    return {
        "quant": "factor_neutrality",
        "paper": "Fama & French (1993), Common Risk Factors in the Returns on Stocks and Bonds",
        "symbol": symbol,
        "as_of": common_dates[-1],
        "factors": [mkt_label, cmd_label],
        "obs": len(common_dates),
        "beta_market": round(fit["beta_mkt"], 3),
        "beta_commodity": round(fit["beta_cmd"], 3),
        "r_squared": round(fit["r2"], 3),
        "idiosyncratic_share": round(fit["idiosyncratic_share"], 3),
        "residual_ann_vol_pct": round(fit["residual_ann_vol_pct"], 2),
        "neutrality_status": neutrality_flag,
        "brief_summary": (
            f"{symbol} ({common_dates[-1]}): {neutrality_flag} "
            f"(R²={round(fit['r2'], 2)}, beta_{mkt_label}={round(fit['beta_mkt'], 2)}, "
            f"beta_{cmd_label}={round(fit['beta_cmd'], 2)})."
        ),
    }

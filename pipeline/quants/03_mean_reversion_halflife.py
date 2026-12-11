"""03 — Mean-Reversion Half-Life (Gatev, Goetzmann & Rouwenhorst, 2006).

Estimates spread mean-reversion speed via Ornstein-Uhlenbeck / AR(1) regression
on log price spread or ratio against a benchmark series (e.g., WTI, BRENT, or XLE).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _ols_ar1(spread: List[float]) -> Optional[Dict[str, float]]:
    if len(spread) < 25:
        return None
    x = spread[:-1]
    y = spread[1:]
    n = len(x)
    mx = sum(x) / n
    my = sum(y) / n
    cov_xy = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y))
    var_x = sum((xi - mx) ** 2 for xi in x)
    if var_x <= 1e-18:
        return None
    phi = cov_xy / var_x
    intercept = my - phi * mx
    residuals = [yi - (intercept + phi * xi) for xi, yi in zip(x, y)]
    sigma_res = math.sqrt(sum(r * r for r in residuals) / max(1, n - 2))
    eq_mean = intercept / (1.0 - phi) if abs(1.0 - phi) > 1e-6 else my
    std_spread = math.sqrt(sum((v - eq_mean) ** 2 for v in spread) / max(1, n - 1))
    z_score = ((spread[-1] - eq_mean) / std_spread) if std_spread > 1e-12 else 0.0
    half_life = (math.log(2.0) / (-math.log(phi))) if (0.0 < phi < 0.9999) else None
    return {
        "phi": phi,
        "eq_mean": eq_mean,
        "std_spread": std_spread,
        "sigma_res": sigma_res,
        "z_score": z_score,
        "half_life_days": half_life,
    }


def run_mean_reversion_halflife(
    target_bars: List[Dict[str, Any]],
    benchmark_bars: List[Dict[str, Any]],
    symbol: str,
    benchmark_symbol: str = "WTI",
    lookback: int = 252,
) -> Dict[str, Any]:
    """Estimate mean-reversion half-life of log(target / benchmark) spread."""
    bench_map = {
        str(b["date"]): float(b["close"])
        for b in benchmark_bars
        if b.get("date") and b.get("close") is not None and float(b["close"]) > 0
    }
    aligned_dates: List[str] = []
    spread: List[float] = []
    for b in target_bars:
        d = str(b.get("date", ""))
        c = b.get("close")
        if d in bench_map and c is not None and float(c) > 0:
            aligned_dates.append(d)
            spread.append(math.log(float(c) / bench_map[d]))

    if len(spread) > lookback:
        aligned_dates = aligned_dates[-lookback:]
        spread = spread[-lookback:]

    fit = _ols_ar1(spread)
    if fit is None:
        return {
            "quant": "mean_reversion_halflife",
            "paper": "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading",
            "symbol": symbol,
            "benchmark": benchmark_symbol,
            "status": "insufficient_overlap",
            "overlap_obs": len(spread),
        }

    hl = fit["half_life_days"]
    return {
        "quant": "mean_reversion_halflife",
        "paper": "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading",
        "symbol": symbol,
        "benchmark": benchmark_symbol,
        "as_of": aligned_dates[-1],
        "overlap_obs": len(spread),
        "ar1_phi": round(fit["phi"], 4),
        "spread_z_score": round(fit["z_score"], 2),
        "half_life_days": round(hl, 2) if hl is not None else None,
        "mean_reverting": bool(hl is not None and 0 < hl <= 120),
        "brief_summary": (
            f"{symbol}/{benchmark_symbol}: half-life "
            f"{f'{round(hl, 1)}d' if hl is not None else 'non-reverting'}, "
            f"spread z-score {round(fit['z_score'], 2)} (n={len(spread)})."
        ),
    }

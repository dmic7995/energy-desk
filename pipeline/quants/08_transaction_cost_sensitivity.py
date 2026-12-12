"""08 — Transaction Cost Sensitivity (Kourtis, 2014).

Stress-tests simple trend/momentum returns across round-trip transaction cost
tiers while excluding close-only rows where open == high == low == close.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _is_real_ohlc(bar: Dict[str, Any]) -> bool:
    o = bar.get("open")
    h = bar.get("high")
    l = bar.get("low")
    c = bar.get("close")
    if o is None or h is None or l is None or c is None:
        return False
    fo, fh, fl, fc = float(o), float(h), float(l), float(c)
    if fo <= 0 or fh <= 0 or fl <= 0 or fc <= 0:
        return False
    return not (fo == fh == fl == fc)


def run_transaction_cost_sensitivity(
    bars: List[Dict[str, Any]],
    symbol: str,
    lookback: int = 20,
    cost_bps_grid: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Compute gross vs. net return across cost tiers on real-OHLC bars only."""
    tk = symbol.upper()
    bps_list = cost_bps_grid if cost_bps_grid is not None else [0.0, 10.0, 25.0, 50.0, 100.0]
    ohlc_bars = [b for b in bars if _is_real_ohlc(b)]
    excluded_close_only = len([b for b in bars if b.get("close") is not None]) - len(ohlc_bars)

    closes = [float(b["close"]) for b in ohlc_bars]
    dates = [str(b["date"]) for b in ohlc_bars]

    if len(closes) < lookback + 10:
        return {
            "quant": "transaction_cost_sensitivity",
            "paper": "Kourtis (2014), Transaction Costs and Portfolio Sensitivity",
            "symbol": tk,
            "status": "insufficient_real_ohlc",
            "real_ohlc_bars": len(closes),
            "excluded_close_only_bars": max(0, excluded_close_only),
            "brief_summary": (
                f"{tk}: insufficient real-OHLC bars ({len(closes)}; excluded "
                f"{max(0, excluded_close_only)} close-only rows)."
            ),
        }

    strat_rets: List[float] = []
    turnovers: List[float] = []
    prev_pos = 0

    for i in range(lookback, len(closes) - 1):
        c_prev = closes[i - lookback]
        c_now = closes[i]
        c_next = closes[i + 1]
        pos = 1 if (c_prev > 0 and c_now > c_prev) else 0
        to = abs(pos - prev_pos)
        turnovers.append(to)
        day_r = ((c_next / c_now) - 1.0) * pos if c_now > 0 else 0.0
        strat_rets.append(day_r)
        prev_pos = pos

    total_turnover = sum(turnovers)
    gross_ret = 1.0
    for r in strat_rets:
        gross_ret *= (1.0 + r)
    gross_pct = (gross_ret - 1.0) * 100.0

    scenarios: List[Dict[str, Any]] = []
    for bps in bps_list:
        cost_rate = bps / 10000.0
        net_val = 1.0
        for r, to in zip(strat_rets, turnovers):
            net_val *= (1.0 + r - (to * cost_rate))
        net_pct = (net_val - 1.0) * 100.0
        scenarios.append({
            "cost_bps": bps,
            "net_return_pct": round(net_pct, 2),
            "drag_pct_pts": round(net_pct - gross_pct, 2),
        })

    return {
        "quant": "transaction_cost_sensitivity",
        "paper": "Kourtis (2014), Transaction Costs and Portfolio Sensitivity",
        "symbol": tk,
        "status": "ok",
        "as_of": dates[-1],
        "real_ohlc_bars": len(closes),
        "excluded_close_only_bars": max(0, excluded_close_only),
        "observations": len(strat_rets),
        "position_switches": int(total_turnover),
        "gross_return_pct": round(gross_pct, 2),
        "scenarios": scenarios,
        "brief_summary": (
            f"{tk} (real OHLC n={len(closes)}, excl={max(0, excluded_close_only)}): "
            f"gross {gross_pct:+.2f}%, {int(total_turnover)} switches."
        ),
    }

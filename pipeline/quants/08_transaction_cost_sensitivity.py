"""08 — Transaction Cost Sensitivity (Kourtis, 2014).

Stress-tests simple trend/momentum returns under round-trip spread, slippage,
and turnover friction assumptions.
"""
from __future__ import annotations

from typing import Any, Dict, List


def run_transaction_cost_sensitivity(
    bars: List[Dict[str, Any]],
    symbol: str,
    lookback: int = 20,
    cost_bps_grid: Optional[List[float]] = None,  # type: ignore[name-defined]
) -> Dict[str, Any]:
    """Compute gross vs. net cumulative return across round-trip cost levels (in bps)."""
    bps_list = cost_bps_grid if cost_bps_grid is not None else [0.0, 10.0, 25.0, 50.0, 100.0]
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    if len(closes) < lookback + 10:
        return {
            "quant": "transaction_cost_sensitivity",
            "paper": "Kourtis (2014), Transaction Costs and Portfolio Sensitivity",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
        }

    positions: List[int] = []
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
        positions.append(pos)
        prev_pos = pos

    total_turnover = sum(turnovers)
    gross_ret = 1.0
    for r in strat_rets:
        gross_ret *= (1.0 + r)
    gross_pct = (gross_ret - 1.0) * 100.0

    scenarios: List[Dict[str, Any]] = []
    for bps in bps_list:
        cost_rate = bps / 10000.0
        # Apply cost proportionally on position transitions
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
        "symbol": symbol,
        "as_of": dates[-1],
        "observations": len(strat_rets),
        "position_switches": int(total_turnover),
        "gross_return_pct": round(gross_pct, 2),
        "scenarios": scenarios,
        "brief_summary": (
            f"{symbol}: gross {gross_pct:+.2f}% across {int(total_turnover)} switches; "
            f"at 25 bps/switch net is {next((s['net_return_pct'] for s in scenarios if s['cost_bps'] == 25.0), round(gross_pct, 2)):+.2f}%."
        ),
    }

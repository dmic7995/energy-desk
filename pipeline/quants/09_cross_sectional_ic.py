"""09 — Cross-Sectional IC Study (Cross-Sectional Return Prediction Literature).

Computes rank/Spearman Information Coefficient (IC) between a candidate signal
(e.g., 20-day return or momentum) and forward returns across the desk universe.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List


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


def _spearman(x: List[float], y: List[float]) -> Optional[float]:  # type: ignore[name-defined]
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
    lookback: int = 20,
    fwd_horizon: int = 5,
) -> Dict[str, Any]:
    """Compute cross-sectional Spearman IC across symbols with sufficient history."""
    signals: List[float] = []
    forwards: List[float] = []
    included: List[str] = []

    for sym, bars in sorted(universe_bars.items()):
        closes = [float(b["close"]) for b in bars if b.get("close") is not None]
        if len(closes) < lookback + fwd_horizon + 2:
            continue
        # Use second-to-last available anchor so forward return is realized in the sample
        anchor_idx = len(closes) - 1 - fwd_horizon
        base_idx = anchor_idx - lookback
        if base_idx < 0 or closes[base_idx] <= 0 or closes[anchor_idx] <= 0:
            continue
        sig = (closes[anchor_idx] / closes[base_idx]) - 1.0
        fwd = (closes[anchor_idx + fwd_horizon] / closes[anchor_idx]) - 1.0
        signals.append(sig)
        forwards.append(fwd)
        included.append(sym)

    ic = _spearman(signals, forwards)
    return {
        "quant": "cross_sectional_ic",
        "paper": "Cross-Sectional Return Prediction & Time-Varying IC Literature",
        "universe_size": len(included),
        "signal": f"mom_{lookback}d",
        "forward_horizon_days": fwd_horizon,
        "spearman_ic": round(ic, 4) if ic is not None else None,
        "tickers_evaluated": included,
        "brief_summary": (
            f"Cross-sectional IC ({len(included)} tickers, {lookback}d -> {fwd_horizon}d): "
            f"{f'{ic:+.4f}' if ic is not None else 'n/a'}."
        ),
    }

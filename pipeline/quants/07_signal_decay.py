"""07 — Signal Decay Curve (Bajgrowicz & Scaillet, 2012).

Measures how a momentum/breakout signal's mean forward return and win rate
decay across holding horizons (1d, 5d, 20d, 60d).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def run_signal_decay(
    bars: List[Dict[str, Any]],
    symbol: str,
    lookback: int = 20,
    horizons: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Evaluate forward return decay across horizons after positive momentum signals."""
    hs = horizons or [1, 5, 20, 60]
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    max_h = max(hs) if hs else 1

    if len(closes) < lookback + max_h + 10:
        return {
            "quant": "signal_decay",
            "paper": "Bajgrowicz & Scaillet (2012), Technical Trading Revisited",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
        }

    curve: List[Dict[str, Any]] = []
    for h in hs:
        fwd_rets: List[float] = []
        for i in range(lookback, len(closes) - h):
            prev_c = closes[i - lookback]
            cur_c = closes[i]
            fut_c = closes[i + h]
            if prev_c > 0 and cur_c > 0 and (cur_c / prev_c - 1.0) > 0.0:
                fwd_rets.append((fut_c / cur_c) - 1.0)
        if fwd_rets:
            mean_r = (sum(fwd_rets) / len(fwd_rets)) * 100.0
            win_r = (sum(1 for r in fwd_rets if r > 0) / len(fwd_rets)) * 100.0
            curve.append({
                "horizon_days": h,
                "signals": len(fwd_rets),
                "mean_fwd_return_pct": round(mean_r, 3),
                "win_rate_pct": round(win_r, 1),
            })
        else:
            curve.append({
                "horizon_days": h,
                "signals": 0,
                "mean_fwd_return_pct": None,
                "win_rate_pct": None,
            })

    best_h = max(
        (c for c in curve if c["mean_fwd_return_pct"] is not None),
        key=lambda c: c["mean_fwd_return_pct"],
        default=None,
    )

    return {
        "quant": "signal_decay",
        "paper": "Bajgrowicz & Scaillet (2012), Technical Trading Revisited",
        "symbol": symbol,
        "as_of": dates[-1],
        "signal_lookback_days": lookback,
        "decay_curve": curve,
        "peak_horizon_days": best_h["horizon_days"] if best_h else None,
        "brief_summary": (
            f"{symbol}: peak forward edge at {best_h['horizon_days']}d "
            f"({best_h['mean_fwd_return_pct']:+.2f}%, win rate {best_h['win_rate_pct']}%)."
            if best_h
            else f"{symbol}: insufficient triggered signals to estimate decay curve."
        ),
    }

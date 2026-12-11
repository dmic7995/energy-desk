"""05 — Regime-Dependent Momentum (Daniel & Moskowitz, 2016).

Evaluates multi-horizon price momentum conditioned on volatility and trend
regimes so momentum crash / reversal risk is surfaced explicitly.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def run_regime_momentum(
    bars: List[Dict[str, Any]],
    symbol: str,
    mom_lookback: int = 63,
    vol_lookback: int = 20,
) -> Dict[str, Any]:
    """Compute momentum return, volatility regime, and crash-risk state."""
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    if len(closes) < max(mom_lookback, vol_lookback) + 15:
        return {
            "quant": "regime_momentum",
            "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
        }

    rets = [
        math.log(closes[i] / closes[i - 1])
        for i in range(1, len(closes))
        if closes[i - 1] > 0 and closes[i] > 0
    ]
    recent_rets = rets[-vol_lookback:]
    m = sum(recent_rets) / len(recent_rets)
    ann_vol = math.sqrt(sum((r - m) ** 2 for r in recent_rets) / max(1, len(recent_rets) - 1)) * math.sqrt(252.0)

    # Historical 20d vol distribution
    hist_vols: List[float] = []
    for i in range(vol_lookback, len(rets) + 1):
        seg = rets[i - vol_lookback : i]
        sm = sum(seg) / len(seg)
        v = math.sqrt(sum((x - sm) ** 2 for x in seg) / max(1, len(seg) - 1)) * math.sqrt(252.0)
        hist_vols.append(v)

    vol_pct = 100.0 * sum(1 for v in hist_vols if v <= ann_vol) / max(1, len(hist_vols))
    c_now = closes[-1]
    c_prev = closes[-(mom_lookback + 1)]
    mom_ret = ((c_now / c_prev) - 1.0) if c_prev > 0 else 0.0

    # Daniel & Moskowitz (2016) highlight high-volatility rebounds after drawdowns
    # as classic momentum-crash environments.
    recent_5d_ret = ((closes[-1] / closes[-6]) - 1.0) if len(closes) >= 6 and closes[-6] > 0 else 0.0
    if mom_ret < 0 and vol_pct >= 75.0 and recent_5d_ret > 0.03:
        regime_label = "high_vol_rebound_crash_risk"
    elif mom_ret > 0 and vol_pct < 75.0:
        regime_label = "constructive_trend"
    elif mom_ret > 0 and vol_pct >= 75.0:
        regime_label = "volatile_trend"
    else:
        regime_label = "negative_or_choppy"

    return {
        "quant": "regime_momentum",
        "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
        "symbol": symbol,
        "as_of": dates[-1],
        "mom_lookback_days": mom_lookback,
        "momentum_pct": round(mom_ret * 100.0, 2),
        "recent_5d_pct": round(recent_5d_ret * 100.0, 2),
        "ann_vol_pct": round(ann_vol * 100.0, 2),
        "vol_percentile": round(vol_pct, 1),
        "regime": regime_label,
        "brief_summary": (
            f"{symbol} ({dates[-1]}): {regime_label} "
            f"({mom_lookback}d momentum {round(mom_ret * 100.0, 2)}%, "
            f"vol {round(vol_pct, 0):.0f}th pct)."
        ),
    }

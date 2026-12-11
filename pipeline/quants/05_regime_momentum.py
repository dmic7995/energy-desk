"""05 — Regime-Dependent Momentum (Daniel & Moskowitz, 2016).

Tailored for energy-desk daily bars (`data/bars/*.csv`) and brief outputs:
- Computes short (20d), medium (63d), and longer (126d) momentum alongside 5d/20d
  volatility percentiles and trend-vs-rebound crash-risk classification
- Emits brief-ready bullets tailored for ticker research notes and morning briefs
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _rolling_ann_vol_series(rets: List[float], vol_lookback: int, ann_days: int = 252) -> List[float]:
    if len(rets) < vol_lookback:
        return []
    out: List[float] = []
    for i in range(vol_lookback, len(rets) + 1):
        seg = rets[i - vol_lookback : i]
        mean = sum(seg) / len(seg)
        var = sum((x - mean) ** 2 for x in seg) / max(1, len(seg) - 1)
        out.append(math.sqrt(max(0.0, var)) * math.sqrt(ann_days))
    return out


def _period_return_pct(closes: List[float], lookback: int) -> Optional[float]:
    if len(closes) <= lookback:
        return None
    past = closes[-(lookback + 1)]
    cur = closes[-1]
    if past <= 0.0:
        return None
    return round(((cur / past) - 1.0) * 100.0, 2)


def run_regime_momentum(
    bars: List[Dict[str, Any]],
    symbol: str,
    mom_lookback: int = 63,
    vol_lookback: int = 20,
    brief_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute regime-conditioned momentum metrics and brief bullets for one series."""
    filtered = [
        (str(b["date"]), float(b["close"]))
        for b in bars
        if b.get("date") and b.get("close") is not None and float(b["close"]) > 0.0
    ]
    dates = [d for d, _ in filtered]
    closes = [c for _, c in filtered]

    min_required = max(mom_lookback, vol_lookback, 126) + 15
    if len(closes) < max(mom_lookback, vol_lookback) + 15:
        return {
            "quant": "regime_momentum",
            "section": "01_daily_bar_quants",
            "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
            "brief_bullets": [
                f"{symbol}: regime momentum skipped ({len(closes)} daily bars available)."
            ],
            "brief_summary": f"{symbol}: insufficient daily history for regime-dependent momentum.",
        }

    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    hist_vols = _rolling_ann_vol_series(rets, vol_lookback, 252)
    ann_vol = hist_vols[-1] if hist_vols else 0.0
    vol_pct = (
        100.0 * sum(1 for v in hist_vols if v <= ann_vol) / len(hist_vols)
        if hist_vols
        else 50.0
    )

    mom_20d = _period_return_pct(closes, 20)
    mom_63d = _period_return_pct(closes, mom_lookback)
    mom_126d = _period_return_pct(closes, 126)
    recent_5d = _period_return_pct(closes, 5) or 0.0

    primary_mom = mom_63d if mom_63d is not None else (mom_20d or 0.0)
    if primary_mom < 0.0 and vol_pct >= 75.0 and recent_5d > 3.0:
        regime_label = "high_vol_rebound_crash_risk"
    elif primary_mom > 0.0 and vol_pct < 75.0:
        regime_label = "constructive_trend"
    elif primary_mom > 0.0 and vol_pct >= 75.0:
        regime_label = "volatile_trend"
    else:
        regime_label = "negative_or_choppy"

    mom_126_str = f"{mom_126d:+.2f}%" if mom_126d is not None else "n/a"
    mom_20_str = f"{mom_20d:+.2f}%" if mom_20d is not None else "n/a"

    brief_bullets = [
        (
            f"Regime momentum ({symbol}, as of {dates[-1]}): `{regime_label}` "
            f"({mom_lookback}d {primary_mom:+.2f}%, 20d {mom_20_str}, 126d {mom_126_str}; "
            f"{vol_lookback}d vol {ann_vol * 100.0:.2f}%, {vol_pct:.0f}th pct)."
        ),
        (
            f"Rebound vs. trend context ({symbol}): last 5 sessions {recent_5d:+.2f}% "
            f"({'elevated vol rebound/whipsaw watch' if vol_pct >= 75.0 else 'sub-75th pct vol window'}, "
            f"history {len(closes)}d/{min_required}d target)."
        ),
    ]

    return {
        "quant": "regime_momentum",
        "section": "01_daily_bar_quants",
        "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
        "symbol": symbol,
        "status": "ok",
        "as_of": dates[-1],
        "bars_count": len(closes),
        "mom_lookback_days": mom_lookback,
        "vol_lookback_days": vol_lookback,
        "momentum_pct": primary_mom,
        "momentum_20d_pct": mom_20d,
        "momentum_126d_pct": mom_126d,
        "recent_5d_pct": recent_5d,
        "ann_vol_pct": round(ann_vol * 100.0, 2),
        "vol_percentile": round(vol_pct, 1),
        "regime": regime_label,
        "brief_bullets": brief_bullets,
        "brief_summary": " ".join(brief_bullets),
    }

"""05 — Regime-Dependent Momentum (Daniel & Moskowitz, 2016).

Evaluates multi-horizon price momentum conditioned on volatility and trend
regimes so momentum crash / reversal risk is surfaced explicitly in briefs.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def run_regime_momentum(
    bars: List[Dict[str, Any]],
    symbol: str,
    mom_lookback: int = 63,
    vol_lookback: int = 20,
    brief_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute momentum return, volatility regime, and crash-risk state for briefs."""
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    ctx = brief_context or {}
    sub_group = ctx.get("group") or ctx.get("sector_group") or "Energy / Tabula"

    if len(closes) < max(mom_lookback, vol_lookback) + 15:
        return {
            "quant": "regime_momentum",
            "section_id": "regime_momentum_05",
            "brief_section": "Technical & Regime Diagnostics",
            "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
            "symbol": symbol,
            "group": sub_group,
            "status": "insufficient_history",
            "bars_count": len(closes),
            "brief_card": {
                "title": f"{symbol} — Regime Momentum",
                "status": "insufficient_history",
                "summary": f"{symbol}: insufficient daily bars ({len(closes)}) for {mom_lookback}d regime momentum.",
            },
        }

    rets = [
        math.log(closes[i] / closes[i - 1])
        for i in range(1, len(closes))
        if closes[i - 1] > 0 and closes[i] > 0
    ]
    recent_rets = rets[-vol_lookback:]
    m = sum(recent_rets) / len(recent_rets)
    ann_vol = math.sqrt(sum((r - m) ** 2 for r in recent_rets) / max(1, len(recent_rets) - 1)) * math.sqrt(252.0)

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

    recent_5d_ret = ((closes[-1] / closes[-6]) - 1.0) if len(closes) >= 6 and closes[-6] > 0 else 0.0
    if mom_ret < 0 and vol_pct >= 75.0 and recent_5d_ret > 0.03:
        regime_label = "high_vol_rebound_crash_risk"
        brief_takeaway = "High-vol rebound against negative multi-quarter trend; watch for reversal whipsaw."
    elif mom_ret > 0 and vol_pct < 75.0:
        regime_label = "constructive_trend"
        brief_takeaway = "Positive momentum inside contained volatility regime."
    elif mom_ret > 0 and vol_pct >= 75.0:
        regime_label = "volatile_trend"
        brief_takeaway = "Positive momentum but elevated volatility; size/risk discipline key."
    else:
        regime_label = "negative_or_choppy"
        brief_takeaway = "Sub-trend or range-bound momentum profile."

    summary_text = (
        f"{symbol} [{sub_group}] ({dates[-1]}): {regime_label} — {mom_lookback}d return "
        f"{round(mom_ret * 100.0, 2):+.2f}%, 5d {round(recent_5d_ret * 100.0, 2):+.2f}%, "
        f"vol {round(vol_pct, 0):.0f}th pct. {brief_takeaway}"
    )

    return {
        "quant": "regime_momentum",
        "section_id": "regime_momentum_05",
        "brief_section": "Technical & Regime Diagnostics",
        "paper": "Daniel & Moskowitz (2016), Momentum Crashes",
        "symbol": symbol,
        "group": sub_group,
        "status": "ok",
        "as_of": dates[-1],
        "mom_lookback_days": mom_lookback,
        "momentum_pct": round(mom_ret * 100.0, 2),
        "recent_5d_pct": round(recent_5d_ret * 100.0, 2),
        "ann_vol_pct": round(ann_vol * 100.0, 2),
        "vol_percentile": round(vol_pct, 1),
        "regime": regime_label,
        "brief_takeaway": brief_takeaway,
        "brief_summary": summary_text,
        "brief_card": {
            "title": f"{symbol} — Regime Momentum ({regime_label})",
            "status": "ok",
            "metric_primary": f"{round(mom_ret * 100.0, 2):+.2f}% ({mom_lookback}d)",
            "metric_secondary": f"vol {round(vol_pct, 0):.0f}th pct",
            "summary": summary_text,
        },
    }

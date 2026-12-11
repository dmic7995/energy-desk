"""10 — Triple-Barrier Label Explorer (Lopez de Prado, Advances in Financial ML).

Applies upper take-profit, lower stop-loss, and vertical time barriers over
subsequent closes to classify event paths as +1 (upper), -1 (lower), or 0 (time).
"""
from __future__ import annotations

from typing import Any, Dict, List


def run_triple_barrier_labels(
    bars: List[Dict[str, Any]],
    symbol: str,
    upper_pct: float = 0.05,
    lower_pct: float = 0.05,
    max_holding_days: int = 10,
) -> Dict[str, Any]:
    """Generate first-touch triple-barrier outcome counts across historical bars."""
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]
    if len(closes) < max_holding_days + 5:
        return {
            "quant": "triple_barrier_labels",
            "paper": "Lopez de Prado (2018), Advances in Financial Machine Learning (Ch. 3)",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
        }

    counts = {"upper_hit": 0, "lower_hit": 0, "vertical_expiry": 0}
    labels: List[int] = []

    for i in range(len(closes) - 1):
        entry = closes[i]
        if entry <= 0:
            continue
        up_px = entry * (1.0 + upper_pct)
        dn_px = entry * (1.0 - lower_pct)
        horizon_end = min(len(closes) - 1, i + max_holding_days)
        hit = 0
        for j in range(i + 1, horizon_end + 1):
            c = closes[j]
            if c >= up_px:
                hit = 1
                counts["upper_hit"] += 1
                break
            if c <= dn_px:
                hit = -1
                counts["lower_hit"] += 1
                break
        if hit == 0:
            counts["vertical_expiry"] += 1
        labels.append(hit)

    total = len(labels)
    upper_share = round(100.0 * counts["upper_hit"] / total, 1) if total else 0.0
    lower_share = round(100.0 * counts["lower_hit"] / total, 1) if total else 0.0

    return {
        "quant": "triple_barrier_labels",
        "paper": "Lopez de Prado (2018), Advances in Financial Machine Learning (Ch. 3)",
        "symbol": symbol,
        "as_of": dates[-1],
        "upper_barrier_pct": round(upper_pct * 100.0, 2),
        "lower_barrier_pct": round(lower_pct * 100.0, 2),
        "max_holding_days": max_holding_days,
        "events_labeled": total,
        "counts": counts,
        "upper_hit_pct": upper_share,
        "lower_hit_pct": lower_share,
        "brief_summary": (
            f"{symbol} (barriers +{upper_pct*100:.1f}%/-{lower_pct*100:.1f}%, {max_holding_days}d): "
            f"upper {upper_share}%, lower {lower_share}%, expiry {total - counts['upper_hit'] - counts['lower_hit']}."
        ),
    }

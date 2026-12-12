"""10 — Triple-Barrier Label Explorer (Lopez de Prado, Advances in Financial ML).

Sets upper profit-taking and lower stop-loss barriers dynamically from rolling
return volatility (rather than a fixed +/-5% threshold) alongside a vertical
holding-horizon barrier.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List


def run_triple_barrier_labels(
    bars: List[Dict[str, Any]],
    symbol: str,
    vol_window: int = 20,
    upper_vol_mult: float = 1.5,
    lower_vol_mult: float = 1.5,
    max_holding_days: int = 10,
) -> Dict[str, Any]:
    """Generate first-touch triple-barrier labels using rolling volatility barriers."""
    tk = symbol.upper()
    closes = [float(b["close"]) for b in bars if b.get("close") is not None]
    dates = [str(b["date"]) for b in bars if b.get("close") is not None]

    if len(closes) < vol_window + max_holding_days + 5:
        return {
            "quant": "triple_barrier_labels",
            "paper": "Lopez de Prado (2018), Advances in Financial Machine Learning (Ch. 3)",
            "symbol": tk,
            "status": "insufficient_history",
            "bars_count": len(closes),
            "brief_summary": f"{tk}: insufficient daily bars ({len(closes)}) for volatility-scaled triple barriers.",
        }

    rets = [
        math.log(closes[i] / closes[i - 1])
        for i in range(1, len(closes))
        if closes[i - 1] > 0 and closes[i] > 0
    ]

    counts = {"upper_hit": 0, "lower_hit": 0, "vertical_expiry": 0}
    barriers_used: List[tuple[float, float]] = []

    for i in range(vol_window, len(closes) - 1):
        entry = closes[i]
        if entry <= 0:
            continue
        # ret index for closes[i] is i - 1; use window ending at i - 1
        end_r = min(len(rets), i)
        start_r = max(0, end_r - vol_window)
        seg = rets[start_r:end_r]
        if len(seg) < 5:
            continue
        mean_r = sum(seg) / len(seg)
        roll_vol = math.sqrt(sum((x - mean_r) ** 2 for x in seg) / max(1, len(seg) - 1))
        if roll_vol <= 1e-8:
            continue

        up_pct = upper_vol_mult * roll_vol
        dn_pct = lower_vol_mult * roll_vol
        barriers_used.append((up_pct, dn_pct))

        up_px = entry * (1.0 + up_pct)
        dn_px = entry * (1.0 - dn_pct)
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

    total = counts["upper_hit"] + counts["lower_hit"] + counts["vertical_expiry"]
    if total == 0:
        return {
            "quant": "triple_barrier_labels",
            "paper": "Lopez de Prado (2018), Advances in Financial Machine Learning (Ch. 3)",
            "symbol": tk,
            "status": "no_valid_events",
            "brief_summary": f"{tk}: no valid volatility-scaled barrier events.",
        }

    avg_up_pct = round((sum(u for u, _ in barriers_used) / len(barriers_used)) * 100.0, 2)
    avg_dn_pct = round((sum(d for _, d in barriers_used) / len(barriers_used)) * 100.0, 2)
    upper_share = round(100.0 * counts["upper_hit"] / total, 1)
    lower_share = round(100.0 * counts["lower_hit"] / total, 1)

    return {
        "quant": "triple_barrier_labels",
        "paper": "Lopez de Prado (2018), Advances in Financial Machine Learning (Ch. 3)",
        "symbol": tk,
        "status": "ok",
        "as_of": dates[-1],
        "barrier_mode": "rolling_volatility",
        "vol_window": vol_window,
        "upper_vol_mult": upper_vol_mult,
        "lower_vol_mult": lower_vol_mult,
        "avg_upper_barrier_pct": avg_up_pct,
        "avg_lower_barrier_pct": avg_dn_pct,
        "max_holding_days": max_holding_days,
        "events_labeled": total,
        "counts": counts,
        "upper_hit_pct": upper_share,
        "lower_hit_pct": lower_share,
        "brief_summary": (
            f"{tk} (vol-scaled avg +{avg_up_pct}%/-{avg_dn_pct}%, {max_holding_days}d): "
            f"upper {upper_share}%, lower {lower_share}%, expiry {counts['vertical_expiry']}."
        ),
    }

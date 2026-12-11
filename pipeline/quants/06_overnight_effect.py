"""06 — The Overnight Effect (Cooper, Cliff & Gulen, 2008).

Tailored for energy-desk daily OHLC bars (`data/bars/*.csv`) and brief outputs:
- Decomposes close-to-close return into close-to-open (overnight) and
  open-to-close (intraday) components over configurable rolling windows (default 126d)
- Computes overnight vs. intraday share of cumulative move, hit rates, and
  annualized volatility for brief insertion
"""
from __future__ import annotations

import math
from typing import Any, Dict, List


def run_overnight_effect(
    bars: List[Dict[str, Any]],
    symbol: str,
    window: int = 126,
) -> Dict[str, Any]:
    """Compare close-to-open (overnight) vs open-to-close (intraday) returns."""
    valid = [
        b
        for b in bars
        if b.get("date")
        and b.get("open") is not None
        and b.get("close") is not None
        and float(b["open"]) > 0.0
        and float(b["close"]) > 0.0
    ]
    if len(valid) > window + 1:
        valid = valid[-(window + 1) :]

    if len(valid) < 15:
        return {
            "quant": "overnight_effect",
            "section": "01_daily_bar_quants",
            "paper": "Cooper, Cliff & Gulen (2008), Return Differences Between Trading and Non-Trading Hours",
            "symbol": symbol,
            "status": "insufficient_ohlc",
            "bars_count": len(valid),
            "brief_bullets": [
                f"{symbol}: overnight-vs-intraday decomposition skipped ({len(valid)} OHLC bars available)."
            ],
            "brief_summary": f"{symbol}: insufficient OHLC daily bars for overnight effect.",
        }

    on_rets: List[float] = []
    id_rets: List[float] = []
    tot_rets: List[float] = []

    for i in range(1, len(valid)):
        prev_c = float(valid[i - 1]["close"])
        cur_o = float(valid[i]["open"])
        cur_c = float(valid[i]["close"])
        if prev_c > 0.0 and cur_o > 0.0 and cur_c > 0.0:
            on_rets.append((cur_o / prev_c) - 1.0)
            id_rets.append((cur_c / cur_o) - 1.0)
            tot_rets.append((cur_c / prev_c) - 1.0)

    n = len(tot_rets)
    cum_on = (math.prod(1.0 + r for r in on_rets) - 1.0) * 100.0 if on_rets else 0.0
    cum_id = (math.prod(1.0 + r for r in id_rets) - 1.0) * 100.0 if id_rets else 0.0
    cum_tot = (math.prod(1.0 + r for r in tot_rets) - 1.0) * 100.0 if tot_rets else 0.0

    on_mean = sum(on_rets) / n
    id_mean = sum(id_rets) / n
    on_vol = math.sqrt(sum((r - on_mean) ** 2 for r in on_rets) / max(1, n - 1)) * math.sqrt(252.0) * 100.0
    id_vol = math.sqrt(sum((r - id_mean) ** 2 for r in id_rets) / max(1, n - 1)) * math.sqrt(252.0) * 100.0

    on_pos_rate = round(100.0 * sum(1 for r in on_rets if r > 0.0) / n, 1)
    id_pos_rate = round(100.0 * sum(1 for r in id_rets if r > 0.0) / n, 1)

    abs_sum = abs(cum_on) + abs(cum_id)
    overnight_share_pct = round(100.0 * abs(cum_on) / abs_sum, 1) if abs_sum > 1e-12 else 50.0
    dominant_session = (
        "overnight_close_to_open" if abs(cum_on) >= abs(cum_id) else "intraday_open_to_close"
    )

    brief_bullets = [
        (
            f"Overnight vs. intraday ({symbol}, {n} sessions to {valid[-1]['date']}): "
            f"close-to-open {cum_on:+.2f}% (up {on_pos_rate}% of days, vol {on_vol:.2f}%) "
            f"vs. open-to-close {cum_id:+.2f}% (up {id_pos_rate}% of days, vol {id_vol:.2f}%); "
            f"close-to-close {cum_tot:+.2f}%."
        ),
        (
            f"Session dominance ({symbol}): `{dominant_session}` accounts for "
            f"{overnight_share_pct if dominant_session == 'overnight_close_to_open' else round(100.0 - overnight_share_pct, 1):.1f}% "
            f"of combined directional magnitude."
        ),
    ]

    return {
        "quant": "overnight_effect",
        "section": "01_daily_bar_quants",
        "paper": "Cooper, Cliff & Gulen (2008), Return Differences Between Trading and Non-Trading Hours",
        "symbol": symbol,
        "status": "ok",
        "as_of": str(valid[-1]["date"]),
        "sessions": n,
        "cum_overnight_pct": round(cum_on, 2),
        "cum_intraday_pct": round(cum_id, 2),
        "cum_close_to_close_pct": round(cum_tot, 2),
        "overnight_pos_rate_pct": on_pos_rate,
        "intraday_pos_rate_pct": id_pos_rate,
        "overnight_ann_vol_pct": round(on_vol, 2),
        "intraday_ann_vol_pct": round(id_vol, 2),
        "overnight_share_pct": overnight_share_pct,
        "dominant_session": dominant_session,
        "brief_bullets": brief_bullets,
        "brief_summary": " ".join(brief_bullets),
    }

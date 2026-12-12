"""06 — The Overnight Effect (Cooper, Cliff & Gulen, 2008).

Decomposes close-to-close returns into close-to-open (overnight) and
open-to-close (intraday) components using OHLC bars, and explicitly flags
commodity futures (such as WTI, Brent, Henry Hub) as not comparable to
the equity-market close-to-open overnight effect.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

FUTURES_SYMBOLS = {"WTI", "BRENT", "WCS", "CL=F", "BZ=F", "NG", "NG=F", "RB=F", "HO=F", "HG=F", "GC=F", "SI=F", "PA=F"}


def _is_futures(symbol: str) -> bool:
    tk = symbol.upper()
    return tk in FUTURES_SYMBOLS or tk.endswith("=F") or tk.endswith("1!")


def run_overnight_effect(
    bars: List[Dict[str, Any]],
    symbol: str,
    window: int = 126,
    brief_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compare close-to-open vs open-to-close returns and flag futures comparability."""
    tk = symbol.upper()
    ctx = brief_context or {}
    sub_group = ctx.get("group") or ctx.get("sector_group") or "Energy / Tabula"
    is_fut = _is_futures(tk)

    valid = [
        b for b in bars
        if b.get("open") is not None and b.get("close") is not None
        and float(b["open"]) > 0 and float(b["close"]) > 0
    ]
    if len(valid) > window + 1:
        valid = valid[-(window + 1) :]

    if len(valid) < 15:
        return {
            "quant": "overnight_effect",
            "paper": "Cooper, Cliff & Gulen (2008), Return Differences Between Trading and Non-Trading Hours",
            "symbol": tk,
            "group": sub_group,
            "comparable_to_stock_close_to_open": not is_fut,
            "status": "insufficient_ohlc",
            "bars_count": len(valid),
            "brief_summary": f"{tk}: insufficient valid OHLC bars ({len(valid)}) for overnight/intraday split.",
        }

    on_rets: List[float] = []
    id_rets: List[float] = []
    tot_rets: List[float] = []

    for i in range(1, len(valid)):
        prev_c = float(valid[i - 1]["close"])
        cur_o = float(valid[i]["open"])
        cur_c = float(valid[i]["close"])
        if prev_c > 0 and cur_o > 0 and cur_c > 0:
            on_rets.append((cur_o / prev_c) - 1.0)
            id_rets.append((cur_c / cur_o) - 1.0)
            tot_rets.append((cur_c / prev_c) - 1.0)

    n = len(tot_rets)
    cum_on = (math.prod(1.0 + r for r in on_rets) - 1.0) * 100.0 if on_rets else 0.0
    cum_id = (math.prod(1.0 + r for r in id_rets) - 1.0) * 100.0 if id_rets else 0.0
    cum_tot = (math.prod(1.0 + r for r in tot_rets) - 1.0) * 100.0 if tot_rets else 0.0

    on_std = math.sqrt(sum((r - (sum(on_rets) / n)) ** 2 for r in on_rets) / max(1, n - 1)) * math.sqrt(252.0) * 100.0
    id_std = math.sqrt(sum((r - (sum(id_rets) / n)) ** 2 for r in id_rets) / max(1, n - 1)) * math.sqrt(252.0) * 100.0

    dominant_session = "overnight_close_to_open" if abs(cum_on) >= abs(cum_id) else "intraday_open_to_close"
    comparability_note = (
        "Not comparable to stock-market close-to-open overnight effect (futures trade nearly 24h; bar timestamps reflect settlement/roll conventions)."
        if is_fut
        else "Comparable to stock-market close-to-open vs. open-to-close session split."
    )

    summary_text = (
        f"{tk} [{sub_group}] ({n}d to {valid[-1]['date']}): overnight {cum_on:+.2f}% "
        f"vs. intraday {cum_id:+.2f}% (total {cum_tot:+.2f}%). {comparability_note}"
    )

    return {
        "quant": "overnight_effect",
        "paper": "Cooper, Cliff & Gulen (2008), Return Differences Between Trading and Non-Trading Hours",
        "symbol": tk,
        "group": sub_group,
        "comparable_to_stock_close_to_open": not is_fut,
        "comparability_note": comparability_note,
        "status": "ok",
        "as_of": str(valid[-1]["date"]),
        "sessions": n,
        "cum_overnight_pct": round(cum_on, 2),
        "cum_intraday_pct": round(cum_id, 2),
        "cum_close_to_close_pct": round(cum_tot, 2),
        "overnight_ann_vol_pct": round(on_std, 2),
        "intraday_ann_vol_pct": round(id_std, 2),
        "dominant_session": dominant_session,
        "brief_summary": summary_text,
        "brief_card": {
            "title": f"{tk} — Overnight vs. Intraday Split",
            "status": "ok",
            "metric_primary": f"ON {cum_on:+.2f}% / ID {cum_id:+.2f}%",
            "metric_secondary": "Futures (non-stock)" if is_fut else f"Tot {cum_tot:+.2f}%",
            "summary": summary_text,
        },
    }

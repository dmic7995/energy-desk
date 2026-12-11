"""02 — Intraday Seasonality Map (Andersen & Bollerslev, 1997).

Analyzes returns, volume share, and realized range/volatility across time-of-day
buckets when 30m/60m intraday bars are supplied, and gracefully reports when
only daily Tabula bars are present on disk.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import math
from typing import Any, Dict, List


def _parse_bucket(ts_val: str) -> str:
    s = str(ts_val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            dt = datetime.strptime(s[:19], fmt if "%Z" not in fmt else "%Y-%m-%dT%H:%M:%S")
            return f"{dt.hour:02d}:{(dt.minute // 30) * 30:02d}"
        except ValueError:
            continue
    return s[11:16] if len(s) >= 16 else "daily_close"


def run_intraday_seasonality(
    bars: List[Dict[str, Any]],
    symbol: str,
) -> Dict[str, Any]:
    """Compute time-of-day seasonality metrics from intraday bars if available."""
    intraday_bars = [b for b in bars if ":" in str(b.get("date", "")) or "datetime" in b or "ts" in b]
    if not intraday_bars:
        return {
            "quant": "intraday_seasonality",
            "paper": "Andersen & Bollerslev (1997), Intraday Periodicity and Volatility Dynamics",
            "symbol": symbol,
            "status": "daily_bars_only",
            "buckets": [],
            "peak_vol_bucket": None,
            "peak_volume_bucket": None,
            "brief_summary": (
                f"{symbol}: intraday seasonality map awaits 30m/60m bars "
                f"(only daily bars found in current dataset)."
            ),
        }

    by_bucket: Dict[str, List[Dict[str, float]]] = defaultdict(list)
    prev_close: Optional_float = None  # type: ignore[name-defined]
    total_vol = 0.0

    for b in intraday_bars:
        ts_raw = b.get("ts") or b.get("datetime") or b.get("date") or ""
        bucket = _parse_bucket(str(ts_raw))
        o = float(b.get("open") or b.get("close") or 0.0)
        h = float(b.get("high") or max(o, float(b.get("close") or o)))
        l = float(b.get("low") or min(o, float(b.get("close") or o)))
        c = float(b.get("close") or o)
        v = float(b.get("volume") or 0.0)
        total_vol += max(0.0, v)

        ret = ((c - prev_close) / prev_close) if (prev_close and prev_close > 0) else ((c - o) / o if o > 0 else 0.0)
        hl_range = ((h - l) / l) if l > 0 else 0.0
        by_bucket[bucket].append({"ret": ret, "range": hl_range, "vol": max(0.0, v)})
        prev_close = c

    buckets_out: List[Dict[str, Any]] = []
    for bucket in sorted(by_bucket.keys()):
        obs = by_bucket[bucket]
        n = len(obs)
        avg_ret = sum(x["ret"] for x in obs) / n
        rms_vol = math.sqrt(sum(x["ret"] ** 2 for x in obs) / n)
        avg_range = sum(x["range"] for x in obs) / n
        b_vol = sum(x["vol"] for x in obs)
        vol_share = (100.0 * b_vol / total_vol) if total_vol > 0 else None
        buckets_out.append({
            "bucket": bucket,
            "observations": n,
            "avg_return_pct": round(avg_ret * 100.0, 4),
            "rms_volatility_pct": round(rms_vol * 100.0, 4),
            "avg_range_pct": round(avg_range * 100.0, 4),
            "volume_share_pct": round(vol_share, 2) if vol_share is not None else None,
        })

    peak_vol = max(buckets_out, key=lambda x: x["rms_volatility_pct"])["bucket"]
    peak_vol_share = (
        max(buckets_out, key=lambda x: x["volume_share_pct"] or -1.0)["bucket"]
        if any(x["volume_share_pct"] is not None for x in buckets_out)
        else None
    )

    return {
        "quant": "intraday_seasonality",
        "paper": "Andersen & Bollerslev (1997), Intraday Periodicity and Volatility Dynamics",
        "symbol": symbol,
        "status": "ok",
        "buckets": buckets_out,
        "peak_vol_bucket": peak_vol,
        "peak_volume_bucket": peak_vol_share,
        "brief_summary": (
            f"{symbol}: peak intraday volatility bucket {peak_vol}"
            + (f", peak volume bucket {peak_vol_share}" if peak_vol_share else "")
            + f" across {len(buckets_out)} time buckets."
        ),
    }

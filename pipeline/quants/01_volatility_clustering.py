"""01 — Volatility Clustering Detector (Cont, 2001).

Tailored for energy-desk daily bars (`data/bars/*.csv`) and brief outputs:
- Computes rolling realized volatility (20d and 63d) and EWMA variance
- Measures return vs. |r| and r^2 autocorrelation across lags 1, 5, and 10
- Evaluates clustering persistence (variance-of-variance / clustering ratio) and
  classifies brief-ready regimes: `high_vol_cluster`, `normal_vol`,
  `low_vol_compression`, or `insufficient_history`
- Formats structured fields and concise brief bullets without buy/sell advice
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _log_returns(closes: List[float]) -> List[float]:
    out: List[float] = []
    for i in range(1, len(closes)):
        c0, c1 = closes[i - 1], closes[i]
        out.append(math.log(c1 / c0) if (c0 > 0.0 and c1 > 0.0) else 0.0)
    return out


def _autocorr(vals: List[float], lag: int) -> Optional[float]:
    n = len(vals)
    if lag <= 0 or n <= lag + 5:
        return None
    mean = sum(vals) / n
    num = sum((vals[i] - mean) * (vals[i - lag] - mean) for i in range(lag, n))
    den = sum((v - mean) ** 2 for v in vals)
    if den <= 1e-18:
        return None
    return num / den


def _percentile_rank(series: List[float], current: Optional[float]) -> Optional[float]:
    if current is None or not series:
        return None
    below = sum(1 for v in series if v <= current)
    return round(100.0 * below / len(series), 2)


def _rolling_ann_vol(rets: List[float], window: int, ann_days: int) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for i in range(len(rets)):
        if i + 1 < window:
            out.append(None)
            continue
        seg = rets[i + 1 - window : i + 1]
        mean = sum(seg) / len(seg)
        var = sum((x - mean) ** 2 for x in seg) / max(1, len(seg) - 1)
        out.append(math.sqrt(max(0.0, var)) * math.sqrt(ann_days))
    return out


def _ewma_ann_vol(rets: List[float], lam: float, ann_days: int) -> Optional[float]:
    if not rets:
        return None
    var = rets[0] ** 2
    for r in rets[1:]:
        var = lam * var + (1.0 - lam) * (r ** 2)
    return math.sqrt(max(0.0, var)) * math.sqrt(ann_days)


def _fmt_num(val: Optional[float], decimals: int = 2, suffix: str = "") -> str:
    if val is None:
        return "n/a"
    return f"{val:.{decimals}f}{suffix}"


def run_volatility_clustering(
    bars: List[Dict[str, Any]],
    symbol: str,
    window: int = 20,
    med_window: int = 63,
    ewma_lambda: float = 0.94,
    annualization_days: int = 252,
    brief_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute volatility clustering diagnostics and brief payload for one series."""
    filtered = [
        (str(b["date"]), float(b["close"]))
        for b in bars
        if b.get("date") and b.get("close") is not None and float(b["close"]) > 0.0
    ]
    dates = [d for d, _ in filtered]
    closes = [c for _, c in filtered]

    min_required = max(window, med_window) + 15
    if len(closes) < min_required:
        return {
            "quant": "volatility_clustering",
            "section": "01_daily_bar_quants",
            "paper": "Cont (2001), Volatility Clustering in Financial Markets",
            "symbol": symbol,
            "status": "insufficient_history",
            "bars_count": len(closes),
            "min_required_bars": min_required,
            "brief_bullets": [
                f"{symbol}: volatility clustering skipped ({len(closes)}/{min_required} daily bars available)."
            ],
            "brief_summary": f"{symbol}: insufficient daily history ({len(closes)} bars) for volatility clustering.",
        }

    rets = _log_returns(closes)
    abs_rets = [abs(r) for r in rets]
    sq_rets = [r * r for r in rets]

    vol_short_series = _rolling_ann_vol(rets, window, annualization_days)
    vol_med_series = _rolling_ann_vol(rets, med_window, annualization_days)

    valid_short = [v for v in vol_short_series if v is not None]
    valid_med = [v for v in vol_med_series if v is not None]

    cur_vol_short = valid_short[-1] if valid_short else None
    cur_vol_med = valid_med[-1] if valid_med else None
    ewma_vol = _ewma_ann_vol(rets, ewma_lambda, annualization_days)

    vol_pct_short = _percentile_rank(valid_short, cur_vol_short)
    vol_pct_med = _percentile_rank(valid_med, cur_vol_med)

    ac1_raw = _autocorr(rets, 1)
    ac1_abs = _autocorr(abs_rets, 1)
    ac5_abs = _autocorr(abs_rets, 5)
    ac10_abs = _autocorr(abs_rets, 10)
    ac1_sq = _autocorr(sq_rets, 1)
    ac5_sq = _autocorr(sq_rets, 5)

    clustering_ratio = (
        round(ac1_abs - (ac1_raw if ac1_raw is not None else 0.0), 4)
        if ac1_abs is not None
        else None
    )

    if vol_pct_short is None:
        regime = "unknown"
    elif vol_pct_short >= 80.0:
        regime = "high_vol_cluster"
    elif vol_pct_short <= 25.0:
        regime = "low_vol_compression"
    else:
        regime = "normal_vol"

    term_structure = "inverted_short_gt_med" if (
        cur_vol_short is not None and cur_vol_med is not None and cur_vol_short > cur_vol_med
    ) else "normal_or_flat"

    short_pct_str = _fmt_num(cur_vol_short * 100.0 if cur_vol_short is not None else None, 2, "%")
    med_pct_str = _fmt_num(cur_vol_med * 100.0 if cur_vol_med is not None else None, 2, "%")
    ewma_pct_str = _fmt_num(ewma_vol * 100.0 if ewma_vol is not None else None, 2, "%")

    brief_bullets = [
        (
            f"Volatility clustering ({symbol}, as of {dates[-1]}): regime `{regime}` "
            f"({window}d ann. vol {short_pct_str}, {_fmt_num(vol_pct_short, 1, 'th')} pct; "
            f"{med_window}d ann. vol {med_pct_str}, {_fmt_num(vol_pct_med, 1, 'th')} pct; "
            f"EWMA vol {ewma_pct_str})."
        ),
        (
            f"Autocorrelation check ({symbol}): raw lag-1 {_fmt_num(ac1_raw, 4)} vs. "
            f"|r| lag-1 {_fmt_num(ac1_abs, 4)}, lag-5 {_fmt_num(ac5_abs, 4)}, lag-10 {_fmt_num(ac10_abs, 4)} "
            f"(r^2 lag-1 {_fmt_num(ac1_sq, 4)}, clustering spread {_fmt_num(clustering_ratio, 4)}; "
            f"vol term structure: {term_structure})."
        ),
    ]

    return {
        "quant": "volatility_clustering",
        "section": "01_daily_bar_quants",
        "paper": "Cont (2001), Volatility Clustering in Financial Markets",
        "symbol": symbol,
        "status": "ok",
        "as_of": dates[-1],
        "bars_count": len(closes),
        "window": window,
        "med_window": med_window,
        "ewma_lambda": ewma_lambda,
        "regime": regime,
        "term_structure": term_structure,
        "annualized_vol_pct": round(cur_vol_short * 100.0, 2) if cur_vol_short is not None else None,
        "med_annualized_vol_pct": round(cur_vol_med * 100.0, 2) if cur_vol_med is not None else None,
        "ewma_annualized_vol_pct": round(ewma_vol * 100.0, 2) if ewma_vol is not None else None,
        "vol_percentile": vol_pct_short,
        "med_vol_percentile": vol_pct_med,
        "autocorr_raw_lag1": round(ac1_raw, 4) if ac1_raw is not None else None,
        "autocorr_abs_lag1": round(ac1_abs, 4) if ac1_abs is not None else None,
        "autocorr_abs_lag5": round(ac5_abs, 4) if ac5_abs is not None else None,
        "autocorr_abs_lag10": round(ac10_abs, 4) if ac10_abs is not None else None,
        "autocorr_sq_lag1": round(ac1_sq, 4) if ac1_sq is not None else None,
        "autocorr_sq_lag5": round(ac5_sq, 4) if ac5_sq is not None else None,
        "abs_minus_raw_lag1": clustering_ratio,
        "brief_bullets": brief_bullets,
        "brief_summary": " ".join(brief_bullets),
    }

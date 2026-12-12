"""03 — Mean-Reversion Half-Life (Gatev, Goetzmann & Rouwenhorst, 2006).

Selects same-subsector pairs by minimum normalized price distance, tests
cointegration via OLS regression + residual AR(1) / ADF-style stationarity check,
and reports half-lives only for pairs that pass cointegration.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


def _aligned_closes(
    bars_a: List[Dict[str, Any]],
    bars_b: List[Dict[str, Any]],
    lookback: int = 252,
) -> Tuple[List[str], List[float], List[float]]:
    map_b = {
        str(b["date"]): float(b["close"])
        for b in bars_b
        if b.get("date") and b.get("close") is not None and float(b["close"]) > 0
    }
    dates: List[str] = []
    ca: List[float] = []
    cb: List[float] = []
    for b in bars_a:
        d = str(b.get("date", ""))
        c = b.get("close")
        if d in map_b and c is not None and float(c) > 0:
            dates.append(d)
            ca.append(float(c))
            cb.append(map_b[d])
    if len(dates) > lookback:
        return dates[-lookback:], ca[-lookback:], cb[-lookback:]
    return dates, ca, cb


def _normalized_distance(ca: List[float], cb: List[float]) -> Optional[float]:
    if len(ca) < 30 or ca[0] <= 0 or cb[0] <= 0:
        return None
    na = [x / ca[0] for x in ca]
    nb = [x / cb[0] for x in cb]
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(na, nb)) / len(na))


def _engle_granger_test(y: List[float], x: List[float]) -> Optional[Dict[str, Any]]:
    """OLS cointegration regression y = alpha + beta*x + u and residual unit-root test."""
    n = len(y)
    if n < 40:
        return None
    mx = sum(x) / n
    my = sum(y) / n
    var_x = sum((xi - mx) ** 2 for xi in x)
    if var_x <= 1e-18:
        return None
    cov_xy = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y))
    beta = cov_xy / var_x
    alpha = my - beta * mx
    resid = [yi - (alpha + beta * xi) for xi, yi in zip(x, y)]

    # Residual AR(1) / Dickey-Fuller regression: delta_u_t = gamma * u_{t-1} + eps_t
    du = [resid[i] - resid[i - 1] for i in range(1, n)]
    u_lag = resid[:-1]
    denom = sum(u * u for u in u_lag)
    if denom <= 1e-18:
        return None
    gamma = sum(d * u for d, u in zip(du, u_lag)) / denom
    df_res = [d - gamma * u for d, u in zip(du, u_lag)]
    s2 = sum(e * e for e in df_res) / max(1, n - 2)
    se_gamma = math.sqrt(s2 / denom) if s2 > 0 else float("inf")
    t_stat = (gamma / se_gamma) if se_gamma > 0 else 0.0

    # Conservative Engle-Granger 5% critical value threshold (~ -3.37 for bivariate with constant)
    passed = bool(t_stat < -3.37 and -1.0 < gamma < 0.0)
    phi = 1.0 + gamma
    half_life = (math.log(2.0) / (-math.log(phi))) if (passed and 0.0 < phi < 0.9999) else None

    std_r = math.sqrt(sum(r * r for r in resid) / max(1, n - 1))
    z_score = (resid[-1] / std_r) if std_r > 1e-12 else 0.0

    return {
        "beta": beta,
        "alpha": alpha,
        "adf_t_stat": t_stat,
        "cointegrated": passed,
        "half_life_days": half_life,
        "z_score": z_score,
    }


def run_mean_reversion_halflife(
    symbol: str,
    universe_bars: Dict[str, List[Dict[str, Any]]],
    subsectors: Optional[Dict[str, str]] = None,
    fallback_benchmark_bars: Optional[List[Dict[str, Any]]] = None,
    benchmark_symbol: str = "WTI",
    lookback: int = 252,
) -> Dict[str, Any]:
    """Find closest same-subsector peer by normalized price distance and test cointegration."""
    tk = symbol.upper()
    target_bars = universe_bars.get(tk, [])
    sub_map = {k.upper(): str(v) for k, v in (subsectors or {}).items()}
    my_sub = sub_map.get(tk, "energy")

    peers = [
        other_tk
        for other_tk, other_bars in universe_bars.items()
        if other_tk != tk and other_bars and sub_map.get(other_tk, "energy") == my_sub
    ]

    best_peer: Optional[str] = None
    best_dist: Optional[float] = None
    best_dates: List[str] = []
    best_ya: List[float] = []
    best_xb: List[float] = []

    for peer_tk in sorted(peers):
        d_list, ca, cb = _aligned_closes(target_bars, universe_bars[peer_tk], lookback=lookback)
        dist = _normalized_distance(ca, cb)
        if dist is not None and (best_dist is None or dist < best_dist):
            best_dist = dist
            best_peer = peer_tk
            best_dates = d_list
            best_ya = [math.log(v) for v in ca]
            best_xb = [math.log(v) for v in cb]

    if best_peer is None:
        return {
            "quant": "mean_reversion_halflife",
            "paper": "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading",
            "symbol": tk,
            "subsector": my_sub,
            "status": "no_same_subsector_peer",
            "cointegrated": False,
            "half_life_days": None,
            "brief_summary": f"{tk} ({my_sub}): no same-subsector peer with sufficient overlapping bars.",
        }

    eg = _engle_granger_test(best_ya, best_xb)
    if eg is None or not eg["cointegrated"]:
        t_txt = f"{eg['adf_t_stat']:.2f}" if eg else "n/a"
        return {
            "quant": "mean_reversion_halflife",
            "paper": "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading",
            "symbol": tk,
            "subsector": my_sub,
            "pair_symbol": best_peer,
            "normalized_distance": round(best_dist, 4) if best_dist is not None else None,
            "overlap_obs": len(best_dates),
            "adf_t_stat": round(eg["adf_t_stat"], 3) if eg else None,
            "cointegrated": False,
            "half_life_days": None,
            "status": "not_cointegrated",
            "brief_summary": (
                f"{tk} / {best_peer} ({my_sub}): failed Engle-Granger cointegration "
                f"(t={t_txt}); half-life omitted."
            ),
        }

    hl = round(eg["half_life_days"], 2)
    return {
        "quant": "mean_reversion_halflife",
        "paper": "Gatev, Goetzmann & Rouwenhorst (2006), Pairs Trading",
        "symbol": tk,
        "subsector": my_sub,
        "pair_symbol": best_peer,
        "as_of": best_dates[-1],
        "normalized_distance": round(best_dist, 4) if best_dist is not None else None,
        "overlap_obs": len(best_dates),
        "adf_t_stat": round(eg["adf_t_stat"], 3),
        "cointegrated": True,
        "half_life_days": hl,
        "spread_z_score": round(eg["z_score"], 2),
        "status": "ok",
        "brief_summary": (
            f"{tk} / {best_peer} ({my_sub}): cointegrated (t={eg['adf_t_stat']:.2f}), "
            f"half-life {hl}d, z={eg['z_score']:+.2f}."
        ),
    }

"""04 — Factor Neutrality Check (Fama & French, 1993).

Regresses asset returns on real market, size (SMB), and value (HML) factor
series when supplied with source and date provenance; never regresses a series
on itself, and reports when external FF factor data is missing.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def _daily_ret_map(bars: List[Dict[str, Any]]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    prev_c: Optional[float] = None
    for b in bars:
        d = str(b.get("date", ""))
        c_raw = b.get("close")
        if not d or c_raw is None:
            continue
        c = float(c_raw)
        if prev_c is not None and prev_c > 0 and c > 0:
            out[d] = (c - prev_c) / prev_c
        prev_c = c
    return out


def _ols_three_factor(
    y: List[float],
    x_mkt: List[float],
    x_smb: List[float],
    x_hml: List[float],
) -> Optional[Dict[str, float]]:
    """Ordinary least squares for y = alpha + b_mkt*MKT + b_smb*SMB + b_hml*HML."""
    n = len(y)
    if n < 30:
        return None
    # Build design matrix X with intercept column
    X = [[1.0, x_mkt[i], x_smb[i], x_hml[i]] for i in range(n)]
    p = 4
    # Solve (X^T X) beta = X^T y via Gaussian elimination
    xtx = [[sum(X[k][i] * X[k][j] for k in range(n)) for j in range(p)] for i in range(p)]
    xty = [sum(X[k][i] * y[k] for k in range(n)) for i in range(p)]

    aug = [xtx[i][:] + [xty[i]] for i in range(p)]
    for col in range(p):
        piv = max(range(col, p), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) <= 1e-16:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        for j in range(col, p + 1):
            aug[col][j] /= div
        for r in range(p):
            if r != col and aug[r][col] != 0.0:
                factor = aug[r][col]
                for j in range(col, p + 1):
                    aug[r][j] -= factor * aug[col][j]

    beta = [aug[i][p] for i in range(p)]
    preds = [sum(beta[j] * X[i][j] for j in range(p)) for i in range(n)]
    res = [y[i] - preds[i] for i in range(n)]
    my = sum(y) / n
    sst = sum((yi - my) ** 2 for yi in y)
    sse = sum(e * e for e in res)
    r2 = max(0.0, min(1.0, 1.0 - (sse / sst))) if sst > 1e-18 else 0.0
    return {
        "alpha": beta[0],
        "beta_mkt": beta[1],
        "beta_smb": beta[2],
        "beta_hml": beta[3],
        "r2": r2,
        "idiosyncratic_share": 1.0 - r2,
    }


def run_factor_neutrality(
    bars: List[Dict[str, Any]],
    symbol: str,
    ff_factors: Optional[Dict[str, Any]] = None,
    fallback_mkt_bars: Optional[List[Dict[str, Any]]] = None,
    fallback_cmd_bars: Optional[List[Dict[str, Any]]] = None,
    mkt_label: str = "SPX",
    cmd_label: str = "WTI",
    lookback: int = 252,
) -> Dict[str, Any]:
    """Run Fama-French 3-factor regression when FF factor series are supplied."""
    tk = symbol.upper()
    ry = _daily_ret_map(bars)

    # Check if real Fama-French series (mkt, smb, hml) are supplied
    factor_rows = (ff_factors or {}).get("rows") or {}
    source_meta = (ff_factors or {}).get("source")
    as_of_meta = (ff_factors or {}).get("as_of")

    if not isinstance(factor_rows, dict) or not factor_rows:
        return {
            "quant": "factor_neutrality",
            "paper": "Fama & French (1993), Common Risk Factors in the Returns on Stocks and Bonds",
            "symbol": tk,
            "status": "missing_ff_factor_data",
            "reason": "Fama-French MKT/SMB/HML factor series not present in repository; no self-regression performed.",
            "factor_source": source_meta,
            "factor_as_of": as_of_meta,
            "brief_summary": f"{tk}: FF3 factor neutrality skipped (missing MKT/SMB/HML factor series).",
        }

    common_dates: List[str] = []
    y_vals: List[float] = []
    mkt_vals: List[float] = []
    smb_vals: List[float] = []
    hml_vals: List[float] = []

    for d in sorted(ry.keys()):
        f_entry = factor_rows.get(d)
        if not isinstance(f_entry, dict):
            continue
        if all(k in f_entry and f_entry[k] is not None for k in ("mkt", "smb", "hml")):
            common_dates.append(d)
            y_vals.append(ry[d])
            mkt_vals.append(float(f_entry["mkt"]))
            smb_vals.append(float(f_entry["smb"]))
            hml_vals.append(float(f_entry["hml"]))

    if len(common_dates) > lookback:
        common_dates = common_dates[-lookback:]
        y_vals = y_vals[-lookback:]
        mkt_vals = mkt_vals[-lookback:]
        smb_vals = smb_vals[-lookback:]
        hml_vals = hml_vals[-lookback:]

    fit = _ols_three_factor(y_vals, mkt_vals, smb_vals, hml_vals)
    if fit is None:
        return {
            "quant": "factor_neutrality",
            "paper": "Fama & French (1993), Common Risk Factors in the Returns on Stocks and Bonds",
            "symbol": tk,
            "status": "insufficient_overlap",
            "overlap_obs": len(common_dates),
            "factor_source": source_meta,
            "factor_as_of": as_of_meta,
            "brief_summary": f"{tk}: insufficient overlapping dates ({len(common_dates)}) with FF3 factors.",
        }

    neutrality_flag = "high_idiosyncratic" if fit["idiosyncratic_share"] >= 0.65 else "factor_driven"
    return {
        "quant": "factor_neutrality",
        "paper": "Fama & French (1993), Common Risk Factors in the Returns on Stocks and Bonds",
        "symbol": tk,
        "status": "ok",
        "as_of": common_dates[-1],
        "obs": len(common_dates),
        "factor_source": source_meta or "provided_ff_factors",
        "factor_as_of": as_of_meta or common_dates[-1],
        "beta_mkt": round(fit["beta_mkt"], 3),
        "beta_smb": round(fit["beta_smb"], 3),
        "beta_hml": round(fit["beta_hml"], 3),
        "r_squared": round(fit["r2"], 3),
        "idiosyncratic_share": round(fit["idiosyncratic_share"], 3),
        "neutrality_status": neutrality_flag,
        "brief_summary": (
            f"{tk} ({common_dates[-1]}): {neutrality_flag} "
            f"(R²={fit['r2']:.2f}, MKT={fit['beta_mkt']:+.2f}, "
            f"SMB={fit['beta_smb']:+.2f}, HML={fit['beta_hml']:+.2f})."
        ),
    }

"""Runner tying the micro quant suite to Tabula data and brief outputs.

Supports execution both as a script (`python pipeline/quants/run_quants.py`) and
as a module (`python -m pipeline.quants.run_quants`), resolves `repo_root` to
`parents[2]`, processes all tickers in `data/stocks.json`, records tickers with
missing `data/bars/S_<TK>.csv` / `<TK>.csv` files without fabricating bars, and
writes a unified brief payload to `data/briefs/quants.json` (plus per-symbol
files under `data/briefs/quants/` and `exports/breve/quants.json`).
"""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def load_bars_csv(csv_path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            if not r.get("date"):
                continue

            def _num(key: str) -> Optional[float]:
                val = r.get(key)
                if val is None or str(val).strip() == "":
                    return None
                try:
                    return float(val)
                except ValueError:
                    return None

            rows.append({
                "date": str(r["date"]).strip(),
                "open": _num("open"),
                "high": _num("high"),
                "low": _num("low"),
                "close": _num("close"),
                "volume": _num("volume"),
            })
    return rows


def find_symbol_bar_path(bars_dir: Path, symbol: str) -> Optional[Path]:
    clean = symbol.upper().replace(":", "_")
    for candidate in (bars_dir / f"S_{clean}.csv", bars_dir / f"{clean}.csv"):
        if candidate.exists():
            return candidate
    return None


def load_symbol_bars(bars_dir: Path, symbol: str) -> List[Dict[str, Any]]:
    path = find_symbol_bar_path(bars_dir, symbol)
    return load_bars_csv(path) if path is not None else []


def _load_brief_context_map(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    """Load optional coverage metadata (group, subsector, days_to_catalyst)."""
    ctx_map: Dict[str, Dict[str, Any]] = {}
    cov_path = repo_root / "data" / "coverage" / "coverage.json"
    if cov_path.exists():
        try:
            raw = json.loads(cov_path.read_text(encoding="utf-8"))
            rows = raw if isinstance(raw, list) else raw.get("rows", []) if isinstance(raw, dict) else []
            for r in rows:
                tk = str(r.get("ticker", "")).strip().upper()
                if tk:
                    ctx_map[tk] = {
                        "group": r.get("group"),
                        "subsector": r.get("subsector") or r.get("group") or "energy",
                        "days_to_catalyst": r.get("days_to_catalyst"),
                    }
        except Exception:
            pass
    return ctx_map


def _load_ff_factors(repo_root: Path) -> Optional[Dict[str, Any]]:
    """Load optional Fama-French factor series if present in repo; never fabricate."""
    for rel in ("data/factors/ff3_daily.json", "data/briefs/factors/ff3.json"):
        p = repo_root / rel
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def build_daily_bar_brief_section(
    symbol: str,
    q01: Dict[str, Any],
    q05: Dict[str, Any],
    q06: Dict[str, Any],
) -> Dict[str, Any]:
    """Assemble a focused brief block for daily-bar modules (01, 05, 06)."""
    cards = [
        q01.get("brief_card") or {"title": f"{symbol} — Volatility Clustering", "summary": q01.get("brief_summary", "")},
        q05.get("brief_card") or {"title": f"{symbol} — Regime Momentum", "summary": q05.get("brief_summary", "")},
        q06.get("brief_card") or {"title": f"{symbol} — Overnight vs. Intraday Split", "summary": q06.get("brief_summary", "")},
    ]
    bullets = [
        s for s in [
            q01.get("brief_summary", ""),
            q05.get("brief_summary", ""),
            q06.get("brief_summary", ""),
        ] if s
    ]
    return {
        "heading": "Daily-Bar Quant Diagnostics (Volatility, Regime Momentum & Overnight Split)",
        "sources": [
            q01.get("paper", ""),
            q05.get("paper", ""),
            q06.get("paper", ""),
        ],
        "cards": cards,
        "bullets": bullets,
    }


def run_quants_for_desk(
    repo_root: Path,
    symbols: List[str],
    benchmark_symbol: str = "WTI",
    market_symbol: str = "SPX",
    brief_context_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Execute quant suite across all supplied symbols and write brief-ready JSONs."""
    bars_dir = repo_root / "data" / "bars"
    bench_bars = load_symbol_bars(bars_dir, benchmark_symbol)
    mkt_bars = load_symbol_bars(bars_dir, market_symbol)
    ctx_map = brief_context_map if brief_context_map is not None else _load_brief_context_map(repo_root)
    ff_data = _load_ff_factors(repo_root)

    mod_01 = importlib.import_module("pipeline.quants.01_volatility_clustering").run_volatility_clustering
    mod_02 = importlib.import_module("pipeline.quants.02_intraday_seasonality").run_intraday_seasonality
    pairs = importlib.import_module("pipeline.quants.03_mean_reversion_halflife")
    mod_04 = importlib.import_module("pipeline.quants.04_factor_neutrality").run_factor_neutrality
    mod_05 = importlib.import_module("pipeline.quants.05_regime_momentum").run_regime_momentum
    mod_06 = importlib.import_module("pipeline.quants.06_overnight_effect").run_overnight_effect
    mod_07 = importlib.import_module("pipeline.quants.07_signal_decay").run_signal_decay
    mod_08 = importlib.import_module("pipeline.quants.08_transaction_cost_sensitivity").run_transaction_cost_sensitivity
    mod_09 = importlib.import_module("pipeline.quants.09_cross_sectional_ic").run_cross_sectional_ic
    mod_10 = importlib.import_module("pipeline.quants.10_triple_barrier_labels").run_triple_barrier_labels

    universe_bars: Dict[str, List[Dict[str, Any]]] = {}
    universe_subsectors: Dict[str, str] = {}
    missing_bar_tickers: List[str] = []

    for sym in symbols:
        tk = str(sym).strip().upper()
        if not tk:
            continue
        b = load_symbol_bars(bars_dir, tk)
        if b:
            universe_bars[tk] = b
            universe_subsectors[tk] = str((ctx_map.get(tk) or {}).get("subsector") or "energy")
        else:
            missing_bar_tickers.append(tk)

    ic_result = mod_09(universe_bars, subsectors=universe_subsectors)

    briefs_dir = repo_root / "data" / "briefs"
    out_dir = briefs_dir / "quants"
    out_dir.mkdir(parents=True, exist_ok=True)
    breve_dir = repo_root / "exports" / "breve"
    breve_dir.mkdir(parents=True, exist_ok=True)

    # every pair first: the correction for luck needs to know how many were tested
    q03_all = pairs.confirm_pairs({
        tk: pairs.run_mean_reversion_halflife(
            tk,
            universe_bars,
            subsectors=universe_subsectors,
            fallback_benchmark_bars=bench_bars,
            benchmark_symbol=benchmark_symbol,
        )
        for tk in dict.fromkeys(str(s).strip().upper() for s in symbols) if tk
    })

    per_symbol: Dict[str, Any] = {}
    brief_rows: List[Dict[str, Any]] = []

    for sym in symbols:
        tk = str(sym).strip().upper()
        if not tk:
            continue
        b = universe_bars.get(tk, [])
        sym_ctx = ctx_map.get(tk, {"subsector": "energy"})
        q01 = mod_01(b, tk, brief_context=sym_ctx)
        q02 = mod_02(b, tk)
        q03 = q03_all[tk]
        q04 = mod_04(
            b,
            tk,
            ff_factors=ff_data,
            fallback_mkt_bars=mkt_bars,
            fallback_cmd_bars=bench_bars,
            mkt_label=market_symbol,
            cmd_label=benchmark_symbol,
        )
        q05 = mod_05(b, tk, brief_context=sym_ctx)
        q06 = mod_06(b, tk, brief_context=sym_ctx)
        q07 = mod_07(b, tk)
        q08 = mod_08(b, tk)
        q10 = mod_10(b, tk)

        daily_section = build_daily_bar_brief_section(tk, q01, q05, q06)

        bundle = {
            "symbol": tk,
            "has_bars": bool(b),
            "daily_bar_brief_section": daily_section,
            "modules": {
                "01_volatility_clustering": q01,
                "02_intraday_seasonality": q02,
                "03_mean_reversion_halflife": q03,
                "04_factor_neutrality": q04,
                "05_regime_momentum": q05,
                "06_overnight_effect": q06,
                "07_signal_decay": q07,
                "08_transaction_cost_sensitivity": q08,
                "09_cross_sectional_ic": ic_result,
                "10_triple_barrier_labels": q10,
            },
        }
        per_symbol[tk] = bundle
        with (out_dir / f"{tk.replace(':', '_')}.json").open("w", encoding="utf-8") as f:
            json.dump(bundle, f, indent=2, ensure_ascii=False)

        brief_rows.append({
            "symbol": tk,
            "has_bars": bool(b),
            "vol_regime": q01.get("regime"),
            "vol_pct": q01.get("vol_percentile"),
            "half_life_days": q03.get("half_life_days"),
            "pair_partner": q03.get("pair_symbol"),
            "cointegrated": q03.get("cointegrated"),
            "neutrality": q04.get("neutrality_status"),
            "momentum_regime": q05.get("regime"),
            "momentum_pct": q05.get("momentum_pct"),
            "overnight_pct": q06.get("cum_overnight_pct"),
            "intraday_pct": q06.get("cum_intraday_pct"),
            "overnight_comparable": q06.get("comparable_to_stock_close_to_open"),
            "peak_horizon_days": q07.get("peak_horizon_days"),
            "upper_barrier_pct": q10.get("upper_hit_pct"),
            "daily_bar_brief_section": daily_section,
            "bullets": [
                q01.get("brief_summary", ""),
                q03.get("brief_summary", ""),
                q04.get("brief_summary", ""),
                q05.get("brief_summary", ""),
                q06.get("brief_summary", ""),
                q07.get("brief_summary", ""),
                q08.get("brief_summary", ""),
                q10.get("brief_summary", ""),
            ],
        })

    payload = {
        "benchmark_symbol": benchmark_symbol,
        "market_symbol": market_symbol,
        "symbols_requested": len(symbols),
        "symbols_with_bars": len(universe_bars),
        "missing_bar_tickers": missing_bar_tickers,
        "cross_sectional_ic": ic_result,
        "tickers": brief_rows,
    }
    unified_out = briefs_dir / "quants.json"
    with unified_out.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with (breve_dir / "quants.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return {
        "repo_root": str(repo_root),
        "symbols_processed": len(brief_rows),
        "symbols_with_bars": len(universe_bars),
        "missing_bar_tickers": missing_bar_tickers,
        "unified_output": str(unified_out),
        "per_symbol_dir": str(out_dir),
        "breve_export": str(breve_dir / "quants.json"),
    }


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    stocks_file = repo_root / "data" / "stocks.json"
    symbols: List[str] = []
    if stocks_file.exists():
        data = json.loads(stocks_file.read_text(encoding="utf-8"))
        for item in data.get("stocks", []):
            tk = str(item.get("ticker", "")).strip().upper()
            if tk and tk not in symbols:
                symbols.append(tk)
    if not symbols:
        symbols = ["WTI", "BRENT", "GOLD", "SPX"]
    summary = run_quants_for_desk(repo_root, symbols)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

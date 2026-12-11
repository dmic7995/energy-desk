"""Runner tying the 10 micro quant modules to Tabula data and brief outputs,
with dedicated daily-bar brief section payload (`daily_bar_brief_section`)
for Volatility Clustering, Regime-Dependent Momentum, and Overnight Effect.
"""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT_MODULES = [
    ("01_volatility_clustering", "run_volatility_clustering"),
    ("02_intraday_seasonality", "run_intraday_seasonality"),
    ("03_mean_reversion_halflife", "run_mean_reversion_halflife"),
    ("04_factor_neutrality", "run_factor_neutrality"),
    ("05_regime_momentum", "run_regime_momentum"),
    ("06_overnight_effect", "run_overnight_effect"),
    ("07_signal_decay", "run_signal_decay"),
    ("08_transaction_cost_sensitivity", "run_transaction_cost_sensitivity"),
    ("09_cross_sectional_ic", "run_cross_sectional_ic"),
    ("10_triple_barrier_labels", "run_triple_barrier_labels"),
]


def load_bars_csv(csv_path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            if not r.get("date"):
                continue

            def _num(key: str):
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


def _candidate_csv_paths(bars_dir: Path, symbol: str) -> List[Path]:
    clean = symbol.upper().replace(":", "_")
    return [
        bars_dir / f"{clean}.csv",
        bars_dir / f"S_{clean}.csv",
    ]


def load_symbol_bars(bars_dir: Path, symbol: str) -> List[Dict[str, Any]]:
    for p in _candidate_csv_paths(bars_dir, symbol):
        if p.exists():
            return load_bars_csv(p)
    return []


def _load_brief_context_map(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    """Load optional coverage metadata (group, days_to_catalyst) without mutating source files."""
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
                        "days_to_catalyst": r.get("days_to_catalyst"),
                    }
        except Exception:
            pass
    return ctx_map


def build_daily_bar_brief_section(
    symbol: str,
    q01: Dict[str, Any],
    q05: Dict[str, Any],
    q06: Dict[str, Any],
) -> Dict[str, Any]:
    """Assemble a focused brief block for Step 1 daily-bar modules (01, 05, 06)."""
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
    """Execute all 10 quant modules using Tabula bars and write brief-ready JSONs."""
    bars_dir = repo_root / "data" / "bars"
    bench_bars = load_symbol_bars(bars_dir, benchmark_symbol)
    mkt_bars = load_symbol_bars(bars_dir, market_symbol)
    ctx_map = brief_context_map if brief_context_map is not None else _load_brief_context_map(repo_root)

    mod_01 = importlib.import_module("pipeline.quants.01_volatility_clustering").run_volatility_clustering
    mod_02 = importlib.import_module("pipeline.quants.02_intraday_seasonality").run_intraday_seasonality
    mod_03 = importlib.import_module("pipeline.quants.03_mean_reversion_halflife").run_mean_reversion_halflife
    mod_04 = importlib.import_module("pipeline.quants.04_factor_neutrality").run_factor_neutrality
    mod_05 = importlib.import_module("pipeline.quants.05_regime_momentum").run_regime_momentum
    mod_06 = importlib.import_module("pipeline.quants.06_overnight_effect").run_overnight_effect
    mod_07 = importlib.import_module("pipeline.quants.07_signal_decay").run_signal_decay
    mod_08 = importlib.import_module("pipeline.quants.08_transaction_cost_sensitivity").run_transaction_cost_sensitivity
    mod_09 = importlib.import_module("pipeline.quants.09_cross_sectional_ic").run_cross_sectional_ic
    mod_10 = importlib.import_module("pipeline.quants.10_triple_barrier_labels").run_triple_barrier_labels

    universe_bars: Dict[str, List[Dict[str, Any]]] = {}
    for sym in symbols:
        b = load_symbol_bars(bars_dir, sym)
        if b:
            universe_bars[sym] = b

    ic_result = mod_09(universe_bars)

    out_dir = repo_root / "data" / "briefs" / "quants"
    out_dir.mkdir(parents=True, exist_ok=True)
    breve_dir = repo_root / "exports" / "breve"
    breve_dir.mkdir(parents=True, exist_ok=True)

    per_symbol: Dict[str, Any] = {}
    brief_rows: List[Dict[str, Any]] = []

    for sym in symbols:
        b = universe_bars.get(sym, [])
        sym_ctx = ctx_map.get(sym.upper(), {})
        q01 = mod_01(b, sym, brief_context=sym_ctx)
        q02 = mod_02(b, sym)
        q03 = mod_03(b, bench_bars, sym, benchmark_symbol=benchmark_symbol)
        q04 = mod_04(b, mkt_bars, bench_bars, sym, mkt_label=market_symbol, cmd_label=benchmark_symbol)
        q05 = mod_05(b, sym, brief_context=sym_ctx)
        q06 = mod_06(b, sym, brief_context=sym_ctx)
        q07 = mod_07(b, sym)
        q08 = mod_08(b, sym)
        q10 = mod_10(b, sym)

        daily_section = build_daily_bar_brief_section(sym, q01, q05, q06)

        bundle = {
            "symbol": sym,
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
        per_symbol[sym] = bundle
        with (out_dir / f"{sym.replace(':', '_')}.json").open("w", encoding="utf-8") as f:
            json.dump(bundle, f, indent=2, ensure_ascii=False)

        brief_rows.append({
            "symbol": sym,
            "vol_regime": q01.get("regime"),
            "vol_pct": q01.get("vol_percentile"),
            "half_life_days": q03.get("half_life_days"),
            "neutrality": q04.get("neutrality_status"),
            "momentum_regime": q05.get("regime"),
            "momentum_pct": q05.get("momentum_pct"),
            "overnight_pct": q06.get("cum_overnight_pct"),
            "intraday_pct": q06.get("cum_intraday_pct"),
            "dominant_session": q06.get("dominant_session"),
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
        "cross_sectional_ic": ic_result,
        "tickers": brief_rows,
    }
    with (breve_dir / "quants.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return {"symbols_processed": len(symbols), "output_dir": str(out_dir), "breve_export": str(breve_dir / "quants.json")}


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    stocks_file = repo_root / "data" / "stocks.json"
    symbols: List[str] = ["WTI", "BRENT", "GOLD", "SPX"]
    if stocks_file.exists():
        data = json.loads(stocks_file.read_text(encoding="utf-8"))
        for item in data.get("stocks", []):
            tk = item.get("ticker")
            if tk and tk not in symbols:
                symbols.append(tk)
    summary = run_quants_for_desk(repo_root, symbols[:30])
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

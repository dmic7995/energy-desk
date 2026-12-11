"""Runner tying the 10 micro quant modules to Tabula data and brief outputs."""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
from typing import Any, Dict, List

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


def build_section_01_brief_payload(
    symbol: str,
    q01: Dict[str, Any],
    q05: Dict[str, Any],
    q06: Dict[str, Any],
) -> Dict[str, Any]:
    """Build tailored brief section-01 daily-bar quant output for a ticker/series."""
    bullets: List[str] = []
    for mod_out in (q01, q05, q06):
        b_list = mod_out.get("brief_bullets")
        if isinstance(b_list, list) and b_list:
            bullets.extend(str(x) for x in b_list if x)
        elif mod_out.get("brief_summary"):
            bullets.append(str(mod_out["brief_summary"]))

    as_of = q01.get("as_of") or q05.get("as_of") or q06.get("as_of")
    return {
        "symbol": symbol,
        "section": "01_daily_bar_quants",
        "as_of": as_of,
        "vol_regime": q01.get("regime"),
        "vol_percentile": q01.get("vol_percentile"),
        "annualized_vol_pct": q01.get("annualized_vol_pct"),
        "momentum_regime": q05.get("regime"),
        "momentum_63d_pct": q05.get("momentum_pct"),
        "momentum_20d_pct": q05.get("momentum_20d_pct"),
        "momentum_126d_pct": q05.get("momentum_126d_pct"),
        "overnight_pct": q06.get("cum_overnight_pct"),
        "intraday_pct": q06.get("cum_intraday_pct"),
        "dominant_session": q06.get("dominant_session"),
        "bullets": bullets,
    }


def run_quants_for_desk(
    repo_root: Path,
    symbols: List[str],
    benchmark_symbol: str = "WTI",
    market_symbol: str = "SPX",
) -> Dict[str, Any]:
    """Execute all 10 quant modules using Tabula bars and write brief-ready JSONs."""
    bars_dir = repo_root / "data" / "bars"
    bench_bars = load_symbol_bars(bars_dir, benchmark_symbol)
    mkt_bars = load_symbol_bars(bars_dir, market_symbol)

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
    section01_dir = repo_root / "data" / "briefs" / "section_01"
    section01_dir.mkdir(parents=True, exist_ok=True)
    breve_dir = repo_root / "exports" / "breve"
    breve_dir.mkdir(parents=True, exist_ok=True)

    per_symbol: Dict[str, Any] = {}
    section_01_map: Dict[str, Any] = {}
    brief_rows: List[Dict[str, Any]] = []

    for sym in symbols:
        b = universe_bars.get(sym, [])
        q01 = mod_01(b, sym)
        q02 = mod_02(b, sym)
        q03 = mod_03(b, bench_bars, sym, benchmark_symbol=benchmark_symbol)
        q04 = mod_04(b, mkt_bars, bench_bars, sym, mkt_label=market_symbol, cmd_label=benchmark_symbol)
        q05 = mod_05(b, sym)
        q06 = mod_06(b, sym)
        q07 = mod_07(b, sym)
        q08 = mod_08(b, sym)
        q10 = mod_10(b, sym)

        sec01 = build_section_01_brief_payload(sym, q01, q05, q06)
        section_01_map[sym] = sec01
        with (section01_dir / f"{sym.replace(':', '_')}.json").open("w", encoding="utf-8") as f:
            json.dump(sec01, f, indent=2, ensure_ascii=False)

        bundle = {
            "symbol": sym,
            "section_01_daily_bar_quants": sec01,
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
            "section_01": sec01,
            "vol_regime": q01.get("regime"),
            "half_life_days": q03.get("half_life_days"),
            "neutrality": q04.get("neutrality_status"),
            "momentum_regime": q05.get("regime"),
            "overnight_pct": q06.get("cum_overnight_pct"),
            "intraday_pct": q06.get("cum_intraday_pct"),
            "peak_horizon_days": q07.get("peak_horizon_days"),
            "upper_barrier_pct": q10.get("upper_hit_pct"),
            "bullets": sec01["bullets"] + [
                q03.get("brief_summary", ""),
                q04.get("brief_summary", ""),
                q07.get("brief_summary", ""),
                q08.get("brief_summary", ""),
                q10.get("brief_summary", ""),
            ],
        })

    section01_bundle = {
        "section": "01_daily_bar_quants",
        "modules": ["01_volatility_clustering", "05_regime_momentum", "06_overnight_effect"],
        "by_symbol": section_01_map,
    }
    with (breve_dir / "section_01_quants.json").open("w", encoding="utf-8") as f:
        json.dump(section01_bundle, f, indent=2, ensure_ascii=False)

    payload = {
        "benchmark_symbol": benchmark_symbol,
        "market_symbol": market_symbol,
        "cross_sectional_ic": ic_result,
        "section_01_daily_bar_quants": section01_bundle,
        "tickers": brief_rows,
    }
    with (breve_dir / "quants.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return {
        "symbols_processed": len(symbols),
        "output_dir": str(out_dir),
        "section_01_dir": str(section01_dir),
        "breve_export": str(breve_dir / "quants.json"),
        "breve_section_01_export": str(breve_dir / "section_01_quants.json"),
    }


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

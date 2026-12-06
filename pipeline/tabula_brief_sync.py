#!/usr/bin/env python3
"""Sync all generated brief stocks (and core Tabula ratio benchmarks) natively into
Tabula Mercatuum using yfinance batched downloads (split-adjusted, non-dividend-adjusted,
matching mercatus.py's exact CSV and JSON schemas):
  - data/bars/S_<SAFE_TK>.csv          (full max-history daily OHLCV for D/W/M/3M/Y & 1Y/5Y/10Y/25Y/All)
  - data/intraday/S_<SAFE_TK>_60m.csv  (rolling ~2Y hourly bars for 1H timeframe)
  - data/intraday/S_<SAFE_TK>_30m.csv  (rolling ~60d 30-minute bars for 30m timeframe)
  - data/manifest.json                 (series metadata, segments, intraday counts)
  - data/summary.json                  (1D, WTD, MTD, QTD, 52W hi/lo, Force Index)
  - data/setups.json                   (swing ideas across all Tabula series)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "pipeline") not in sys.path:
    sys.path.insert(0, str(ROOT / "pipeline"))

import mercatus  # noqa: E402

CORE_BENCHMARKS = [
    ("WTI", "CL=F"),
    ("BRENT", "BZ=F"),
    ("GOLD", "GC=F"),
    ("SILVER", "SI=F"),
    ("PALLADIUM", "PA=F"),
    ("SPX", "^GSPC"),
    ("DJI", "^DJI"),
    ("RUT", "^RUT"),
    ("DXY", "DX-Y.NYB"),
    ("EURUSD", "EURUSD=X"),
    ("USDJPY", "JPY=X"),
    ("GBPUSD", "GBPUSD=X"),
    ("USDCAD", "CAD=X"),
]


def _yahoo_sym(tk: str, brief_data_dir: Path) -> str:
    safe = tk.replace(":", "_").upper()
    dp = brief_data_dir / f"{safe}.json"
    if dp.exists():
        try:
            d = json.loads(dp.read_text(encoding="utf-8"))
            ys = d.get("yahoo_symbol")
            if ys:
                return str(ys)
        except Exception:
            pass
    if ":" in tk:
        base, exch = tk.split(":", 1)
        suf = {"CA": ".TO", "CV": ".V", "L": ".L"}.get(exch.upper(), "")
        return base + suf
    return tk


def _brief_company_meta(tk: str, brief_data_dir: Path) -> Tuple[str, str]:
    safe = tk.replace(":", "_").upper()
    dp = brief_data_dir / f"{safe}.json"
    name = tk
    cur = "CAD" if tk.endswith(":CA") else "USD"
    if dp.exists():
        try:
            d = json.loads(dp.read_text(encoding="utf-8"))
            prof = ((d.get("fincept") or {}).get("profile") or {})
            nm = prof.get("companyName") or prof.get("shortName")
            if nm:
                name = str(nm).strip()
            c = prof.get("currency") or ((d.get("fincept") or {}).get("info") or {}).get("currency")
            if c:
                cur = str(c).strip().upper()
        except Exception:
            pass
    return name, cur


def _valid_num(x) -> Optional[float]:
    try:
        v = float(x)
        return v if (not math.isnan(v) and not math.isinf(v)) else None
    except Exception:
        return None


def _df_to_daily_rows(df) -> Dict[str, dict]:
    rows: Dict[str, dict] = {}
    if df is None or df.empty:
        return rows
    for idx, r in df.iterrows():
        o = _valid_num(r.get("Open"))
        h = _valid_num(r.get("High"))
        l = _valid_num(r.get("Low"))
        c = _valid_num(r.get("Close"))
        v = _valid_num(r.get("Volume")) or 0.0
        if None in (o, h, l, c) or c <= 0:
            continue
        d = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
        h = max(h, o, c)
        l = min(l, o, c)
        flat = (o == h == l == c)
        rows[d] = {
            "date": d,
            "open": o,
            "high": h,
            "low": l,
            "close": c,
            "volume": int(max(0, round(v))),
            "final": 1,
            "q": 1 if flat else 0,
            "src": "Y",
        }
    return rows


def _df_to_intraday_rows(df) -> List[Tuple[int, float, float, float, float, int]]:
    out: List[Tuple[int, float, float, float, float, int]] = []
    if df is None or df.empty:
        return out
    for idx, r in df.iterrows():
        o = _valid_num(r.get("Open"))
        h = _valid_num(r.get("High"))
        l = _valid_num(r.get("Low"))
        c = _valid_num(r.get("Close"))
        v = _valid_num(r.get("Volume")) or 0.0
        if None in (o, h, l, c) or c <= 0:
            continue
        try:
            t = int(idx.timestamp())
        except Exception:
            continue
        out.append((t, o, max(h, o, c), min(l, o, c), c, int(max(0, round(v)))))
    return out


def _extract_sym_df(batch_df, sym: str, single: bool):
    if batch_df is None or batch_df.empty:
        return None
    if single:
        return batch_df
    try:
        if sym in batch_df.columns.get_level_values(0):
            return batch_df[sym].dropna(how="all")
    except Exception:
        pass
    return None


def batch_download_yf(syms: List[str], period: str, interval: str) -> Dict[str, object]:
    """Download multiple symbols via yf.download in chunks of 20 to avoid throttling."""
    out: Dict[str, object] = {}
    uniq = list(dict.fromkeys(syms))
    chunk_size = 20
    for i in range(0, len(uniq), chunk_size):
        chunk = uniq[i:i + chunk_size]
        single = len(chunk) == 1
        try:
            df = yf.download(
                chunk[0] if single else chunk,
                period=period,
                interval=interval,
                auto_adjust=False,
                group_by="ticker",
                threads=True,
                progress=False,
            )
            for s in chunk:
                sub = _extract_sym_df(df, s, single)
                if sub is not None and not sub.empty:
                    out[s] = sub
        except Exception as e:
            print(f"[tabula_brief_sync] chunk {interval} warning: {e}", file=sys.stderr, flush=True)
        # Per-ticker fallback for any symbol missed in batch
        for s in chunk:
            if s not in out:
                fallback_periods = [period] + (["1y"] if interval == "60m" and period != "1y" else [])
                for fp in fallback_periods:
                    try:
                        sub = yf.Ticker(s).history(period=fp, interval=interval, auto_adjust=False)
                        if sub is not None and not sub.empty:
                            out[s] = sub
                            break
                    except Exception:
                        pass
    return out


def write_intraday_file(out_dir: Path, key: str, iv: str, rows: List[Tuple[int, float, float, float, float, int]], dec: int) -> int:
    if not rows:
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    f = lambda x: f"{x:.{dec + 2}f}".rstrip("0").rstrip(".")
    p = out_dir / f"{key}_{iv}.csv"
    with p.open("w", encoding="utf-8") as fh:
        fh.write("t,open,high,low,close,volume\n")
        fh.writelines(f"{t},{f(o)},{f(h)},{f(l)},{f(c)},{v}\n" for t, o, h, l, c, v in rows)
    return len(rows)


def discover_brief_tickers(root: Path) -> List[str]:
    tks: List[str] = []
    seen = set()
    for p in sorted((root / "data" / "briefs" / "html").glob("*.html")):
        tk = p.stem.replace("_", ":").upper()
        if tk and tk not in seen:
            seen.add(tk)
            tks.append(tk)
    return tks


def load_stocks_groups(root: Path) -> Dict[str, Dict[str, str]]:
    sp = root / "data" / "stocks.json"
    out: Dict[str, Dict[str, str]] = {}
    if sp.exists():
        try:
            d = json.loads(sp.read_text(encoding="utf-8"))
            for row in d.get("stocks", d if isinstance(d, list) else []):
                tk = str(row.get("ticker") or "").strip().upper()
                if tk:
                    out[tk] = {"group": str(row.get("group") or "Coverage"), "name": str(row.get("name") or "")}
        except Exception:
            pass
    return out


def sync_tabula(
    root: Path,
    tickers: Optional[List[str]] = None,
    refresh_benchmarks: bool = True,
    with_intraday: bool = True,
) -> dict:
    bars_dir = root / "data" / "bars"
    intra_dir = root / "data" / "intraday"
    brief_data_dir = root / "data" / "briefs" / "data"
    bars_dir.mkdir(parents=True, exist_ok=True)
    intra_dir.mkdir(parents=True, exist_ok=True)

    man_path = root / "data" / "manifest.json"
    sum_path = root / "data" / "summary.json"

    manifest = json.loads(man_path.read_text(encoding="utf-8")) if man_path.exists() else {"series": []}
    summary = json.loads(sum_path.read_text(encoding="utf-8")) if sum_path.exists() else {"series": {}, "errors": {}}

    man_list: List[dict] = list(manifest.get("series") or [])
    man_by_key: Dict[str, dict] = {m["key"]: m for m in man_list if m.get("key")}
    sum_series: Dict[str, dict] = dict(summary.get("series") or {})
    sum_errors: Dict[str, str] = dict(summary.get("errors") or {})

    stock_groups = load_stocks_groups(root)
    target_tks = [t.strip().upper() for t in tickers] if tickers else discover_brief_tickers(root)

    jobs: List[Tuple[str, str, str, Optional[str], str, str, str, int]] = []
    if refresh_benchmarks:
        for key, sym in CORE_BENCHMARKS:
            m = man_by_key.get(key)
            if m:
                jobs.append(("bench", key, sym, None, m["name"], m["group"], m["unit"], int(m.get("decimals", 2))))

    for tk in target_tks:
        safe = "".join(ch if ch.isalnum() else "_" for ch in tk)
        key = f"S_{safe}"
        sym = _yahoo_sym(tk, brief_data_dir)
        existing = man_by_key.get(key)
        sg = stock_groups.get(tk) or {}
        group = (existing or {}).get("group") or sg.get("group") or "Coverage"
        bname, bcur = _brief_company_meta(tk, brief_data_dir)
        name = sg.get("name") or bname or (existing or {}).get("name") or tk
        unit = (existing or {}).get("unit") or f"{bcur} per share"
        dec = int((existing or {}).get("decimals", 2))
        jobs.append(("stock", key, sym, tk, name, group, unit, dec))

    all_syms = [j[2] for j in jobs]
    print(f"[tabula_brief_sync] Downloading daily (max) for {len(all_syms)} series...", flush=True)
    daily_dfs = batch_download_yf(all_syms, period="max", interval="1d")

    intra_60m_dfs: Dict[str, object] = {}
    intra_30m_dfs: Dict[str, object] = {}
    if with_intraday:
        print(f"[tabula_brief_sync] Downloading 60m (720d) for {len(all_syms)} series...", flush=True)
        intra_60m_dfs = batch_download_yf(all_syms, period="720d", interval="60m")
        print(f"[tabula_brief_sync] Downloading 30m (60d) for {len(all_syms)} series...", flush=True)
        intra_30m_dfs = batch_download_yf(all_syms, period="60d", interval="30m")

    def insert_idx() -> int:
        last_cov = -1
        for i, m in enumerate(man_list):
            if m.get("list") in (None, "stocks") and m.get("group") in ("Coverage", "Queue"):
                last_cov = i
        return last_cov + 1 if last_cov >= 0 else len(man_list)

    added_stocks = 0
    updated_stocks = 0
    bench_updated = 0
    ok_stocks = 0
    intra_ok = 0
    err_stocks: Dict[str, str] = {}

    for kind, key, sym, tk, name, group, unit, dec in jobs:
        csv_path = bars_dir / f"{key}.csv"
        prev = mercatus.read_csv(str(csv_path)) if csv_path.exists() else {}
        new_rows = _df_to_daily_rows(daily_dfs.get(sym))
        err = None if new_rows else f"No Yahoo daily rows returned for {sym}"
        rows = mercatus.merge(prev, new_rows)
        if rows:
            mercatus.write_csv(str(csv_path), rows, dec)

        intra_counts: Dict[str, int] = dict((man_by_key.get(key) or {}).get("intraday") or {})
        if with_intraday:
            r60 = _df_to_intraday_rows(intra_60m_dfs.get(sym))
            r30 = _df_to_intraday_rows(intra_30m_dfs.get(sym))
            if r60:
                intra_counts["60m"] = write_intraday_file(intra_dir, key, "60m", r60, dec)
            if r30:
                intra_counts["30m"] = write_intraday_file(intra_dir, key, "30m", r30, dec)

        ds = sorted(rows)
        m_entry = {
            "key": key,
            "symbol": sym,
            "name": name,
            "group": group,
            "unit": unit,
            "decimals": dec,
        }
        if kind == "stock":
            m_entry["ticker"] = tk
            m_entry["stock"] = True
            m_entry["list"] = (man_by_key.get(key) or {}).get("list") or "stocks"
        m_entry.update({
            "rows": len(ds),
            "first": ds[0] if ds else None,
            "last": ds[-1] if ds else None,
            "fetched_rows": len(new_rows),
            "error": err,
            "segments": mercatus.segments(rows, sym) if rows else [],
        })
        if intra_counts:
            m_entry["intraday"] = intra_counts

        if key in man_by_key:
            idx = next(i for i, m in enumerate(man_list) if m.get("key") == key)
            man_list[idx] = m_entry
            if kind == "stock":
                updated_stocks += 1
            else:
                bench_updated += 1
        else:
            man_list.insert(insert_idx(), m_entry)
            added_stocks += 1
        man_by_key[key] = m_entry

        s = mercatus.summarize(rows, dec) if rows else None
        fi = mercatus.force_index(rows) if rows else None
        if s:
            s_entry = {"name": name, "unit": unit}
            if kind == "stock":
                s_entry["ticker"] = tk
                s_entry["group"] = group
            s_entry.update(s)
            if fi is not None:
                s_entry["fi"] = fi
            sum_series[key] = s_entry

        if kind == "stock":
            if len(ds) > 0:
                ok_stocks += 1
            if intra_counts.get("60m", 0) > 0 or intra_counts.get("30m", 0) > 0:
                intra_ok += 1
            if err:
                err_stocks[key] = err
                sum_errors[key] = err
            else:
                sum_errors.pop(key, None)

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest["updated_at"] = stamp
    manifest["series"] = man_list
    summary["updated_at"] = stamp
    summary["series"] = sum_series
    summary["errors"] = sum_errors

    man_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    sum_path.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    setups_n = 0
    try:
        setups_n = mercatus.write_setups(str(root), man_list)
    except Exception as e:
        print(f"[tabula_brief_sync] warning: write_setups failed: {e}", file=sys.stderr)

    return {
        "updated_at": stamp,
        "brief_stocks_targeted": len(target_tks),
        "brief_stocks_ok": ok_stocks,
        "brief_stocks_added_to_manifest": added_stocks,
        "brief_stocks_updated_in_manifest": updated_stocks,
        "brief_stocks_with_intraday": intra_ok,
        "benchmarks_refreshed": bench_updated,
        "total_manifest_series": len(man_list),
        "swing_setups": setups_n,
        "errors": err_stocks,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync brief stocks and core benchmarks into Tabula Mercatuum")
    ap.add_argument("--tickers", nargs="*", help="Specific tickers to sync (default: all generated briefs)")
    ap.add_argument("--all", action="store_true", help="Sync all generated briefs")
    ap.add_argument("--no-benchmarks", action="store_true", help="Skip refreshing core benchmarks")
    ap.add_argument("--no-intraday", action="store_true", help="Skip 60m/30m intraday bars")
    args = ap.parse_args()

    stats = sync_tabula(
        ROOT,
        tickers=args.tickers if args.tickers else None,
        refresh_benchmarks=not args.no_benchmarks,
        with_intraday=not args.no_intraday,
    )
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

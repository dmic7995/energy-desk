#!/usr/bin/env python3
"""EIA inventory analytics derived from data/eia/inventories_5y.json (no fetch): data/eia/analytics.json.

    python pipeline/eia_analytics.py

  surprise   each stock series' latest weekly change against the average change for the same ISO week over the
             previous five years (the seasonal norm), and where this week's change ranks among every same-week
             change in the ten-year history. No consensus forecast is used: that data is not free.
  derived    weekly series computed from EIA's own numbers, each with the same 5-year seasonal band as the
             fetched series (eia_inventories_5y.series_stats):
               days of supply  crude = commercial crude stocks / refiner crude inputs (4-week average);
                               gasoline and distillate = stocks / product supplied (4-week average)
               net crude imports = imports - exports
               crude + gasoline + distillate stocks (ex-SPR)
             A derived series is skipped, with the reason, when an input series is missing.

Every input is an EIA weekly series (Weekly Petroleum Status Report / Weekly Natural Gas Storage Report),
latest vintage: EIA revises past weeks in place, so a derived value can change when an input is revised.
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eia_inventories_5y as inv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "eia" / "inventories_5y.json"
OUT = ROOT / "data" / "eia" / "analytics.json"


def hist(series: Dict[str, Any], key: str) -> Dict[str, float]:
    s = series.get(key) or {}
    return {o["period"]: float(o["value"]) for o in (s.get("history") or []) if o.get("value") is not None}


def surprise(s: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Latest week-over-week change vs the same ISO week's average change in the previous five years."""
    h = sorted(((o["period"], float(o["value"])) for o in (s.get("history") or []) if o.get("value") is not None))
    if len(h) < 60:
        return None
    ch = [(h[i][0], h[i][1] - h[i - 1][1]) for i in range(1, len(h))
          if (dt.date.fromisoformat(h[i][0]) - dt.date.fromisoformat(h[i - 1][0])).days <= 8]
    if not ch:
        return None
    last_d, last_c = ch[-1]
    wk = inv._week_key(last_d)
    y = int(last_d[:4])
    same = [(d, c) for d, c in ch[:-1] if inv._week_key(d) == wk]
    prior5 = [c for d, c in same if y - 5 <= int(d[:4]) < y]
    if len(prior5) < 3:
        return None
    norm = statistics.fmean(prior5)
    allsame = [c for _, c in same] + [last_c]
    rank = 100.0 * sum(1 for c in allsame if c <= last_c) / len(allsame)
    return {"period": last_d, "week": wk, "change": round(last_c, 1), "norm_5y": round(norm, 1), "vs_norm": round(last_c - norm, 1),
            "norm_years": len(prior5), "rank_pct_same_week": round(rank, 1), "same_week_n": len(allsame),
            "same_week_min": round(min(allsame), 1), "same_week_max": round(max(allsame), 1),
            "recent": [{"period": d, "change": round(c, 1),
                        "norm_5y": round(statistics.fmean([c2 for d2, c2 in ch if inv._week_key(d2) == inv._week_key(d)
                                                           and int(d[:4]) - 5 <= int(d2[:4]) < int(d[:4])]), 1)
                        if sum(1 for d2, _ in ch if inv._week_key(d2) == inv._week_key(d) and int(d[:4]) - 5 <= int(d2[:4]) < int(d[:4])) >= 3 else None}
                       for d, c in ch[-12:]]}


def rolling_mean(h: Dict[str, float], n: int = 4) -> Dict[str, float]:
    ks = sorted(h)
    return {ks[i]: statistics.fmean(h[k] for k in ks[i - n + 1:i + 1]) for i in range(n - 1, len(ks))}


def derived_series(series: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    out: Dict[str, Any] = {}
    skipped: List[Dict[str, str]] = []

    def build(id_, label, unit, inputs, fn, note):
        hs = [hist(series, k) for k in inputs]
        missing = [k for k, h in zip(inputs, hs) if not h]
        if missing:
            skipped.append({"id": id_, "reason": f"input series missing: {', '.join(missing)}"})
            return
        dates = sorted(set.intersection(*[set(h) for h in hs]))
        rows = []
        for d in dates:
            v = fn(*[h[d] for h in hs])
            if v is not None:
                rows.append({"period": d, "value": round(v, 3)})
        if len(rows) < 60:
            skipped.append({"id": id_, "reason": f"only {len(rows)} weeks where every input has a value"})
            return
        spec = {"id": id_, "label": label, "group": "Derived from EIA", "kind": "derived", "route": None}
        meta = {"source": "derived", "inputs": [(series.get(k) or {}).get("provenance", {}).get("series_id") or k for k in inputs],
                "formula": note}
        st = inv.series_stats(spec, rows, unit, meta)
        st["formula"] = note
        out[id_] = st

    def dos(stock_key, flow_key, id_, label, note):
        if not (hist(series, stock_key) and hist(series, flow_key)):
            skipped.append({"id": id_, "reason": f"input series missing: {stock_key if not hist(series, stock_key) else flow_key}"})
            return
        avg = rolling_mean(hist(series, flow_key), 4)
        shadow = {**series, f"_{flow_key}_4w": {"history": [{"period": d, "value": v} for d, v in avg.items()]}}
        build_inputs = [stock_key, f"_{flow_key}_4w"]
        hs = [hist(shadow, k) for k in build_inputs]
        dates = sorted(set(hs[0]) & set(hs[1]))
        rows = [{"period": d, "value": round(hs[0][d] / hs[1][d], 2)} for d in dates if hs[1][d] > 0]
        if len(rows) < 60:
            skipped.append({"id": id_, "reason": f"only {len(rows)} weeks with both inputs"})
            return
        spec = {"id": id_, "label": label, "group": "Derived from EIA", "kind": "derived", "route": None}
        st = inv.series_stats(spec, rows, "days", {"source": "derived", "inputs": [stock_key, flow_key], "formula": note})
        st["formula"] = note
        out[id_] = st

    dos("crude_commercial", "refinery_crude_inputs", "days_supply_crude", "Days of supply: commercial crude (refinery inputs)",
        "commercial crude stocks (thousand bbl) / refiner net input of crude, 4-week average (thousand bbl/d)")
    dos("gasoline_total", "gasoline_supplied", "days_supply_gasoline", "Days of supply: motor gasoline",
        "total motor gasoline stocks / finished motor gasoline product supplied, 4-week average")
    dos("distillate_total", "distillate_supplied", "days_supply_distillate", "Days of supply: distillate",
        "distillate stocks / distillate product supplied, 4-week average")
    build("net_crude_imports", "US Net Crude Oil Imports (imports − exports)", "thousand barrels per day",
          ["crude_imports", "crude_exports"], lambda i, e: i - e, "crude imports - crude exports (thousand bbl/d)")
    build("stocks_big_three", "Crude + Gasoline + Distillate Stocks (ex-SPR)", "thousand barrels",
          ["crude_commercial", "gasoline_total", "distillate_total"], lambda a, b, c: a + b + c,
          "commercial crude + total motor gasoline + distillate stocks (thousand bbl)")
    return out, skipped


def build() -> Dict[str, Any]:
    src = json.loads(SRC.read_text())
    series = src.get("series") or {}
    sur = {}
    for k, s in series.items():
        if s.get("kind", "stock") == "stock" and s.get("history"):
            r = surprise(s)
            if r:
                sur[k] = {"label": s.get("label"), "unit": s.get("unit"), "group": s.get("group", "Stocks"), **r}
    derived, skipped = derived_series(series)
    res = {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source": "U.S. Energy Information Administration weekly data (data/eia/inventories_5y.json); derived here",
           "inputs_generated_at": src.get("generated_at"), "surprise": sur, "derived": derived, "skipped": skipped,
           "notes": ["Seasonal norm = average change for the same ISO week over the previous five years; no consensus forecast is used.",
                     "Days of supply divide stocks by a 4-week average of the matching flow; EIA revises past weeks, so values can move."]}
    OUT.write_text(json.dumps(res, indent=1))
    return res


def check() -> int:
    """Gate: the analytics exist, every derived series names its formula, and days of supply are positive."""
    fails = []
    try:
        r = json.loads(OUT.read_text())
    except (OSError, ValueError):
        print("FAIL: data/eia/analytics.json missing or unreadable")
        return 1
    if not r.get("surprise"):
        fails.append("no seasonal-surprise rows")
    for k, v in (r.get("derived") or {}).items():
        if not v.get("formula"):
            fails.append(f"{k}: no formula")
        if k.startswith("days_supply") and not all(o["value"] > 0 for o in v.get("history") or []):
            fails.append(f"{k}: non-positive days of supply")
    for sk in r.get("skipped") or []:
        print(f"warn: skipped {sk['id']}: {sk['reason']}")
    for f in fails:
        print("FAIL:", f)
    print(f"eia analytics gate: {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


def main() -> int:
    if "--check" in sys.argv[1:]:
        return check()
    r = build()
    for k, v in r["surprise"].items():
        print(f"{k:26} {v['period']} change {v['change']:>10} norm {v['norm_5y']:>10} vs {v['vs_norm']:>9}  rank {v['rank_pct_same_week']}% of {v['same_week_n']}")
    for k, v in r["derived"].items():
        print(f"{k:26} {v['latest_period']} {v['latest_value']} {v['unit']}  5y pct {v['percentile_5y']}")
    for s in r["skipped"]:
        print(f"skipped {s['id']}: {s['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

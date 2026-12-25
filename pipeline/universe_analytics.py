#!/usr/bin/env python3
"""Sector analytics for the energy universe, computed with Polars from the same daily prices as
pipeline/universe_metrics.py (which calls build() after its fetch) and from data already in the repo:

  breadth       share of each sector above its 200-day average, new 52-week highs and lows, and how
                widely one-month returns are spread inside the sector (interquartile range)
  correlation   rolling 60-day correlation of each sector with oil, gas and the S&P 500; the current
                correlation grid; the weeks each sector moved more with oil than with the stock market
  reactions     sector moves on the day of each weekly EIA inventory report, against the inventory
                surprise (data/eia/inventories_5y.json)
  crack         the Gulf Coast 3-2-1 crack spread (EIA spot prices via FRED, data/fincept/fred_series.json)
                against the refining sector

Output: data/universe/analytics.json (CONTRACTS.md §J). A sector "index" here is the cumulative median
daily return of its members, so one large or broken name can't move it; a day needs 5 members with a
return to count. Stale and erratic names (metrics.json) are left out. Every window must be full, or the
value is null. Weekly series are sampled on the last trading day of each week.
"""
from __future__ import annotations

import bisect
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
EIA = ROOT / "data" / "eia" / "inventories_5y.json"
FRED = ROOT / "data" / "fincept" / "fred_series.json"
MIN_NAMES = 5                    # members with a return that day for the sector index to count
SAMPLE_FROM = dt.date(2019, 1, 1)  # after a year of history, so 200-day and 252-day windows are full
CORR_WIN = 60
SKIP_SECTORS = {"Coverage (other)"}  # a mix of tankers, uranium and other covered names: in "All" only
BENCH_SYM = {"oil": "USO", "gas": "UNG", "spx": "^GSPC"}
RELEASE_OFFSET = {"natural_gas_working": 6}   # days after the Friday week-end; petroleum reports: 5 (Wednesday)
INVENTORY_PRICE = {"natural_gas_working": "gas"}
BBL_GAL = 42

DEFINITIONS = {
    "pct_above_200d": "Share of the sector's members whose adjusted close is above its 200-day average",
    "new_highs": "Members closing at their highest close of the last 252 trading days",
    "new_lows": "Members closing at their lowest close of the last 252 trading days",
    "dispersion_1m": "Interquartile range of the members' 21-day returns, in percentage points",
    "sector_index": "Cumulative median daily return of the sector's members (needs 5 members that day), rebased to 100",
    "corr_60d": "Correlation of the sector index's daily returns with USO (oil), UNG (gas) or the S&P 500, last 60 trading days",
    "oil_led_share": "Share of weeks since 2019 in which the sector's 60-day correlation with oil was above its correlation with the S&P 500",
    "surprise": "The week's inventory change minus the average change for the same week of the year in the 5 prior years (at least 3); no analyst consensus is used",
    "surprise_sd": "Surprise divided by the standard deviation of all surprises in the sample (full-sample scaling, used only to compare series)",
    "reaction": "Return from the previous close to the close on the release day: petroleum reports on the Wednesday after the week ends, natural gas on the Thursday; the next trading day if markets were shut (holiday-delayed releases fall a day off)",
    "slope": "Ordinary least-squares change in the sector's release-day return (percentage points) per 1 standard deviation of surprise",
    "crack_321": "(2 × Gulf Coast gasoline + 1 × Gulf Coast ultra-low-sulfur diesel, both $/gal × 42) − 3 × WTI Cushing, divided by 3: dollars per barrel of crude",
    "crack_beta": "Weekly refining-sector return (percentage points) per $1/bbl weekly change in the 3-2-1 crack, ordinary least squares",
}


def clean(v: Any, nd: int = 4) -> Any:
    if v is None:
        return None
    if isinstance(v, float):
        return None if math.isnan(v) or math.isinf(v) else round(v, nd)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def col(df: pl.DataFrame, name: str, nd: int = 4) -> list:
    return [clean(x, nd) for x in df[name].to_list()] if name in df.columns else []


def ols(x: list[float], y: list[float]) -> dict:
    pts = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    n = len(pts)
    if n < 20:
        return {"n": n}
    mx = sum(a for a, _ in pts) / n
    my = sum(b for _, b in pts) / n
    sxx = sum((a - mx) ** 2 for a, _ in pts)
    syy = sum((b - my) ** 2 for _, b in pts)
    sxy = sum((a - mx) * (b - my) for a, b in pts)
    if sxx == 0 or syy == 0:
        return {"n": n}
    slope = sxy / sxx
    resid = syy - slope * sxy
    se = math.sqrt(max(resid, 0) / (n - 2) / sxx) if n > 2 else None
    return {"n": n, "slope": clean(slope), "corr": clean(sxy / math.sqrt(sxx * syy)),
            "t": clean(slope / se, 2) if se else None}


# ------------------------------------------------------------------------------------- shared panels
def member_panel(prices: pl.DataFrame, metrics: dict) -> pl.DataFrame:
    """Daily rows for priced members that are neither stale nor erratic, with their sector and signals."""
    ok = {m["ticker"]: m["sector"] for m in metrics["members"] if not m.get("stale") and not m.get("erratic")}
    ymap = {}
    for m in metrics.get("_universe_members", []):
        if m["ticker"] in ok:
            ymap[m["yahoo"]] = ok[m["ticker"]]
    sec = pl.DataFrame({"symbol": list(ymap), "sector": list(ymap.values())})
    per = lambda e: e.over("symbol")
    return (prices.join(sec, on="symbol", how="inner").sort(["symbol", "date"])
            .with_columns(r=per(pl.col("adj").pct_change()),
                          sma200=per(pl.col("adj").rolling_mean(200)),
                          hi=per(pl.col("close").rolling_max(252, min_samples=252)),
                          lo=per(pl.col("close").rolling_min(252, min_samples=252)),
                          r21=per(pl.col("adj") / pl.col("adj").shift(21) - 1)))


def with_all(panel: pl.DataFrame) -> pl.DataFrame:
    return pl.concat([panel.filter(~pl.col("sector").is_in(list(SKIP_SECTORS))),
                      panel.with_columns(pl.lit("All").alias("sector"))])


def sector_returns(panel: pl.DataFrame) -> pl.DataFrame:
    """date × sector median daily return (null when fewer than MIN_NAMES members have one)."""
    g = (with_all(panel).filter(pl.col("r").is_not_null())
         .group_by(["date", "sector"]).agg(pl.col("r").median().alias("r"), pl.len().alias("k")))
    return g.with_columns(pl.when(pl.col("k") >= MIN_NAMES).then(pl.col("r")).alias("r")).drop("k").sort("date")


def weekly_last(dates: pl.Series) -> set:
    d = pl.DataFrame({"date": dates.unique().sort()}).with_columns(
        wk=pl.col("date").dt.truncate("1w"))
    return set(d.group_by("wk").agg(pl.col("date").max())["date"].to_list())


def bench_returns(prices: pl.DataFrame) -> pl.DataFrame:
    out = None
    for k, s in BENCH_SYM.items():
        b = (prices.filter(pl.col("symbol") == s).sort("date")
             .select("date", (pl.col("adj").pct_change()).alias(k)))
        out = b if out is None else out.join(b, on="date", how="full", coalesce=True)
    return out.sort("date")


# ----------------------------------------------------------------------------------------------- breadth
def breadth(panel: pl.DataFrame, weeks: set) -> dict:
    p = with_all(panel)
    g = (p.group_by(["date", "sector"]).agg(
        n200=pl.col("sma200").is_not_null().sum(),
        above=(pl.col("adj") > pl.col("sma200")).sum(),
        n252=pl.col("hi").is_not_null().sum(),
        highs=((pl.col("close") >= pl.col("hi")) & pl.col("hi").is_not_null()).sum(),
        lows=((pl.col("close") <= pl.col("lo")) & pl.col("lo").is_not_null()).sum(),
        q75=pl.col("r21").quantile(0.75), q25=pl.col("r21").quantile(0.25),
        n21=pl.col("r21").is_not_null().sum())
        .with_columns(pct=pl.when(pl.col("n200") >= MIN_NAMES).then(pl.col("above") / pl.col("n200")),
                      disp=pl.when(pl.col("n21") >= MIN_NAMES).then((pl.col("q75") - pl.col("q25")) * 100))
        .filter(pl.col("date") >= SAMPLE_FROM).sort("date"))
    last_day = g["date"].max()
    keep = weeks | {last_day}
    w = g.filter(pl.col("date").is_in(list(keep)))
    dates = sorted(w["date"].unique().to_list())
    out = {"dates": [d.isoformat() for d in dates], "sectors": {}, "latest": {}}
    for sec, part in w.group_by("sector"):
        name = sec[0]
        part = pl.DataFrame({"date": dates}).join(part, on="date", how="left").sort("date")
        out["sectors"][name] = {"pct_above_200d": col(part, "pct", 3), "new_highs": col(part, "highs"),
                                "new_lows": col(part, "lows"), "dispersion_1m": col(part, "disp", 2)}
    for r in g.filter(pl.col("date") == last_day).iter_rows(named=True):
        out["latest"][r["sector"]] = {"date": clean(r["date"]), "members": r["n200"],
                                      "pct_above_200d": clean(r["pct"], 3), "new_highs": r["highs"],
                                      "new_lows": r["lows"], "dispersion_1m": clean(r["disp"], 2)}
    return out


# ------------------------------------------------------------------------------------------- correlation
def correlation(sr: pl.DataFrame, br: pl.DataFrame, weeks: set, order: list[str]) -> dict:
    wide = sr.pivot(on="sector", index="date", values="r").sort("date")
    secs = [s for s in order if s in wide.columns]
    df = wide.join(br, on="date", how="inner").sort("date")
    cols = []
    for s in secs:
        for k in BENCH_SYM:
            cols.append(pl.rolling_corr(pl.col(s), pl.col(k), window_size=CORR_WIN).alias(f"{s}|{k}"))
    roll = df.with_columns(cols).filter(pl.col("date") >= SAMPLE_FROM)
    last_day = roll["date"].max()
    w = roll.filter(pl.col("date").is_in(list(weeks | {last_day})))
    out = {"dates": [d.isoformat() for d in w["date"].to_list()], "sectors": {}, "regimes": {}}
    for s in secs:
        oil, gas, spx = (col(w, f"{s}|{k}", 3) for k in BENCH_SYM)
        out["sectors"][s] = {"oil": oil, "gas": gas, "spx": spx}
        lab = [None if a is None or b is None else ("oil" if a > b else "equity") for a, b in zip(oil, spx)]
        seg, start = [], None
        for i, x in enumerate(lab):
            if x != (lab[i - 1] if i else None):
                if start is not None and lab[start] is not None:
                    seg.append({"from": out["dates"][start], "to": out["dates"][i - 1], "led_by": lab[start]})
                start = i
        if start is not None and lab[start] is not None:
            seg.append({"from": out["dates"][start], "to": out["dates"][-1], "led_by": lab[start]})
        known = [x for x in lab if x]
        out["regimes"][s] = {"oil_led_share": clean(sum(x == "oil" for x in known) / len(known), 3) if known else None,
                             "current": lab[-1] if lab else None, "segments": seg}
    labels = secs + ["Oil (USO)", "Gas (UNG)", "S&P 500"]
    keys = secs + list(BENCH_SYM)
    for win, name in ((60, "matrix_60d"), (252, "matrix_252d")):
        tail = df.tail(win)
        mat = []
        for a in keys:
            row = []
            for b in keys:
                x = tail.select(pl.corr(a, b)).item() if a != b else 1.0
                row.append(clean(x, 3))
            mat.append(row)
        out[name] = {"labels": labels, "values": mat, "to": clean(tail["date"].max()), "days": tail.height}
    return out


# --------------------------------------------------------------------------------------------- reactions
def surprises(hist: list[dict]) -> list[dict]:
    rows = sorted((h["period"], float(h["value"])) for h in hist if h.get("value") is not None)
    ch = [(dt.date.fromisoformat(p), v - rows[i - 1][1]) for i, (p, v) in enumerate(rows) if i]
    by_week: dict[int, list[tuple[int, float]]] = {}
    for d, c in ch:
        by_week.setdefault(d.isocalendar().week, []).append((d.year, c))
    out = []
    for d, c in ch:
        prior = [x for y, x in by_week[d.isocalendar().week] if d.year - 5 <= y < d.year]
        if len(prior) >= 3:
            out.append({"period": d, "change": c, "norm": sum(prior) / len(prior), "surprise": c - sum(prior) / len(prior)})
    return out


def reactions(sr: pl.DataFrame, br: pl.DataFrame, eia: dict | None, order: list[str]) -> dict:
    if not eia:
        return {"missing": "data/eia/inventories_5y.json not found"}
    wide = sr.pivot(on="sector", index="date", values="r").join(br, on="date", how="left").sort("date")
    days = wide["date"].to_list()
    secs = [s for s in order if s in wide.columns]
    out = {}
    for sid, s in (eia.get("series") or {}).items():
        sup = [x for x in surprises(s.get("history") or []) if x["period"] >= dt.date(2018, 1, 1)]
        if len(sup) < 30:
            continue
        sd = (sum(x["surprise"] ** 2 for x in sup) / len(sup) - (sum(x["surprise"] for x in sup) / len(sup)) ** 2) ** 0.5
        bench = INVENTORY_PRICE.get(sid, "oil")
        pts = []
        for x in sup:
            rel = x["period"] + dt.timedelta(days=RELEASE_OFFSET.get(sid, 5))
            j = bisect.bisect_left(days, rel)
            if j >= len(days) or days[j] - rel > dt.timedelta(days=4):
                continue
            row = wide.row(j, named=True)
            pts.append({"period": x["period"].isoformat(), "release": days[j].isoformat(), "change": clean(x["change"], 1),
                        "surprise": clean(x["surprise"], 1), "z": clean(x["surprise"] / sd if sd else None, 3),
                        "r": {k: clean(row.get(k) * 100 if row.get(k) is not None else None, 2) for k in secs + [bench]}})
        if not pts:
            continue
        z = [p["z"] for p in pts]
        zs = sorted(v for v in z if v is not None)
        lo, hi = zs[len(zs) // 3], zs[2 * len(zs) // 3]
        stats = {}
        for k in secs + [bench]:
            y = [p["r"].get(k) for p in pts]
            fit = ols(z, y)
            def avg(sel):
                v = [b for a, b in zip(z, y) if a is not None and b is not None and sel(a)]
                return {"mean": clean(sum(v) / len(v), 3), "n": len(v)} if v else {"n": 0}
            fit.update(draws=avg(lambda a: a <= lo), normal=avg(lambda a: lo < a < hi), builds=avg(lambda a: a >= hi))
            stats[k] = fit
        cols = secs + [bench]
        out[sid] = {"label": s.get("label"), "unit": s.get("unit"), "benchmark": bench, "surprise_sd": clean(sd, 1),
                    "from": pts[0]["period"], "to": pts[-1]["period"], "stats": stats,
                    # one row per report: release day, week's change, surprise, surprise in SDs, then a return per column
                    "point_columns": ["release", "change", "surprise", "z"] + cols,
                    "points": [[p["release"], p["change"], p["surprise"], p["z"]] + [p["r"].get(k) for k in cols] for p in pts]}
    return {"series": out, "sectors": secs}


# ------------------------------------------------------------------------------------------------- crack
def crack(sr: pl.DataFrame, fred: dict | None) -> dict:
    need = {"DCOILWTICO": "wti", "DGASUSGULF": "gas", "DDFUELUSGULF": "ulsd"}
    ser = (fred or {}).get("series") or {}
    lacking = [k for k in need if k not in ser]
    if lacking:
        return {"missing": f"FRED series not yet fetched: {', '.join(lacking)} (pipeline/fetch_fred.py)"}
    df = None
    for sid, name in need.items():
        obs = ser[sid]["observations"]
        part = pl.DataFrame({"date": [dt.date.fromisoformat(d) for d in obs], name: [float(v) for v in obs.values()]})
        df = part if df is None else df.join(part, on="date", how="inner")
    df = (df.sort("date").with_columns(
        crack_321=(2 * pl.col("gas") * BBL_GAL + pl.col("ulsd") * BBL_GAL - 3 * pl.col("wti")) / 3,
        gas_crack=pl.col("gas") * BBL_GAL - pl.col("wti"),
        ulsd_crack=pl.col("ulsd") * BBL_GAL - pl.col("wti")))
    ref = (sr.filter(pl.col("sector") == "Refining").sort("date")
           .with_columns(idx=(1 + pl.col("r").fill_null(0)).cum_prod()))
    j = df.join(ref.select("date", "idx"), on="date", how="inner").filter(pl.col("date") >= dt.date(2018, 1, 1))
    w = j.filter(pl.col("date").is_in(list(weekly_last(j["date"])))).sort("date")
    w = w.with_columns(d_crack=pl.col("crack_321").diff(), r_ref=(pl.col("idx").pct_change() * 100))
    base = w["idx"][0]
    last = j.tail(1).row(0, named=True)
    five = j.filter(pl.col("date") >= last["date"] - dt.timedelta(days=5 * 365))["crack_321"]
    fit_all = ols(w["d_crack"].to_list(), w["r_ref"].to_list())
    fit_52 = ols(w["d_crack"].to_list()[-52:], w["r_ref"].to_list()[-52:])
    return {"dates": [d.isoformat() for d in w["date"].to_list()],
            "crack_321": col(w, "crack_321", 2), "gas_crack": col(w, "gas_crack", 2), "ulsd_crack": col(w, "ulsd_crack", 2),
            "refining_index": [clean(v / base * 100, 2) for v in w["idx"].to_list()],
            "latest": {"date": clean(last["date"]), "crack_321": clean(last["crack_321"], 2),
                       "gas_crack": clean(last["gas_crack"], 2), "ulsd_crack": clean(last["ulsd_crack"], 2),
                       "wti": clean(last["wti"], 2), "gas": clean(last["gas"], 3), "ulsd": clean(last["ulsd"], 3),
                       "pctile_5y": clean((five < last["crack_321"]).mean(), 3), "min_5y": clean(five.min(), 2),
                       "max_5y": clean(five.max(), 2)},
            "fit_weekly": fit_all, "fit_52w": fit_52,
            "provenance": {"prices": "EIA spot prices (WTI Cushing, Gulf Coast conventional regular gasoline, Gulf Coast "
                                     "ultra-low-sulfur No. 2 diesel), as republished by FRED: DCOILWTICO, DGASUSGULF, "
                                     "DDFUELUSGULF; fetched " + str((fred or {}).get("fetched_at")),
                           "refining": "median daily return of the Refining sector (SIC 2911, 2990)"}}


# ------------------------------------------------------------------------------------------------- build
def build(prices: pl.DataFrame, metrics: dict, universe_members: list[dict], now: str,
          eia: dict | None = None, fred: dict | None = None) -> dict:
    m = dict(metrics, _universe_members=universe_members)
    panel = member_panel(prices, m)
    sr = sector_returns(panel)
    br = bench_returns(prices)
    weeks = weekly_last(sr["date"])
    sizes = (panel.group_by("sector").agg(pl.col("symbol").n_unique().alias("n")).sort(["n", "sector"], descending=[True, False]))
    order = ["All"] + [s for s in sizes["sector"].to_list() if s not in SKIP_SECTORS]
    idx = (sr.filter(pl.col("date") >= SAMPLE_FROM).sort("date")
           .with_columns(i=((1 + pl.col("r").fill_null(0)).cum_prod() * 100).over("sector"))
           .filter(pl.col("date").is_in(list(weeks))))
    index = {s[0]: {"dates": [d.isoformat() for d in p["date"].to_list()], "values": col(p, "i", 2)}
             for s, p in idx.group_by("sector")}
    return {
        "as_of": metrics.get("as_of"), "generated_at": now,
        "provenance": {"prices": metrics.get("provenance", {}).get("prices"),
                       "universe": metrics.get("provenance", {}).get("universe"),
                       "benchmarks": "USO (oil), UNG (gas), ^GSPC (S&P 500), as in metrics.json",
                       "inventories": "data/eia/inventories_5y.json (EIA Open Data API v2), weekly history",
                       "from": SAMPLE_FROM.isoformat(), "sample": "weekly, last trading day of each week"},
        "definitions": DEFINITIONS,
        "sector_sizes": {r["sector"]: r["n"] for r in sizes.iter_rows(named=True)},
        "sector_index": index,
        "breadth": breadth(panel, weeks),
        "correlation": correlation(sr, br, weeks, order),
        "reactions": reactions(sr, br, eia, order),
        "crack": crack(sr, fred),
    }


def load(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None

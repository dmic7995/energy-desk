#!/usr/bin/env python3
"""Build site/dist/ using an explicit ALLOWLIST (§2.10).
Private newsletter facts (data/news/inbox_facts/), secrets, drafts, and
Tradify247 (unless opted in via INCLUDE_TRADIFY247=1 per R4) are NEVER copied
into a public build. Also indexes prepared brief PDFs and workbooks into
site/dist/data/briefs/index.json for direct download links."""
import csv
import glob
import json
import os
import sys
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

PUBLIC_DATA_ALLOWLIST = [
    "data/manifest.json",
    "data/summary.json",
    "data/setups.json",
    "data/cpi.csv",
    "data/stocks.json",
    "data/lists/industry_map.json",  # industry for tickers on no watchlist
    "data/briefs/quants.json",  # unified quant brief payload (pipeline/quants/run_quants.py)
    "data/briefs/ppi_reconciliation.json",  # collated nominal & PPI/CPI-adjusted EPS/Rev/OCF/FCF
    "data/eia/inventories_5y.json",  # 5-year EIA inventories tab (pipeline/eia_inventories_5y.py)
    "data/eia/analytics.json",  # seasonal surprise, days of supply, net imports (pipeline/eia_analytics.py)
    "data/liquidity/history.csv",  # Chart Workbench: SOFR, IORB, RRP, reserves, TGA, settlements since 2017-10
    "data/universe/metrics.json",  # Energy Universe tab (pipeline/universe_metrics.py): metrics only, no raw prices
    "data/universe/energy.json",  # the universe itself: SEC tickers and SIC codes (pipeline/energy_universe.py)
    "data/universe/analytics.json",  # breadth, correlation, report reactions, crack (pipeline/universe_analytics.py)
    "data/universe/fundamentals.json",  # SEC XBRL figures by company and sector (pipeline/universe_fundamentals.py)
    "data/universe/factors.json",  # factor research: rank IC, quintiles, absorption (pipeline/universe_factors.py)
    "data/universe/coverage_scorecard.json",  # coverage research scorecard, built here (pipeline/coverage_scorecard.py)
    "data/markets/stats.json",  # Markets board analytics from the committed bars, built here (pipeline/market_stats.py)
    "data/desk/pulse.json",  # Today tab: the desk pulse, joined from committed files here (pipeline/desk_pulse.py)
    "data/rates/curve.json",  # Treasury par and zero curves, bond pricer inputs (pipeline/rates_curve.py)
    "data/rates/swaps.json",  # SOFR swap curve from DTCC trades, energy swap activity (pipeline/swaps_dtcc.py)
    "data/fx/var.json",  # 99% VaR backtest on ECB reference rates (pipeline/fx_var.py)
    "data/risk/volatility.json",  # VIX/OVX regimes (pipeline/vol_factors.py)
    "data/risk/universe_risk.json",  # factor betas, VaR, FX exposure (pipeline/universe_risk.py)
    "data/fincept/fred_series.json",  # FRED series for the chart workbench (FRED terms notice shown on charts)
    "data/exclusions.json",
    "data/live/quotes.json",
    "data/coverage/coverage.json",
    "data/coverage/queue.json",
    "data/news/feed.json",
    "data/news/fincept_news.json",
    "data/news/developments.json",
    "data/fincept/corporate_snapshot.json",
    "data/fincept/eia_petroleum.json",
    "data/recon/recon.json",
    "data/recon/cashflow.json",
    "data/undercovered/history.json",
    "data/mining_expansion_plan.json",
    "data/runs/task-runs.jsonl",
    "data/liquidity/regime.json",  # X. Liquidity tab (pipeline/liquidity/, W19): money-market regime
    "data/liquidity/calendar.json",  # dated cash events with net amounts and labels
    "data/liquidity/buybacks.json",  # estimated buyback windows, top 50 + coverage (from SEC filings)
    "data/liquidity/swing_study.json",  # pre-registered swing-range study results
    "data/liquidity/status.json",  # which sources answered
    "data/liquidity/analytics.json",  # stress map, rate gauge, regime history, event tiles, weekly flows (analytics.py)
    "data/lists/priority.json",  # brief priority: contracts, then the most affected coverage names
]

PUBLIC_DIR_ALLOWLIST = [
    "data/undercovered/raw",  # full lists, so the sector filter can show every GICS sector
    "data/bars",
    "data/flow",  # Kraken 1-minute buy/sell volume bars for the order-flow zones panel
    "data/intraday",  # present in Actions cache / local builds when rebuilt nightly
    "data/briefs/pdf",
    "data/briefs/html",
    "data/briefs/charts",
    "data/briefs/data",
    "data/briefs/corp_intel",
    "data/briefs/quarterly",
    "data/liquidity/brief",  # the weekday morning brief (HTML/JSON/MD) and its archive; sent.json holds only counts
    "data/liquidity/contracts",  # ES NQ CL GC ZN 6J briefs
    "data/liquidity/bars",  # ES NQ CL GC ZN 6J daily futures bars, for the Chart Workbench
]


def inject_tabula_adapter(dist_tabula_index: str) -> None:
    if not os.path.exists(dist_tabula_index):
        return
    tag = '<script src="./standalone_adapter.js"></script>'
    with open(dist_tabula_index, "r", encoding="utf-8") as f:
        html = f.read()
    if tag in html:
        return
    if "<head>" in html:
        html = html.replace("<head>", "<head>" + tag, 1)
    else:
        html = tag + "\n" + html
    # Live tape timeframes (1m/15s/1s/Tick) & TradingView-style drawing tools.
    # Must load after the inline chart script (they hook its globals without touching index.html).
    for script in ("./tape_adapter.js", "./drawing_adapter.js"):
        s_tag = f'<script src="{script}"></script>'
        if s_tag not in html:
            html = html.replace("</body>", s_tag + "</body>", 1) if "</body>" in html else html + s_tag
    with open(dist_tabula_index, "w", encoding="utf-8") as f:
        f.write(html)


def _num(v):
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if (f == f and abs(f) != float("inf")) else None
    except (TypeError, ValueError):
        return None


def _brief_quote_for_ticker(tk: str) -> dict:
    """Extract latest price, 1D/WTD/MTD returns, and 52W range for any brief ticker
    from local bars CSV, brief summary JSON, or Fincept brief data JSON."""
    safe = tk.replace(":", "_")
    out = {"ticker": tk, "name": tk, "group": "Coverage", "from_brief": True}

    # 1. Local daily bars CSV (most complete for 1D / WTD / MTD / 52W range)
    for bp in (f"data/bars/S_{safe}.csv", f"data/bars/{safe}.csv"):
        if not os.path.exists(bp):
            continue
        rows = []
        try:
            with open(bp, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    d = (r.get("date") or r.get("Date") or "").strip()[:10]
                    c = _num(r.get("close") or r.get("Close"))
                    h = _num(r.get("high") or r.get("High")) or c
                    lo = _num(r.get("low") or r.get("Low")) or c
                    if d and c is not None and c > 0:
                        rows.append((d, c, h, lo))
        except Exception:
            rows = []
        if rows:
            rows.sort(key=lambda x: x[0])
            last_d, last_c = rows[-1][0], rows[-1][1]
            out["close"] = round(last_c, 4)
            out["date"] = last_d
            if len(rows) >= 2 and rows[-2][1] > 0:
                out["chg_pct"] = round((last_c / rows[-2][1] - 1.0) * 100.0, 2)
            # WTD (~5 trading days)
            if len(rows) >= 6 and rows[-6][1] > 0:
                out["wtd"] = {"chg_pct": round((last_c / rows[-6][1] - 1.0) * 100.0, 2)}
            # MTD (vs last bar of prior month)
            ym = last_d[:7]
            prior_m = [x for x in rows if x[0][:7] < ym]
            if prior_m and prior_m[-1][1] > 0:
                out["mtd"] = {"chg_pct": round((last_c / prior_m[-1][1] - 1.0) * 100.0, 2)}
            win52 = rows[-252:]
            out["hi_52w"] = round(max(x[2] for x in win52), 4)
            out["lo_52w"] = round(min(x[3] for x in win52), 4)
            break

    # 2. Brief summary JSON (fills company name, subsector, and any missing price/returns)
    sp = f"data/briefs/summaries/{safe}.json"
    if os.path.exists(sp):
        try:
            sd = json.load(open(sp, encoding="utf-8"))
            if sd.get("name"):
                out["name"] = str(sd["name"])
            if sd.get("subsector"):
                out["subsector"] = str(sd["subsector"])
            if out.get("close") is None and _num(sd.get("price")) is not None:
                out["close"] = round(float(sd["price"]), 4)
                out["date"] = sd.get("price_date") or out.get("date")
            rets = sd.get("returns") or {}
            if out.get("chg_pct") is None and _num(rets.get("1d")) is not None:
                out["chg_pct"] = round(float(rets["1d"]), 2)
            if "wtd" not in out and _num(rets.get("1w")) is not None:
                out["wtd"] = {"chg_pct": round(float(rets["1w"]), 2)}
            if "mtd" not in out and _num(rets.get("1m")) is not None:
                out["mtd"] = {"chg_pct": round(float(rets["1m"]), 2)}
            if out.get("lo_52w") is None and _num(rets.get("lo52")) is not None:
                out["lo_52w"] = round(float(rets["lo52"]), 4)
            if out.get("hi_52w") is None and _num(rets.get("hi52")) is not None:
                out["hi_52w"] = round(float(rets["hi52"]), 4)
        except Exception:
            pass

    # 3. Fincept raw brief data JSON fallback (fills missing close, 1D chg%, 52W range, or name)
    dp = f"data/briefs/data/{safe}.json"
    if (out.get("close") is None or out.get("chg_pct") is None or out.get("name") == tk) and os.path.exists(dp):
        try:
            dd = json.load(open(dp, encoding="utf-8"))
            fin = dd.get("fincept") or {}
            prof = fin.get("profile") or {}
            info = fin.get("info") or {}
            if out.get("name") == tk and (prof.get("companyName") or info.get("company_name")):
                out["name"] = str(prof.get("companyName") or info.get("company_name"))
            px = out.get("close") or _num(info.get("current_price") or info.get("regular_market_price") or prof.get("price"))
            prev = _num(info.get("previous_close") or info.get("regular_market_previous_close"))
            if px is not None:
                if out.get("close") is None:
                    out["close"] = round(px, 4)
                if prev and prev > 0 and out.get("chg_pct") is None:
                    out["chg_pct"] = round((px / prev - 1.0) * 100.0, 2)
            if out.get("lo_52w") is None and _num(info.get("fifty_two_week_low")) is not None:
                out["lo_52w"] = round(float(info["fifty_two_week_low"]), 4)
            if out.get("hi_52w") is None and _num(info.get("fifty_two_week_high")) is not None:
                out["hi_52w"] = round(float(info["fifty_two_week_high"]), 4)
        except Exception:
            pass

    return out


def inject_liquidity_overview(dist_index: str) -> None:
    """Write the Overview's "Liquidity Today" lines into the page at build time, so the card does not grow after
    load (it sits above the fold and moved everything below it: CLS). The tab script leaves built content alone."""
    import html as _h
    try:
        reg = json.load(open("data/liquidity/regime.json", encoding="utf-8"))
        cal = json.load(open("data/liquidity/calendar.json", encoding="utf-8"))
    except (OSError, ValueError):
        return
    lab = {"known": "known", "announced": "announced", "estimated": "est."}
    lis = "".join(f"<li>{_h.escape(x)}</li>" for x in (reg.get("summary") or [])[:4])
    nxt = [d for d in cal.get("days", []) if not d.get("past") and d.get("events")][:4]
    def money(v):
        return "" if v is None else f" {'+' if v >= 0 else '−'}${abs(v):,.1f} bn"
    parts = " · ".join(f"{d['date'][5:]} {' + '.join(e['title'] for e in d['events'])}{money(d.get('net_bn'))}"
                       + (f" ({lab.get(d.get('net_label'), '')})" if d.get("net_label") else "") for d in nxt)
    body = (f'<div id="ov-liquidity-body" data-built="{_h.escape(str(reg.get("as_of")))}"><ul class="liq-summary">{lis}</ul>'
            f'<p class="muted">Next: {_h.escape(parts)}</p></div>')
    with open(dist_index, "r", encoding="utf-8") as f:
        page = f.read()
    page = re.sub(r'<div id="ov-liquidity-body">.*?</div>', lambda m: body, page, count=1, flags=re.S)
    with open(dist_index, "w", encoding="utf-8") as f:
        f.write(page)


def publish_api_section(dist):
    cfg_path = "data/api/config.json"
    if not os.path.exists(cfg_path):
        return
    with open(cfg_path) as f:
        cfg = json.load(f)
    doc, rows = None, {}
    lic = "data/api/private/wsb_weekly.json"
    if cfg.get("publish_to_site") is True and os.environ.get("API_WSB_PUBLISH") == "1" and os.path.exists(lic):
        with open(lic) as f:
            doc = json.load(f)
        for key, rs in doc.get("series", {}).items():
            rows.setdefault(key, {}).update({r["period"]: r for r in rs})
    news = "data/api/news/accepted.json"
    if cfg.get("publish_news_readings") is True and os.path.exists(news):
        with open(news) as f:
            acc = json.load(f)
        for r in acc.get("accepted", []):  # licensed rows win where both exist
            rows.setdefault(r["series"], {}).setdefault(r["period"], {
                "period": r["period"], "release_date": r["release_date"], "value": None, "change": r["change"],
                "consensus": None, "origin": "news:" + ",".join(r["outlets"])})
        doc = doc or {"source": "API figures as reported by news outlets (two-outlet agreement)", "generated_at": acc.get("generated_at")}
    if not rows:
        return
    doc = dict(doc)
    doc["labels"] = {k: v["label"] for k, v in cfg.get("series", {}).items()}
    doc["series"] = {k: [v[p] for p in sorted(v)] for k, v in rows.items()}
    dst = os.path.join(dist, "data/api/wsb_weekly.json")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w") as f:
        json.dump(doc, f)


def build_briefs_index(dist: str, include_workbooks: bool) -> None:
    files = []
    statuses = {}
    brief_quotes = {}

    for sp in sorted(glob.glob("data/briefs/status/*.json")):
        try:
            doc = json.load(open(sp, encoding="utf-8"))
            tk = doc.get("ticker") or os.path.splitext(os.path.basename(sp))[0]
            statuses[tk] = doc
        except Exception:
            pass

    for htm in sorted(glob.glob("data/briefs/html/*.html"), reverse=True):
        name = os.path.basename(htm)
        tk = os.path.splitext(name)[0].upper().replace("_", ":")
        q = _brief_quote_for_ticker(tk)
        if q.get("close") is not None:
            brief_quotes["S_" + tk.replace(":", "_")] = q
        files.append({
            "ticker": tk,
            "kind": "Mensura Stock Brief",
            "name": name,
            "company": q.get("name") or tk,
            "price": q.get("close"),
            "chg_pct": q.get("chg_pct"),
            "price_date": q.get("date") or "",
            "date": datetime.fromtimestamp(os.path.getmtime(htm), timezone.utc).strftime("%Y-%m-%d"),
            "bytes": os.path.getsize(htm),
            "href": f"./data/briefs/html/{name}",
        })

    for pdf in sorted(glob.glob("data/briefs/pdf/*.pdf"), reverse=True):
        name = os.path.basename(pdf)
        m = re.match(r"^([A-Z0-9.:-]+)[_-]", name, re.I)
        tk = m.group(1).upper() if m else os.path.splitext(name)[0].upper()
        dm = re.search(r"(20\d{2}[-_]?\d{2}[-_]?\d{2}|\d{6})", name)
        key = "S_" + tk.replace(":", "_")
        q = brief_quotes.get(key) or _brief_quote_for_ticker(tk)
        if q.get("close") is not None and key not in brief_quotes:
            brief_quotes[key] = q
        files.append({
            "ticker": tk,
            "kind": "PDF Brief",
            "name": name,
            "company": q.get("name") or tk,
            "price": q.get("close"),
            "chg_pct": q.get("chg_pct"),
            "price_date": q.get("date") or "",
            "date": dm.group(1) if dm else "",
            "bytes": os.path.getsize(pdf),
            "href": f"./data/briefs/pdf/{name}",
        })

    if include_workbooks:
        for wb in sorted(glob.glob("data/workbooks/xlsx/*.xlsx"), reverse=True):
            name = os.path.basename(wb)
            m = re.match(r"^([A-Z0-9.:-]+)[_-]", name, re.I)
            tk = m.group(1).upper() if m else os.path.splitext(name)[0].upper()
            dst = os.path.join(dist, "data/workbooks/xlsx", name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(wb, dst)
            files.append({
                "ticker": tk,
                "kind": "Workbook (.xlsx)",
                "name": name,
                "date": "",
                "bytes": os.path.getsize(wb),
                "href": f"./data/workbooks/xlsx/{name}",
            })

    # Liquidity briefs first (the morning brief, then ES NQ CL GC ZN 6J), then every other brief in the
    # priority order of data/lists/priority.json (the coverage names most affected by buyback windows first).
    liq = []
    if os.path.exists("data/liquidity/brief/latest.json"):
        mb = json.load(open("data/liquidity/brief/latest.json", encoding="utf-8"))
        liq.append({"ticker": "LIQUIDITY", "company": "Morning liquidity brief", "name": "latest.html", "kind": "Liquidity brief",
                    "date": mb.get("date"), "bytes": os.path.getsize("data/liquidity/brief/latest.html") if os.path.exists("data/liquidity/brief/latest.html") else None,
                    "href": "./data/liquidity/brief/latest.html", "priority": 0})
    for i, code in enumerate(["ES", "NQ", "CL", "GC", "ZN", "6J"], 1):
        hp = f"data/liquidity/contracts/{code}.html"
        if os.path.exists(hp):
            cj = json.load(open(f"data/liquidity/contracts/{code}.json", encoding="utf-8"))
            liq.append({"ticker": code, "company": cj.get("markdown", "").split("\n", 1)[0].lstrip("# ").split(":")[0], "name": f"{code}.html",
                        "kind": "Contract brief", "date": (cj.get("generated_at") or "")[:10], "bytes": os.path.getsize(hp),
                        "href": f"./{hp}", "priority": i})
    order = []
    if os.path.exists("data/lists/priority.json"):
        order = json.load(open("data/lists/priority.json", encoding="utf-8")).get("order") or []
    rank = {t: i for i, t in enumerate(order)}
    files.sort(key=lambda f: rank.get(str(f.get("ticker") or "").upper(), len(rank)))   # stable: keeps date order within a ticker
    files = liq + files

    out = os.path.join(dist, "data/briefs/index.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": files,
            "statuses": statuses,
            "brief_quotes": brief_quotes,
        }, f, indent=2)


def inject_desk_pulse(index_path: str) -> None:
    """Write the Today tab's desk pulse into the page at build time (pipeline/desk_pulse.py renders it), so it
    paints with the page instead of pushing the cards below it down when it loads (CLS)."""
    try:
        from html import escape
        from pipeline.desk_pulse import headline, render_html
        with open("data/desk/pulse.json", encoding="utf-8") as f:
            pulse = json.load(f)
        meta, body = render_html(pulse)
        line, names = headline(pulse)
    except Exception as exc:
        print(f"Warning: desk pulse not injected ({exc})")
        return
    with open(index_path, encoding="utf-8") as f:
        page = f.read()
    page = page.replace('<div class="pl-meta" id="pulse-meta" aria-live="polite"></div>', f'<div class="pl-meta" id="pulse-meta">{meta}</div>', 1)
    page = re.sub(r'(<h2 id="pulse-line"[^>]*>).*?(</h2>)', lambda m: m[1] + escape(line) + m[2], page, count=1)
    page = page.replace('<p class="pl-names" id="pulse-names"></p>', '<p class="pl-names" id="pulse-names">' + "".join(f"<span>{escape(n)}</span>" for n in names.splitlines()) + "</p>", 1)
    page = re.sub(r'<div id="pulse" class="pulse">.*?</div>', lambda m: f'<div id="pulse" class="pulse" data-built="1">{body}</div>', page, count=1, flags=re.S)
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(page)


def main():
    # `python site/build.py` puts site/ on the path, not the repository: without this the pipeline.* steps
    # below (PPI collation, coverage scorecard) were skipped with "No module named 'pipeline'"
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    dist = "site/dist"
    if os.path.exists(dist):
        shutil.rmtree(dist)
    os.makedirs(dist, exist_ok=True)

    try:
        from pipeline.collate_ppi_recon import write_ppi_reconciliation
        write_ppi_reconciliation(Path("."))
    except Exception as exc:
        print(f"Warning: collate_ppi_recon skipped ({exc})")

    try:  # coverage research scorecard, joined from committed files (pipeline/coverage_scorecard.py)
        from pipeline.coverage_scorecard import main as build_scorecard
        build_scorecard()
    except Exception as exc:
        print(f"Warning: coverage_scorecard skipped ({exc})")

    try:  # Markets board analytics from the committed bars (pipeline/market_stats.py), then the Today pulse that reads them
        from pipeline.market_stats import main as build_market_stats
        build_market_stats()
    except Exception as exc:
        print(f"Warning: market_stats skipped ({exc})")
    try:
        from pipeline.desk_pulse import main as build_pulse
        build_pulse()
    except Exception as exc:
        print(f"Warning: desk_pulse skipped ({exc})")

    for root_file in ("site/src/index.html", "site/src/tokens.css", "site/src/fonts.css", "site/src/styles.css", "site/src/app.js", "site/src/breve_bridge.js", "site/src/brief_charts.css", "site/src/brief_charts.js"):
        if os.path.exists(root_file):
            shutil.copy2(root_file, os.path.join(dist, os.path.basename(root_file)))

    # Stamp cache-busting query string on styles.css & app.js so Safari never serves stale JS
    dist_idx = os.path.join(dist, "index.html")
    if os.path.exists(dist_idx):
        ver = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        with open(dist_idx, "r", encoding="utf-8") as f:
            idx_html = f.read()
        idx_html = idx_html.replace('href="./tokens.css"', f'href="./tokens.css?v={ver}"')
        idx_html = idx_html.replace('href="./styles.css"', f'href="./styles.css?v={ver}"')
        idx_html = idx_html.replace('src="./app.js"', f'src="./app.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/chart_export.js"', f'src="./tracker/chart_export.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/detail_pop.js"', f'src="./tracker/detail_pop.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/palette.js"', f'src="./tracker/palette.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/ed_components.js"', f'src="./tracker/ed_components.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/ed_mounts.js"', f'src="./tracker/ed_mounts.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/ed_pair.js"', f'src="./tracker/ed_pair.js?v={ver}"')
        idx_html = idx_html.replace('src="./tracker/phone_tables.js"', f'src="./tracker/phone_tables.js?v={ver}"')
        with open(dist_idx, "w", encoding="utf-8") as f:
            f.write(idx_html)

    for src in ("site/src/tracker", "site/src/tabula", "site/src/launcher", "site/src/status", "site/src/fonts", "site/src/figures"):
        if os.path.exists(src):
            shutil.copytree(src, os.path.join(dist, os.path.basename(src)))

    inject_tabula_adapter(os.path.join(dist, "tabula", "index.html"))
    inject_liquidity_overview(os.path.join(dist, "index.html"))
    inject_desk_pulse(os.path.join(dist, "index.html"))

    for rel in PUBLIC_DATA_ALLOWLIST:
        if os.path.exists(rel):
            dst = os.path.join(dist, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(rel, dst)

    for rel_dir in PUBLIC_DIR_ALLOWLIST:
        if os.path.isdir(rel_dir):
            shutil.copytree(rel_dir, os.path.join(dist, rel_dir), dirs_exist_ok=True)

    # the Chart Workbench lists only symbols that have a bar file (data/bars/index.json, built here)
    bars_dir = os.path.join(dist, "data", "bars")
    if os.path.isdir(bars_dir):
        names = sorted(f[:-4] for f in os.listdir(bars_dir) if f.endswith(".csv"))
        with open(os.path.join(bars_dir, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"files": names}, f)

    # API (American Petroleum Institute) WSB data is licensed (LSEG/ICE): off the public site by default.
    # Licensed loads (data/api/private/) need config "publish_to_site" AND API_WSB_PUBLISH=1.
    # News-reported figures (data/api/news/accepted.json) need config "publish_news_readings".
    publish_api_section(dist)

    include_wb = os.environ.get("INCLUDE_WORKBOOKS", "1") == "1"
    build_briefs_index(dist, include_workbooks=include_wb)

    if os.environ.get("INCLUDE_TRADIFY247") == "1" and os.path.exists("data/lists/tradify247.json"):
        dst = os.path.join(dist, "data/lists/tradify247.json")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2("data/lists/tradify247.json", dst)

    print(f"Built unified Energy Desk site in {dist}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Energy Desk site quality & accessibility harness.

Copies site/, data/, and pipeline/ to a temp directory, builds site/dist via
site/build.py, serves it locally, and measures:
- First-view transfer bytes and request count
- Cumulative Layout Shift (CLS) and long tasks (> 50 ms)
- axe-core accessibility violations across all tabs/workspaces, Nocturne theme, and Tabula
- Mobile 390x844 viewport overflow & above-the-fold market data visibility
- Worst-case (break-ui) resilience at 320px width

Writes reports/site_quality.json and reports/site_quality.md (or --output).
Exits non-zero when any gate threshold fails (unless --baseline is passed).
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scheme_gate import check_schemes  # noqa: E402  (T28 colour-meaning gate)

REPO_ROOT = Path(__file__).resolve().parent.parent
AXE_PATH = REPO_ROOT / "tools" / "vendor" / "axe.min.js"

MAX_HOME_TRANSFER_BYTES = 1500 * 1024  # 1,500 KB
MAX_CLS = 0.1
MAX_LONG_TASK_MS = 50
MOBILE_W, MOBILE_H = 390, 844
SETTLE_MS = 2500        # quiet time after a view's features appear, so lazy work is measured
FEATURE_TIMEOUT_MS = 20000

# Each view must actually render these. A view whose script failed to load used to pass
# with "0 axe problems" because the panel was empty; now it fails here.
FEATURES = {
    "overview": ["#pulse .pulse-tile", "#ov-setups-list", "#ed-arrange-btn"],
    "markets": ["#tabula-frame"],
    "markets/board": ["#board-table tbody tr"],
    "markets/board#pair": ["dialog.pv .pv-sc", "dialog.pv .pv-roll", "dialog.pv iframe.pv-3d"],
    "markets/setups": [],
    "markets/crypto": ["#btc-tape select", "#btc-tape .bt-kpi", "#ed-live-body canvas"],
    "markets/crypto#zones": ["#flow-zones .fz-kpi", "#flow-zones canvas"],
    "energy": ["#cov-table tbody tr"],
    "energy/scorecard": ["#cov-scorecard table.cov-sc"],
    "energy/inventories": ["#eia-inventories-panel table", "#eia-surprise svg", "#ed-crude-tracker-body .tk"],
    "energy/universe": ['table[aria-label="Energy universe metrics"]'],
    "energy/universe/breadth": ["#ed-breadth-list-body .bl li"],
    "energy/universe/factors": ["#uf-ic table.uf-table", "#uf-absorb svg"],
    "energy/universe/betas": ["#risk-factors select", "#risk-factors table"],
    "macro": ["#liq-regime .liq-chip.has-pop", "#liq-calendar table", "#liq-calendar svg", "#liq-stress g.has-pop", "#ed-cash-sankey-body svg.sk"],
    "macro/events": ["#liq-events .liq-events-body > *", "#liq-study .liq-study-body > *"],
    "macro/history": ["#liq-flows .liq-flows-body > *", "#liq-regime-history .liq-rh-body > *"],
    "macro/buybacks": ["#liq-buybacks .liq-bb-body > *"],
    "macro/risk": ["#risk-curve canvas", "#risk-curve input"],
    "macro/risk/swaps": ["#risk-swaps .kpi", "#risk-swaps canvas"],
    "macro/risk/fxvar": ["#risk-fxvar .kpi", "#risk-fxvar table"],
    "macro/risk/volatility": ["#risk-volatility .kpi", "#risk-volatility canvas", "#ed-vol-bands-body .cb", "#ed-ovx-year-body svg.yc"],
    "research": ["#chart-workbench canvas"],
    "research/reaction": ["#report-reaction .rr-kpi", "#report-reaction canvas"],
    "research/ppi": ["#ppi-reconciliation canvas, #ppi-reconciliation table"],
    "research/briefs": ["#briefs-table tbody tr"],
    "ops": [],
}

# Steps measured after a tab opens: sub-tabs to click and cards to scroll into view.
# (name, kind, target): kind "sub" clicks .stab[data-parent=<tab>][data-sub=<target>], "sub2" clicks the
# third-level .stab named "parent:sub" (the sections of III, IV and V have their own sub-tabs), "scroll" scrolls <target>.
SUB_STEPS = {
    "markets": [
        ("markets/board", "sub", "board"),
        ("markets/board#pair", "click", 'button.mb-pair[data-a="GOLD"][data-b="SILVER"]'),
        ("markets/setups", "sub", "setups"),
        ("markets/crypto", "sub", "crypto"),
        ("markets/crypto#zones", "scroll", "#flow-zones"),
    ],
    "energy": [
        ("energy/scorecard", "sub2", "coverage:scorecard"),
        ("energy/inventories", "sub", "inventories"),
        ("energy/universe", "sub", "universe"),
        ("energy/universe/breadth", "sub2", "universe:breadth"),
        ("energy/universe/factors", "sub2", "universe:factors"),
        ("energy/universe/betas", "sub2", "universe:betas"),
    ],
    "macro": [
        ("macro/events", "sub2", "liquidity:events"),
        ("macro/history", "sub2", "liquidity:history"),
        ("macro/buybacks", "sub2", "liquidity:buybacks"),
        ("macro/risk", "sub", "risk"),
        ("macro/risk/swaps", "sub2", "risk:swaps"),
        ("macro/risk/fxvar", "sub2", "risk:fxvar"),
        ("macro/risk/volatility", "sub2", "risk:volatility"),
    ],
    "research": [
        ("research/reaction", "sub2", "workbench:reaction"),
        ("research/ppi", "sub2", "workbench:ppi"),
        ("research/briefs", "sub", "briefs"),
    ],
}

# Long tasks over 50 ms that cannot be split from this repository. Each has a ceiling and a
# reason; anything over 50 ms is still listed in the report as a warning, and anything over
# the ceiling fails. Keep this list short and give every entry a reason.
LONG_TASK_EXCEPTIONS = {
    "markets": (90, "the pinned Tabula iframe starting up (site/src/tabula/index.html is SHA-pinned)"),
    "markets/crypto": (100, "first Chart.js build of the order-flow zones, which starts with the tape (one library call)"),
    "markets/crypto#zones": (100, "first Chart.js build of the order-flow zones (one library call)"),
}

GROUPS = {"energy": ("coverage", "inventories", "universe"), "macro": ("liquidity", "risk"), "research": ("workbench", "briefs")}
SEC_GROUP = {sec: g for g, secs in GROUPS.items() for sec in secs}


def all_routes(index_html: str) -> dict:
    """Every #tab and #tab/sub link the page can write itself (shareable), plus HASH_ROUTES."""
    import re
    routes = dict(HASH_ROUTES)
    for tab in re.findall(r'class="ptab"[^>]*data-tab="([a-z]+)"', index_html):
        routes.setdefault("#" + tab, "panel-" + tab)
    for parent, sub in re.findall(r'class="stab[^"]*"[^>]*data-parent="([a-z]+)"[^>]*data-sub="([a-z-]+)"', index_html):
        if parent in GROUPS:
            routes.setdefault(f"#{parent}/{sub}", "panel-" + parent)
        elif parent in SEC_GROUP:   # a section's own sub-tabs: its old links land there too
            g = SEC_GROUP[parent]
            routes.setdefault(f"#{g}/{parent}/{sub}", "panel-" + g)
            routes.setdefault(f"#{parent}/{sub}", "panel-" + g)
        else:
            routes.setdefault(f"#{parent}/{sub}", "panel-" + parent)
    return routes


# Live market data the page fetches from exchanges on purpose (public, no key). Code, styles
# and fonts must never come from another host.
LIVE_DATA_HOSTS = ("https://api.kraken.com/", "wss://ws.kraken.com/", "wss://ws-feed.exchange.coinbase.com", "wss://advanced-trade-ws.coinbase.com")

# Files the page asks for that are deliberately not published; the page handles their absence.
EXPECTED_404 = {
    "/data/api/wsb_weekly.json": "licensed API data, off the public site unless both publish switches are on",
    "/data/coverage/coverage.json": "private coverage tracker, not in the public allowlist",
    "/data/coverage/queue.json": "private write queue, not in the public allowlist",
    "/data/runs/task-runs.jsonl": "private run log, not in the public allowlist",
}

# Old and shared links must open the right tab, on a fresh load and on an address change.
HASH_ROUTES = {
    "#liquidity": "panel-macro",
    "#risk": "panel-macro",
    "#risk/swaps": "panel-macro",
    "#risk/factors": "panel-energy",
    "#eia": "panel-energy",
    "#inventories": "panel-energy",
    "#energy": "panel-energy",
    "#workbench": "panel-research",
    "#workbench?wb=e30=": "panel-research",
    "#briefs": "panel-research",
    "#ops": "panel-ops",
    "#universe": "panel-energy",
    "#markets/setups": "panel-markets",
    "#coverage": "panel-energy",
    "#overview": "panel-overview",
}

PERF_INIT_JS = """
window.__edPerf = { cls: 0, longTasks: [], maxLongTask: 0 };
try {
  new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      if (!entry.hadRecentInput) {
        window.__edPerf.cls += entry.value;
      }
    }
  }).observe({ type: 'layout-shift', buffered: true });
} catch (e) {}
try {
  new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      const dur = Math.round(entry.duration);
      window.__edPerf.longTasks.push(dur);
      if (dur > window.__edPerf.maxLongTask) {
        window.__edPerf.maxLongTask = dur;
      }
    }
  }).observe({ type: 'longtask', buffered: true });
} catch (e) {}
"""

BREAK_UI_SCRIPT = """
() => {
  const longText = 'EXXON_MOBIL_LONG_UNBROKEN_CORPORATE_ENTITY_NAME_1234567890_ALPHA';
  document.querySelectorAll('.ticker-strip .tk-name, .ticker-strip .t-lbl').forEach((el, i) => {
    if (i === 0) el.textContent = longText;
    if (i === 1) el.textContent = '0.00';
  });
  document.querySelectorAll('table tbody tr:first-child td').forEach((td, i) => {
    if (i === 0) td.textContent = 'LONG_TK';
    else if (i === 1) td.textContent = longText;
    else if (td.classList.contains('num')) td.textContent = '+999,999,999.99%';
  });
  document.querySelectorAll('.kpi .k-val, .kpi-val').forEach((el, i) => {
    if (i === 0) el.textContent = '$9,999,999.99';
    if (i === 1) el.textContent = '—';
  });
  return {
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth
  };
}
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class ReusableTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def copy_and_build(tmp_dir: Path) -> Path:
    for folder in ("site", "data", "pipeline"):
        src = REPO_ROOT / folder
        dst = tmp_dir / folder
        if src.exists():
            shutil.copytree(
                src,
                dst,
                ignore=shutil.ignore_patterns("dist", "__pycache__", ".pytest_cache", "*.pyc"),
            )
    res = subprocess.run(
        [sys.executable, str(tmp_dir / "site" / "build.py")],
        cwd=str(tmp_dir),
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"site/build.py failed:\n{res.stdout}\n{res.stderr}")
    dist = tmp_dir / "site" / "dist"
    if not dist.is_dir():
        raise RuntimeError("site/dist was not created by site/build.py")
    return dist


def start_server(dist_dir: Path):
    handler = functools.partial(QuietHandler, directory=str(dist_dir))
    server = ReusableTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def summarize_axe(raw: dict) -> dict:
    violations = []
    counts = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0}
    element_total = 0
    for v in raw.get("violations", []):
        impact = v.get("impact") or "minor"
        nodes = v.get("nodes", [])
        counts[impact] = counts.get(impact, 0) + len(nodes)
        element_total += len(nodes)
        violations.append(
            {
                "id": v.get("id"),
                "impact": impact,
                "nodes": len(nodes),
                "help": v.get("help"),
                "targets": [n.get("target", []) for n in nodes[:3]],
            }
        )
    return {
        "rule_count": len(violations),
        "element_count": element_total,
        "by_impact": counts,
        "violations": violations,
    }


def run_audit(dist_dir: Path, axe_js: str) -> dict:
    server, port = start_server(dist_dir)
    base_url = f"http://127.0.0.1:{port}"
    report = {
        "home_transfer_bytes": 0,
        "home_transfer_kb": 0.0,
        "home_requests": 0,
        "views": {},
        "dark_theme": {},
        "scheme_axe": {},
        "tabula": {},
        "mobile": {},
        "break_ui": {},
        "failures": [],
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            # Warm-up: the first page in a new browser process pays a one-off start-up cost
            # (first style and font set-up, 50-70 ms on a 2-core runner) that is the browser's,
            # not this site's. Load the home page once in a throwaway context; every measured
            # context below still starts with an empty HTTP cache, so transfer sizes are cold.
            w_ctx = browser.new_context()
            w_ctx.new_page().goto(base_url + "/", wait_until="networkidle", timeout=30000)
            w_ctx.close()

            # 1. Desktop home + all primary tabs
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.add_init_script(PERF_INIT_JS)

            home_bytes = 0
            home_reqs = 0
            counting_home = True
            page_errors = []

            def on_response(resp):
                nonlocal home_bytes, home_reqs
                if not counting_home:
                    return
                home_reqs += 1
                try:
                    cl = resp.headers.get("content-length")
                    if cl and cl.isdigit():
                        home_bytes += int(cl)
                    else:
                        home_bytes += len(resp.body())
                except Exception:
                    pass

            page.on("response", on_response)
            # Every request must stay on this site (no runtime CDN or font host) and none may 404.
            report["offsite_requests"] = []
            report["failed_requests"] = []
            def on_any_request(req):
                u = req.url
                if u.startswith(base_url) or u.startswith(("data:", "blob:")):
                    return
                if u.startswith(LIVE_DATA_HOSTS) and req.resource_type in ("fetch", "xhr", "websocket"):
                    return
                report["offsite_requests"].append(f"{req.resource_type} {u[:150]}")
            def on_bad_response(resp):
                if resp.status >= 400 and resp.url.startswith(base_url):
                    path = resp.url[len(base_url):].split("?")[0]
                    if path not in EXPECTED_404:
                        report["failed_requests"].append(f"{resp.status} {path[:120]}")
            page.on("request", on_any_request)
            page.on("response", on_bad_response)
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))

            page.goto(base_url + "/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(800)
            counting_home = False

            report["home_transfer_bytes"] = home_bytes
            report["home_transfer_kb"] = round(home_bytes / 1024.0, 1)
            report["home_requests"] = home_reqs

            # Private and licensed data must never be in the public build (CLAUDE.md R1).
            report["private_in_dist"] = sorted(
                str(x.relative_to(dist_dir)) for x in dist_dir.rglob("*")
                if x.is_file() and (
                    "inbox_facts" in x.parts
                    or x.name == "tradify247.json"
                    or (x.parts[-3:-1] == ("data", "api") or "private" in x.parts and "api" in x.parts)
                )
            )
            ROUTES = all_routes((dist_dir / "index.html").read_text(encoding="utf-8"))

            def reset_perf():
                page.evaluate("() => { window.__edPerf.cls = 0; window.__edPerf.longTasks = []; window.__edPerf.maxLongTask = 0; }")

            def measure(view_name: str, action) -> None:
                if action is not None:
                    reset_perf()
                    action()
                missing = []
                for sel in FEATURES.get(view_name, []):
                    try:
                        page.wait_for_selector(sel, state="attached", timeout=FEATURE_TIMEOUT_MS)
                    except Exception:
                        missing.append(sel)
                page.wait_for_timeout(SETTLE_MS)
                perf = page.evaluate("() => window.__edPerf")
                page.evaluate(axe_js)
                axe_sum = summarize_axe(page.evaluate("async () => await axe.run(document)"))
                report["views"][view_name] = {
                    "cls": round(perf.get("cls", 0.0), 4),
                    "long_tasks": perf.get("longTasks", []),
                    "max_long_task_ms": perf.get("maxLongTask", 0),
                    "missing_features": missing,
                    "axe": axe_sum,
                    "page_errors": list(page_errors),
                }
                page_errors.clear()

            tabs = page.locator('[role="tab"][data-tab]')
            tab_names = [tabs.nth(i).get_attribute("data-tab") for i in range(tabs.count())]
            for idx, tab_name in enumerate(tab_names):
                if idx == 0:
                    measure(tab_name, None)  # measured from the first load
                else:
                    measure(tab_name, lambda t=tab_name: page.click(f'.ptab[data-tab="{t}"]'))
                for step_name, kind, target in SUB_STEPS.get(tab_name, []):
                    if kind == "sub":
                        act = lambda t=tab_name, g=target: page.click(f'.stab[data-parent="{t}"][data-sub="{g}"]')
                    elif kind == "sub2":
                        act = lambda g=target: page.click('.stab[data-parent="{}"][data-sub="{}"]'.format(*g.split(":")))
                    elif kind == "click":
                        act = lambda g=target: page.click(g)
                    else:
                        act = lambda g=target: page.evaluate(f"document.querySelector({json.dumps(g)}).scrollIntoView()")
                    measure(step_name, act)
                    if kind == "click":
                        page.keyboard.press("Escape")

            # design tokens must reach the built page (tokens.css used to be missing from dist)
            report["tokens"] = page.evaluate("""() => { const cs = getComputedStyle(document.documentElement);
              return Object.fromEntries(['--data-up', '--data-down', '--accent'].map(k => [k, cs.getPropertyValue(k).trim()])); }""")

            # in-page address changes
            report["hash_routes"] = {}
            for h, want in ROUTES.items():
                page.evaluate(f"location.hash = {json.dumps(h)}")
                page.wait_for_timeout(400)
                got = page.evaluate("[...document.querySelectorAll('section.panel')].filter(s => !s.hidden).map(s => s.id)")
                report["hash_routes"]["change " + h] = {"want": want, "got": got}

            # Every scheme in the menu, on the first tab (T28). Ends on navy, the default light scheme.
            tabs.nth(0).click()
            page.wait_for_timeout(200)
            toggle = page.locator("#theme-toggle")
            if toggle.count() > 0:
                for sid in ("sapphire", "nocturne", "petrol", "mensura", "navy"):
                    toggle.click()
                    page.wait_for_timeout(150)
                    item = page.locator(f'#theme-menu button[data-scheme="{sid}"]')
                    if item.count() == 0:
                        report["scheme_axe"][sid] = None
                        continue
                    item.click()
                    page.wait_for_timeout(250)
                    report["scheme_axe"][sid] = summarize_axe(page.evaluate("async () => await axe.run(document)"))
                report["dark_theme"] = report["scheme_axe"].get("sapphire") or {}

            ctx.close()

            # 1b. Fresh loads of shared links
            for h, want in ROUTES.items():
                f_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                f_page = f_ctx.new_page()
                f_page.goto(base_url + "/index.html" + h, wait_until="networkidle", timeout=30000)
                f_page.wait_for_timeout(600)
                got = f_page.evaluate("[...document.querySelectorAll('section.panel')].filter(s => !s.hidden).map(s => s.id)")
                report["hash_routes"]["load " + h] = {"want": want, "got": got}
                f_ctx.close()

            # 2. Tabula standalone
            t_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            t_page = t_ctx.new_page()
            t_page.add_init_script(PERF_INIT_JS)
            t_errors = []
            t_page.on("pageerror", lambda exc: t_errors.append(str(exc)))
            t_page.goto(base_url + "/tabula/index.html", wait_until="networkidle", timeout=30000)
            t_page.wait_for_timeout(600)
            t_perf = t_page.evaluate("() => window.__edPerf")
            t_page.evaluate(axe_js)
            t_axe = summarize_axe(t_page.evaluate("async () => await axe.run(document)"))
            report["tabula"] = {
                "cls": round(t_perf.get("cls", 0.0), 4),
                "max_long_task_ms": t_perf.get("maxLongTask", 0),
                "axe": t_axe,
                "page_errors": t_errors,
            }
            t_ctx.close()

            # 3. Mobile 390x844
            m_ctx = browser.new_context(
                viewport={"width": MOBILE_W, "height": MOBILE_H},
                is_mobile=True,
                has_touch=True,
            )
            m_page = m_ctx.new_page()
            m_page.add_init_script(PERF_INIT_JS)
            m_errors = []
            m_page.on("pageerror", lambda exc: m_errors.append(str(exc)))
            m_page.goto(base_url + "/", wait_until="networkidle", timeout=30000)
            m_page.wait_for_timeout(700)
            mobile_info = m_page.evaluate(
                """() => {
                  const vw = window.innerWidth;
                  const vh = window.innerHeight;
                  const sw = document.documentElement.scrollWidth;
                  const candidates = document.querySelectorAll('.ticker-strip, .kpi-grid, [data-market-visible]');
                  let marketVisible = false;
                  for (const el of candidates) {
                    const r = el.getBoundingClientRect();
                    if (r.height > 10 && r.top < vh && r.bottom > 0 && (el.innerText || '').trim().length > 0) {
                      marketVisible = true;
                      break;
                    }
                  }
                  return { viewportWidth: vw, scrollWidth: sw, marketVisible, overflow: sw > vw };
                }"""
            )
            mobile_info["page_errors"] = m_errors
            report["mobile"] = mobile_info
            m_ctx.close()

            # 4. Break-UI 320px worst-case fixtures
            b_ctx = browser.new_context(viewport={"width": 320, "height": 700})
            b_page = b_ctx.new_page()
            b_errors = []
            b_page.on("pageerror", lambda exc: b_errors.append(str(exc)))
            b_page.goto(base_url + "/", wait_until="networkidle", timeout=30000)
            b_page.wait_for_timeout(500)
            b_res = b_page.evaluate(BREAK_UI_SCRIPT)
            b_res["page_errors"] = b_errors
            b_res["overflow"] = b_res["scrollWidth"] > b_res["clientWidth"]
            report["break_ui"] = b_res
            b_ctx.close()

            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    # Evaluate gates
    failures = []
    warnings = []
    sg = check_schemes(REPO_ROOT / "site" / "src" / "tokens.css", REPO_ROOT / "site" / "src" / "app.js")
    report["scheme_gate"] = sg
    failures.extend(f"scheme: {m}" for m in sg["failures"])
    warnings.extend(f"scheme: {m}" for m in sg["warnings"])
    for sid, r in report.get("scheme_axe", {}).items():
        if r is None:
            failures.append(f"scheme {sid} is missing from the theme menu")
            continue
        c, se = r["by_impact"].get("critical", 0), r["by_impact"].get("serious", 0)
        if c or se:
            failures.append(f"scheme:{sid} axe critical={c} serious={se}")
    for u in sorted(set(report.get("offsite_requests", []))):
        failures.append(f"request to another host: {u}")
    for r in sorted(set(report.get("failed_requests", []))):
        failures.append(f"failed request: {r}")
    for leak in report.get("private_in_dist", []):
        failures.append(f"private or licensed file in the public build: {leak}")
    for k, v in report.get("tokens", {}).items():
        if not v:
            failures.append(f"design token {k} is not defined on the built page")
    for route, r in report.get("hash_routes", {}).items():
        if r["got"] != [r["want"]]:
            failures.append(f"route {route} opened {r['got']}, expected {r['want']}")
    if report["home_transfer_bytes"] > MAX_HOME_TRANSFER_BYTES:
        failures.append(
            f"home_transfer_kb {report['home_transfer_kb']} > {MAX_HOME_TRANSFER_BYTES // 1024} KB"
        )
    for name, v in report["views"].items():
        crit = v["axe"]["by_impact"].get("critical", 0)
        ser = v["axe"]["by_impact"].get("serious", 0)
        if crit > 0 or ser > 0:
            failures.append(f"view:{name} axe critical={crit} serious={ser}")
        if v["cls"] >= MAX_CLS:
            failures.append(f"view:{name} cls={v['cls']} >= {MAX_CLS}")
        if v["missing_features"]:
            failures.append(f"view:{name} did not render {', '.join(v['missing_features'])}")
        lt = v["max_long_task_ms"]
        if lt > MAX_LONG_TASK_MS:
            ceiling, reason = LONG_TASK_EXCEPTIONS.get(name, (MAX_LONG_TASK_MS, ""))
            if lt > ceiling:
                failures.append(f"view:{name} max_long_task_ms={lt} > {ceiling}")
            else:
                warnings.append(f"view:{name} long task {lt} ms (over {MAX_LONG_TASK_MS}, under the {ceiling} ms ceiling: {reason})")
        if v["page_errors"]:
            failures.append(f"view:{name} page_errors={len(v['page_errors'])}")

    if report["dark_theme"]:
        dc = report["dark_theme"]["by_impact"].get("critical", 0)
        ds = report["dark_theme"]["by_impact"].get("serious", 0)
        if dc > 0 or ds > 0:
            failures.append(f"dark_theme axe critical={dc} serious={ds}")

    tc = report["tabula"]["axe"]["by_impact"].get("critical", 0)
    ts = report["tabula"]["axe"]["by_impact"].get("serious", 0)
    if tc > 0 or ts > 0:
        failures.append(f"tabula axe critical={tc} serious={ts}")
    if report["tabula"]["max_long_task_ms"] > LONG_TASK_EXCEPTIONS["markets"][0]:
        failures.append(f"tabula max_long_task_ms={report['tabula']['max_long_task_ms']} > {LONG_TASK_EXCEPTIONS['markets'][0]}")
    if report["tabula"]["cls"] >= MAX_CLS:
        failures.append(f"tabula cls={report['tabula']['cls']} >= {MAX_CLS}")
    if report["tabula"]["page_errors"]:
        failures.append(f"tabula page_errors={len(report['tabula']['page_errors'])}")

    if report["mobile"].get("overflow"):
        failures.append(
            f"mobile scrollWidth={report['mobile'].get('scrollWidth')} > {MOBILE_W}"
        )
    if not report["mobile"].get("marketVisible"):
        failures.append("mobile market data not visible above the fold")

    if report["break_ui"].get("overflow") or report["break_ui"].get("page_errors"):
        failures.append(
            f"break_ui overflow={report['break_ui'].get('overflow')} errors={len(report['break_ui'].get('page_errors', []))}"
        )

    report["warnings"] = warnings
    report["failures"] = failures
    report["passed"] = len(failures) == 0
    return report


def format_markdown(report: dict) -> str:
    lines = [
        "# Site Quality Report",
        "",
        f"- **Home transfer:** {report['home_transfer_kb']} KB ({report['home_requests']} requests)",
        f"- **Mobile (390×844):** scrollWidth={report['mobile'].get('scrollWidth')} (overflow={report['mobile'].get('overflow')}), marketVisible={report['mobile'].get('marketVisible')}",
        f"- **Break-UI (320px):** overflow={report['break_ui'].get('overflow')}, errors={len(report['break_ui'].get('page_errors', []))}",
        f"- **Gate status:** {'PASS' if report['passed'] else 'FAIL'}",
        "",
        f"- **Links:** {sum(1 for r in report.get('hash_routes', {}).values() if r['got'] == [r['want']])} of {len(report.get('hash_routes', {}))} open the right tab",
        "",
        "| View | Renders | CLS | Long tasks (ms) | Axe Critical | Axe Serious | Axe Total Elements |",
        "|---|---|---:|---|---:|---:|---:|",
    ]
    for name, v in report["views"].items():
        bi = v["axe"]["by_impact"]
        renders = "yes" if not v.get("missing_features") else "NO: " + ", ".join(v["missing_features"])
        lts = ", ".join(str(x) for x in v.get("long_tasks", [])) or "none"
        lines.append(
            f"| `{name}` | {renders} | {v['cls']} | {lts} | {bi.get('critical', 0)} | {bi.get('serious', 0)} | {v['axe']['element_count']} |"
        )
    tbi = report["tabula"]["axe"]["by_impact"]
    lines.append(
        f"| `tabula` | — | {report['tabula']['cls']} | {report['tabula']['max_long_task_ms']} | {tbi.get('critical', 0)} | {tbi.get('serious', 0)} | {report['tabula']['axe']['element_count']} |"
    )
    if report["dark_theme"]:
        dbi = report["dark_theme"]["by_impact"]
        lines.append(
            f"| `dark_theme` | — | — | — | {dbi.get('critical', 0)} | {dbi.get('serious', 0)} | {report['dark_theme']['element_count']} |"
        )
    if report.get("warnings"):
        lines.extend(["", "## Warnings (allowed, with reasons)", *[f"- {w}" for w in report["warnings"]]])
    if report["failures"]:
        lines.extend(["", "## Failures", *[f"- {f}" for f in report["failures"]]])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Energy Desk site quality harness")
    parser.add_argument("--baseline", help="Write baseline JSON to this path and exit 0")
    parser.add_argument("--output", default="reports/site_quality.json", help="Output JSON path")
    parser.add_argument("--summary", default="reports/site_quality.md", help="Output Markdown summary path")
    args = parser.parse_args()

    if not AXE_PATH.is_file():
        print(f"Missing vendored axe-core at {AXE_PATH}", file=sys.stderr)
        return 2
    axe_js = AXE_PATH.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="ed_quality_") as tmp:
        dist_dir = copy_and_build(Path(tmp))
        report = run_audit(dist_dir, axe_js)

    out_path = REPO_ROOT / (args.baseline or args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = format_markdown(report)
    if not args.baseline:
        sum_path = REPO_ROOT / args.summary
        sum_path.parent.mkdir(parents=True, exist_ok=True)
        sum_path.write_text(md, encoding="utf-8")

    print(md)
    if args.baseline:
        return 0
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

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

REPO_ROOT = Path(__file__).resolve().parent.parent
AXE_PATH = REPO_ROOT / "tools" / "vendor" / "axe.min.js"

MAX_HOME_TRANSFER_BYTES = 1500 * 1024  # 1,500 KB
MAX_CLS = 0.1
MAX_LONG_TASK_MS = 50
MOBILE_W, MOBILE_H = 390, 844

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
        "tabula": {},
        "mobile": {},
        "break_ui": {},
        "failures": [],
    }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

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
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))

            page.goto(base_url + "/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(800)
            counting_home = False

            report["home_transfer_bytes"] = home_bytes
            report["home_transfer_kb"] = round(home_bytes / 1024.0, 1)
            report["home_requests"] = home_reqs

            tabs = page.locator('[role="tab"][data-tab]')
            tab_count = tabs.count()
            tab_names = [tabs.nth(i).get_attribute("data-tab") for i in range(tab_count)]

            for idx, tab_name in enumerate(tab_names):
                if idx > 0:
                    page.evaluate("() => { window.__edPerf.cls = 0; window.__edPerf.longTasks = []; window.__edPerf.maxLongTask = 0; }")
                    tabs.nth(idx).click()
                    page.wait_for_timeout(600)

                perf = page.evaluate("() => window.__edPerf")
                page.evaluate(axe_js)
                axe_raw = page.evaluate("async () => await axe.run(document)")
                axe_sum = summarize_axe(axe_raw)
                report["views"][tab_name] = {
                    "cls": round(perf.get("cls", 0.0), 4),
                    "long_tasks": perf.get("longTasks", []),
                    "max_long_task_ms": perf.get("maxLongTask", 0),
                    "axe": axe_sum,
                    "page_errors": list(page_errors),
                }
                page_errors.clear()

            # Check Nocturne dark theme on first tab
            tabs.nth(0).click()
            page.wait_for_timeout(200)
            toggle = page.locator("#theme-toggle")
            if toggle.count() > 0:
                toggle.click()
                page.wait_for_timeout(250)
                axe_dark = page.evaluate("async () => await axe.run(document)")
                report["dark_theme"] = summarize_axe(axe_dark)
                toggle.click()  # restore light theme

            ctx.close()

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
        if v["max_long_task_ms"] > MAX_LONG_TASK_MS:
            failures.append(f"view:{name} max_long_task_ms={v['max_long_task_ms']} > {MAX_LONG_TASK_MS}")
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
        "| View | CLS | Max Long Task (ms) | Axe Critical | Axe Serious | Axe Total Elements |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, v in report["views"].items():
        bi = v["axe"]["by_impact"]
        lines.append(
            f"| `{name}` | {v['cls']} | {v['max_long_task_ms']} | {bi.get('critical', 0)} | {bi.get('serious', 0)} | {v['axe']['element_count']} |"
        )
    tbi = report["tabula"]["axe"]["by_impact"]
    lines.append(
        f"| `tabula` | {report['tabula']['cls']} | {report['tabula']['max_long_task_ms']} | {tbi.get('critical', 0)} | {tbi.get('serious', 0)} | {report['tabula']['axe']['element_count']} |"
    )
    if report["dark_theme"]:
        dbi = report["dark_theme"]["by_impact"]
        lines.append(
            f"| `dark_theme` | — | — | {dbi.get('critical', 0)} | {dbi.get('serious', 0)} | {report['dark_theme']['element_count']} |"
        )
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

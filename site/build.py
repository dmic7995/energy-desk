#!/usr/bin/env python3
"""Build site/dist/ using an explicit ALLOWLIST (§2.10).
Private newsletter facts (data/news/inbox_facts/), secrets, drafts, and
Tradify247 (unless opted in via INCLUDE_TRADIFY247=1 per R4) are NEVER copied
into a public build. Also indexes prepared brief PDFs and workbooks into
site/dist/data/briefs/index.json for direct download links."""
import glob
import json
import os
import re
import shutil
from datetime import datetime, timezone

PUBLIC_DATA_ALLOWLIST = [
    "data/manifest.json",
    "data/summary.json",
    "data/setups.json",
    "data/cpi.csv",
    "data/stocks.json",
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
    "data/runs/task-runs.jsonl",
]

PUBLIC_DIR_ALLOWLIST = [
    "data/bars",
    "data/intraday",  # present in Actions cache / local builds when rebuilt nightly
    "data/briefs/pdf",
    "data/briefs/html",
    "data/briefs/charts",
    "data/briefs/data",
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
    with open(dist_tabula_index, "w", encoding="utf-8") as f:
        f.write(html)


def build_briefs_index(dist: str, include_workbooks: bool) -> None:
    files = []
    statuses = {}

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
        files.append({
            "ticker": tk,
            "kind": "Mensura Stock Brief",
            "name": name,
            "date": datetime.fromtimestamp(os.path.getmtime(htm), timezone.utc).strftime("%Y-%m-%d"),
            "bytes": os.path.getsize(htm),
            "href": f"./data/briefs/html/{name}",
        })

    for pdf in sorted(glob.glob("data/briefs/pdf/*.pdf"), reverse=True):
        name = os.path.basename(pdf)
        m = re.match(r"^([A-Z0-9.:-]+)[_-]", name, re.I)
        tk = m.group(1).upper() if m else os.path.splitext(name)[0].upper()
        dm = re.search(r"(20\d{2}[-_]?\d{2}[-_]?\d{2}|\d{6})", name)
        files.append({
            "ticker": tk,
            "kind": "PDF Brief",
            "name": name,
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

    out = os.path.join(dist, "data/briefs/index.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "files": files,
            "statuses": statuses,
        }, f, indent=2)


def main():
    dist = "site/dist"
    if os.path.exists(dist):
        shutil.rmtree(dist)
    os.makedirs(dist, exist_ok=True)

    for root_file in ("site/src/index.html", "site/src/styles.css", "site/src/app.js"):
        if os.path.exists(root_file):
            shutil.copy2(root_file, os.path.join(dist, os.path.basename(root_file)))

    # Stamp cache-busting query string on styles.css & app.js so Safari never serves stale JS
    dist_idx = os.path.join(dist, "index.html")
    if os.path.exists(dist_idx):
        ver = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        with open(dist_idx, "r", encoding="utf-8") as f:
            idx_html = f.read()
        idx_html = idx_html.replace('href="./styles.css"', f'href="./styles.css?v={ver}"')
        idx_html = idx_html.replace('src="./app.js"', f'src="./app.js?v={ver}"')
        with open(dist_idx, "w", encoding="utf-8") as f:
            f.write(idx_html)

    for src in ("site/src/tracker", "site/src/tabula", "site/src/launcher", "site/src/status"):
        if os.path.exists(src):
            shutil.copytree(src, os.path.join(dist, os.path.basename(src)))

    inject_tabula_adapter(os.path.join(dist, "tabula", "index.html"))

    for rel in PUBLIC_DATA_ALLOWLIST:
        if os.path.exists(rel):
            dst = os.path.join(dist, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(rel, dst)

    for rel_dir in PUBLIC_DIR_ALLOWLIST:
        if os.path.isdir(rel_dir):
            shutil.copytree(rel_dir, os.path.join(dist, rel_dir), dirs_exist_ok=True)

    include_wb = os.environ.get("INCLUDE_WORKBOOKS", "1") == "1"
    build_briefs_index(dist, include_workbooks=include_wb)

    if os.environ.get("INCLUDE_TRADIFY247") == "1" and os.path.exists("data/lists/tradify247.json"):
        dst = os.path.join(dist, "data/lists/tradify247.json")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2("data/lists/tradify247.json", dst)

    print(f"Built unified Energy Desk site in {dist}")


if __name__ == "__main__":
    main()

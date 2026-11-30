#!/usr/bin/env python3
"""Build site/dist/ using an explicit ALLOWLIST (§2.10).
Private newsletter facts, drafts, secrets, and Tradify247 (unless explicitly
opted in via INCLUDE_TRADIFY247=1 per R4) are NEVER copied into a public build."""
import os
import shutil

PUBLIC_DATA_ALLOWLIST = [
    "data/manifest.json",
    "data/summary.json",
    "data/setups.json",
    "data/cpi.csv",
    "data/stocks.json",
    "data/live/quotes.json",
    "data/coverage/coverage.json",
    "data/recon/recon.json",
    "data/recon/cashflow.json",
]

PUBLIC_DIR_ALLOWLIST = [
    "data/bars",
    "data/intraday",  # present in Actions cache / local builds when rebuilt nightly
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


def main():
    dist = "site/dist"
    if os.path.exists(dist):
        shutil.rmtree(dist)
    os.makedirs(dist, exist_ok=True)

    root_index = "site/src/index.html"
    if os.path.exists(root_index):
        shutil.copy2(root_index, os.path.join(dist, "index.html"))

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

    if os.environ.get("INCLUDE_TRADIFY247") == "1" and os.path.exists("data/lists/tradify247.json"):
        dst = os.path.join(dist, "data/lists/tradify247.json")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2("data/lists/tradify247.json", dst)

    print(f"Built allowlisted site in {dist}")


if __name__ == "__main__":
    main()

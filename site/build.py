#!/usr/bin/env python3
"""Build site/dist/ using an explicit ALLOWLIST (§2.10).
Private newsletter facts, drafts, secrets, and Tradify247 (unless opted in)
are NEVER copied into a public site build."""
import os, shutil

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

    for rel in PUBLIC_DATA_ALLOWLIST:
        if os.path.exists(rel):
            dst = os.path.join(dist, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(rel, dst)

    print(f"Built allowlisted site in {dist}")

if __name__ == "__main__":
    main()

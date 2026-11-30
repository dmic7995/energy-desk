#!/usr/bin/env python3
"""Step 7 side-by-side verifier (§5): compare old Tabula exports vs new GitHub Actions outputs."""
import argparse, json, sys

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--old-summary", required=True)
    p.add_argument("--new-summary", required=True)
    p.add_argument("--old-stocks", required=True)
    p.add_argument("--new-stocks", required=True)
    args = p.parse_args()

    old_s, new_s = load_json(args.old_summary), load_json(args.new_summary)
    old_k, new_k = load_json(args.old_stocks), load_json(args.new_stocks)

    diffs = []
    for key in sorted(set(old_s.keys()) | set(new_s.keys())):
        o, n = old_s.get(key), new_s.get(key)
        if not isinstance(o, dict) or not isinstance(n, dict):
            continue
        if o.get("close") != n.get("close") or o.get("date") != n.get("date"):
            diffs.append({"series": key, "old": {"date": o.get("date"), "close": o.get("close")}, "new": {"date": n.get("date"), "close": n.get("close")}})

    old_tks = {s["ticker"] for s in old_k.get("stocks", [])}
    new_tks = {s["ticker"] for s in new_k.get("stocks", [])}
    stock_diff = {"missing_in_new": sorted(old_tks - new_tks), "extra_in_new": sorted(new_tks - old_tks)}

    report = {"close_diffs": diffs, "stocklist_diff": stock_diff, "ok": (not diffs and not stock_diff["missing_in_new"] and not stock_diff["extra_in_new"])}
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["ok"] else 1)

if __name__ == "__main__":
    main()

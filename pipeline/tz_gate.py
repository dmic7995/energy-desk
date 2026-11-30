#!/usr/bin/env python3
"""Timezone gate for UTC GitHub Actions crons targeting America/New_York."""
import argparse, sys
from datetime import datetime
from zoneinfo import ZoneInfo

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--at", help="Target HH:MM in local tz")
    p.add_argument("--between", help="Window HH:MM-HH:MM in local tz")
    p.add_argument("--tz", default="America/New_York")
    p.add_argument("--window", type=int, default=15, help="Allowed +/- minutes around --at")
    args = p.parse_args()

    now = datetime.now(ZoneInfo(args.tz))
    cur_min = now.hour * 60 + now.minute

    if args.at:
        hh, mm = map(int, args.at.split(":"))
        target = hh * 60 + mm
        ok = abs(cur_min - target) <= args.window
    elif args.between:
        s, e = args.between.split("-")
        sh, sm = map(int, s.split(":"))
        eh, em = map(int, e.split(":"))
        ok = (sh * 60 + sm) <= cur_min <= (eh * 60 + em)
    else:
        ok = True

    print(f"tz_gate: now={now.isoformat()} ok={ok}")
    sys.exit(0 if ok else 78)

if __name__ == "__main__":
    main()

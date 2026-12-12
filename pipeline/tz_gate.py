#!/usr/bin/env python3
"""Timezone gate for UTC GitHub Actions crons targeting America/New_York.

GitHub often starts scheduled runs hours late, so a narrow window around one time misses most days.
Modes:
  --at HH:MM [--window M]        within M minutes of a time (old behaviour)
  --between HH:MM-HH:MM          inside a window (may cross midnight, e.g. 17:40-09:00)
  --once-per-session FILE        with --between: pass only if this session has not run yet; the session is
                                 the date on which the window opened. Record success with --mark FILE.
  --soft                         never fail: write ok=true/false to $GITHUB_OUTPUT and exit 0, so a skipped
                                 run is not reported as a failed run (exit 78 used to mark every skip red).
"""
import argparse
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def _mins(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def session_date(now: datetime, start: int, end: int) -> str:
    """Date the window opened: today if past the start, else yesterday (for windows crossing midnight)."""
    cur = now.hour * 60 + now.minute
    if start > end and cur <= end:
        return (now.date() - timedelta(days=1)).isoformat()
    return now.date().isoformat()


def in_window(now: datetime, start: int, end: int) -> bool:
    cur = now.hour * 60 + now.minute
    return start <= cur <= end if start <= end else (cur >= start or cur <= end)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--at", help="Target HH:MM in local tz")
    p.add_argument("--between", help="Window HH:MM-HH:MM in local tz (may cross midnight)")
    p.add_argument("--tz", default="America/New_York")
    p.add_argument("--window", type=int, default=15, help="Allowed +/- minutes around --at")
    p.add_argument("--once-per-session", metavar="FILE")
    p.add_argument("--mark", metavar="FILE", help="Record that this session ran (use after a successful run)")
    p.add_argument("--soft", action="store_true")
    a = p.parse_args(argv)
    now = datetime.now(ZoneInfo(a.tz))

    if a.mark:
        s, e = (a.between or "00:00-23:59").split("-")
        if not in_window(now, _mins(s), _mins(e)):  # a manual run outside the window must not use up tonight's session
            print(f"tz_gate: {now.isoformat()} is outside {a.between}; session not marked")
            return 0
        os.makedirs(os.path.dirname(a.mark) or ".", exist_ok=True)
        with open(a.mark, "w") as f:
            f.write(session_date(now, _mins(s), _mins(e)) + "\n")
        print(f"tz_gate: marked session {open(a.mark).read().strip()} in {a.mark}")
        return 0

    reason = ""
    if a.at:
        ok = abs(now.hour * 60 + now.minute - _mins(a.at)) <= a.window
    elif a.between:
        s, e = a.between.split("-")
        start, end = _mins(s), _mins(e)
        ok = in_window(now, start, end)
        if ok and a.once_per_session:
            sess = session_date(now, start, end)
            done = open(a.once_per_session).read().strip() if os.path.exists(a.once_per_session) else ""
            if done == sess:
                ok, reason = False, f" (session {sess} already ran)"
    else:
        ok = True

    print(f"tz_gate: now={now.isoformat()} ok={ok}{reason}")
    if a.soft:
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as f:
                f.write(f"ok={'true' if ok else 'false'}\n")
        return 0
    return 0 if ok else 78


if __name__ == "__main__":
    sys.exit(main())

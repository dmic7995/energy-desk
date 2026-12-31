#!/usr/bin/env python3
"""Email the morning liquidity brief to the desk's readers.

    python -m pipeline.liquidity.mail            # sends data/liquidity/brief/latest.* once per day
    python -m pipeline.liquidity.mail --force    # send again today
    python -m pipeline.liquidity.mail --dry-run  # build the message, send nothing

Settings come from GitHub Actions secrets only (never from files in the repo):
  LIQUIDITY_BRIEF_TO   recipients, separated by commas, semicolons or new lines (sent as Bcc, so readers do not see each other)
  MAIL_USERNAME        the sending account (for Gmail, the full address)
  MAIL_APP_PASSWORD    an app password for that account (Gmail: Google Account > Security > App passwords)
  MAIL_SMTP_HOST       optional, default smtp.gmail.com
  MAIL_SMTP_PORT       optional, default 465 (SSL)
  MAIL_FROM            optional display sender, default MAIL_USERNAME

Addresses are never printed or written: the log and data/liquidity/brief/sent.json keep only a count.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
BRIEF = ROOT / "data" / "liquidity" / "brief"
SENT = BRIEF / "sent.json"
CT = ZoneInfo("America/Chicago")


def recipients(raw: str) -> list:
    out = []
    for a in re.split(r"[,;\s]+", raw or ""):
        a = a.strip()
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", a) and a.lower() not in (x.lower() for x in out):
            out.append(a)
    return out


def build_message(brief: dict, html_body: str, sender: str, to: list) -> EmailMessage:
    m = EmailMessage()
    day = dt.date.fromisoformat(brief["date"])
    m["Subject"] = f"Liquidity brief — {day.strftime('%a %b %-d')}"
    m["From"] = sender
    m["To"] = sender
    m["Bcc"] = ", ".join(to)
    m["Date"] = formatdate(localtime=False)
    m["Message-ID"] = make_msgid(domain="energy-desk.local")
    m.set_content(brief["markdown"])
    m.add_alternative(html_body, subtype="html")
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    brief = json.loads((BRIEF / "latest.json").read_text())
    html_body = (BRIEF / "latest.html").read_text()
    now = dt.datetime.now(CT).date()
    today = now.isoformat()
    sys.path.insert(0, str(ROOT))
    from pipeline.liquidity.liq_calendar import is_bday
    if not is_bday(now) and not a.force:
        print(f"SKIP: {today} is not a Fedwire business day (weekend or Federal Reserve holiday); no email")
        return 0
    if brief["date"] != today:
        print(f"FAIL: latest brief is for {brief['date']}, not today {today}; build it first")
        return 1
    sent = json.loads(SENT.read_text()) if SENT.exists() else {}
    if today in sent and not a.force:
        print(f"already sent today at {sent[today]['sent_at']} to {sent[today]['recipients']} recipients; use --force to send again")
        return 0
    to = recipients(os.environ.get("LIQUIDITY_BRIEF_TO", ""))
    user = (os.environ.get("MAIL_USERNAME") or "").strip()
    pwd = (os.environ.get("MAIL_APP_PASSWORD") or "").strip()
    missing = [k for k, v in (("LIQUIDITY_BRIEF_TO", to), ("MAIL_USERNAME", user), ("MAIL_APP_PASSWORD", pwd)) if not v]
    if missing and not a.dry_run:
        print("SKIP: email secrets not set: " + ", ".join(missing) + " (the brief is still on the desk at #liquidity)")
        return 0
    sender = os.environ.get("MAIL_FROM") or user or "energy-desk@localhost"
    msg = build_message(brief, html_body, sender, to or ["reader@example.com"])
    if a.dry_run:
        print(f"dry run: subject {msg['Subject']!r}, {len(to)} recipients, {len(html_body):,} bytes of HTML")
        return 0
    host = os.environ.get("MAIL_SMTP_HOST") or "smtp.gmail.com"
    port = int(os.environ.get("MAIL_SMTP_PORT") or 465)
    ctx = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=60) as s:
                s.login(user, pwd)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=60) as s:
                s.starttls(context=ctx)
                s.login(user, pwd)
                s.send_message(msg)
    except smtplib.SMTPRecipientsRefused as e:
        print(f"FAIL: SMTP refused {len(getattr(e, 'recipients', {}) or {})} of {len(to)} recipients (addresses not printed)")
        return 1
    except (smtplib.SMTPException, OSError) as e:
        code = getattr(e, "smtp_code", None)
        print(f"FAIL: SMTP {type(e).__name__}" + (f" (code {code})" if code else "") + " - details not printed, they can contain addresses")
        return 1
    sent[today] = {"sent_at": dt.datetime.now(CT).isoformat(timespec="minutes"), "recipients": len(to), "subject": msg["Subject"]}
    SENT.write_text(json.dumps(dict(sorted(sent.items())[-60:]), indent=1))
    print(f"sent {msg['Subject']!r} to {len(to)} recipients")
    return 0


if __name__ == "__main__":
    sys.exit(main())

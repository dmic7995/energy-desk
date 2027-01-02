#!/usr/bin/env python3
"""Colour-scheme gate for site/src/tokens.css (T28, PR #53 fix).

Axe checks contrast only. This gate also checks colour meaning: on this desk red and green
mean down and up, so a brand colour (accent, gilt, rule) must sit far from --data-up and
--data-down, and --warn must not look like the brand accent.

Checks for every scheme listed in app.js SCHEMES:
  1. text pairs  >= 4.5:1 on --bg, --surface and --surface-alt
  2. brand vs data  CIEDE2000 >= 15  (accent, gilt, rule  vs  data-up, data-down)
  3. warn vs accent CIEDE2000 >= 15
  4. schemes the library keeps off energy-desk are not offered
  5. the light and dark defaults are the tested ones (navy = Ivory, sapphire)
Schemes in KEPT are Daniel's house themes: their check-2/3 misses print as warnings.

Usage: python3 tools/scheme_gate.py  [--tokens PATH] [--app PATH] [--json]
Exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MIN_CONTRAST = 4.5
MIN_DE = 15.0
DEFAULTS = {"light": "navy", "dark": "sapphire"}
# ai-skills-library docs/color-schemes.md: not for energy-desk (red/green accents mean down/up there,
# Green/Bordeaux is not for charts, Black/Orange is for posters).
AVOID = {"green", "black", "cognac", "emerald", "ruby", "amethyst", "ocean"}
KEPT = {
    "mensura": "house theme kept selectable (accent is close to data-down)",
    "nocturne": "house theme kept selectable (warn equals accent)",
}
TEXT = ("ink", "muted", "accent", "data-up", "data-down", "ok", "warn", "bad")
GROUNDS = ("bg", "surface", "surface-alt")
BRAND = ("accent", "gilt", "rule")
DATA = ("data-up", "data-down")


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _lum(h):
    return sum(k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
               for k, x in zip((0.2126, 0.7152, 0.0722), _rgb(h)))


def contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _lab(h):
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in _rgb(h)]
    X = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047
    Y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    Z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883
    f = [t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in (X, Y, Z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def de2000(a, b):
    L1, a1, b1 = _lab(a)
    L2, a2, b2 = _lab(b)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1 = math.degrees(math.atan2(b1, a1p)) % 360
    h2 = math.degrees(math.atan2(b2, a2p)) % 360
    dL, dC = L2 - L1, C2p - C1p
    dh = 0 if C1p * C2p == 0 else (h2 - h1 if abs(h2 - h1) <= 180 else h2 - h1 - 360 if h2 > h1 else h2 - h1 + 360)
    dH = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lm, Cmp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hm = h1 + h2
    elif abs(h1 - h2) <= 180:
        hm = (h1 + h2) / 2
    else:
        hm = (h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hm - 30)) + 0.24 * math.cos(math.radians(2 * hm))
         + 0.32 * math.cos(math.radians(3 * hm + 6)) - 0.20 * math.cos(math.radians(4 * hm - 63)))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / math.sqrt(20 + (Lm - 50) ** 2)
    SC, SH = 1 + 0.045 * Cmp, 1 + 0.015 * Cmp * T
    RT = (-2 * math.sqrt(Cmp ** 7 / (Cmp ** 7 + 25 ** 7))
          * math.sin(math.radians(60 * math.exp(-(((hm - 275) / 25) ** 2)))))
    return math.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH))


def parse_blocks(css: str):
    """[(selectors, {token: value})] for every rule in tokens.css, in order."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        toks = dict(re.findall(r"--([\w-]+)\s*:\s*([^;]+);", body))
        if toks:
            out.append(([s.strip() for s in sel.split(",")], {k: v.strip() for k, v in toks.items()}))
    return out


def parse_schemes(app_js: str):
    """{id: mode} from app.js SCHEMES, in menu order."""
    return {m.group(1): m.group(2)
            for m in re.finditer(r"id:\s*'([\w-]+)',\s*mode:\s*'(light|dark)'", app_js)}


def resolve(blocks, scheme, mode):
    t = {}
    for sels, toks in blocks:
        if ":root" in sels:
            t.update(toks)
    for sels, toks in blocks:
        if f':root[data-theme="{mode}"]' in sels:
            t.update(toks)
    for sels, toks in blocks:
        if f':root[data-scheme="{scheme}"]' in sels:
            t.update(toks)
    return t


def is_hex(v):
    return bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", v or ""))


def check_schemes(tokens_path: Path, app_path: Path) -> dict:
    blocks = parse_blocks(tokens_path.read_text(encoding="utf-8"))
    app = app_path.read_text(encoding="utf-8")
    schemes = parse_schemes(app)
    failures, warnings, rows = [], [], {}
    if not schemes:
        failures.append("no SCHEMES list found in app.js")
    for sid in sorted(AVOID & schemes.keys()):
        failures.append(f"{sid}: the library keeps this scheme off energy-desk (docs/color-schemes.md)")
    for mode, want in DEFAULTS.items():
        m = re.search(rf"DEFAULT_{mode.upper()}\s*=\s*'([\w-]+)'", app)
        got = m.group(1) if m else None
        if got != want:
            failures.append(f"default {mode} scheme is {got!r}, expected {want!r}")
    for sid, mode in schemes.items():
        t = resolve(blocks, sid, mode)
        row = {"mode": mode, "min_contrast": None, "brand_vs_data": None, "warn_vs_accent": None}
        crs = []
        for fg in TEXT:
            for bg in GROUNDS:
                if is_hex(t.get(fg)) and is_hex(t.get(bg)):
                    c = contrast(t[fg], t[bg])
                    crs.append(c)
                    if c < MIN_CONTRAST:
                        failures.append(f"{sid}: --{fg} {t[fg]} on --{bg} {t[bg]} is {c:.2f}:1 (< {MIN_CONTRAST})")
                elif fg in ("ink", "muted", "accent"):
                    failures.append(f"{sid}: --{fg} or --{bg} is missing or not #RRGGBB")
        if is_hex(t.get("sub-active-fg")) and is_hex(t.get("sub-active-bg")):
            c = contrast(t["sub-active-fg"], t["sub-active-bg"])
            crs.append(c)
            if c < MIN_CONTRAST:
                failures.append(f"{sid}: active sub-tab text is {c:.2f}:1 (< {MIN_CONTRAST})")
        row["min_contrast"] = round(min(crs), 2) if crs else None
        meaning = []
        des = []
        for b in BRAND:
            for d in DATA:
                if is_hex(t.get(b)) and is_hex(t.get(d)):
                    de = de2000(t[b], t[d])
                    des.append(de)
                    if de < MIN_DE:
                        meaning.append(f"{sid}: --{b} {t[b]} is {de:.1f} CIEDE2000 from --{d} {t[d]} (< {MIN_DE:.0f}); it reads as a price move")
        row["brand_vs_data"] = round(min(des), 1) if des else None
        if is_hex(t.get("warn")) and is_hex(t.get("accent")):
            de = de2000(t["warn"], t["accent"])
            row["warn_vs_accent"] = round(de, 1)
            if de < MIN_DE:
                meaning.append(f"{sid}: --warn {t['warn']} is {de:.1f} CIEDE2000 from --accent {t['accent']} (< {MIN_DE:.0f}); a caution badge looks like the brand")
        if sid in KEPT:
            warnings.extend(f"{m} [kept: {KEPT[sid]}]" for m in meaning)
            if sid in DEFAULTS.values():
                failures.append(f"{sid}: a kept house theme cannot be a default")
        else:
            failures.extend(meaning)
        rows[sid] = row
    return {"schemes": rows, "failures": failures, "warnings": warnings, "passed": not failures}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tokens", default=str(REPO_ROOT / "site/src/tokens.css"))
    ap.add_argument("--app", default=str(REPO_ROOT / "site/src/app.js"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = check_schemes(Path(a.tokens), Path(a.app))
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"{'scheme':<10} {'mode':<5} {'min text':>9} {'brand-data dE':>14} {'warn-accent dE':>15}")
        for sid, row in r["schemes"].items():
            print(f"{sid:<10} {row['mode']:<5} {row['min_contrast']!s:>9} {row['brand_vs_data']!s:>14} {row['warn_vs_accent']!s:>15}")
        for w in r["warnings"]:
            print("WARN", w)
        for f in r["failures"]:
            print("FAIL", f)
        print("scheme gate:", "PASS" if r["passed"] else f"FAIL ({len(r['failures'])})")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

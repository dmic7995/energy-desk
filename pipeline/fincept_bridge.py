#!/usr/bin/env python3
"""Bridge to Fincept Terminal's Python analytics & data connector scripts.

Auto-discovers Fincept's scripts directory (local Mac clone, built .app bundle,
external SSD, or CI sparse checkout) and invokes scripts cleanly with isolated
PYTHONPATH so energy-desk, Tabula Mercatuum, and Breve Matutinum can pull
corporate fundamentals, peers, SEC filings, EIA energy series, and news
directly from Fincept without duplicating connector code.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_CANDIDATES = [
    Path.home() / "FinceptTerminal" / "fincept-qt" / "scripts",
    Path.home() / "FinceptTerminal" / "fincept-qt" / "build" / "macos-release" / "FinceptTerminal.app" / "Contents" / "MacOS" / "scripts",
    Path("/Volumes/DANIEL'S HD/FinceptTerminal/fincept-qt/scripts"),
    Path(__file__).resolve().parent.parent / ".fincept_scripts" / "fincept-qt" / "scripts",
    Path(__file__).resolve().parent.parent / ".fincept_scripts",
]


def find_scripts_dir() -> Optional[Path]:
    env_dir = os.environ.get("FINCEPT_SCRIPTS_DIR", "").strip()
    if env_dir:
        p = Path(env_dir).expanduser()
        if (p / "yfinance_data.py").exists():
            return p
        if (p / "fincept-qt" / "scripts" / "yfinance_data.py").exists():
            return p / "fincept-qt" / "scripts"
    for cand in DEFAULT_CANDIDATES:
        if (cand / "yfinance_data.py").exists():
            return cand
    return None


def find_python() -> str:
    env_py = os.environ.get("FINCEPT_PYTHON", "").strip()
    if env_py and Path(env_py).exists():
        return env_py
    local_venv = Path(__file__).resolve().parent.parent / ".venv" / "bin" / "python"
    if local_venv.exists():
        return str(local_venv)
    return sys.executable


def to_yahoo_symbol(ticker: str) -> str:
    tk = str(ticker).strip().upper()
    if tk.endswith(":CA"):
        return tk[:-3] + ".TO"
    if tk.endswith(":LN"):
        return tk[:-3] + ".L"
    return tk


def _parse_json_output(raw: str) -> Any:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Scan backwards for the last JSON object/array line
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if ln.startswith("{") or ln.startswith("["):
            try:
                return json.loads(ln)
            except json.JSONDecodeError:
                continue
    # Try slicing from first '{' or '['
    for ch in ("{", "["):
        idx = text.find(ch)
        if idx >= 0:
            try:
                return json.loads(text[idx:])
            except json.JSONDecodeError:
                pass
    return None


def run_fincept_script(
    script_name: str,
    args: List[str],
    timeout: int = 45,
    scripts_dir: Optional[Path] = None,
    stdin_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a Fincept script and return {'ok': bool, 'data': ..., 'error': ..., 'script': ...}."""
    sdir = scripts_dir or find_scripts_dir()
    if not sdir:
        return {
            "ok": False,
            "data": None,
            "error": "Fincept scripts directory not found (set FINCEPT_SCRIPTS_DIR or clone ~/FinceptTerminal).",
            "script": script_name,
        }
    script_path = sdir / script_name
    if not script_path.exists():
        return {
            "ok": False,
            "data": None,
            "error": f"Fincept script missing: {script_path}",
            "script": script_name,
        }

    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{sdir}{os.pathsep}{existing_pp}" if existing_pp else str(sdir)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("SEC_USER_AGENT", "EnergyDeskResearch/1.0 (dmic7995@users.noreply.github.com)")

    cmd = [find_python(), str(script_path), *args]
    try:
        proc = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            cwd=str(sdir),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "data": None, "error": f"Timed out after {timeout}s", "script": script_name}
    except Exception as exc:
        return {"ok": False, "data": None, "error": str(exc), "script": script_name}

    parsed = _parse_json_output(proc.stdout)
    if parsed is None:
        err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:400]
        return {"ok": False, "data": None, "error": err, "script": script_name}

    if isinstance(parsed, dict) and parsed.get("error") and not parsed.get("success", True):
        return {"ok": False, "data": parsed, "error": str(parsed.get("error")), "script": script_name}
    if isinstance(parsed, dict) and "error" in parsed and len(parsed) <= 4:
        return {"ok": False, "data": parsed, "error": str(parsed.get("error")), "script": script_name}

    return {"ok": True, "data": parsed, "error": None, "script": script_name}

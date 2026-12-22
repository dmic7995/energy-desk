#!/usr/bin/env python3
"""Find (or fetch) the ai-skills-library copy this repo is wired to, and resolve its chains.

    python3 pipeline/skills_lib.py path              # print the library path (clones it if missing)
    python3 pipeline/skills_lib.py verify            # check .agents/hierarchy.yml against the library
    python3 pipeline/skills_lib.py packet brief-quant --model claude [--json]

Search order: $SKILLS_LIB, ~/ai-skills-library, .cache/ai-skills-library. If none is a library
checkout, it is cloned into .cache/ai-skills-library (shallow, at `ref` from
.agents/skills-library.yml) with only the vendor submodules listed there. Cloning needs git access
to the private repo (gh auth on a laptop; SKILLS_LIB_TOKEN in CI).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

ROOT = Path(__file__).resolve().parent.parent
PIN = ROOT / ".agents" / "skills-library.yml"
CACHE = ROOT / ".cache" / "ai-skills-library"


def pin() -> Dict[str, Any]:
    return yaml.safe_load(PIN.read_text()) if PIN.exists() else {"repo": "dmic7995/ai-skills-library", "ref": "main", "submodules": []}


def _is_lib(p: Path) -> bool:
    return (p / "tools" / "resolve_chain.py").is_file() and (p / "hierarchy" / "hierarchy.yml").is_file()


def _git(args: List[str], cwd: Optional[Path] = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def ensure_submodules(lib: Path, cfg: Dict[str, Any]) -> None:
    for sub in cfg.get("submodules") or []:
        d = lib / sub
        if d.is_dir() and any(d.iterdir()):
            continue
        if (lib / ".git").exists():
            _git(["submodule", "update", "--init", "--depth", "1", sub], cwd=lib)


def find_library(fetch: bool = True) -> Path:
    cfg = pin()
    cands = [os.environ.get("SKILLS_LIB"), str(Path.home() / "ai-skills-library"), str(CACHE)]
    for c in cands:
        if c and _is_lib(Path(c).expanduser()):
            lib = Path(c).expanduser().resolve()
            ensure_submodules(lib, cfg)
            return lib
    if not fetch:
        raise SystemExit("ai-skills-library not found: set SKILLS_LIB, or clone it to ~/ai-skills-library")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("SKILLS_LIB_TOKEN")
    url = (f"https://x-access-token:{token}@github.com/{cfg['repo']}.git" if token
           else f"https://github.com/{cfg['repo']}.git")
    _git(["clone", "--depth", "1", "--branch", str(cfg.get("ref", "main")), url, str(CACHE)])
    if token:  # do not leave the token in the clone's config
        _git(["remote", "set-url", "origin", f"https://github.com/{cfg['repo']}.git"], cwd=CACHE)
    ensure_submodules(CACHE, cfg)
    return CACHE


def library_commit(lib: Path) -> Optional[str]:
    try:
        return _git(["rev-parse", "HEAD"], cwd=lib)
    except Exception:
        return None


def check_features(lib: Path) -> List[str]:
    missing = []
    if "repo_hierarchy" in (pin().get("min_features") or []) and not (lib / "tools" / "verify_repo_hierarchy.py").is_file():
        missing.append("repo_hierarchy (tools/verify_repo_hierarchy.py): update the library")
    return missing


def refresh_cache(lib: Path) -> bool:
    """Update the repo's own cached clone (never a checkout the user keeps elsewhere)."""
    if lib.resolve() != CACHE.resolve():
        return False
    ref = str(pin().get("ref", "main"))
    _git(["fetch", "--depth", "1", "origin", ref], cwd=lib)
    _git(["reset", "--hard", "FETCH_HEAD"], cwd=lib)
    ensure_submodules(lib, pin())
    return True


def usable_library() -> Path:
    lib = find_library()
    if check_features(lib) and refresh_cache(lib):
        lib = find_library()
    return lib


def verify(model: str = "claude") -> int:
    lib = usable_library()
    for m in check_features(lib):
        print("FAIL:", m)
        return 1
    return subprocess.run([sys.executable, str(lib / "tools" / "verify_repo_hierarchy.py"), "--repo", str(ROOT), "--model", model]).returncode


def packet(chain: str, model: str = "claude", as_json: bool = False) -> str:
    lib = usable_library()
    for m in check_features(lib):
        raise SystemExit("FAIL: " + m)
    args = [sys.executable, str(lib / "tools" / "resolve_chain.py"), "--repo", str(ROOT), "--model", model,
            "--chain", chain, "--compile"] + (["--json"] if as_json else [])
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"resolve_chain failed for {chain}: {r.stderr.strip()}")
    return r.stdout


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("path", "verify", "packet"):
        print(__doc__)
        return 2
    model = argv[argv.index("--model") + 1] if "--model" in argv else "claude"
    if argv[0] == "path":
        lib = find_library()
        print(lib)
        print(f"commit {library_commit(lib)}", file=sys.stderr)
        return 0
    if argv[0] == "verify":
        return verify(model)
    print(packet(argv[1], model, "--json" in argv))
    return 0


if __name__ == "__main__":
    sys.exit(main())

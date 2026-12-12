"""The desk's zone engine (site/src/tracker/flow_engine.js) must match the Sierra Chart study
(sierra/MetricsOutlierZonesV3.cpp) bar for bar. Compiles the study against a stand-in header, runs both
on the same synthetic bars (test data only), compares zones and signed levels. Skips without g++/node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(not (shutil.which("g++") and shutil.which("node")), reason="needs g++ and node")
@pytest.mark.parametrize("mode", [0, 1])
def test_engine_matches_sierra_v3(tmp_path, mode):
    exe = tmp_path / "parity"
    subprocess.run(["g++", "-std=c++17", "-O1", "-I", str(ROOT / "sierra" / "tests"), str(ROOT / "sierra" / "tests" / "parity.cpp"), "-o", str(exe)], check=True)
    bars = tmp_path / "bars.json"
    cpp = json.loads(subprocess.run([str(exe), str(mode), str(bars)], check=True, capture_output=True, text=True).stdout)
    js = subprocess.run(["node", "-e", f"""
      const E=require({json.dumps(str(ROOT / 'site/src/tracker/flow_engine.js'))});
      const r=E.run(require({json.dumps(str(bars))}),{{erase:{json.dumps('close' if mode else 'trade')}}});
      console.log(JSON.stringify({{zones:r.zones.map(z=>[z.bar,z.dir,z.bottom,z.top]),level:r.level}}));"""],
        check=True, capture_output=True, text=True).stdout
    js = json.loads(js)
    assert js["level"] == cpp["level"]
    assert [z[:2] for z in js["zones"]] == [z[:2] for z in cpp["zones"]]
    for a, b in zip(js["zones"], cpp["zones"]):
        assert abs(a[2] - b[2]) < 1e-3 and abs(a[3] - b[3]) < 1e-3  # C++ stores prices as float
    assert sum(1 for v in cpp["level"] if v) > 50 and len(cpp["zones"]) > 5

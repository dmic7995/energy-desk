"""EIA inventory fetch: checks, the gas release cross-check, and never replacing good data with worse."""
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))

import eia_inventories_5y as inv  # noqa: E402
import eia_sources as src  # noqa: E402


def weekly(n, start="2016-12-16", base=400000.0, step=2000.0):
    rng = random.Random(7)                       # a random walk, like real weekly stocks
    d0, v, out = date.fromisoformat(start), base, []
    for i in range(n):
        v += rng.gauss(0, step)
        out.append(((d0 + timedelta(days=7 * i)).isoformat(), round(v, 1)))
    return out


def test_validate_clean_series_is_ok():
    q = src.validate(weekly(260), "MBBL", "thousand barrels", server_total=260)
    assert q["status"] == "ok" and q["gaps"] == [] and q["unit_ok"]


def test_validate_flags_gap_stale_outlier_and_unit():
    rows = weekly(120)
    rows = rows[:50] + rows[52:]                                     # two missing weeks
    rows[80:86] = [(d, 5.0e5) for d, _ in rows[80:86]]               # six identical weeks
    rows[100] = (rows[100][0], rows[100][1] + 90000)                 # a jump far outside normal moves
    q = src.validate(rows, "MBBL", "thousand barrels")
    assert q["gaps"] and q["gaps"][0]["days"] == 21
    assert q["stale_runs"]
    assert any(o["week"] == rows[100][0] for o in q["outliers"])
    assert q["status"] == "warn"
    assert src.validate(rows, "MMcf", "Bcf")["status"] == "fail"     # wrong unit fails


def test_validate_flags_row_count_mismatch():
    assert src.validate(weekly(100), "MBBL", "thousand barrels", server_total=120)["status"] == "fail"


def test_merge_release_adds_new_week_and_detects_mismatch():
    rows = [("2026-12-04", 3811.0)]
    merged, cc = src.merge_release(rows, [("2026-12-04", 3811.0), ("2026-12-11", 3756.0)])
    assert merged[-1] == ("2026-12-11", 3756.0) and cc["added_from_release"] == ["2026-12-11"] and cc["status"] == "ok"
    _, cc = src.merge_release(rows, [("2026-12-04", 3790.0)])
    assert cc["status"] == "mismatch"


def run_main(tmp_path, monkeypatch, api_rows, release_rows, previous=None):
    out = tmp_path / "inv.json"
    monkeypatch.setattr(inv, "OUT_JSON", out)
    monkeypatch.setattr(inv, "READY_DIR", tmp_path / "ready")
    if previous is not None:
        out.write_text(json.dumps(previous))
    monkeypatch.setenv("EIA_API_KEY", "test-key-123")

    def fake_api(key, route, sid, start, end):
        rows = api_rows(sid)
        unit = "BCF" if "natural-gas" in route else "%" if sid == "WPULEUS3" else "MBBL/D" if sid.endswith("US2") else "MBBL"
        return rows, unit, {"source": "eia_api", "url": "u", "series_id": sid,
                                                                      "server_total": len(rows), "retrieved": len(rows)}
    monkeypatch.setattr(src, "eia_api", fake_api)
    monkeypatch.setattr(src, "eia_release_gas", lambda: (release_rows, "bcf", {"url": src.WNGSR, "release_date": "r"}))
    rc = inv.main()
    return rc, json.loads(out.read_text())


def test_main_builds_series_with_provenance_and_gas_cross_check(tmp_path, monkeypatch):
    today = date.today()
    last_fri = today - timedelta(days=(today.weekday() - 4) % 7 + 7)
    start = (last_fri - timedelta(days=7 * 519)).isoformat()
    gas = [(d, round(v / 100, 0)) for d, v in weekly(520, start)]
    nxt = (date.fromisoformat(gas[-1][0]) + timedelta(days=7)).isoformat()
    rc, doc = run_main(tmp_path, monkeypatch,
                       lambda sid: gas if sid.startswith("NW2") else weekly(520, start),
                       [gas[-1], (nxt, gas[-1][1] + 12)])
    assert rc == 0 and doc["errors"] == []
    g = doc["series"]["natural_gas_working"]
    assert g["latest_period"] == nxt and g["cross_check"]["added_from_release"] == [nxt]
    assert g["quality"]["status"] in ("ok", "warn") and g["provenance"]["series_id"] == "NW2_EPG0_SWO_R48_BCF"
    assert doc["series"]["crude_commercial"]["source"] == "eia_api"


def test_main_keeps_stored_data_when_new_data_is_older(tmp_path, monkeypatch):
    prev_series = {"latest_period": "2099-01-01", "history_count": 520, "observations_count": 260}
    previous = {"series": {k["id"]: dict(prev_series, id=k["id"]) for k in inv.EIA_SERIES}}
    rc, doc = run_main(tmp_path, monkeypatch, lambda sid: weekly(520), [], previous)
    c = doc["series"]["crude_commercial"]
    assert c["stale"] is True and c["latest_period"] == "2099-01-01"
    assert any("older or shorter" in e["error"] for e in doc["errors"])

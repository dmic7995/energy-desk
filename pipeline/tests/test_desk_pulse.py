"""Known-answer tests for pipeline/desk_pulse.py: tones follow the stated bands; missing inputs say so."""
import json
from datetime import date

from pipeline import desk_pulse as dp


def _put(root, rel, obj):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def test_missing_inputs_are_tiles_that_say_so(tmp_path, monkeypatch):
    monkeypatch.setattr(dp, "ROOT", tmp_path)
    out = dp.build(date(2027, 1, 1))
    assert out["tiles"], "every tile is still listed"
    assert all(t["tone"] == "none" and t.get("missing") for t in out["tiles"] if t["value"] == "—")
    assert out["attention"] == []


def test_funding_bands_and_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(dp, "ROOT", tmp_path)
    _put(tmp_path, "data/liquidity/regime.json", {
        "as_of": "2026-12-01",
        "state": {"funding": "pressure, at the ceiling", "buffer": "drained", "at_ceiling": True},
        "thresholds": {"pressure_bp": 2.0, "rrp_thin_bn": 50.0, "rrp_ample_bn": 200.0},
        "items": [{"key": "sofr", "value": 4.2}, {"key": "iorb", "value": 4.15}, {"key": "sofr_iorb", "value": 5.0}, {"key": "rrp", "value": 120.0}],
    })
    out = dp.build(date(2027, 1, 1))
    t = {x["id"]: x for x in out["tiles"]}
    assert t["funding"]["tone"] == "alert" and t["funding"]["stale"] is True
    assert "+5 bp" in t["funding"]["sub"]
    assert t["buffer"]["tone"] == "watch"            # between thin (50) and ample (200)
    assert out["attention"][0] == "funding"


def test_vol_percentile_bands_and_unusual(tmp_path, monkeypatch):
    monkeypatch.setattr(dp, "ROOT", tmp_path)
    _put(tmp_path, "data/risk/volatility.json", {"as_of": "2026-12-31", "latest": {"ovx": 60.0, "ovx_pctl": 0.95, "ovx_regime": "stressed", "vix": 15.0, "vix_pctl": 0.4, "vix_regime": "calm"}})
    _put(tmp_path, "data/markets/stats.json", {"as_of": "2026-12-31", "unusual_z": 2.5, "unusual": [{"key": "S_PSX", "z_1d": -3.1, "move_1d": -6.0, "move_unit": "%"}]})
    t = {x["id"]: x for x in dp.build(date(2027, 1, 1))["tiles"]}
    assert t["ovx"]["tone"] == "alert" and t["ovx"]["sub"].startswith("95th percentile")
    assert t["vix"]["tone"] == "calm"
    assert t["unusual"]["value"] == "1" and t["unusual"]["items"][0]["key"] == "S_PSX"
    meta, body = dp.render_html(dp.build(date(2027, 1, 1)))
    assert "PSX" in body and "▼3.1σ" in body and "outside band" in meta


def test_ordinals_and_percentile():
    assert [dp._ord(x) for x in (0.01, 0.02, 0.03, 0.11, 0.22, 0.63)] == ["1st", "2nd", "3rd", "11th", "22nd", "63rd"]
    assert dp._pctl(list(range(100)), 49) == 0.5
    assert dp._pctl([1, 2, 3], 2) is None                 # too short to rank

from pathlib import Path
from pipeline.quants import run_quants
from pipeline.quants.run_quants import run_quants_for_desk


def test_repo_root_is_parents_two():
    expected_root = Path(run_quants.__file__).resolve().parents[2]
    assert (expected_root / "pipeline" / "quants").is_dir()


def test_full_universe_and_missing_bars(tmp_path: Path):
    bars_dir = tmp_path / "data" / "bars"
    bars_dir.mkdir(parents=True)
    for tk in ("AAA", "BBB", "CCC", "DDD"):
        lines = ["date,open,high,low,close,volume"]
        for i in range(90):
            px = 100.0 + i * 0.2
            lines.append(f"2025-01-{(i % 28) + 1:02d},{px:.2f},{px+1:.2f},{px-1:.2f},{px+0.3:.2f},1000")
        (bars_dir / f"S_{tk}.csv").write_text("\n".join(lines), encoding="utf-8")

    res = run_quants_for_desk(tmp_path, ["AAA", "BBB", "CCC", "DDD", "MISSING_TK"])
    assert res["symbols_processed"] == 5
    assert "MISSING_TK" in res["missing_bar_tickers"]
    assert (tmp_path / "data" / "briefs" / "quants.json").exists()

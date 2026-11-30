import glob, json, os
import jsonschema

def test_ready_flags_match_schema():
    schema = json.load(open("pipeline/schemas/ready_flag.json", encoding="utf-8"))
    for path in glob.glob("data/_ready/*/*.json"):
        doc = json.load(open(path, encoding="utf-8"))
        jsonschema.validate(doc, schema)

def test_csv_bars_sorted_and_unique():
    for path in glob.glob("data/bars/*.csv"):
        with open(path, encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()][1:]
        dates = [ln.split(",")[0] for ln in lines]
        assert dates == sorted(dates), f"Unsorted dates in {path}"
        assert len(dates) == len(set(dates)), f"Duplicate dates in {path}"

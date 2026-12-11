# API (American Petroleum Institute) weekly inventory data

API publishes its Weekly Statistical Bulletin (WSB) on Tuesdays at 4:30 pm ET, the day before the EIA report. It is sold **only by subscription through LSEG (Refinitiv) and ICE**, so the data is licensed. That has two effects:

- Loaded data goes to `data/api/private/wsb_weekly.json`, which git ignores. Never commit it.
- It reaches the public site only if **both** `"publish_to_site": true` is set in `config.json` **and** the build runs with `API_WSB_PUBLISH=1`. Check the subscription terms before turning either on.

## Option 1: database or file injection (works now)

```
python3 pipeline/api_wsb.py --from-db my_export.csv      # columns as inject_template.csv
python3 pipeline/api_wsb.py --from-db my_store.sqlite    # table "api_wsb" (config db.table), opened read-only
python3 pipeline/api_wsb.py --check
```

Columns: `period` (the week-ending Friday), `series`, `value` (stock level) and/or `change` (build + / draw −). Optional columns: `units` (kbbl, mbbl or bbl; the default is in config), `release_date`, `consensus`.

- Series keys and aliases are listed in `config.json`, for example `crude`, `cushing`, `gasoline` and `distillate`.
- If your columns are named differently, edit `db.field_map` instead of renaming them.

## Option 2: API key feed (connect once the vendor format is known)

1. Add the GitHub Actions secrets `API_WSB_KEY` and `API_WSB_URL`.
2. Set `http.format` (json or csv), `http.records_path` and `http.field_map` in `config.json` to match the vendor's response.
3. Run `python3 pipeline/api_wsb.py --from-http`.

The key is only ever sent in the auth header. It is never printed or written to a file.

## How the site uses it

In **V. Chart Workbench → Report-Day Reaction**, set **Source → API**. The reaction is measured from the **Tuesday close to the Wednesday open**, the overnight move after API's release and before EIA's report at 10:30. The surprise is measured against the 5-year EIA normal for the week or, where your feed supplies one, against the consensus. The panel also shows how often API and EIA agreed on direction.

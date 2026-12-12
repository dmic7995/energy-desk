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

## Option 3: free headline tracker (runs automatically)

`pipeline/api_news_tracker.py` reads API's weekly figures from public news headlines. It runs through `.github/workflows/api-news.yml` every Tuesday, Wednesday and Thursday at 23:40 UTC.

- **Sources:** GDELT (free, no key) and the desk's RSS feeds. X posts are added once credits are loaded; the bearer token is in the secret `X_USER_AGENT`. X is read only on Tuesday and Wednesday evenings, up to 50 posts per run, which is about $0.25 a run.
- **Accuracy rule:** a weekly number is accepted only when two different outlets agree to within 0.15 million barrels. Numbers that disagree go to `conflicts`, and numbers with only one outlet go to `unconfirmed`. The tracker skips headlines about forecasts, EIA, production or exports.
- **What's stored:** `data/api/news/readings.json` and `accepted.json`, holding only the parsed numbers, outlet, link and time, with no article text.
- **History:** GDELT keeps about 90 days, so a manual run with `days=90` backfills one quarter at most. Older weeks need the licensed feed or manual entry (Option 1).
- **On the site:** news figures appear only after you set `"publish_news_readings": true` in `config.json`. Data loaded under Options 1 and 2 takes precedence over news figures for the same week.

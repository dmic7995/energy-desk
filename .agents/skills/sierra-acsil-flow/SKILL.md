---
name: sierra-acsil-flow
description: "Edit or test Sierra Chart ACSIL C++ studies (sierra/MetricsOutlier*.cpp) and order-flow zone logic. Do not use for Python pipeline scripts or crypto API fetchers."
---

# Sierra ACSIL order-flow studies

Her study (`sierra/MetricsOutlierMarkerV2.cpp`, never edited) and V3 (`sierra/MetricsOutlierZonesV3.cpp`), plus the desk's JavaScript port (`site/src/tracker/flow_engine.js`), which must stay in step with V3.

## Rules
- Leave V2 unchanged. Changes go in V3, and the same change goes in `flow_engine.js` in the same PR.
- Outlier score: rolling N-bar mean and standard deviation; position = z / clamp. Tiers 0.5 and 0.75 (z ≥ 1 and ≥ 1.5 at clamp 2). Sign = direction.
- Zones are created before the erase check on each bar. A zone is erased on trade-through or close-through.
- Install notes and known Sierra limits are in `sierra/README.md`.

## Checks
- `python3 -m pytest -q pipeline/tests/test_flow_parity.py`: compiles V3 against `sierra/tests/sierrachart.h` and compares it with `flow_engine.js` on the same bars.

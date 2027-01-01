# Site Quality Report

- **Home transfer:** 934.7 KB (28 requests)
- **Mobile (390×844):** scrollWidth=390 (overflow=False), marketVisible=True
- **Break-UI (320px):** overflow=False, errors=0
- **Gate status:** PASS

- **Links:** 154 of 154 open the right tab

| View | Renders | CLS | Long tasks (ms) | Axe Critical | Axe Serious | Axe Total Elements |
|---|---|---:|---|---:|---:|---:|
| `overview` | yes | 0.0143 | none | 0 | 0 | 0 |
| `markets` | yes | 0.0 | none | 0 | 0 | 0 |
| `markets/board` | yes | 0 | none | 0 | 0 | 0 |
| `markets/setups` | yes | 0 | none | 0 | 0 | 0 |
| `markets/crypto` | yes | 0.006 | 53 | 0 | 0 | 0 |
| `markets/crypto#zones` | yes | 0 | none | 0 | 0 | 0 |
| `energy` | yes | 0 | none | 0 | 0 | 0 |
| `energy/scorecard` | yes | 0 | none | 0 | 0 | 0 |
| `energy/inventories` | yes | 0 | none | 0 | 0 | 0 |
| `energy/universe` | yes | 0 | none | 0 | 0 | 0 |
| `energy/universe/factors` | yes | 0 | none | 0 | 0 | 0 |
| `energy/universe/betas` | yes | 0.0053 | none | 0 | 0 | 0 |
| `macro` | yes | 0.0005 | none | 0 | 0 | 0 |
| `macro/events` | yes | 0 | none | 0 | 0 | 0 |
| `macro/history` | yes | 0 | none | 0 | 0 | 0 |
| `macro/buybacks` | yes | 0 | none | 0 | 0 | 0 |
| `macro/risk` | yes | 0.0052 | none | 0 | 0 | 0 |
| `macro/risk/swaps` | yes | 0.0052 | none | 0 | 0 | 0 |
| `macro/risk/fxvar` | yes | 0.0052 | none | 0 | 0 | 0 |
| `macro/risk/volatility` | yes | 0.0052 | none | 0 | 0 | 0 |
| `research` | yes | 0.0052 | none | 0 | 0 | 0 |
| `research/reaction` | yes | 0.0052 | none | 0 | 0 | 0 |
| `research/ppi` | yes | 0.0053 | none | 0 | 0 | 0 |
| `research/briefs` | yes | 0 | none | 0 | 0 | 0 |
| `ops` | yes | 0 | none | 0 | 0 | 0 |
| `tabula` | — | 0.0754 | 54 | 0 | 0 | 2 |
| `dark_theme` | — | — | — | 0 | 0 | 0 |

## Warnings (allowed, with reasons)
- view:markets/crypto long task 53 ms (over 50, under the 100 ms ceiling: first Chart.js build of the order-flow zones, which starts with the tape (one library call))

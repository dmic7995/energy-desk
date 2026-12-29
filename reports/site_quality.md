# Site Quality Report

- **Home transfer:** 799.2 KB (23 requests)
- **Mobile (390×844):** scrollWidth=390 (overflow=False), marketVisible=True
- **Break-UI (320px):** overflow=False, errors=0
- **Gate status:** PASS

- **Links:** 66 of 66 open the right tab

| View | Renders | CLS | Long tasks (ms) | Axe Critical | Axe Serious | Axe Total Elements |
|---|---|---:|---|---:|---:|---:|
| `overview` | yes | 0.0187 | none | 0 | 0 | 0 |
| `markets` | yes | 0 | 50 | 0 | 0 | 0 |
| `markets/setups` | yes | 0 | none | 0 | 0 | 0 |
| `markets/setups#tape` | yes | 0 | 52 | 0 | 0 | 0 |
| `markets/setups#zones` | yes | 0 | none | 0 | 0 | 0 |
| `coverage` | yes | 0 | none | 0 | 0 | 0 |
| `briefs` | yes | 0 | none | 0 | 0 | 0 |
| `workbench` | yes | 0 | none | 0 | 0 | 0 |
| `workbench/reaction` | yes | 0 | none | 0 | 0 | 0 |
| `workbench/ppi` | yes | 0 | none | 0 | 0 | 0 |
| `inventories` | yes | 0 | none | 0 | 0 | 0 |
| `universe` | yes | 0 | none | 0 | 0 | 0 |
| `risk` | yes | 0 | none | 0 | 0 | 0 |
| `risk/swaps` | yes | 0 | none | 0 | 0 | 0 |
| `risk/fxvar` | yes | 0 | none | 0 | 0 | 0 |
| `risk/volatility` | yes | 0 | none | 0 | 0 | 0 |
| `risk/factors` | yes | 0 | none | 0 | 0 | 0 |
| `ops` | yes | 0 | none | 0 | 0 | 0 |
| `tabula` | — | 0.0753 | 52 | 0 | 0 | 2 |
| `dark_theme` | — | — | — | 0 | 0 | 0 |

## Warnings (allowed, with reasons)
- view:markets/setups#tape long task 52 ms (over 50, under the 100 ms ceiling: first Chart.js build of the order-flow zones, which starts with the tape (one library call))

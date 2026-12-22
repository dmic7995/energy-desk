# Site Quality Report

- **Home transfer:** 626.2 KB (19 requests)
- **Mobile (390×844):** scrollWidth=390 (overflow=False), marketVisible=True
- **Break-UI (320px):** overflow=False, errors=0
- **Gate status:** PASS

- **Links:** 14 of 14 open the right tab

| View | Renders | CLS | Long tasks (ms) | Axe Critical | Axe Serious | Axe Total Elements |
|---|---|---:|---|---:|---:|---:|
| `overview` | yes | 0.0136 | none | 0 | 0 | 0 |
| `markets` | yes | 0 | none | 0 | 0 | 0 |
| `markets/setups` | yes | 0 | none | 0 | 0 | 0 |
| `markets/setups#tape` | yes | 0.0864 | 66 | 0 | 0 | 0 |
| `markets/setups#zones` | yes | 0 | none | 0 | 0 | 0 |
| `coverage` | yes | 0 | none | 0 | 0 | 0 |
| `briefs` | yes | 0 | none | 0 | 0 | 0 |
| `workbench` | yes | 0 | none | 0 | 0 | 0 |
| `inventories` | yes | 0 | none | 0 | 0 | 0 |
| `ops` | yes | 0 | none | 0 | 0 | 0 |
| `tabula` | — | 0.0729 | 57 | 0 | 0 | 2 |
| `dark_theme` | — | — | — | 0 | 0 | 0 |

## Warnings (allowed, with reasons)
- view:markets/setups#tape long task 66 ms (over 50, under the 100 ms ceiling: first Chart.js build of the order-flow zones, which starts with the tape (one library call))

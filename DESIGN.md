# Energy Desk Design System (`DESIGN.md`)

Codifies the **Mensura** (light) and **Nocturne** (dark, Marian blue) visual system for `dmic7995/energy-desk`. Every view, card, table, and chart must consume tokens from `site/src/tokens.css`.

---

## 1. Philosophy & Voice

- **Mode:** *Operate* — decision-first clarity, scanability, tabular precision, and restraint.
- **House style:** Mensura — archival parchment, rubric red rules, blackletter display initial, small-caps headings, and crisp monospace/sans data.
- **Voice:** Plain English labels on every control, metric, and heading. Latin appears only as ornament (the epigraph bar and *Tabula Mercatuum* title). **Never** use buy or sell language anywhere on the site or in briefs.

---

## 2. Color Tokens (`site/src/tokens.css`)

### Light Theme — Mensura (`:root`, `:root[data-theme="mensura"]`)
| Token | Value | Role |
|---|---|---|
| `--bg` | `#F7F0DE` | Primary parchment ground |
| `--bg-grad` | `radial-gradient(ellipse at top, #FBF6E8 0%, #F7F0DE 70%)` | Subtle page wash |
| `--surface` | `#FDFAF2` | Card, table, and topbar surface |
| `--surface-alt` | `#F1E3CF` | Table header, chip, and toolbar surface |
| `--ink` | `#22190F` | Primary text (14.7:1 on `--bg`) |
| `--muted` | `#5A4E3E` | Secondary text, labels, sources (6.9:1 on `--bg`) |
| `--line` | `#D9CBAE` | Hairline borders and gridlines |
| `--rule` | `#A11A1E` | Rubric red structural rule & frame border |
| `--accent` | `#A11A1E` | Brand accent (rubric red) |
| `--accent-soft` | `rgba(161, 26, 30, 0.09)` | Hover/active tint |
| `--gilt` | `#A97C36` | Secondary hairline & frame inset |

### Dark Theme — Nocturne (`:root[data-theme="nocturne"]`)
| Token | Value | Role |
|---|---|---|
| `--bg` | `#0B1528` | Deep Marian blue ground |
| `--bg-grad` | `radial-gradient(ellipse at top, #182D52 0%, #0B1528 65%)` | Subtle page wash |
| `--surface` | `#12213D` | Card, table, and topbar surface |
| `--surface-alt` | `#182D52` | Table header, chip, and toolbar surface |
| `--ink` | `#EEF4FC` | Primary text (13.9:1 on `--surface`) |
| `--muted` | `#9EB8D9` | Secondary text, labels, sources (6.8:1 on `--surface`) |
| `--line` | `rgba(78, 168, 222, 0.28)` | Hairline borders and gridlines |
| `--rule` | `#DFB668` | Gilt structural rule |
| `--accent` | `#DFB668` | Brand accent (gilt) |
| `--accent-soft` | `rgba(78, 168, 222, 0.16)` | Hover/active tint |
| `--gilt` | `#56A8DC` | Secondary accent |

### Dark Variant — Sapphire (`:root[data-theme="nocturne"][data-variant="sapphire"]`)
Midnight Ink / Dark Sapphire / Electric Cobalt: a cooler, quieter dark ground for long data sessions (the Universe tabs, Tabula, the workbench). It keeps `data-theme="nocturne"`, so every dark-mode rule applies; only the palette changes. The theme button cycles Mensura → Nocturne → Sapphire. Data colours are Nocturne's; Electric Cobalt is never used for price direction.

| Token | Value | Role |
|---|---|---|
| `--bg` | `#0A0F1F` | Midnight Ink ground |
| `--bg-grad` | `radial-gradient(ellipse at top, #13224A 0%, #0A0F1F 65%)` | Page wash |
| `--surface` | `#0F1A33` | Cards, tables, top bar |
| `--surface-alt` | `#142347` | Dark Sapphire: table heads, chips, toolbars |
| `--ink` | `#E8EEFF` | Primary text (14.9:1 on `--surface`) |
| `--muted` | `#9AAAD0` | Secondary text (7.4:1 on `--surface`) |
| `--line` | `rgba(47, 107, 255, 0.30)` | Hairlines and gridlines |
| `--rule` | `#2F6BFF` | Electric Cobalt rule: rules, fills, large shapes only (4.2:1 on `--bg`) |
| `--accent` | `#6E9BFF` | Cobalt tint for accent text and the focal chart series (6.4:1 on `--surface`) |
| `--accent-soft` | `rgba(47, 107, 255, 0.16)` | Hover/active tint |
| `--gilt` | `#2F6BFF` | Electric Cobalt secondary accent (shading, markers) |
| `--sub-active-bg` / `-fg` | `#1F4FD8` / `#FFFFFF` | Active sub-tab (6.6:1) |

### Semantic & Data Colors (Separate from Brand)
Rubric red (`--accent: #A11A1E`) is reserved for brand structure, active navigation, and rules—never for price direction. Price moves and signal outcomes use dedicated data tokens and **always** include an explicit sign (`+`/`−`) or arrow (`▲`/`▼`):

| Token | Mensura (Light) | Nocturne (Dark) | Usage |
|---|---|---|---|
| `--data-up` | `#166534` | `#4ADE80` | Positive change, surplus/build |
| `--data-down` | `#A8400C` | `#F87171` | Negative change, deficit/draw (vermilion: kept apart from rubric `--accent`; ΔE 19.8 and 5.43:1 on `--bg`, computed 2026-12-21, see REVAMP_DESIGN.md F12) |
| `--data-neutral` | `#5A4E3E` | `#9EB8D9` | Flat / unchanged |
| `--ok` | `#1B6E42` | `#5FD394` | Healthy / passing status |
| `--warn` | `#7A4F00` | `#DFB668` | Stale / caution status |
| `--bad` | `#9B1C1C` | `#F08277` | Error / failing status |

---

## 3. Typography

- `--blackletter`: `"UnifrakturMaguntia", "EB Garamond", serif` — wordmark initials only.
- `--sc`: `"IM FELL English SC", "EB Garamond", serif` — workspace & card headings.
- `--serif`: `"EB Garamond", Garamond, Georgia, serif` — epigraph and editorial brief copy.
- `--sans`: `"IBM Plex Sans", system-ui, -apple-system, sans-serif` — UI controls, labels, body (`15px/1.45` base).
- `--mono`: `"IBM Plex Mono", ui-monospace, monospace` — ticker, prices, deltas, timestamps.
- **Tabular figures:** Every aligned number (tables, KPI cards, ticker, axis ticks) **must** set `font-variant-numeric: tabular-nums`.
- **Loading:** Webfonts use `font-display: swap` with metric-compatible system fallbacks to keep CLS `< 0.1`.

---

## 4. Spacing & Layout Scale

| Token | Value | Usage |
|---|---|---|
| `--space-1` | `4px` | Tight inline gaps, badge padding |
| `--space-2` | `8px` | Compact control gaps, table cell vertical padding |
| `--space-3` | `12px` | Card internal gaps, form row spacing |
| `--space-4` | `16px` | Standard card padding, grid gutters |
| `--space-5` | `20px` | Section separation |
| `--space-6` | `24px` | Workspace horizontal padding |
| `--radius-sm` | `2px` | Inputs, chips, compact buttons |
| `--radius-md` | `4px` | Cards, panels |

---

## 5. Component Rules

- **Cards (`.card`):** `--surface` background, `1px solid var(--line)` border, `2px solid var(--rule)` top accent, `--space-4` padding. Every data card shows a source and as-of timestamp.
- **Tables:** Sticky `--surface-alt` header (`--sc` or uppercase `--sans` `12px`), `1px solid var(--line)` row dividers, right-aligned `.num` columns with `tabular-nums`, horizontal scroll wrapper or `<600px` card-list collapse on mobile.
- **Chips & Badges:** Compact `--surface-alt` pill with `1px solid var(--line)`, `--mono` `11.5px` for tickers and timestamps.
- **Header (`.topbar`):** The title, date and theme button scroll away; the tab row (`46px`) stays. `app.js` measures the height above the tabs into `--bar-hide`, and what stays into `--bar-slim`, which jump targets use.
- **Tabs:** One `.ptab` row with `aria-selected` and a visible `:focus-visible` outline (`2px solid var(--accent)`); it scrolls sideways and fades at the edge when it doesn't fit. Up to `640px` the same buttons are a fixed bottom bar: four sections with icon and label, the rest in the **More** sheet (Popover API; older browsers keep the row). Anything fixed to the bottom sits above `--bar-bottom`.
- **Deletes:** Anything stored only in this browser is deleted at once with an Undo bar for `7s` (`edUndo(label, putBack)` in `app.js`, also `Ctrl/⌘+Z`). Keep a confirm box for replacing data or for anything outside this browser.
- **Buttons:** Minimum `36px` touch/click target height (`44px` on mobile), explicit accessible name, never icon-only without `aria-label`.
- **Ticker (`.ticker-strip`):** Fixed reserved height (`min-height: 38px`) before data loads to prevent CLS; monospace values with sign/arrow.

---

## 6. Chart Standard (Phase 3+)

1. **Engines:** Tabula (main price chart), Chart.js 4.6.3 (analytical charts), D3 (printable brief charts), `seecode` (diagrams). No other chart libraries.
2. **Title:** States the finding with its key number.
3. **Color:** Data series in muted grey (`--muted` / `--line`), one focal series in `--accent` or `--gilt`; directional encoding uses `--data-up` / `--data-down`.
4. **Axes & Labels:** Direct labels and explicit units on axes; bars start at zero; log scale for multi-year price histories; seasonal ranges as shaded bands; dual y-axes only with a stated reason in the subtitle.
5. **Attribution:** Source and as-of timestamp in the chart footer.

---

## 7. Motion (Preset C, Phase 7+)

- **Preset C:** Rolling numbers (`T1`), signed trend indicators (`D3`), stat cards (`D1`), subtle hover lift (`D2`), smooth chart transitions (`D4`), skeletons & slow-load progress (`L1–L3`), command palette `⌘K` (`M6`), quick-action sidebar (`M7`), inline search (`M9`), confirmation pulse (`U1`), staggered entry (`T2`), shrinking header (`S14`), bottom bar (`M11`), undo (`S16`).
- **Performance:** Composite-only properties (`transform`, `opacity`).
- **Easing:** every CSS transition uses `--ease-glide: cubic-bezier(0.32, 0.72, 0, 1)` (`site/src/tokens.css`), the iOS glide: fast at launch, then a long soft landing. No `linear` or bare `ease` for movement; progress bars glide over `0.5s`, hovers and state changes over `0.12–0.18s`.
- **Reduced motion:** Under `@media (prefers-reduced-motion: reduce)`, all transitions and animations collapse to `0.01ms` / instant state changes.

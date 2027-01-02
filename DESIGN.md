# Energy Desk Design System (`DESIGN.md`)

Codifies the **10 named colour schemes** (4 light, 6 dark, sourced from `ai-skills-library/docs/color-schemes.md`) for `dmic7995/energy-desk`. Every view, card, table, and chart must consume tokens from `site/src/tokens.css` (single source of truth; no `:root` colour overrides in `styles.css`).

---

## 1. Philosophy & Voice

- **Mode:** *Operate* — decision-first clarity, scanability, tabular precision, and restraint.
- **Colour architecture:** `data-theme="light" | "dark"` sets light/dark mode and `data-scheme="<id>"` selects one of the 10 named schemes via `#theme-toggle` / `#theme-menu`. Default on first load is **Petrol / Persimmon / Porcelain** (`petrol`).
- **Voice:** Plain English labels on every control, metric, and heading. Latin appears only as ornament (the epigraph bar and *Tabula Mercatuum* title). **Never** use buy or sell language anywhere on the site or in briefs.

---

## 2. Color Tokens (`site/src/tokens.css`)

All 10 schemes pass WCAG AA (`≥ 4.5:1`) for primary text (`--ink`), secondary text (`--muted`), small-text accent (`--accent`), and status/data tokens on every surface (`--bg`, `--surface`, `--surface-alt`).

### Light Schemes (`data-theme="light"`)
| Scheme (`data-scheme`) | Ground (`--bg`) | Surface (`--surface`) | Main / Rule (`--rule`) | Small-text Accent (`--accent`) |
|---|---|---|---|---|
| **Petrol / Persimmon / Porcelain** (`petrol`, default) | `#F4F5F2` | `#FCFDFA` | `#0F4C5C` | `#B23E1B` |
| **Green / Bordeaux / Beige** (`green`) | `#EFE6D3` | `#FAF5EA` | `#1F4D3A` | `#6B1F2E` |
| **Navy / Olive / Ivory** (`navy`) | `#FAF6E9` | `#FFFDF7` | `#1B2A49` | `#5E5E22` |
| **Black / Orange / Ivory** (`black`) | `#FAF6E9` | `#FFFDF7` | `#141414` | `#A84A08` |

### Dark Schemes (`data-theme="dark"`)
| Scheme (`data-scheme`) | Ground (`--bg`) | Surface (`--surface`) | Signature Rule (`--rule`) | Accent Text (`--accent`) |
|---|---|---|---|---|
| **Sapphire** (`sapphire`) | `#0A0F1F` | `#0F1A33` | `#2F6BFF` | `#6E9BFF` |
| **Cognac** (`cognac`) | `#1A120D` | `#2D1F16` | `#E08A52` | `#F2AE3D` |
| **Emerald** (`emerald`) | `#06120D` | `#0C1E16` | `#1C6B4A` | `#3EE6B0` |
| **Ruby** (`ruby`) | `#0E0B0B` | `#161111` | `#8B1A1A` | `#FF5C67` |
| **Amethyst** (`amethyst`) | `#0D0818` | `#160D28` | `#5B2A9E` | `#BD6BFF` |
| **Ocean** (`ocean`) | `#05080A` | `#0A1215` | `#2F7A70` | `#2DE2FF` |

### Semantic & Data Colors (Separate from Brand)
Price moves and signal outcomes use dedicated data tokens and **always** include an explicit sign (`+`/`−`) or arrow (`▲`/`▼`):

| Token | Light Mode | Dark Mode | Usage |
|---|---|---|---|
| `--data-up` | `#166534` | `#4ADE80` (`#5CE08E` on Cognac) | Positive change, surplus/build |
| `--data-down` | `#A8400C` (`#9E3A0B` on Green) | `#F87171` (`#FF8882`/`#FF7B7B` on Cognac/Ruby) | Negative change, deficit/draw |
| `--data-neutral` | Matches `--muted` | Matches `--muted` | Flat / unchanged |
| `--ok` | `#1B6E42` (`#18603A` on Green) | `#5FD394` | Healthy / passing status |
| `--warn` | `#7A4F00` (`#704800`/`#754C00`) | `#E5B85C` (`#F2B950`/`#E8BE66`) | Stale / caution status |
| `--bad` | `#9B1C1C` (`#8E1919` on Green) | `#F08277` (`#FF8882`/`#FF7B7B`) | Error / failing status |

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

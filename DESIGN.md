# Energy Desk Design System (`DESIGN.md`)

Codifies the **5 colour schemes** of `dmic7995/energy-desk`: Ivory and Sapphire (the defaults, from `ai-skills-library/docs/color-schemes.md`), Porcelain (the library's Petrol, corrected) and the two house themes, Mensura and Nocturne. Every view, card, table, and chart must consume tokens from `site/src/tokens.css` (single source of truth; no `:root` colour overrides in `styles.css`).

---

## 1. Philosophy & Voice

- **Mode:** *Operate* — decision-first clarity, scanability, tabular precision, and restraint.
- **Colour architecture:** `data-theme="light" | "dark"` sets light/dark mode and `data-scheme="<id>"` picks one of the 5 schemes from `#theme-toggle` / `#theme-menu`. With no saved choice the page opens in **Ivory** (`navy`), or **Sapphire** when the system is dark, and follows the system when it switches. Only a choice made in the menu is saved (`energy_desk_scheme`).
- **Voice:** Plain English labels on every control, metric, and heading. Latin appears only as ornament (the epigraph bar and *Tabula Mercatuum* title). **Never** use buy or sell language anywhere on the site or in briefs.

---

## 2. Color Tokens (`site/src/tokens.css`)

`tools/scheme_gate.py` checks every scheme in the menu, and `tools/site_quality.py` runs it and axe on each one. Two tests, both required:
- **Contrast:** `--ink`, `--muted`, `--accent`, the data tokens and the status tokens are ≥ 4.5:1 on `--bg`, `--surface` and `--surface-alt`; so is the active sub-tab.
- **Meaning:** on this desk green and red mean up and down, so `--accent`, `--gilt` and `--rule` sit ≥ 15 CIEDE2000 from `--data-up` and `--data-down`, and `--warn` sits ≥ 15 from `--accent`. Axe cannot see this: PR #53's Petrol accent passed contrast at 4.89:1 but was 4.1 from `--data-down`.

| Scheme (`data-scheme`) | Mode | `--bg` | `--surface` | `--rule` | `--accent` | Lowest text contrast | Brand to up/down (ΔE00) | Warn to accent (ΔE00) |
|---|---|---|---|---|---|---|---|---|
| **Ivory** — Navy / Olive / Ivory (`navy`, default light) | light | `#FAF6E9` | `#FDFBF5` | `#1B2A49` | `#1B2A49` | 5.02:1 | 18.2 | 41.1 |
| **Porcelain** — Petrol, corrected (`petrol`) | light | `#F4F5F2` | `#FAFBF9` | `#0F4C5C` | `#0F4C5C` | 5.03:1 | 27.9 | 37.7 |
| **Mensura** — parchment and rubric (`mensura`, house theme) | light | `#F7F0DE` | `#FDFAF2` | `#A11A1E` | `#A11A1E` | 4.89:1 | **12.5** (kept) | 26.2 |
| **Sapphire** — Midnight Ink / Cobalt (`sapphire`, default dark) | dark | `#0A0F1F` | `#0F1A33` | `#2F6BFF` | `#6E9BFF` | 5.58:1 | 40.9 | 53.5 |
| **Nocturne** — Marian blue and gilt (`nocturne`, house theme) | dark | `#0B1528` | `#12213D` | `#DFB668` | `#DFB668` | 4.94:1 | 33.5 | **0.0** (kept) |

- **Porcelain** is the library's Petrol / Persimmon / Porcelain with two corrections: `--muted` darkened to `#2F6471` (the published one is 4.41:1), and the accent moved to petrol, because persimmon `#B23E1B` is 4.1 CIEDE2000 from `--data-down`. Persimmon stays on the corner diamond only (`--diamond`).
- **Mensura and Nocturne** are kept by choice and are never defaults. Their misses print as warnings, not failures: Mensura's rubric is 12.5 from `--data-down`; Nocturne's `--warn` equals its gilt accent.
- **Not on this desk** (the library's advice): Green / Bordeaux (not for charts), Black / Orange (posters), Cognac, Emerald, Ruby, Amethyst and Ocean. The gate fails if one is added to the menu. Measured on PR #53: Black's accent 3.8 and Ruby's 5.8 from down, Emerald's 8.6 from up, Cognac's warn 3.5 from its accent, Green's rule 11.2 from up.

### Semantic & Data Colors (Separate from Brand)
Price moves and signal outcomes use dedicated data tokens and **always** include an explicit sign (`+`/`−`) or arrow (`▲`/`▼`):

| Token | Light Mode | Dark Mode | Usage |
|---|---|---|---|
| `--data-up` | `#166534` | `#4ADE80` | Positive change, surplus/build |
| `--data-down` | `#A8400C` | `#F87171` | Negative change, deficit/draw |
| `--data-neutral` | Matches `--muted` | Matches `--muted` | Flat / unchanged |
| `--ok` | `#1B6E42` | `#5FD394` | Healthy / passing status |
| `--warn` | `#7A4F00` | `#E5B85C` (Nocturne: `#DFB668`) | Stale / caution status |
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
- **Today page (`#panel-overview`):** opens with one sentence counted from the tiles' tones (`headline()` in `pipeline/desk_pulse.py`; never typed by hand, never advice), then three soft lists of four readings. Groups use `--radius-soft` and `--soft-edge` with no outline or top accent; rows are split by hairlines. Only an unusual reading gets colour: a filled dot and `--warn` outside its band, a hollow dot near one, always with the words.
- **Phone lists (`tracker/phone_tables.js`, 640px and narrower):** the wide tables show as rows of name, figure and change; a tap opens the other columns, each under its own heading. Cells are found by heading text, so add a new wide table to `TABLES` there. Filters and settings fold behind one button (`FOLDS`). Buttons, menus and fields are at least 44px, fields use 16px text so iPhone does not zoom, and sub-tabs stay on one sliding line. A table that stays a table keeps its first column in view.
- **Small text:** nothing in the site's own styles is under 12px (chart labels and the week squares aside).
- **Tables:** Sticky `--surface-alt` header (`--sc` or uppercase `--sans` `12px`), `1px solid var(--line)` row dividers, right-aligned `.num` columns with `tabular-nums`, horizontal scroll wrapper or `<600px` card-list collapse on mobile.
- **Chips & Badges:** Compact `--surface-alt` pill with `1px solid var(--line)`, `--mono` `11.5px` for tickers and timestamps.
- **Header (`.topbar`):** From `1180px` the title, tabs and buttons share one row above the ticker (below `1440px` the two buttons show icons only); the motto sits in the footer. Narrower, the title, date and theme button scroll away; the tab row (`46px`) stays. `app.js` measures the height above the tabs into `--bar-hide`, and what stays into `--bar-slim`, which jump targets use.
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

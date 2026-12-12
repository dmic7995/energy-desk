# TradingView-Style Drawings — Tabula Chart

Adds TradingView Basic/Free-plan drawing workflows to `/tabula/` without modifying `site/src/tabula/index.html` (its SHA-256 stays pinned in `MANIFEST.json`).

- Code: [`site/src/tabula/drawing_adapter.js`](../site/src/tabula/drawing_adapter.js), injected by `site/build.py`.
- Unit tests: `node tools/drawing_adapter.test.js`.

## Cloning (exact slope, length, extensions & style)
- **Cmd+Click & Drag** (macOS) / **Ctrl+Click & Drag** (Windows/Linux) on any drawing: clones it immediately with the exact same slope (bar-index & log-scale preserving), extensions (`extL`/`extR`), color, width, dash style, fill, and label, and drags the clone into position.
- **Cmd+Click** (no drag): drops an exact parallel copy offset slightly from the original and selects it.
- **Cmd+D** / **Clone** button in the floating toolbar (for iPad) / **Right-click → Clone**: same exact clone.
- **Cmd+C / Cmd+V**: copy and paste any drawing.

## Floating Properties Toolbar (shown when a drawing is selected)
Draggable dark toolbar near the top of the chart:
- Color swatch (10 TradingView presets + custom color picker)
- Line width (`1px`–`4px`) and line style (`Solid`, `Dashed`, `Dotted`)
- **Extend Left (`⇤`)** and **Extend Right (`⇥`)** (Trend, Ray, Extended Line, Channel, Arrow, Fib, Rect)
- **Label / Text (`T`)**, **Clone (`⧉`)**, **Settings & Exact Coordinates (`⚙` or double-click drawing)**, **Lock (`🔒`)**, **Delete (`🗑`)**

## Tools & Rail Toggles
Added alongside Tabula's native tools (`trend`, `ray`, `hline`, `channel`, `fib`, `proj`, `measure`, `avwap`, `rect`):
- **Extended Line**, **Horizontal Ray**, **Vertical Line**, **Arrow**, **Long Position (R:R)**, **Short Position (R:R)**, **Text Note**, **Brush** (freehand / Apple Pencil).
- **Undo / Redo** (`⌘Z` / `⌘⇧Z`), **Stay in Drawing Mode**, **Lock All Drawings**, **Hide All Drawings**.
- **Shift-constrain** (`0° / 45° / 90°`) while drawing or dragging endpoints.
- **Shortcuts**: `Alt+H` (H-Line), `Alt+J` (H-Ray), `Alt+V` (V-Line), `Alt+T` (Trend), `Alt+F` (Fib), `Alt+R` (Reset view).

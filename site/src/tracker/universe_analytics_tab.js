/* Energy Universe analytics sub-tabs (VII. Universe): breadth, correlation regimes, inventory-report
   reactions, the refining margin, and reported fundamentals.
   Data: data/universe/analytics.json (pipeline/universe_analytics.py) and data/universe/fundamentals.json
   (pipeline/universe_fundamentals.py). Charts: Chart.js 4.6.3 (DESIGN.md §6): one focal series in the
   accent colour, context in muted grey, direction only in --data-up / --data-down, bars from zero, units
   on axes, source and date under every chart. Safe DOM building only (no innerHTML). No buy or sell
   language (DESIGN.md §1). */
(() => {
  if (window.UniverseAnalytics) return;
  const PATHS = (f) => [`./data/universe/${f}`, `../data/universe/${f}`];
  const cache = {};
  const charts = {};
  const st = { breadth: "All", corr: "Exploration & production", corrWin: "matrix_60d", rxSeries: "crude_commercial",
               rxSector: "Refining", fund: "Exploration & production", shown: new Set() };

  // ------------------------------------------------------------------------------------- helpers
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v; else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
    }
    kids.flat().forEach((c) => c != null && n.appendChild(typeof c === "string" ? document.createTextNode(c) : c));
    return n;
  };
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const alpha = (c, a) => {
    if (c.startsWith("#") && c.length === 7) {
      const n = parseInt(c.slice(1), 16);
      return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
    }
    return c.replace(/rgba?\(([^)]+)\)/, (_, p) => `rgba(${p.split(",").slice(0, 3).join(",")},${a})`);
  };
  const signed = (v, d = 1, unit = "") => {
    if (v == null || !isFinite(v)) return "—";
    const s = Math.abs(v).toFixed(d) + unit;
    return v > 0 ? "▲ +" + s : v < 0 ? "▼ −" + s : s;
  };
  const pct = (v, d = 0) => (v == null ? "—" : (v * 100).toFixed(d) + "%");
  const bn = (v) => (v == null ? "—" : (v / 1e9).toLocaleString(undefined, { maximumFractionDigits: v >= 1e10 ? 0 : 1 }) + "B");
  const tone = (v) => (v == null ? "" : v > 0 ? "var(--data-up)" : v < 0 ? "var(--data-down)" : "var(--data-neutral)");
  const dateText = (s) => (s ? new Date(s + "T00:00:00Z").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : "—");
  async function load(f) {
    if (cache[f] !== undefined) return cache[f];
    for (const u of PATHS(f)) {
      try { const r = await fetch(u, { cache: "no-cache" }); if (r.ok) return (cache[f] = await r.json()); } catch (_) { /* next */ }
    }
    return (cache[f] = null);
  }
  const host = (sub) => document.getElementById(`universe-${sub}`);
  const note = (t) => el("p", { class: "muted ua-note" }, t);
  const foot = (t) => el("p", { class: "ua-foot" }, t);
  const kpi = (label, value, sub, color) => el("div", { class: "kpi" },
    el("div", { class: "kpi-label", text: label }),
    el("div", { class: "kpi-value", style: color ? `color:${color}` : null, text: value }),
    sub ? el("div", { class: "kpi-sub", text: sub }) : null);
  const select = (label, opts, value, on) => {
    const id = "ua-" + label.toLowerCase().replace(/[^a-z]+/g, "-");
    const s = el("select", { id, onchange: (e) => on(e.target.value) },
      ...opts.map(([v, t]) => el("option", { value: v, selected: v === value, text: t })));
    return el("label", { class: "ua-control", for: id }, el("span", { text: label }), s);
  };
  function canvas(key, h = 260, label) {
    const c = el("canvas", { role: "img", "aria-label": label || key });
    const wrap = el("div", { class: "ua-chart", style: `height:${h}px` }, c);
    return [wrap, c];
  }
  function chart(key, c, cfg) {
    if (charts[key]) charts[key].destroy();
    if (!window.Chart) return;
    const ink = css("--ink"), muted = css("--muted"), line = css("--line");
    window.Chart.defaults.color = muted;
    window.Chart.defaults.font.family = css("--sans") || "system-ui";
    cfg.options = Object.assign({ responsive: true, maintainAspectRatio: false, animation: { duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 400 },
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: ink, boxWidth: 12 } }, tooltip: {} } }, cfg.options || {});
    for (const ax of Object.values(cfg.options.scales || {})) {
      ax.grid = Object.assign({ color: alpha(line.startsWith("#") ? line : "#888888", 0.5) }, ax.grid || {});
      ax.ticks = Object.assign({ color: muted }, ax.ticks || {});
      if (ax.title) ax.title.color = muted;
    }
    charts[key] = new window.Chart(c, cfg);
  }
  const timeX = (labels) => ({ type: "category", labels, ticks: { maxTicksLimit: 8, autoSkip: true,
    callback(v) { const s = this.getLabelForValue(v); return s ? s.slice(0, 7) : ""; } } });

  // ------------------------------------------------------------------------------------- breadth
  async function breadth() {
    const H = host("breadth"); const a = await load("analytics.json");
    H.replaceChildren();
    if (!a || !a.breadth) return H.append(note("Breadth data isn't available yet (data/universe/analytics.json)."));
    const b = a.breadth, L = b.latest, all = L.All || {};
    const secs = Object.keys(b.sectors).filter((s) => s !== "All").sort((x, y) => (a.sector_sizes[y] || 0) - (a.sector_sizes[x] || 0));
    H.append(el("h3", { text: `${pct(all.pct_above_200d)} of energy names are above their 200-day average (${dateText(all.date)})` }),
      el("div", { class: "kpi-row" },
        kpi("Above 200-day average", pct(all.pct_above_200d), `${all.members} names`),
        kpi("New 52-week highs", String(all.new_highs ?? "—"), "today", "var(--data-up)"),
        kpi("New 52-week lows", String(all.new_lows ?? "—"), "today", "var(--data-down)"),
        kpi("Spread of 1-month returns", all.dispersion_1m == null ? "—" : all.dispersion_1m.toFixed(1) + " pts", "interquartile range")));
    const tb = el("tbody");
    for (const s of ["All", ...secs]) {
      const r = L[s] || {};
      const bar = el("span", { class: "ua-bar", style: `width:${Math.round((r.pct_above_200d || 0) * 100)}%` });
      tb.append(el("tr", { class: s === st.breadth ? "is-focus" : "", tabindex: "0", onclick: () => { st.breadth = s; breadth(); },
        onkeydown: (e) => { if (e.key === "Enter") { st.breadth = s; breadth(); } } },
        el("th", { scope: "row", text: s }), el("td", { class: "num", text: String(r.members ?? "—") }),
        el("td", { class: "num ua-barcell" }, bar, el("span", { text: pct(r.pct_above_200d) })),
        el("td", { class: "num", style: "color:var(--data-up)", text: String(r.new_highs ?? "—") }),
        el("td", { class: "num", style: "color:var(--data-down)", text: String(r.new_lows ?? "—") }),
        el("td", { class: "num", text: r.dispersion_1m == null ? "—" : r.dispersion_1m.toFixed(1) })));
    }
    H.append(el("div", { class: "table-wrap" }, el("table", { class: "data-table" },
      el("caption", { class: "sr-only", text: "Breadth by sector, latest day" }),
      el("thead", {}, el("tr", {}, ...["Sector", "Names", "Above 200-day", "52w highs", "52w lows", "1M spread (pts)"].map((t, i) => el("th", { scope: "col", class: i ? "num" : "", text: t })))),
      tb)), note("Select a sector to chart it. Sectors with fewer than 5 names priced are blank."));
    const S = b.sectors[st.breadth], A = b.sectors.All;
    const [w1, c1] = canvas("breadth1", 250, `Share of ${st.breadth} above the 200-day average, weekly since 2019`);
    const [w2, c2] = canvas("breadth2", 200, `New 52-week highs and lows, ${st.breadth}`);
    const [w3, c3] = canvas("breadth3", 200, `Spread of one-month returns, ${st.breadth}`);
    H.append(el("h3", { text: `${st.breadth}: share above the 200-day average` }), w1,
      el("h3", { text: "New 52-week highs and lows" }), w2,
      el("h3", { text: "Spread of 1-month returns inside the sector" }), w3,
      foot(`Weekly, last trading day of each week, ${b.dates[0]} to ${b.dates[b.dates.length - 1]}. Source: Yahoo Finance daily prices, data/universe/analytics.json. Stale and erratic series left out.`));
    const acc = css("--accent"), mut = css("--muted");
    const sets = [{ label: st.breadth, data: S.pct_above_200d.map((v) => (v == null ? null : v * 100)), borderColor: acc, backgroundColor: acc, borderWidth: 2, pointRadius: 0, spanGaps: true }];
    if (st.breadth !== "All") sets.push({ label: "All energy", data: A.pct_above_200d.map((v) => (v == null ? null : v * 100)), borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true });
    chart("breadth1", c1, { type: "line", data: { labels: b.dates, datasets: sets },
      options: { scales: { x: timeX(b.dates), y: { min: 0, max: 100, title: { display: true, text: "% of names" } } } } });
    chart("breadth2", c2, { type: "bar", data: { labels: b.dates, datasets: [
      { label: "New highs", data: S.new_highs, backgroundColor: css("--data-up") },
      { label: "New lows", data: S.new_lows.map((v) => (v == null ? null : -v)), backgroundColor: css("--data-down") }] },
      options: { scales: { x: Object.assign(timeX(b.dates), { stacked: true }), y: { stacked: true, title: { display: true, text: "names (lows below zero)" } } },
        plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${Math.abs(c.parsed.y)}` } } } } });
    chart("breadth3", c3, { type: "line", data: { labels: b.dates, datasets: [
      { label: "Interquartile range of 21-day returns", data: S.dispersion_1m, borderColor: acc, borderWidth: 1.5, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(b.dates), y: { min: 0, title: { display: true, text: "percentage points" } } } } });
  }

  // --------------------------------------------------------------------------------- correlation
  async function correlation() {
    const H = host("correlation"); const a = await load("analytics.json");
    H.replaceChildren();
    if (!a || !a.correlation) return H.append(note("Correlation data isn't available yet."));
    const c = a.correlation, secs = Object.keys(c.sectors);
    const S = c.sectors[st.corr], R = c.regimes[st.corr], n = c.dates.length - 1;
    const lead = R.current === "oil" ? "moves more with oil than with the S&P 500" : "moves more with the S&P 500 than with oil";
    H.append(el("h3", { text: `${st.corr} ${lead}: 60-day correlation ${S.oil[n]?.toFixed(2) ?? "—"} with oil, ${S.spx[n]?.toFixed(2) ?? "—"} with the S&P 500` }),
      el("div", { class: "ua-controls" }, select("Sector", secs.map((s) => [s, s]), st.corr, (v) => { st.corr = v; correlation(); })));
    const [w1, c1] = canvas("corr1", 260, `60-day correlation of ${st.corr} with oil, gas and the S&P 500`);
    H.append(w1, foot(`Shaded weeks: the sector's correlation with oil was above its correlation with the S&P 500 (${pct(R.oil_led_share)} of weeks since 2019). Sector = median daily return of its members; oil = USO, gas = UNG.`));
    const acc = css("--accent"), mut = css("--muted"), gil = css("--gilt");
    const boxes = {};
    R.segments.filter((g) => g.led_by === "oil").forEach((g, i) => {
      boxes["s" + i] = { type: "box", xMin: g.from, xMax: g.to, backgroundColor: alpha(gil.startsWith("#") ? gil : "#888888", 0.12), borderWidth: 0 };
    });
    boxes.zero = { type: "line", yMin: 0, yMax: 0, borderColor: mut, borderWidth: 1 };
    chart("corr1", c1, { type: "line", data: { labels: c.dates, datasets: [
      { label: "Oil (USO)", data: S.oil, borderColor: acc, borderWidth: 2, pointRadius: 0, spanGaps: true },
      { label: "S&P 500", data: S.spx, borderColor: mut, borderWidth: 1.5, pointRadius: 0, spanGaps: true },
      { label: "Gas (UNG)", data: S.gas, borderColor: mut, borderDash: [4, 3], borderWidth: 1, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(c.dates), y: { min: -1, max: 1, title: { display: true, text: "correlation, 60 trading days" } } },
        plugins: { annotation: { annotations: boxes } } } });
    // grid
    const M = c[st.corrWin];
    const t = el("table", { class: "data-table ua-matrix" },
      el("caption", { class: "sr-only", text: `Correlation of daily returns, last ${M.days} trading days` }),
      el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "" }), ...M.labels.map((l) => el("th", { scope: "col", class: "num", title: l, text: l.replace("Exploration & production", "E&P").replace("Oilfield ", "OF ").replace("Marketing & storage", "Marketing").replace("Gas transmission", "Gas trans.") })))),
      el("tbody", {}, ...M.values.map((row, i) => el("tr", {}, el("th", { scope: "row", text: M.labels[i] }),
        ...row.map((v) => el("td", { class: "num", style: v == null ? "" : `background:${alpha(acc.startsWith("#") ? acc : "#888888", Math.min(0.75, Math.abs(v) * 0.75))}${Math.abs(v || 0) > 0.55 ? ";color:var(--bg)" : ""}`, text: v == null ? "—" : v.toFixed(2) }))))));
    H.append(el("h3", { text: "Correlation grid" }),
      el("div", { class: "ua-controls" }, select("Window", [["matrix_60d", "Last 60 trading days"], ["matrix_252d", "Last 252 trading days"]], st.corrWin, (v) => { st.corrWin = v; correlation(); })),
      el("div", { class: "table-wrap" }, t),
      foot(`Daily returns to ${dateText(M.to)}. Darker cells: stronger correlation, either sign (the number shows the sign).`));
    const tb = el("tbody", {}, ...secs.map((s) => el("tr", {}, el("th", { scope: "row", text: s }),
      el("td", { class: "num", text: pct(c.regimes[s].oil_led_share) }),
      el("td", { text: c.regimes[s].current === "oil" ? "oil" : c.regimes[s].current === "equity" ? "S&P 500" : "—" }),
      el("td", { class: "num", text: String(c.regimes[s].segments.length) }))));
    H.append(el("h3", { text: "Which way each sector leans" }), el("div", { class: "table-wrap" }, el("table", { class: "data-table" },
      el("thead", {}, el("tr", {}, ...["Sector", "Weeks oil-led", "Moves more with now", "Switches since 2019"].map((x, i) => el("th", { scope: "col", class: i === 1 || i === 3 ? "num" : "", text: x })))), tb)));
  }

  // ----------------------------------------------------------------------------------- reactions
  async function reactions() {
    const H = host("reactions"); const a = await load("analytics.json");
    H.replaceChildren();
    const R = a && a.reactions && a.reactions.series;
    if (!R || !Object.keys(R).length) return H.append(note((a && a.reactions && a.reactions.missing) || "Reaction data isn't available yet."));
    if (!R[st.rxSeries]) st.rxSeries = Object.keys(R)[0];
    const s = R[st.rxSeries], cols = s.point_columns, bench = s.benchmark;
    const keys = Object.keys(s.stats).sort((x, y) => (x === bench ? -1 : y === bench ? 1 : 0));
    if (!s.stats[st.rxSector]) st.rxSector = keys[0];
    const f = s.stats[st.rxSector];
    const nameOf = (k) => (k === "oil" ? "Oil (USO)" : k === "gas" ? "Gas (UNG)" : k);
    H.append(el("h3", { text: `${nameOf(st.rxSector)}: ${signed(f.slope, 2, " pts")} on report day per 1 SD of ${s.label.toLowerCase()} surprise (t ${f.t ?? "—"}, ${f.n} reports)` }),
      el("div", { class: "ua-controls" }, select("Report", Object.entries(R).map(([k, v]) => [k, v.label]), st.rxSeries, (v) => { st.rxSeries = v; reactions(); })),
      note(`Surprise = the week's change minus the average change for the same week in the 5 prior years. 1 SD = ${s.surprise_sd?.toLocaleString()} ${s.unit || ""}. A positive surprise is a larger build (or smaller draw) than usual. Reports ${s.from} to ${s.to}.`));
    const tb = el("tbody");
    for (const k of keys) {
      const x = s.stats[k];
      tb.append(el("tr", { class: (k === st.rxSector ? "is-focus" : "") + (x.t != null && Math.abs(x.t) >= 2 ? " ua-strong" : ""), tabindex: "0",
        onclick: () => { st.rxSector = k; reactions(); }, onkeydown: (e) => { if (e.key === "Enter") { st.rxSector = k; reactions(); } } },
        el("th", { scope: "row", text: nameOf(k) }), el("td", { class: "num", text: String(x.n) }),
        el("td", { class: "num", style: `color:${tone(x.slope)}`, text: signed(x.slope, 2) }),
        el("td", { class: "num", text: x.t == null ? "—" : x.t.toFixed(1) }),
        el("td", { class: "num", text: x.corr == null ? "—" : x.corr.toFixed(2) }),
        ...["draws", "normal", "builds"].map((g) => el("td", { class: "num", style: `color:${tone(x[g].mean)}`, text: signed(x[g].mean, 2) }))));
    }
    H.append(el("div", { class: "table-wrap" }, el("table", { class: "data-table" },
      el("caption", { class: "sr-only", text: "Report-day return against the inventory surprise, by sector" }),
      el("thead", {}, el("tr", {}, ...["", "Reports", "Pts per 1 SD", "t", "Corr.", "Largest-draw third", "Middle third", "Largest-build third"].map((t, i) => el("th", { scope: "col", class: i ? "num" : "", text: t })))), tb)),
      note("Returns are percentage points, previous close to release-day close. Rows in bold: |t| ≥ 2. Select a row to plot it."));
    const ci = cols.indexOf(st.rxSector), zi = cols.indexOf("z");
    const pts = s.points.filter((p) => p[ci] != null && p[zi] != null).map((p) => ({ x: p[zi], y: p[ci], d: p[0] }));
    const xs = pts.map((p) => p.x), x0 = Math.min(...xs), x1 = Math.max(...xs);
    const my = pts.reduce((q, p) => q + p.y, 0) / pts.length, mx = xs.reduce((q, v) => q + v, 0) / xs.length;
    const [w, c] = canvas("rx", 300, `Report-day return of ${nameOf(st.rxSector)} against the surprise`);
    H.append(w, foot("Each dot is one weekly report. Line: least-squares fit. Source: EIA weekly inventories (data/eia/inventories_5y.json), Yahoo Finance prices."));
    chart("rx", c, { type: "scatter", data: { datasets: [
      { label: "Reports", data: pts, backgroundColor: alpha(css("--muted").startsWith("#") ? css("--muted") : "#888888", 0.45), pointRadius: 2.5 },
      { label: "Fit", type: "line", data: [{ x: x0, y: my + f.slope * (x0 - mx) }, { x: x1, y: my + f.slope * (x1 - mx) }], borderColor: css("--accent"), borderWidth: 2, pointRadius: 0 }] },
      options: { interaction: { mode: "nearest", intersect: true },
        scales: { x: { type: "linear", title: { display: true, text: "surprise, standard deviations (draw ← → build)" } },
                  y: { title: { display: true, text: "release-day return, percentage points" } } },
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (q) => (q.raw.d ? `${q.raw.d}: surprise ${q.raw.x.toFixed(2)} SD, ${signed(q.raw.y, 2, " pts")}` : "fit") } } } } });
  }

  // ------------------------------------------------------------------------------------ refining
  async function refining() {
    const H = host("refining"); const a = await load("analytics.json");
    H.replaceChildren();
    const k = a && a.crack;
    if (!k || k.missing) return H.append(note((k && k.missing) || "Crack spread data isn't available yet."));
    const L = k.latest;
    H.append(el("h3", { text: `Gulf Coast 3-2-1 crack: $${L.crack_321?.toFixed(2)}/bbl on ${dateText(L.date)}, ${pct(L.pctile_5y)} of the way up its 5-year range` }),
      el("div", { class: "kpi-row" },
        kpi("3-2-1 crack", `$${L.crack_321?.toFixed(2)}`, "per barrel"),
        kpi("5-year range", `$${L.min_5y?.toFixed(0)}–$${L.max_5y?.toFixed(0)}`, `percentile ${pct(L.pctile_5y)}`),
        kpi("Gasoline crack", `$${L.gas_crack?.toFixed(2)}`, "per barrel"),
        kpi("Diesel crack", `$${L.ulsd_crack?.toFixed(2)}`, "per barrel"),
        kpi("Refiners per $1 crack move", signed(k.fit_weekly.slope, 2, " pts"), `weekly, corr ${k.fit_weekly.corr?.toFixed(2)}; last 52 weeks ${signed(k.fit_52w.slope, 2, " pts")}`)));
    const [w1, c1] = canvas("crack1", 230, "3-2-1 crack spread, weekly");
    const [w2, c2] = canvas("crack2", 200, "Refining sector index, weekly");
    H.append(el("h3", { text: "3-2-1 crack spread" }), w1, el("h3", { text: "Refining sector (median daily return, 2018 = 100)" }), w2,
      foot(`Two charts on one time axis instead of two y-axes. Prices: ${k.provenance.prices}. Refining: ${k.provenance.refining}.`));
    const acc = css("--accent"), mut = css("--muted");
    chart("crack1", c1, { type: "line", data: { labels: k.dates, datasets: [
      { label: "3-2-1", data: k.crack_321, borderColor: acc, borderWidth: 2, pointRadius: 0, spanGaps: true },
      { label: "Gasoline", data: k.gas_crack, borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true },
      { label: "Diesel", data: k.ulsd_crack, borderColor: mut, borderDash: [4, 3], borderWidth: 1, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(k.dates), y: { title: { display: true, text: "$ per barrel" } } } } });
    chart("crack2", c2, { type: "line", data: { labels: k.dates, datasets: [
      { label: "Refining sector", data: k.refining_index, borderColor: mut, borderWidth: 1.5, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(k.dates), y: { type: "logarithmic", title: { display: true, text: "index, log scale" } } }, plugins: { legend: { display: false } } } });
  }

  // -------------------------------------------------------------------------------- fundamentals
  async function fundamentals() {
    const H = host("fundamentals"); const F = await load("fundamentals.json");
    H.replaceChildren();
    if (!F || !F.sectors) return H.append(note("Fundamentals aren't available yet (data/universe/fundamentals.json)."));
    const secs = F.sectors.map((s) => s.sector);
    if (!secs.includes(st.fund)) st.fund = secs[0];
    const S = F.sectors.find((s) => s.sector === st.fund);
    const Y = S.years.filter((y) => y.revenue != null);
    const last = Y[Y.length - 1] || {};
    H.append(el("h3", { text: `${st.fund}: ${bn(last.revenue)} revenue in ${last.year} across ${last.companies} filers, ${signed(last.revenue_growth != null ? last.revenue_growth * 100 : null, 1, "%")} on the same companies` }),
      el("div", { class: "ua-controls" }, select("Sector", secs.map((s) => [s, s]), st.fund, (v) => { st.fund = v; fundamentals(); })),
      el("div", { class: "kpi-row" },
        kpi("Capex / operating cash flow", pct(last.reinvestment), `${last.year}, ${last.matched_n} filers reporting both`),
        kpi("Real revenue growth", signed(last.real_revenue_growth != null ? last.real_revenue_growth * 100 : null, 1, "%"), S.deflator ? "2018 prices" : "no matched index", tone(last.real_revenue_growth)),
        kpi("Median FCF yield", pct(S.fcf_yield_median, 1), `${S.fcf_yield_n} companies, TTM`),
        kpi("Filers with data", String(S.companies), `of ${F.counts.filers} SEC filers in the universe`)));
    if (S.deflator_note) H.append(note(S.deflator_note + (S.r2_price != null ? ` (R² ${S.r2_price.toFixed(2)} over ${S.r2_n} years).` : ".")));
    else if (S.deflator) H.append(note(`Deflator: ${S.deflator_title} (${S.deflator}). R² of revenue growth on price growth ${S.r2_price?.toFixed(2) ?? "—"} over ${S.r2_n} years: real revenue keeps a meaningful volume and mix signal.`));
    const labels = Y.map((y) => String(y.year));
    const [w1, c1] = canvas("fund1", 240, `Operating cash flow and capital spending, ${st.fund}`);
    const [w2, c2] = canvas("fund2", 220, `Revenue, nominal and in 2018 prices, ${st.fund}`);
    H.append(el("h3", { text: "Operating cash flow and capital spending (companies reporting both)" }), w1, el("h3", { text: "Revenue: as reported and in 2018 prices" }), w2,
      foot("Sums over the filers that reported each year (the count changes year to year; growth figures use only companies present in both years). Calendar year = the year holding the middle of the fiscal year. Source: SEC XBRL company facts."));
    const acc = css("--accent"), mut = css("--muted");
    chart("fund1", c1, { type: "bar", data: { labels, datasets: [
      { label: "Operating cash flow", data: Y.map((y) => (y.ocf_matched == null ? null : y.ocf_matched / 1e9)), backgroundColor: mut },
      { label: "Capex", data: Y.map((y) => (y.capex_matched == null ? null : y.capex_matched / 1e9)), backgroundColor: acc }] },
      options: { scales: { x: {}, y: { beginAtZero: true, title: { display: true, text: "$ billions" } } },
        plugins: { tooltip: { callbacks: { afterBody: (it) => `${Y[it[0].dataIndex].matched_n} filers reporting both` } } } } });
    const ds = [{ label: "As reported", data: Y.map((y) => y.revenue / 1e9), borderColor: mut, borderWidth: 1.5, pointRadius: 2 }];
    if (S.deflator) ds.unshift({ label: "In 2018 prices", data: Y.map((y) => (y.real_revenue == null ? null : y.real_revenue / 1e9)), borderColor: acc, borderWidth: 2, pointRadius: 2 });
    chart("fund2", c2, { type: "line", data: { labels, datasets: ds },
      options: { scales: { x: {}, y: { beginAtZero: true, title: { display: true, text: "$ billions" } } } } });
    const tb = el("tbody", {}, ...Y.map((y) => el("tr", {},
      el("th", { scope: "row", text: String(y.year) }), el("td", { class: "num", text: String(y.companies) }),
      el("td", { class: "num", text: bn(y.revenue) }),
      el("td", { class: "num", style: `color:${tone(y.revenue_growth)}`, text: signed(y.revenue_growth != null ? y.revenue_growth * 100 : null, 1, "%") }),
      el("td", { class: "num", style: `color:${tone(y.real_revenue_growth)}`, text: signed(y.real_revenue_growth != null ? y.real_revenue_growth * 100 : null, 1, "%") }),
      el("td", { class: "num", text: bn(y.ocf) }), el("td", { class: "num", text: bn(y.capex) }), el("td", { class: "num", text: bn(y.fcf) }),
      el("td", { class: "num", text: pct(y.reinvestment) }))));
    H.append(el("div", { class: "table-wrap" }, el("table", { class: "data-table" },
      el("caption", { class: "sr-only", text: `${st.fund} fundamentals by calendar year` }),
      el("thead", {}, el("tr", {}, ...["Year", "Filers", "Revenue", "Growth", "Real growth", "Op. cash flow", "Capex", "FCF", "Capex / OCF"].map((t, i) => el("th", { scope: "col", class: i ? "num" : "", text: t })))), tb)));
    // FCF yield distribution
    const cs = F.companies.filter((c) => c.sector === st.fund && !c.currency && c.fcf_yield != null);
    const edges = [-0.3, -0.2, -0.1, -0.05, 0, 0.05, 0.1, 0.15, 0.2, 0.3];
    const bins = new Array(edges.length + 1).fill(0);
    cs.forEach((c) => { let i = edges.findIndex((e) => c.fcf_yield < e); bins[i < 0 ? edges.length : i]++; });
    const blab = ["< −30%", ...edges.slice(1).map((e, i) => `${Math.round(edges[i] * 100)} to ${Math.round(e * 100)}%`), "≥ 30%"];
    const [w3, c3] = canvas("fund3", 200, `Free-cash-flow yield of ${st.fund} companies`);
    H.append(el("h3", { text: `Free-cash-flow yield: median ${pct(S.fcf_yield_median, 1)} across ${cs.length} companies` }), w3,
      foot("TTM free cash flow (operating cash flow minus capex) divided by market value (cover-page shares × last close). Companies without a capex tag or current shares are left out."));
    chart("fund3", c3, { type: "bar", data: { labels: blab, datasets: [{ label: "Companies", data: bins,
      backgroundColor: blab.map((_, i) => (i <= 4 ? css("--data-down") : css("--data-up"))) }] },
      options: { interaction: { mode: "nearest", intersect: true }, scales: { x: { title: { display: true, text: "FCF yield" } }, y: { beginAtZero: true, ticks: { precision: 0 }, title: { display: true, text: "companies" } } }, plugins: { legend: { display: false } } } });
    const rows = F.companies.filter((c) => c.sector === st.fund).sort((p, q) => ((q.ttm || {}).revenue || 0) - ((p.ttm || {}).revenue || 0));
    const ct = el("tbody", {}, ...rows.map((c) => el("tr", {},
      el("th", { scope: "row", text: c.ticker }), el("td", { text: c.name }),
      el("td", { class: "num", text: bn((c.ttm || {}).revenue) }), el("td", { class: "num", text: bn((c.ttm || {}).fcf) }),
      el("td", { class: "num", style: `color:${tone(c.fcf_yield)}`, text: c.fcf_yield == null ? "—" : signed(c.fcf_yield * 100, 1, "%") }),
      el("td", { class: "num", text: bn((c.years || []).length ? c.years[c.years.length - 1].debt : null) }),
      el("td", { class: "ua-flags", text: c.currency ? `reports in ${c.currency}` : (c.flags || []).join("; ") }))));
    H.append(el("details", { class: "ua-details" }, el("summary", { text: `Companies (${rows.length}) and the checks they failed` }),
      el("div", { class: "table-wrap" }, el("table", { class: "data-table" },
        el("thead", {}, el("tr", {}, ...["Ticker", "Company", "TTM revenue", "TTM FCF", "FCF yield", "Debt", "Notes"].map((t, i) => el("th", { scope: "col", class: i >= 2 && i <= 5 ? "num" : "", text: t })))), ct))),
      foot(`As of ${dateText(F.as_of)}. ${F.counts.with_data} of ${F.counts.filers} filers have usable data; ${F.counts.other_currency} report in another currency and ${F.counts.no_facts} have no XBRL facts. ${F.provenance.source}.`));
  }

  const VIEWS = { breadth, correlation, reactions, refining, fundamentals };
  new MutationObserver(() => st.shown.forEach((v) => VIEWS[v] && VIEWS[v]())).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  window.UniverseAnalytics = {
    show(sub) {
      if (!VIEWS[sub]) return;
      st.shown.add(sub);
      VIEWS[sub]().catch((e) => { const h = host(sub); if (h) h.replaceChildren(note("Couldn't draw this view: " + e.message)); });
    },
  };
})();

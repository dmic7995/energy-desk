/* Rates & Risk tab (VIII): the Treasury curve and a bond pricer, the dollar swap curve rebuilt from DTCC
   trades with energy swap activity, a 99% VaR backtest on ECB reference rates, VIX/OVX regimes, and
   factor betas for the energy universe.
   Data: data/rates/curve.json (pipeline/rates_curve.py), data/rates/swaps.json (pipeline/swaps_dtcc.py),
   data/fx/var.json (pipeline/fx_var.py), data/risk/volatility.json (pipeline/vol_factors.py),
   data/risk/universe_risk.json (pipeline/universe_risk.py). Charts: Chart.js 4.6.3 (DESIGN.md §6): one
   focal series in the accent colour, context in muted grey, direction only in --data-up / --data-down,
   bars from zero, units on axes, source and date under every chart. Safe DOM building only (no innerHTML).
   No buy or sell language (DESIGN.md §1). */
(() => {
  if (window.RatesRisk) return;
  const cache = {};
  const charts = {};
  const st = { sector: "Exploration & production", shown: new Set(), coupon: 4, years: 10 };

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
  const fx = (v, d = 2) => (v == null || !isFinite(v) ? "—" : Number(v).toFixed(d));
  const pctv = (v, d = 2) => (v == null || !isFinite(v) ? "—" : Number(v).toFixed(d) + "%");
  const signed = (v, d = 2, unit = "") => {
    if (v == null || !isFinite(v)) return "—";
    const s = Math.abs(v).toFixed(d) + unit;
    return v > 0 ? "+" + s : v < 0 ? "−" + s : s;
  };
  const bp = (v) => (v == null || !isFinite(v) ? null : v * 100);
  const tone = (v) => (v == null ? "" : v > 0 ? "var(--data-up)" : v < 0 ? "var(--data-down)" : "var(--data-neutral)");
  const dateText = (s) => (s ? new Date(s.slice(0, 10) + "T00:00:00Z").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : "—");
  async function load(path) {
    if (cache[path] !== undefined) return cache[path];
    for (const u of [`./data/${path}`, `../data/${path}`]) {
      try { const r = await fetch(u, { cache: "no-cache" }); if (r.ok) return (cache[path] = await r.json()); } catch (_) { /* next */ }
    }
    return (cache[path] = null);
  }
  const host = (sub) => document.getElementById(`risk-${sub}`);
  const note = (t) => el("p", { class: "muted ua-note" }, t);
  const foot = (t) => el("p", { class: "ua-foot" }, t);
  const kpi = (label, value, sub, color) => el("div", { class: "kpi" },
    el("div", { class: "kpi-label", text: label }),
    el("div", { class: "kpi-value", style: color ? `color:${color}` : null, text: value }),
    sub ? el("div", { class: "kpi-sub", text: sub }) : null);
  const select = (label, opts, value, on) => {
    const id = "rr-" + label.toLowerCase().replace(/[^a-z]+/g, "-");
    const s = el("select", { id, onchange: (e) => on(e.target.value) },
      ...opts.map(([v, t]) => el("option", { value: v, selected: v === value, text: t })));
    return el("label", { class: "ua-control", for: id }, el("span", { text: label }), s);
  };
  const table = (caption, heads, rows, numFrom = 1) => el("div", { class: "table-wrap", tabindex: "0", role: "region", "aria-label": caption }, el("table", { class: "data-table" },
    el("caption", { class: "sr-only", text: caption }),
    el("thead", {}, el("tr", {}, ...heads.map((t, i) => el("th", { scope: "col", class: i >= numFrom ? "num" : "", text: t })))),
    el("tbody", {}, ...rows)));
  function canvas(key, h = 260, label) {
    const c = el("canvas", { role: "img", "aria-label": label || key });
    return [el("div", { class: "ua-chart", style: `height:${h}px` }, c), c];
  }
  function chart(key, c, cfg) {
    if (charts[key]) charts[key].destroy();
    if (!window.Chart) return;
    const ink = css("--ink"), muted = css("--muted"), line = css("--line");
    window.Chart.defaults.color = muted;
    window.Chart.defaults.font.family = css("--sans") || "system-ui";
    cfg.options = Object.assign({ responsive: true, maintainAspectRatio: false,
      animation: { duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 400 },
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: ink, boxWidth: 12 } }, tooltip: {} } }, cfg.options || {});
    for (const ax of Object.values(cfg.options.scales || {})) {
      ax.grid = Object.assign({ color: alpha(line.startsWith("#") ? line : "#888888", 0.25) }, ax.grid || {});
      ax.ticks = Object.assign({ color: muted }, ax.ticks || {});
      if (ax.title) ax.title.color = muted;
    }
    charts[key] = new window.Chart(c, cfg);
  }
  const timeX = (labels) => ({ type: "category", labels, ticks: { maxTicksLimit: 8, autoSkip: true,
    callback(v) { const s = this.getLabelForValue(v); return s ? s.slice(0, 7) : ""; } } });
  const tenorX = (title = "maturity (years)") => ({ type: "linear", min: 0, max: 30, title: { display: true, text: title } });
  const LIGHT = { green: "var(--data-up)", yellow: "var(--gilt)", red: "var(--data-down)" };
  const lightCell = (text, light) => el("td", { class: "num" },
    light ? el("span", { class: "rr-dot", "aria-hidden": "true", style: `background:${LIGHT[light]}` }) : null, text);
  const yieldFrame = () => new Promise((r) => setTimeout(r, 0));

  // ------------------------------------------------------------------------------- bond maths (client)
  function discount(nodes, t) {
    if (t <= 0) return 1;
    const p = nodes;
    if (t <= p[0].t) return Math.pow(p[0].df, t / p[0].t);
    for (let i = 1; i < p.length; i++) {
      if (t <= p[i].t) {
        const w = (t - p[i - 1].t) / (p[i].t - p[i - 1].t);
        return Math.exp((1 - w) * Math.log(p[i - 1].df) + w * Math.log(p[i].df));
      }
    }
    const last = p[p.length - 1];
    return Math.pow(last.df, t / last.t);
  }
  function priceBond(nodes, coupon, years) {
    const n = Math.round(years * 2), c = coupon / 2, times = [], flows = [];
    for (let k = 1; k <= n; k++) { times.push(k / 2); flows.push(c + (k === n ? 100 : 0)); }
    const price = flows.reduce((s, f, i) => s + f * discount(nodes, times[i]), 0);
    const pv = (y) => flows.reduce((s, f, i) => s + f / Math.pow(1 + y / 2, 2 * times[i]), 0);
    let lo = -0.05, hi = 0.5;
    for (let i = 0; i < 200; i++) { const m = (lo + hi) / 2; if (pv(m) > price) lo = m; else hi = m; }
    const y = (lo + hi) / 2, p0 = pv(y);
    const mac = flows.reduce((s, f, i) => s + times[i] * f / Math.pow(1 + y / 2, 2 * times[i]), 0) / p0;
    const mod = mac / (1 + y / 2);
    return { price, ytm: y * 100, mac, mod, dv01: mod * price / 10000 };
  }

  /* Curve shape against its own history (dashboard-design: every number answers "compared to what"):
     three slopes, each ranked among the daily readings since 2018 (the history is weekly before that, so
     it is left out of the rank), its four-week change, and how long it has kept its sign. */
  function curveShape(c) {
    const h = c.history || {}, D = h.date || [];
    const start = D.findIndex((d) => d >= "2018-01-01");
    const slopes = [["10-year less 2-year", "10Y", "2Y"], ["10-year less 3-month", "10Y", "3M"], ["30-year less 5-year", "30Y", "5Y"]];
    const rows = slopes.map(([label, a, b]) => {
      const A = h[a] || [], B = h[b] || [];
      const s = D.map((_, i) => (isFinite(A[i]) && isFinite(B[i]) ? (A[i] - B[i]) * 100 : null));
      const n = s.length - 1, now = s[n];
      if (now == null) return el("tr", {}, el("th", { scope: "row", text: label }), el("td", { class: "num", colspan: "4", text: "—" }));
      const cut = new Date(D[n]); cut.setDate(cut.getDate() - 28);
      let j = n; while (j > 0 && new Date(D[j]) > cut) j--;
      const win = s.slice(Math.max(0, start)).filter((x) => x != null);
      const pct = win.length >= 250 ? win.filter((x) => x <= now).length / win.length : null;
      let k = n; while (k > 0 && s[k - 1] != null && Math.sign(s[k - 1]) === Math.sign(now)) k--;
      const chg = s[j] != null ? now - s[j] : null;
      const sign = (v) => (v > 0 ? "+" : v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(0);
      return el("tr", {},
        el("th", { scope: "row", text: label }),
        el("td", { class: "num", text: sign(now) + " bp" + (now < 0 ? " (inverted)" : "") }),
        el("td", { class: "num", text: chg != null ? sign(chg) + " bp" : "—" }),
        el("td", { class: "num", text: pct != null ? Math.round(pct * 100) + "%" : "—" }),
        el("td", { class: "num", text: `${now < 0 ? "inverted" : "positive"} since ${D[k]}` }));
    });
    const wrap = el("div", {});
    wrap.append(el("h3", { text: "Curve shape against its history" }),
      table("Treasury curve slopes against their history since 2018", ["Slope", "Now", "4 weeks", "Pctl since 2018", "Sign held"], rows),
      foot(`Percentile: share of daily readings since 2018 at or below today's slope (${D.length - Math.max(0, start)} readings). Par yields from the US Treasury, ${dateText(c.as_of)}.`));
    return wrap;
  }

  // ----------------------------------------------------------------------------------- the curve
  async function curve() {
    const H = host("curve"); const c = await load("rates/curve.json");
    H.replaceChildren();
    if (!c) return H.append(note("The Treasury curve isn't available yet (data/rates/curve.json)."));
    const P = c.par, B = c.brief_inputs || {};
    H.append(el("h3", { text: `10-year Treasury par yield ${pctv(P["10Y"])} on ${dateText(c.as_of)}; 10y–2y slope ${signed(bp(B.slope_10y_2y_pct), 0, " bp")}` }),
      el("div", { class: "kpi-row" },
        kpi("3-month bill", pctv(P["3M"]), "par yield"), kpi("2-year", pctv(P["2Y"]), "par yield"),
        kpi("10-year", pctv(P["10Y"]), `zero ${pctv(B.rf_10y_zero_cc_pct)} (continuous)`), kpi("30-year", pctv(P["30Y"]), "par yield"),
        kpi("10y – 3m", signed(bp(B.slope_10y_3m_pct), 0, " bp"), "curve slope", tone(B.slope_10y_3m_pct))));
    H.append(curveShape(c));
    const [w1, c1] = canvas("curve1", 280, "Treasury par and zero curves today, with the par curve a week, a month and a year earlier");
    const [w2, c2] = canvas("curve2", 240, "Treasury 2-year and 10-year par yields and the 10y–2y slope since 1990");
    // pricer
    const out = el("div", { class: "kpi-row", "aria-live": "polite" });
    const draw = () => {
      const r = priceBond(c.nodes, st.coupon, st.years);
      out.replaceChildren(kpi("Price per 100", fx(r.price, 2), `${st.years}-year ${st.coupon}% bond`),
        kpi("Yield to maturity", pctv(r.ytm, 3), "semi-annual"), kpi("Modified duration", fx(r.mod, 2), "years"),
        kpi("DV01", fx(r.dv01, 4), "per 100 face, per basis point"));
    };
    const num = (label, key, min, max, step) => {
      const id = `rr-bond-${key}`;
      const i = el("input", { id, type: "number", min, max, step, value: st[key], inputmode: "decimal",
        oninput: (e) => { const v = parseFloat(e.target.value); if (isFinite(v) && v >= min && v <= max) { st[key] = key === "years" ? Math.round(v * 2) / 2 : v; draw(); } } });
      return el("label", { class: "ua-control", for: id }, el("span", { text: label }), i);
    };
    H.append(el("h3", { text: "Par and zero curves" }), w1,
      foot(`Par yields from the Treasury; zero rates bootstrapped (bills as zero rates, par yields linear at half-year nodes, stripped in order). Source: ${c.provenance.source}, ${dateText(c.as_of)}.`),
      el("h3", { text: "Price a bond on today's curve" }),
      el("div", { class: "ua-controls" }, num("Coupon (%)", "coupon", 0, 15, 0.125), num("Maturity (years)", "years", 0.5, 30, 0.5)), out,
      note(`Settles on a coupon date (no accrued interest), semi-annual coupons, each cash flow discounted on the bootstrapped curve. Example on file: ${c.example_bond.label}: ${fx(c.example_bond.price, 2)}.`),
      el("h3", { text: "2-year and 10-year yields and the slope" }), w2,
      foot(`Daily since 2018, Fridays before. ${c.provenance.rows.toLocaleString()} published days from ${c.provenance.first_date}. Source: US Treasury.`));
    draw();
    const acc = css("--accent"), mut = css("--muted"), line = css("--line") || mut;
    const pts = (par) => Object.entries(par).map(([k, v]) => ({ x: k.endsWith("W") ? 0.125 : k.endsWith("M") ? parseFloat(k) / 12 : parseFloat(k), y: v })).sort((a, b) => a.x - b.x);
    const sets = [{ label: `Par ${c.as_of}`, data: pts(P), borderColor: acc, backgroundColor: acc, borderWidth: 2, pointRadius: 3 },
      { label: "Zero (semi-annual)", data: c.nodes.map((n) => ({ x: n.t, y: n.zero_sa })), borderColor: acc, borderDash: [5, 4], borderWidth: 1.5, pointRadius: 0 }];
    for (const [k, lab, a] of [["1w", "a week earlier", 0.9], ["1m", "a month earlier", 0.6], ["1y", "a year earlier", 0.35]]) {
      const cc = c.compare[k];
      if (cc) sets.push({ label: `Par ${lab} (${cc.date})`, data: pts(cc.par), borderColor: alpha(mut.startsWith("#") ? mut : "#888888", a), borderWidth: 1, pointRadius: 0 });
    }
    await yieldFrame(); chart("curve1", c1, { type: "line", data: { datasets: sets }, options: { interaction: { mode: "nearest", intersect: false },
      scales: { x: tenorX(), y: { title: { display: true, text: "yield (%)" } } } } });
    const endLabels = { id: "endLabels", afterDatasetsDraw(ch) { const { ctx, chartArea } = ch; ctx.save();
      ctx.font = `500 11px ${css("--sans") || "system-ui"}`; ctx.textBaseline = "middle";
      const items = [];
      ch.data.datasets.forEach((ds, i) => { const m = ch.getDatasetMeta(i); if (m.hidden) return;
        for (let j = m.data.length - 1; j >= 0; j--) { if (ds.data[j] != null) { items.push({ x: m.data[j].x + 6, y: m.data[j].y, label: ds.label, color: ds.borderColor }); break; } } });
      items.sort((a, b) => a.y - b.y);
      for (let i = 1; i < items.length; i++) if (items[i].y - items[i - 1].y < 13) items[i].y = items[i - 1].y + 13;
      const avail = ch.width - chartArea.right - 8;
      items.forEach((it) => { ctx.fillStyle = it.color;
        if (ctx.measureText(it.label).width > avail && it.label.includes(" (")) {
          const [a, b] = it.label.split(" (");
          ctx.fillText(a, it.x, it.y - 6); ctx.fillText("(" + b, it.x, it.y + 7);
        } else ctx.fillText(it.label, it.x, it.y); });
      ctx.restore(); } };
    const h = c.history, N = h.date.length, stride = Math.max(1, Math.floor(N / 900));
    const keep = []; // display-only stride keeps focalArea fill under the 50 ms frame budget; curveShape uses full history
    for (let i = 0; i < N; i += stride) keep.push(i);
    if (N && keep[keep.length - 1] !== N - 1) keep.push(N - 1);
    const hd = keep.map((i) => h.date[i]);
    await yieldFrame(); chart("curve2", c2, { type: "line", plugins: [endLabels], data: { labels: hd, datasets: [
      (window.EDC ? EDC.focalArea({ label: "10-year", data: keep.map((i) => h["10Y"][i]), spanGaps: true }, "--accent") : { label: "10-year", data: keep.map((i) => h["10Y"][i]), borderColor: acc, borderWidth: 1.5, pointRadius: 0, spanGaps: true }),
      { label: "2-year", data: keep.map((i) => h["2Y"][i]), borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true },
      { label: "10y – 2y (percentage points)", data: keep.map((i) => h.s10_2[i]), borderColor: css("--gilt"), borderWidth: 1.5, borderDash: [3, 3], pointRadius: 0, spanGaps: true }] },
      options: { animation: false, layout: { padding: { right: 120 } }, plugins: { legend: { display: false }, tooltip: {} },
        scales: { x: timeX(hd), y: { title: { display: true, text: "percent / percentage points" } } } } });
  }

  // ----------------------------------------------------------------------------------- swaps
  async function swaps() {
    const H = host("swaps"); const s = await load("rates/swaps.json"); const c = await load("rates/curve.json");
    H.replaceChildren();
    if (!s || !s.curve || !s.curve.length) return H.append(note("The swap curve isn't available yet (data/rates/swaps.json)."));
    const by = Object.fromEntries(s.curve.map((r) => [r.tenor, r]));
    const t10 = by[10] || {};
    const sp10 = s.spreads_bp["10"];
    H.append(el("h3", { text: `10-year SOFR swap ${pctv(t10.median, 3)} on ${dateText(s.as_of)}, the median of ${t10.trades ?? "—"} trades; ${sp10 == null ? "" : Math.abs(sp10).toFixed(0) + " bp " + (sp10 < 0 ? "below" : "above") + " the 10-year Treasury"}` }),
      el("div", { class: "kpi-row" }, ...[2, 5, 10, 30].map((t) => kpi(`${t}-year swap`, pctv(by[t]?.median, 3), by[t] ? `${by[t].trades} trades · spread ${signed(s.spreads_bp[String(t)], 0, " bp")}` : "no trades"))));
    const [w1, c1] = canvas("sw1", 270, "SOFR swap curve from DTCC trades with the interquartile range, against the Treasury par curve");
    const [w2, c2] = canvas("sw2", 200, "Swap spread to the Treasury par curve by tenor, basis points");
    const [w3, c3] = canvas("sw3", 230, "10-year SOFR swap median and 2- and 30-year medians, daily");
    H.append(el("h3", { text: "Swap curve from trades" }), w1,
      foot(`Median fixed rate of spot-starting, unpackaged USD SOFR OIS trades at each standard tenor; whiskers are the 25th–75th percentiles. ${s.provenance.source}, report of ${dateText(s.as_of)}; Treasury par curve of ${dateText(s.treasury_date)}.`),
      el("h3", { text: "Swap spreads" }), w2,
      foot("Swap rate minus the Treasury par yield at the same maturity (interpolated). Negative spreads mean swaps trade below Treasuries."),
      el("h3", { text: "Swap rates over time" }), w3,
      foot(`${s.provenance.days_stored} reporting days from ${s.provenance.first_date}; DTCC keeps about a year of daily files, so the history grows from there.`));
    const acc = css("--accent"), mut = css("--muted");
    const tre = c ? Object.entries(c.par).map(([k, v]) => ({ x: k.endsWith("W") ? 0.125 : k.endsWith("M") ? parseFloat(k) / 12 : parseFloat(k), y: v })).filter((p) => p.x >= 1).sort((a, b) => a.x - b.x) : [];
    const sets = [{ label: "SOFR swap (median trade)", data: s.curve.filter((r) => r.tenor <= 30).map((r) => ({ x: r.tenor, y: r.median })), borderColor: acc, backgroundColor: acc, borderWidth: 2, pointRadius: 3 },
      { label: "25th percentile", data: s.curve.filter((r) => r.tenor <= 30).map((r) => ({ x: r.tenor, y: r.p25 })), borderColor: alpha(acc.startsWith("#") ? acc : "#888888", 0.35), borderWidth: 1, pointRadius: 0 },
      { label: "75th percentile", data: s.curve.filter((r) => r.tenor <= 30).map((r) => ({ x: r.tenor, y: r.p75 })), borderColor: alpha(acc.startsWith("#") ? acc : "#888888", 0.35), borderWidth: 1, pointRadius: 0 }];
    if (tre.length) sets.push({ label: "Treasury par", data: tre, borderColor: mut, borderWidth: 1.5, borderDash: [4, 3], pointRadius: 2 });
    await yieldFrame(); chart("sw1", c1, { type: "line", data: { datasets: sets }, options: { interaction: { mode: "nearest", intersect: false }, scales: { x: tenorX(), y: { title: { display: true, text: "rate (%)" } } } } });
    const ten = Object.keys(s.spreads_bp).map(Number).sort((a, b) => a - b);
    await yieldFrame(); chart("sw2", c2, { type: "bar", data: { labels: ten.map((t) => t + "y"), datasets: [{ label: "Spread (bp)", data: ten.map((t) => s.spreads_bp[String(t)]),
      backgroundColor: ten.map((t) => (s.spreads_bp[String(t)] < 0 ? css("--data-down") : css("--data-up"))) }] },
      options: { plugins: { legend: { display: false } }, scales: { x: { title: { display: true, text: "maturity" } }, y: { beginAtZero: true, title: { display: true, text: "basis points" } } } } });
    const hh = s.history;
    await yieldFrame(); chart("sw3", c3, { type: "line", data: { labels: hh.date, datasets: [
      { label: "10-year", data: hh.y10, borderColor: acc, borderWidth: 1.5, pointRadius: 0, spanGaps: true },
      { label: "2-year", data: hh.y2, borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true },
      { label: "30-year", data: hh.y30, borderColor: mut, borderDash: [3, 3], borderWidth: 1, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(hh.date), y: { title: { display: true, text: "rate (%)" } } } } });
    // energy swaps
    const E = s.energy || {};
    if (E.latest && E.latest.length) {
      const fams = [...new Set(E.latest.map((r) => r.family))];
      const rows = E.latest.map((r) => el("tr", {},
        el("th", { scope: "row", text: r.family }), el("td", { class: "num", text: String(r.trades) }),
        el("td", { text: r.price_unit || "—" }), el("td", { class: "num", text: String(r.priced) }),
        el("td", { class: "num", text: r.median_price == null ? "—" : fx(r.median_price, 3) }),
        el("td", { class: "num", text: r.qty == null ? "—" : Number(r.qty).toLocaleString() + " " + (r.qty_unit || "") })));
      const [w4, c4] = canvas("sw4", 220, "New energy swap trades per week by family");
      H.append(el("h3", { text: `Energy swaps reported on ${dateText(E.as_of)}: ${fams.length} families` }),
        table("Energy swap prints by family and price unit", ["Family", "Trades", "Price unit", "Priced", "Median price", "Quantity"], rows),
        note("Prices are summarised per price unit because one family mixes contracts. Units as DTCC reports them: BARL barrel, USGA US gallon, MBTU million British thermal units, MWHO megawatt-hour, THMS therm, TONE metric tonne, LITR litre; ACCY is reported without a physical unit. Trades without a price count toward Trades only; a quantity of 10 billion units or more in one trade is a reporting error and is left out of Quantity."),
        el("h3", { text: "Energy swap trades per week" }), w4,
        foot(`New trades not later cancelled, from the DTCC commodities report. ${E.dates.length} days from ${E.dates[0]}.`));
      // weekly totals (weeks labelled by their Friday): lighter to draw and easier to read than daily bars
      const wk = (d) => { const t = new Date(d + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() + ((5 - t.getUTCDay() + 7) % 7)); return t.toISOString().slice(0, 10); };
      const weeks = [...new Set(E.dates.map(wk))];
      const idx = Object.fromEntries(weeks.map((w, i) => [w, i]));
      const greys = [0.85, 0.65, 0.5, 0.38, 0.28, 0.2];
      const ds = Object.entries(E.trades_by_family).map(([f, v], i) => {
        const tot = new Array(weeks.length).fill(0);
        v.forEach((n, j) => { if (n) tot[idx[wk(E.dates[j])]] += n; });
        return { label: f, data: tot, stack: "a", backgroundColor: f === "Crude oil" ? acc : alpha(mut.startsWith("#") ? mut : "#888888", greys[i % greys.length]) };
      });
      await yieldFrame(); chart("sw4", c4, { type: "bar", data: { labels: weeks, datasets: ds },
        options: { scales: { x: Object.assign(timeX(weeks), { stacked: true }), y: { stacked: true, beginAtZero: true, title: { display: true, text: "trades per week" } } } } });
    }
  }

  // ---------------------------------------------------------------------------------- FX & VaR
  async function fxvar() {
    const H = host("fxvar"); const v = await load("fx/var.json");
    H.replaceChildren();
    if (!v || !v.pairs) return H.append(note("The VaR backtest isn't available yet (data/fx/var.json)."));
    const E = v.pairs.find((p) => p.ccy === "EUR");
    H.append(el("h3", { text: `Euro-dollar broke its 99% one-day VaR ${E.breaks} times against ${E.expected} expected since ${E.first_test_day.slice(0, 4)} (Kupiec p = ${E.kupiec_p < 0.001 ? E.kupiec_p.toExponential(1) : E.kupiec_p.toFixed(3)})` }),
      el("div", { class: "kpi-row" },
        kpi("Breaks", String(E.breaks), `${E.test_days.toLocaleString()} test days`), kpi("Expected at 1%", String(E.expected), "breaks"),
        kpi("Back-to-back breaks", String(E.back_to_back_breaks), `independence p = ${E.independence_p.toFixed(2)}`),
        kpi("Last 250 days", String(E.breaks_last_250), `Basel ${E.traffic_light}`),
        kpi("VaR now", pctv(-E.var_latest * 100, 2), "one-day loss at 99%")));
    const [w1, c1] = canvas("fx1", 280, "Euro-dollar daily log returns, the 99% VaR line and the breaks");
    const [w2, c2] = canvas("fx2", 200, "Euro-dollar VaR breaks per year against the 1% expectation");
    const rows = v.pairs.map((p) => el("tr", {},
      el("th", { scope: "row", text: p.pair }), el("td", { text: p.name }),
      el("td", { class: "num", text: p.test_days.toLocaleString() }), el("td", { class: "num", text: String(p.breaks) }),
      el("td", { class: "num", text: String(p.expected) }), el("td", { class: "num", text: fx(p.breaks / p.expected, 2) }),
      el("td", { class: "num", text: p.kupiec_p < 0.001 ? "<0.001" : p.kupiec_p.toFixed(3) }),
      el("td", { class: "num", text: p.independence_p < 0.001 ? "<0.001" : p.independence_p.toFixed(3) }),
      lightCell(`${p.breaks_last_250} (${p.traffic_light})`, p.traffic_light)));
    H.append(el("h3", { text: "Returns, VaR and breaks" }), w1,
      foot(`Daily log returns of USD per EUR. VaR(t) is the 1st percentile of the previous ${v.window} returns, so each forecast uses only earlier days. Source: ${v.provenance.source}, to ${dateText(v.as_of)}.`),
      el("h3", { text: "Breaks per year" }), w2,
      el("h3", { text: "Every currency against the dollar" }),
      table("VaR backtest by currency", ["Pair", "Currency", "Test days", "Breaks", "Expected", "Ratio", "Kupiec p", "Independence p", "Last 250"], rows, 2),
      note("Kupiec tests whether the share of breaks is 1%; independence tests whether breaks cluster (a break more likely after a break). A ratio above 1 means the historical window understated the tails. Basel light on the last 250 days: green 0–4, yellow 5–9, red 10 or more."),
      foot(`Method: ${v.provenance.method}.`));
    const S = v.eurusd_chart, acc = css("--accent"), mut = css("--muted");
    const brk = S.date.map((d, i) => (S.break[i] ? S.ret[i] * 100 : null));
    await yieldFrame(); chart("fx1", c1, { type: "line", data: { labels: S.date, datasets: [
      { label: "Daily return (%)", data: S.ret.map((x) => x * 100), borderColor: alpha(mut.startsWith("#") ? mut : "#888888", 0.55), borderWidth: 0.6, pointRadius: 0 },
      { label: "99% VaR (%)", data: S.var.map((x) => x * 100), borderColor: acc, borderWidth: 1.5, pointRadius: 0 },
      { label: "Break", data: brk, showLine: false, pointRadius: 2.5, pointBackgroundColor: css("--data-down"), borderColor: css("--data-down") }] },
      options: { animation: false, interaction: { mode: "nearest", intersect: false }, plugins: { decimation: { enabled: true } },
        scales: { x: timeX(S.date), y: { title: { display: true, text: "daily log return (%)" } } } } });
    const yrs = Object.keys(E.breaks_by_year).sort();
    const days = {}; S.date.forEach((d) => { days[d.slice(0, 4)] = (days[d.slice(0, 4)] || 0) + 1; });
    await yieldFrame(); chart("fx2", c2, { type: "bar", data: { labels: yrs, datasets: [
      { label: "Breaks", data: yrs.map((y) => E.breaks_by_year[y]), backgroundColor: acc },
      { type: "line", label: "Expected (1% of days)", data: yrs.map((y) => (days[y] || 0) / 100), borderColor: mut, borderWidth: 1, pointRadius: 0, borderDash: [4, 3] }] },
      options: { scales: { x: { title: { display: true, text: "year" } }, y: { beginAtZero: true, title: { display: true, text: "breaks" } } } } });
  }

  // ------------------------------------------------------------------------------- volatility
  async function volatility() {
    const H = host("volatility"); const v = await load("risk/volatility.json"); const u = await load("risk/universe_risk.json");
    H.replaceChildren();
    if (!v) return H.append(note("Volatility data isn't available yet (data/risk/volatility.json)."));
    const L = v.latest;
    const pc = (p) => (p == null ? "—" : Math.round(p * 100) + "th pct");
    H.append(el("h3", { text: `OVX ${fx(L.ovx, 1)} (${L.ovx_regime}, ${pc(L.ovx_pctl)} of five years); VIX ${fx(L.vix, 1)} (${L.vix_regime}) on ${dateText(v.as_of)}` }),
      el("div", { class: "kpi-row" },
        kpi("OVX (oil)", fx(L.ovx, 2), `${L.ovx_regime} · ${pc(L.ovx_pctl)}`), kpi("VIX (S&P 500)", fx(L.vix, 2), `${L.vix_regime} · ${pc(L.vix_pctl)}`),
        kpi("OVX ÷ VIX", fx(L.ratio, 2), `${pc(L.ratio_pctl)}`)));
    const h = v.history;
    const [w1, c1] = canvas("vol1", 260, "OVX and VIX daily since 2018");
    const [w2, c2] = canvas("vol2", 200, "OVX and VIX percentile ranks against the previous five years");
    H.append(el("h3", { text: "Oil and equity implied volatility" }), w1,
      el("h3", { text: "Where each sits against its own last five years" }), w2,
      foot(`Rank against the previous 1,260 trading days with today left out; calm below the 33rd percentile, stressed above the 67th. Sources: Cboe VIX and OVX history, to ${dateText(v.as_of)}.`));
    const acc = css("--accent"), mut = css("--muted");
    await yieldFrame(); chart("vol1", c1, { type: "line", data: { labels: h.date, datasets: [
      { label: "OVX", data: h.ovx, borderColor: acc, borderWidth: 1.5, pointRadius: 0, spanGaps: true },
      { label: "VIX", data: h.vix, borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(h.date), y: { type: "logarithmic", title: { display: true, text: "index points (log scale)" } } } } });
    await yieldFrame(); chart("vol2", c2, { type: "line", data: { labels: h.date, datasets: [
      { label: "OVX percentile", data: h.ovx_pctl.map((p) => (p == null ? null : p * 100)), borderColor: acc, borderWidth: 1.2, pointRadius: 0, spanGaps: true },
      { label: "VIX percentile", data: h.vix_pctl.map((p) => (p == null ? null : p * 100)), borderColor: mut, borderWidth: 1, pointRadius: 0, spanGaps: true }] },
      options: { scales: { x: timeX(h.date), y: { min: 0, max: 100, title: { display: true, text: "percentile (33 / 67 mark the regimes)" } } } } });
    if (u && u.sectors) {
      const rows = u.sectors.filter((s) => s.ovx_regime_mean_daily_pct && s.n >= 3).map((s) => {
        const g = s.ovx_regime_mean_daily_pct;
        const cell = (k) => el("td", { class: "num", style: `color:${tone(g[k]?.mean)}`, text: g[k] ? signed(g[k].mean, 3, "%") : "—" });
        return el("tr", {}, el("th", { scope: "row", text: s.sector }), el("td", { class: "num", text: String(s.n) }), cell("calm"), cell("normal"), cell("stressed"));
      });
      const anyS = u.sectors.find((s) => s.ovx_regime_mean_daily_pct);
      const d = anyS ? anyS.ovx_regime_mean_daily_pct : {};
      H.append(el("h3", { text: "How each sector moved on calm, normal and stressed OVX days" }),
        table("Average daily return of the sector's median member by OVX regime", ["Sector", "Names", "Calm", "Normal", "Stressed"], rows),
        note(`Same-day averages of the median member's daily return since 2018 (${d.calm?.days ?? "—"} calm, ${d.normal?.days ?? "—"} normal, ${d.stressed?.days ?? "—"} stressed days). Descriptive, not a forecast.`));
    }
  }

  // ---------------------------------------------------------------------------------- factors
  async function factors() {
    const H = host("factors"); const u = await load("risk/universe_risk.json");
    H.replaceChildren();
    if (!u || !u.members) return H.append(note("Factor betas aren't available yet (data/risk/universe_risk.json)."));
    const secs = u.sectors.filter((s) => s.n >= 3).map((s) => s.sector);
    if (!secs.includes(st.sector)) st.sector = secs[0];
    const S = u.sectors.find((s) => s.sector === st.sector);
    const mb = S.median_betas;
    H.append(el("h3", { text: `${st.sector}: median oil-industry beta ${fx(mb.oilx, 2)} beyond the market and market beta ${fx(mb.mkt_rf, 2)} (${S.n} names, factors to ${dateText(u.factors_last_date)})` }),
      el("div", { class: "ua-controls" }, select("Sector", secs.map((s) => [s, s]), st.sector, (v) => { st.sector = v; factors(); })));
    const [w1, c1] = canvas("fac1", 220, `Median factor betas of ${st.sector}`);
    const labels = { mkt_rf: "Market", smb: "Size", hml: "Value", rmw: "Profitability", cma: "Investment", mom: "Momentum", oilx: "Oil industry" };
    const K = Object.keys(labels);
    H.append(w1, foot("Median across the sector of OLS betas on three years of daily excess returns. Oil industry is the French Oil portfolio's excess return minus the market's: exposure to oil stocks beyond the market."));
    await yieldFrame(); chart("fac1", c1, { type: "bar", data: { labels: K.map((k) => labels[k]), datasets: [{ label: "Median beta", data: K.map((k) => mb[k]),
      backgroundColor: K.map((k) => (k === "oilx" ? css("--accent") : alpha(css("--muted").startsWith("#") ? css("--muted") : "#888888", 0.6))) }] },
      options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, title: { display: true, text: "beta" } } } } });
    const mem = u.members.filter((m) => m.sector === st.sector && m.factors && !m.thin).sort((a, b) => b.factors.oilx - a.factors.oilx);
    const rows = mem.map((m) => {
      const f = m.factors, vr = m.var || {};
      return el("tr", {}, el("th", { scope: "row", text: m.ticker }), el("td", { text: m.name || "" }),
        ...K.map((k) => el("td", { class: "num", title: `t = ${f[k + "_t"]}`, text: fx(f[k], 2) })),
        el("td", { class: "num", text: fx(f.r2, 2) }),
        el("td", { class: "num", style: `color:${tone(f.alpha_ann_pct)}`, text: signed(f.alpha_ann_pct, 1, "%") }),
        lightCell(vr.breaks != null ? `${vr.breaks} / ${vr.expected} (${vr.traffic_light})` : "—", vr.traffic_light));
    });
    H.append(el("h3", { text: "Every name in the sector" }),
      table(`Factor betas and VaR backtest, ${st.sector}`, ["Ticker", "Company", ...K.map((k) => labels[k]), "R²", "Alpha (yr)", "VaR breaks / expected"], rows, 2),
      note(`${S.n_thin ? S.n_thin + " thin series (stale, erratic or under $1M traded a day) left out. " : ""}Hover a beta for its t-statistic. Alpha is the annualised intercept and is noisy over three years. VaR breaks are counted since 2019 against a rolling 250-day 99% historical VaR; colour shows the Basel light for the last 250 days.`));
    const foreign = u.members.filter((m) => m.fx && !m.thin);
    if (foreign.length) {
      const fr = foreign.sort((a, b) => (b.fx.beta_fx ?? -9) - (a.fx.beta_fx ?? -9)).map((m) => el("tr", {},
        el("th", { scope: "row", text: m.ticker }), el("td", { text: m.name || "" }), el("td", { text: m.fx.ccy }),
        el("td", { class: "num", text: m.fx.available ? fx(m.fx.beta_fx, 2) : "—" }),
        el("td", { class: "num", text: m.fx.available ? fx(m.fx.beta_fx_t, 1) : "—" }),
        el("td", { class: "num", text: m.fx.available ? String(m.fx.weeks) : "—" }),
        el("td", { text: m.fx.available ? "" : m.fx.reason })));
      H.append(el("h3", { text: "Foreign issuers: sensitivity to the home currency" }),
        table("Weekly beta of the US listing to the home currency's dollar value", ["Ticker", "Company", "Currency", "FX beta", "t", "Weeks", "Note"], fr, 3),
        note("Weekly returns (Thursday to Wednesday) since 2018, regressed on the S&P 500 and the dollar value of the home currency from ECB reference rates. A beta of 1 means the listing moved one-for-one with the currency, beyond the market. Weekly because the ECB fixes hours before the New York close."),
        foot(`${u.provenance.method}. Prices: ${u.provenance.prices}.`));
    }
  }

  const VIEWS = { curve, swaps, fxvar, volatility, factors };
  new MutationObserver(() => st.shown.forEach((v) => VIEWS[v] && VIEWS[v]())).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-variant"] });
  window.RatesRisk = {
    show(sub) {
      if (!VIEWS[sub]) return;
      st.shown.add(sub);
      VIEWS[sub]().catch((e) => { const h = host(sub); if (h) h.replaceChildren(note("Couldn't draw this view: " + e.message)); });
    },
  };
})();

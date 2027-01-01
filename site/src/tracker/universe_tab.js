/* Energy Universe tab: rolling metrics for every listed energy company, from data/universe/metrics.json
   (pipeline/universe_metrics.py). Sector medians, a risk map (beta to oil against 60-day volatility) and a
   sortable, filterable table. Safe DOM building only (no innerHTML). Signs and arrows on every move;
   no buy or sell language (DESIGN.md §1). */
(() => {
  const ROOT = document.getElementById("universe-panel");
  if (!ROOT || ROOT.dataset.ready) return;
  ROOT.dataset.ready = "1";
  const PATHS = ["./data/universe/metrics.json", "../data/universe/metrics.json"];
  const SVG = "http://www.w3.org/2000/svg";
  const COLS = [
    ["ticker", "Ticker", "t"], ["name", "Company", "t"], ["sector", "Sector", "t"],
    ["ret_1m", "1M", "p"], ["ret_3m", "3M", "p"], ["ret_12m", "12M", "p"], ["mom_12_1", "12-1 mom.", "p"],
    ["vol_60", "Vol 60d", "v"], ["vol_ratio", "Vol ratio", "x"], ["dd_52w", "From 52w high", "p"],
    ["max_dd", "Max DD", "p"], ["beta_wti", "β oil", "x"], ["beta_hh", "β gas", "x"], ["beta_xle", "β XLE", "x"],
    ["adv_20", "Traded / day", "d"],
  ];
  const st = { data: null, sort: "ret_1m", dir: -1, sector: "", q: "", cov: false, liquid: true };

  const el = (tag, attrs = {}, text) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v; else if (k.startsWith("aria-") || k === "role" || k === "for") n.setAttribute(k, v); else n[k] = v;
    }
    if (text != null) n.textContent = text;
    return n;
  };
  const sv = (tag, attrs = {}) => {
    const n = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    return n;
  };
  const pct = (v, signed = true) => {
    if (v == null) return "—";
    const s = (v * 100).toFixed(1) + "%";
    if (!signed) return s;
    return v > 0 ? "▲ +" + s : v < 0 ? "▼ −" + s.replace("-", "") : s;
  };
  const fmt = (v, kind) => {
    if (v == null) return "—";
    if (kind === "p") return pct(v);
    if (kind === "v") return pct(v, false);
    if (kind === "x") return v.toFixed(2);
    if (kind === "d") return v >= 1e9 ? "$" + (v / 1e9).toFixed(1) + "B" : v >= 1e6 ? "$" + (v / 1e6).toFixed(1) + "M" : "$" + Math.round(v / 1e3) + "K";
    return String(v);
  };
  const tone = (v, kind) => (kind === "p" && v != null ? (v > 0 ? "var(--data-up)" : v < 0 ? "var(--data-down)" : "var(--data-neutral)") : "");

  async function load() {
    for (const u of PATHS) {
      try { const r = await fetch(u, { cache: "no-store" }); if (r.ok) return await r.json(); } catch (_) { /* next path */ }
    }
    return null;
  }

  function rows() {
    const d = st.data;
    const q = st.q.trim().toLowerCase();
    return d.members.filter((r) =>
      !r.stale &&
      (!st.sector || r.sector === st.sector) &&
      (!st.cov || r.coverage) &&
      (!st.liquid || (r.adv_20 || 0) >= 1e6) &&
      (!q || r.ticker.toLowerCase().includes(q) || (r.name || "").toLowerCase().includes(q)));
  }

  function kpis() {
    const d = st.data;
    const wrap = el("div", { class: "kpi-row" });
    const add = (label, val, sub) => {
      const k = el("div", { class: "kpi" });
      k.append(el("span", { class: "k-label" }, label), el("span", { class: "k-val" }, val), el("span", { class: "k-sub" }, sub));
      wrap.append(k);
    };
    add("Listed energy names", String(d.counts.universe), `${d.counts.with_prices} priced, ${d.counts.missing} without prices`);
    add("Prices as of", d.as_of, "daily closes from 2018");
    const ep = d.sectors.find((s) => s.sector === "Exploration & production");
    if (ep) add("E&P median β to oil", ep.median_beta_wti == null ? "—" : ep.median_beta_wti.toFixed(2), `over 252 days, ${ep.n} names`);
    const cov = d.members.filter((r) => r.coverage && !r.stale).length;
    add("On the coverage list", String(cov), "highlighted on the map");
    return wrap;
  }

  function sectorTable() {
    const t = el("table", { "aria-label": "Sector medians" });
    const h = el("tr");
    [["Sector", ""], ["Names", "num"], ["1M", "num"], ["12M", "num"], ["Vol 60d", "num"], ["β oil", "num"], ["β gas", "num"], ["From 52w high", "num"]]
      .forEach(([x, c]) => h.append(el("th", c ? { class: c, scope: "col" } : { scope: "col" }, x)));
    const head = el("thead"); head.append(h);
    const body = el("tbody");
    for (const s of st.data.sectors) {
      const tr = el("tr");
      const b = el("button", { type: "button", class: "btn-link" }, s.sector);
      b.addEventListener("click", () => { st.sector = s.sector; sel.value = s.sector; render(); });
      const td = el("td"); td.append(b); tr.append(td);
      [[s.n, "n"], [s.median_ret_1m, "p"], [s.median_ret_12m, "p"], [s.median_vol_60, "v"], [s.median_beta_wti, "x"], [s.median_beta_hh, "x"], [s.median_dd_52w, "p"]]
        .forEach(([v, k]) => { const c = el("td", { class: "num" }, k === "n" ? String(v) : fmt(v, k)); c.style.color = tone(v, k); tr.append(c); });
      body.append(tr);
    }
    t.append(head, body);
    const w = el("div", { class: "table-wrap" }); w.append(t);
    return w;
  }

  function scatter(list) {
    const W = 640, H = 340, P = { l: 52, r: 14, t: 14, b: 42 };
    const pts = list.filter((r) => r.beta_wti != null && r.vol_60 != null);
    const xs = pts.map((r) => r.beta_wti), ys = pts.map((r) => r.vol_60);
    const q = (a, p) => { const s = [...a].sort((m, n) => m - n); return s[Math.max(0, Math.min(s.length - 1, Math.floor(p * (s.length - 1))))]; };
    const x0 = Math.min(-0.1, q(xs, 0.01)), x1 = Math.max(0.6, q(xs, 0.99)), y0 = 0, y1 = Math.max(0.6, q(ys, 0.98));
    const X = (v) => P.l + ((Math.max(x0, Math.min(x1, v)) - x0) / (x1 - x0)) * (W - P.l - P.r);
    const Y = (v) => H - P.b - ((Math.max(y0, Math.min(y1, v)) - y0) / (y1 - y0)) * (H - P.t - P.b);
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Risk map: beta to oil against 60-day volatility for ${pts.length} names` });
    for (let i = 0; i <= 4; i++) {
      const yv = y0 + ((y1 - y0) * i) / 4, xv = x0 + ((x1 - x0) * i) / 4;
      svg.append(sv("line", { x1: P.l, x2: W - P.r, y1: Y(yv), y2: Y(yv), stroke: "var(--line)", "stroke-width": 1 }));
      const ty = sv("text", { x: P.l - 6, y: Y(yv) + 4, "text-anchor": "end", fill: "var(--muted)", "font-size": 11 }); ty.textContent = Math.round(yv * 100) + "%"; svg.append(ty);
      const tx = sv("text", { x: X(xv), y: H - P.b + 16, "text-anchor": "middle", fill: "var(--muted)", "font-size": 11 }); tx.textContent = xv.toFixed(2); svg.append(tx);
    }
    if (x0 < 0) svg.append(sv("line", { x1: X(0), x2: X(0), y1: P.t, y2: H - P.b, stroke: "var(--gilt)", "stroke-width": 1 }));
    const lx = sv("text", { x: (P.l + W - P.r) / 2, y: H - 6, "text-anchor": "middle", fill: "var(--muted)", "font-size": 12 }); lx.textContent = "Beta to oil (USO), 252 days"; svg.append(lx);
    const ly = sv("text", { x: 14, y: (P.t + H - P.b) / 2, "text-anchor": "middle", fill: "var(--muted)", "font-size": 12, transform: `rotate(-90 14 ${(P.t + H - P.b) / 2})` }); ly.textContent = "Volatility, 60 days"; svg.append(ly);
    for (const r of [...pts].sort((a, b) => a.coverage - b.coverage)) {
      const c = sv("circle", { cx: X(r.beta_wti).toFixed(1), cy: Y(r.vol_60).toFixed(1), r: r.coverage ? 4.5 : 3,
        fill: r.coverage ? "var(--gilt)" : "var(--data-neutral)", "fill-opacity": r.coverage ? 0.95 : 0.45,
        stroke: r.coverage ? "var(--ink)" : "none", "stroke-width": 0.6 });
      const tt = sv("title"); tt.textContent = `${r.ticker} · ${r.sector} · β oil ${r.beta_wti.toFixed(2)} · vol ${pct(r.vol_60, false)}`;
      c.append(tt); svg.append(c);
    }
    const fig = el("figure", { class: "uni-map" }); fig.append(svg);
    fig.append(el("figcaption", { class: "muted" }, "Each dot is a company; the larger, highlighted dots are on the coverage list. Values past the edges are drawn at the edge. Point at a dot for its figures."));
    return fig;
  }

  function table(list) {
    const t = el("table", { "aria-label": "Energy universe metrics" });
    const tr = el("tr");
    for (const [key, label, kind] of COLS) {
      const th = el("th", { scope: "col", class: kind === "t" ? "" : "num" });
      const b = el("button", { type: "button", class: "btn-link" }, label + (st.sort === key ? (st.dir < 0 ? " ▼" : " ▲") : ""));
      b.setAttribute("aria-label", `Sort by ${label}`);
      th.setAttribute("aria-sort", st.sort === key ? (st.dir < 0 ? "descending" : "ascending") : "none");
      b.addEventListener("click", () => { st.dir = st.sort === key ? -st.dir : (kind === "t" ? 1 : -1); st.sort = key; render(); });
      th.append(b);
      const def = st.data && st.data.definitions && st.data.definitions[key];
      if (def && window.EDPop) {
        const i = el("button", { type: "button", class: "pop-i", "aria-label": `About ${label}` }, "i");
        window.EDPop.attach(i, () => ({ title: label, text: def, source: "data/universe/metrics.json (Yahoo Finance daily adjusted close; benchmarks USO, UNG, XLE, S&P 500)" }));
        th.append(i);
      }
      tr.append(th);
    }
    const head = el("thead"); head.append(tr);
    const body = el("tbody");
    const k = st.sort, kind = (COLS.find((c) => c[0] === k) || [])[2];
    const sorted = [...list].sort((a, b) => {
      const va = a[k], vb = b[k];
      if (va == null && vb == null) return 0; if (va == null) return 1; if (vb == null) return -1;
      return (kind === "t" ? String(va).localeCompare(String(vb)) : va - vb) * st.dir;
    });
    for (const r of sorted) {
      const row = el("tr");
      for (const [key, , kd] of COLS) {
        const c = el("td", { class: kd === "t" ? "" : "num" }, kd === "t" ? (r[key] || "—") : fmt(r[key], kd));
        if (key === "ticker" && r.coverage) { c.style.fontWeight = "600"; c.title = "On the coverage list"; }
        if (key === "ticker" && r.erratic) { c.textContent = r.ticker + " ⚠"; c.title = r.erratic; }
        if (kd === "p") c.style.color = tone(r[key], kd);
        row.append(c);
      }
      body.append(row);
    }
    t.append(head, body);
    const w = el("div", { class: "table-wrap" }); w.append(t);
    return w;
  }

  let sel, out;
  function render() {
    const list = rows();
    out.replaceChildren(scatter(list), el("p", { class: "muted" }, `${list.length} names shown.`), table(list));
  }

  function controls() {
    const d = st.data;
    const box = el("div", { class: "controls" });
    sel = el("select", { "aria-label": "Sector" });
    sel.append(el("option", { value: "" }, "All sectors"));
    for (const s of d.sectors) sel.append(el("option", { value: s.sector }, `${s.sector} (${s.n})`));
    sel.addEventListener("change", () => { st.sector = sel.value; render(); });
    const q = el("input", { type: "search", placeholder: "Search ticker or company…", "aria-label": "Search the universe" });
    q.addEventListener("input", () => { st.q = q.value; render(); });
    const mk = (label, key) => {
      const l = el("label", { class: "muted" });
      const c = el("input", { type: "checkbox", checked: st[key] });
      c.addEventListener("change", () => { st[key] = c.checked; render(); });
      l.append(c, document.createTextNode(" " + label));
      return l;
    };
    box.append(sel, q, mk("Coverage list only", "cov"), mk("At least $1M traded a day", "liquid"));
    return box;
  }

  (async () => {
    ROOT.replaceChildren(el("p", { class: "muted" }, "Loading the energy universe…"));
    const d = await load();
    if (!d || !Array.isArray(d.members)) {
      ROOT.replaceChildren(el("p", { class: "muted" }, "The energy universe hasn't been built yet: data/universe/metrics.json is missing."));
      return;
    }
    st.data = d;
    out = el("div");
    const defs = el("details");
    defs.append(el("summary", {}, "How each figure is worked out"));
    const dl = el("dl", { class: "uni-defs" });
    for (const [k, v] of Object.entries(d.definitions || {})) dl.append(el("dt", {}, k), el("dd", {}, v));
    const src = d.provenance || {};
    defs.append(dl, el("p", { class: "muted" }, `Prices: ${src.prices || ""}. Universe: ${src.universe || ""}. ${d.counts.missing} names had no price history and ${d.counts.stale} have stopped trading; they are left out. ${d.counts.erratic || 0} with erratic prices (marked ⚠) are shown but kept out of the sector medians.`));
    ROOT.replaceChildren(kpis(), el("h3", {}, "By sector (medians)"), sectorTable(), el("h3", {}, "Every name"), controls(), out, defs);
    render();
  })();
})();

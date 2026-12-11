/* Render the 5-year EIA Inventories tab from data/eia/inventories_5y.json
   with Saxo/Kemp-style seasonal range/mean SVG charts, weekly build/draw &
   surplus/deficit analytics, and safe DOM creation (no innerHTML injection). */
(() => {
  const CANDIDATE_PATHS = [
    "./data/eia/inventories_5y.json",
    "../data/eia/inventories_5y.json",
    "data/eia/inventories_5y.json",
  ];

  async function fetchInventories() {
    for (const url of CANDIDATE_PATHS) {
      try {
        const res = await fetch(url, { cache: "no-store" });
        if (res.ok) {
          return await res.json();
        }
      } catch (_) {
        // Try next candidate path
      }
    }
    return null;
  }

  function makeCell(text, alignRight = false) {
    const td = document.createElement("td");
    td.textContent = text == null || text === "" ? "—" : String(text);
    if (alignRight) {
      td.style.textAlign = "right";
      td.style.fontVariantNumeric = "tabular-nums";
    }
    return td;
  }

  function fmtNum(v) {
    if (typeof v !== "number" || !Number.isFinite(v)) return "—";
    return v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  }

  function fmtDelta(d, pct) {
    if (typeof d !== "number" || !Number.isFinite(d)) return "—";
    const sign = d > 0 ? "+" : "";
    const pctTxt = typeof pct === "number" && Number.isFinite(pct) ? ` (${sign}${pct}%)` : "";
    return `${sign}${fmtNum(d)}${pctTxt}`;
  }

  function buildSeasonalSvgChart(active) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 760 240");
    svg.setAttribute("width", "100%");
    svg.style.maxHeight = "260px";
    svg.style.display = "block";
    svg.style.margin = "8px 0 14px";

    const series = Array.isArray(active.series) ? active.series : [];
    if (series.length < 2) {
      const msg = document.createElementNS(svgNS, "text");
      msg.setAttribute("x", "16");
      msg.setAttribute("y", "32");
      msg.setAttribute("fill", "currentColor");
      msg.textContent = "Awaiting populated 5-year observation series for seasonal chart.";
      svg.appendChild(msg);
      return svg;
    }

    const padL = 62;
    const padR = 18;
    const padT = 18;
    const padB = 28;
    const plotW = 760 - padL - padR;
    const plotH = 240 - padT - padB;

    const allVals = [];
    for (const pt of series) {
      if (typeof pt.value === "number") allVals.push(pt.value);
      if (typeof pt.seasonal_min_5y === "number") allVals.push(pt.seasonal_min_5y);
      if (typeof pt.seasonal_max_5y === "number") allVals.push(pt.seasonal_max_5y);
    }
    const minV = Math.min(...allVals);
    const maxV = Math.max(...allVals);
    const span = maxV - minV > 0 ? maxV - minV : 1;

    const xFor = (i) => padL + (i / Math.max(1, series.length - 1)) * plotW;
    const yFor = (v) => padT + plotH - ((v - minV) / span) * plotH;

    // Horizontal gridlines & y-axis ticks
    for (let g = 0; g <= 4; g++) {
      const frac = g / 4;
      const yPos = padT + frac * plotH;
      const tickVal = maxV - frac * span;

      const line = document.createElementNS(svgNS, "line");
      line.setAttribute("x1", String(padL));
      line.setAttribute("x2", String(padL + plotW));
      line.setAttribute("y1", yPos.toFixed(1));
      line.setAttribute("y2", yPos.toFixed(1));
      line.setAttribute("stroke", "currentColor");
      line.setAttribute("stroke-opacity", "0.15");
      svg.appendChild(line);

      const lbl = document.createElementNS(svgNS, "text");
      lbl.setAttribute("x", String(padL - 8));
      lbl.setAttribute("y", (yPos + 4).toFixed(1));
      lbl.setAttribute("text-anchor", "end");
      lbl.setAttribute("font-size", "10");
      lbl.setAttribute("fill", "currentColor");
      lbl.textContent = tickVal.toFixed(0);
      svg.appendChild(lbl);
    }

    // 5-year seasonal min-max shaded envelope
    const bandPts = series.filter(
      (pt) => typeof pt.seasonal_min_5y === "number" && typeof pt.seasonal_max_5y === "number"
    );
    if (bandPts.length === series.length) {
      const polyCoords = [];
      for (let i = 0; i < series.length; i++) {
        polyCoords.push(`${xFor(i).toFixed(1)},${yFor(series[i].seasonal_max_5y).toFixed(1)}`);
      }
      for (let i = series.length - 1; i >= 0; i--) {
        polyCoords.push(`${xFor(i).toFixed(1)},${yFor(series[i].seasonal_min_5y).toFixed(1)}`);
      }
      const poly = document.createElementNS(svgNS, "polygon");
      poly.setAttribute("points", polyCoords.join(" "));
      poly.setAttribute("fill", "#64B5F6");
      poly.setAttribute("fill-opacity", "0.16");
      svg.appendChild(poly);
    }

    // 5-year seasonal mean line (dashed)
    const meanCoords = series
      .map((pt, i) => (typeof pt.seasonal_mean_5y === "number" ? `${xFor(i).toFixed(1)},${yFor(pt.seasonal_mean_5y).toFixed(1)}` : null))
      .filter(Boolean);
    if (meanCoords.length >= 2) {
      const meanLine = document.createElementNS(svgNS, "polyline");
      meanLine.setAttribute("fill", "none");
      meanLine.setAttribute("points", meanCoords.join(" "));
      meanLine.setAttribute("stroke", "#DFB668");
      meanLine.setAttribute("stroke-width", "1.5");
      meanLine.setAttribute("stroke-dasharray", "4 3");
      svg.appendChild(meanLine);
    }

    // Actual inventory trajectory line
    const actualCoords = series
      .map((pt, i) => (typeof pt.value === "number" ? `${xFor(i).toFixed(1)},${yFor(pt.value).toFixed(1)}` : null))
      .filter(Boolean);
    if (actualCoords.length >= 2) {
      const actualLine = document.createElementNS(svgNS, "polyline");
      actualLine.setAttribute("fill", "none");
      actualLine.setAttribute("points", actualCoords.join(" "));
      actualLine.setAttribute("stroke", "#C62828");
      actualLine.setAttribute("stroke-width", "2.2");
      svg.appendChild(actualLine);
    }

    // Start & end period labels
    const firstLbl = document.createElementNS(svgNS, "text");
    firstLbl.setAttribute("x", String(padL));
    firstLbl.setAttribute("y", String(240 - 6));
    firstLbl.setAttribute("font-size", "10");
    firstLbl.setAttribute("fill", "currentColor");
    firstLbl.textContent = series[0].period;
    svg.appendChild(firstLbl);

    const lastLbl = document.createElementNS(svgNS, "text");
    lastLbl.setAttribute("x", String(padL + plotW));
    lastLbl.setAttribute("y", String(240 - 6));
    lastLbl.setAttribute("text-anchor", "end");
    lastLbl.setAttribute("font-size", "10");
    lastLbl.setAttribute("fill", "currentColor");
    lastLbl.textContent = series[series.length - 1].period;
    svg.appendChild(lastLbl);

    return svg;
  }

  function renderPanel(container, payload, selectedKey) {
    container.replaceChildren();

    const header = document.createElement("div");
    header.className = "ct-row";

    const title = document.createElement("h2");
    title.textContent = "EIA 5-Year Inventories — Seasonal Bands, Builds/Draws & Surplus/Deficit";
    header.appendChild(title);

    const meta = document.createElement("p");
    meta.className = "ct-note";
    if (!payload || !payload.series) {
      meta.textContent =
        "No 5-year EIA inventory snapshot found yet. Run pipeline/eia_inventories_5y.py with EIA_API_KEY configured.";
      header.appendChild(meta);
      container.appendChild(header);
      return;
    }

    meta.textContent =
      `Window: ${payload.window_start || "—"} to ${payload.window_end || "—"} · ` +
      `Updated: ${payload.generated_at || "—"} · Style: Saxo / Kemp 5Y Seasonal Banding`;
    header.appendChild(meta);
    container.appendChild(header);

    const seriesEntries = Object.entries(payload.series);
    const controls = document.createElement("div");
    controls.className = "ct-controls";
    const label = document.createElement("label");
    label.setAttribute("for", "eia-series-select");
    label.textContent = "Inspect 5-Year Series: ";

    const select = document.createElement("select");
    select.id = "eia-series-select";
    for (const [key, item] of seriesEntries) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = `${item.label || key} (${item.unit || ""})`;
      if (key === selectedKey) opt.selected = true;
      select.appendChild(opt);
    }
    select.addEventListener("change", () => renderPanel(container, payload, select.value));

    label.appendChild(select);
    controls.appendChild(label);
    container.appendChild(controls);

    // Summary table with Saxo/Kemp seasonal surplus/deficit, WoW build/draw, and 5Y range
    const tableWrap = document.createElement("div");
    tableWrap.className = "ct-scroll";
    const table = document.createElement("table");
    const thead = document.createElement("thead");
    const hr = document.createElement("tr");
    [
      "Series",
      "Unit",
      "Latest",
      "WoW Build/Draw",
      "vs. 5Y Seasonal Avg",
      "5Y Band %",
      "YoY Change",
      "5Y Min–Max",
    ].forEach((col, idx) => {
      const th = document.createElement("th");
      th.textContent = col;
      if (idx >= 2) th.style.textAlign = "right";
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    for (const [, item] of seriesEntries) {
      const tr = document.createElement("tr");
      tr.appendChild(makeCell(item.label || item.id));
      tr.appendChild(makeCell(item.unit || "—"));
      tr.appendChild(makeCell(fmtNum(item.latest_value), true));
      tr.appendChild(makeCell(fmtDelta(item.wow_delta, null), true));
      tr.appendChild(makeCell(fmtDelta(item.seasonal_vs_avg, item.seasonal_vs_avg_pct), true));
      tr.appendChild(makeCell(typeof item.seasonal_band_pct === "number" ? `${item.seasonal_band_pct}%` : "—", true));
      tr.appendChild(makeCell(fmtDelta(item.yoy_delta, item.yoy_pct), true));
      const rangeTxt =
        typeof item.min_5y === "number" && typeof item.max_5y === "number"
          ? `${fmtNum(item.min_5y)} – ${fmtNum(item.max_5y)}`
          : "—";
      tr.appendChild(makeCell(rangeTxt, true));
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    tableWrap.appendChild(table);
    container.appendChild(tableWrap);

    // Seasonal chart & recent weekly observations for selected series
    const active = payload.series[selectedKey] || (seriesEntries[0] && seriesEntries[0][1]);
    if (active) {
      const chartTitle = document.createElement("h3");
      chartTitle.textContent = `5-Year Trajectory vs. Seasonal Range & Mean — ${active.label} (${active.unit})`;
      container.appendChild(chartTitle);
      container.appendChild(buildSeasonalSvgChart(active));
    }

    if (active && Array.isArray(active.series) && active.series.length > 0) {
      const subTitle = document.createElement("h3");
      subTitle.textContent = `Recent Weekly Observations & Seasonal Spread — ${active.label}`;
      container.appendChild(subTitle);

      const obsWrap = document.createElement("div");
      obsWrap.className = "ct-scroll";
      const obsTable = document.createElement("table");
      const oHead = document.createElement("thead");
      const oHr = document.createElement("tr");
      ["Period", "Wk", active.unit || "Value", "5Y Seasonal Avg", "vs. Seasonal Avg"].forEach((hText, i) => {
        const th = document.createElement("th");
        th.textContent = hText;
        if (i >= 2) th.style.textAlign = "right";
        oHr.appendChild(th);
      });
      oHead.appendChild(oHr);
      obsTable.appendChild(oHead);

      const oBody = document.createElement("tbody");
      const recent = active.series.slice(-26).reverse();
      for (const pt of recent) {
        const tr = document.createElement("tr");
        tr.appendChild(makeCell(pt.period));
        tr.appendChild(makeCell(pt.week || "—"));
        tr.appendChild(makeCell(fmtNum(pt.value), true));
        tr.appendChild(makeCell(fmtNum(pt.seasonal_mean_5y), true));
        tr.appendChild(makeCell(fmtDelta(pt.seasonal_diff_5y, null), true));
        oBody.appendChild(tr);
      }
      obsTable.appendChild(oBody);
      obsWrap.appendChild(obsTable);
      container.appendChild(obsWrap);
    }
  }

  async function init() {
    const host = document.getElementById("eia-inventories-panel");
    if (!host) return;
    const data = await fetchInventories();
    const firstKey = data && data.series ? Object.keys(data.series)[0] : "crude_commercial";
    renderPanel(host, data, firstKey);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

/* Render the 5-year EIA Inventories tab from data/eia/inventories_5y.json
   using safe DOM creation (never injecting untrusted strings into innerHTML). */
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

  function renderPanel(container, payload, selectedKey) {
    container.replaceChildren();

    const header = document.createElement("div");
    header.className = "ct-row";

    const title = document.createElement("h2");
    title.textContent = "EIA 5-Year Inventories (Commercial Crude, SPR, Products & Natural Gas)";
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
      `Updated: ${payload.generated_at || "—"} · Source: ${payload.source || "EIA API v2"}`;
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

    // Summary table across all 5 series
    const tableWrap = document.createElement("div");
    tableWrap.className = "ct-scroll";
    const table = document.createElement("table");
    const thead = document.createElement("thead");
    const hr = document.createElement("tr");
    ["Series", "Unit", "Latest Period", "Latest Level", "5Y Low", "5Y High", "5Y Avg", "YoY Change", "Obs"].forEach(
      (col, idx) => {
        const th = document.createElement("th");
        th.textContent = col;
        if (idx >= 3) th.style.textAlign = "right";
        hr.appendChild(th);
      }
    );
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    for (const [, item] of seriesEntries) {
      const tr = document.createElement("tr");
      tr.appendChild(makeCell(item.label || item.id));
      tr.appendChild(makeCell(item.unit || "—"));
      tr.appendChild(makeCell(item.latest_period || "—"));
      tr.appendChild(makeCell(fmtNum(item.latest_value), true));
      tr.appendChild(makeCell(fmtNum(item.min_5y), true));
      tr.appendChild(makeCell(fmtNum(item.max_5y), true));
      tr.appendChild(makeCell(fmtNum(item.avg_5y), true));
      tr.appendChild(makeCell(fmtDelta(item.yoy_delta, item.yoy_pct), true));
      tr.appendChild(makeCell(item.observations_count ?? 0, true));
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    tableWrap.appendChild(table);
    container.appendChild(tableWrap);

    // Recent observations table for the selected series
    const active = payload.series[selectedKey] || (seriesEntries[0] && seriesEntries[0][1]);
    if (active && Array.isArray(active.series) && active.series.length > 0) {
      const subTitle = document.createElement("h3");
      subTitle.textContent = `Recent Weekly Observations — ${active.label} (${active.unit})`;
      container.appendChild(subTitle);

      const obsWrap = document.createElement("div");
      obsWrap.className = "ct-scroll";
      const obsTable = document.createElement("table");
      const oHead = document.createElement("thead");
      const oHr = document.createElement("tr");
      ["Period", active.unit || "Value"].forEach((hText, i) => {
        const th = document.createElement("th");
        th.textContent = hText;
        if (i === 1) th.style.textAlign = "right";
        oHr.appendChild(th);
      });
      oHead.appendChild(oHr);
      obsTable.appendChild(oHead);

      const oBody = document.createElement("tbody");
      const recent = active.series.slice(-26).reverse();
      for (const pt of recent) {
        const tr = document.createElement("tr");
        tr.appendChild(makeCell(pt.period));
        tr.appendChild(makeCell(fmtNum(pt.value), true));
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

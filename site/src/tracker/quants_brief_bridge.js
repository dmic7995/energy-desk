/* Attach Tabula quant summaries into website brief views and Breve handoff,
   rendering all values via safe DOM text nodes (never unescaped innerHTML). */
(() => {
  async function loadQuants() {
    const paths = ['../data/briefs/quants.json', './data/briefs/quants.json', '../exports/breve/quants.json'];
    for (const p of paths) {
      try {
        const r = await fetch(p, { cache: 'no-cache' });
        if (r.ok) return await r.json();
      } catch (_) {}
    }
    return null;
  }

  function txtCell(tr, val, bold = false) {
    const td = document.createElement('td');
    const txt = val == null || val === '' ? '—' : String(val);
    if (bold) {
      const b = document.createElement('b');
      b.textContent = txt;
      td.appendChild(b);
    } else {
      td.textContent = txt;
    }
    tr.appendChild(td);
  }

  function renderQuantPanel(quantData) {
    if (!quantData || !Array.isArray(quantData.tickers)) return;
    const target =
      document.getElementById('quant-brief-output') ||
      document.querySelector('#briefs .ct-card, #tab-briefs .ct-card, .ct-card');
    if (!target) return;

    let box = document.getElementById('tabula-quants-panel');
    if (!box) {
      box = document.createElement('section');
      box.id = 'tabula-quants-panel';
      box.className = 'ct-card';
      target.appendChild(box);
    }
    box.replaceChildren();

    const h2 = document.createElement('h2');
    h2.textContent = 'Tabula Quant Briefs (Daily-Bar Priority + Full Suite)';
    box.appendChild(h2);

    const ic = quantData.cross_sectional_ic || {};
    const note = document.createElement('p');
    note.className = 'ct-note';
    note.textContent =
      `Energy Monthly IC (n=${ic.universe_size ?? 0}, ${ic.months_evaluated ?? 0}m): ` +
      `mean=${ic.mean_ic ?? '—'}, std=${ic.std_ic ?? '—'}, ICIR=${ic.icir ?? '—'}`;
    box.appendChild(note);

    const wrap = document.createElement('div');
    wrap.className = 'ct-scroll';
    const table = document.createElement('table');
    const thead = document.createElement('thead');
    const hr = document.createElement('tr');
    ['Symbol', 'Vol Cluster', 'Regime Mom', 'ON / ID', 'Half-Life', 'Factor', 'Barrier Upper'].forEach((col) => {
      const th = document.createElement('th');
      th.textContent = col;
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = document.createElement('tbody');
    quantData.tickers.forEach((t) => {
      const tr = document.createElement('tr');
      txtCell(tr, t.symbol, true);
      txtCell(tr, t.vol_regime ? `${t.vol_regime} (${t.vol_pct ?? '—'}%)` : '—');
      txtCell(tr, t.momentum_regime ? `${t.momentum_regime} (${t.momentum_pct ?? '—'}%)` : '—');
      txtCell(
        tr,
        t.overnight_pct != null && t.intraday_pct != null ? `${t.overnight_pct}% / ${t.intraday_pct}%` : '—'
      );
      txtCell(tr, t.half_life_days != null ? `${t.half_life_days}d` : '—');
      txtCell(tr, t.neutrality);
      txtCell(tr, t.upper_barrier_pct != null ? `${t.upper_barrier_pct}%` : '—');
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    box.appendChild(wrap);
  }

  async function initQuantsBridge() {
    const q = await loadQuants();
    if (q) renderQuantPanel(q);
  }
  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', initQuantsBridge);
  } else {
    initQuantsBridge();
  }
})();

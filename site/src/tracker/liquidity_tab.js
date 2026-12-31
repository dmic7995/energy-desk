/* X. Liquidity: Treasury and Fed cash events, the money-market regime, buyback windows and the
   pre-registered swing-range study, from data/liquidity/ (pipeline/liquidity/, W19).
   Every amount shows its label: known (published), announced (published ahead) or est. (a stated rule).
   DOM is built with textContent only; nothing from the data is parsed as HTML. */
(() => {
  const BASE = './data/liquidity/';
  const LAB = { known: 'known', announced: 'announced', estimated: 'est.' };
  const EVENTS = {
    E1_settle_drain: 'Large settlement (drain)', E2_settle_add: 'Large paydown (add)', E3_tax_date: 'Tax date',
    E4_quarter_end: 'Quarter-end', E5_month_end: 'Month-end', E6_fomc: 'FOMC', E7_blackout_heavy: 'Blackout turns heavy',
    E8_window_reopen: 'Window reopens', C1_scheduled_drains: 'Scheduled drains (pooled)',
  };
  const CONTRACTS = ['ES', 'NQ', 'CL', 'GC', 'ZN', '6J'];
  const cache = {};

  async function get(name) {
    if (name in cache) return cache[name];
    try {
      const r = await fetch(BASE + name, { cache: 'no-store' });
      cache[name] = r.ok ? await r.json() : null;
    } catch (_) { cache[name] = null; }
    return cache[name];
  }

  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') n.className = v; else if (k === 'text') n.textContent = v; else n.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids.flat()) if (c != null) n.append(c instanceof Node ? c : document.createTextNode(String(c)));
    return n;
  }
  const bn = (v, signed = true) => (v == null ? '—' : (signed ? (v >= 0 ? '+' : '−') : '') + '$' + Math.abs(v).toLocaleString('en-US', { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + ' bn');
  const pct = (v, d = 0) => (v == null ? '—' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d) + '%');
  const badge = (label) => el('span', { class: 'liq-lab liq-lab-' + (label || 'estimated'), text: LAB[label] || label || '' });

  function regimeCard(reg, status) {
    const box = document.querySelector('#liq-regime .liq-chips');
    const list = document.querySelector('#liq-regime .liq-summary');
    const meta = document.querySelector('#liq-regime .liq-meta');
    if (!box || !reg) return;
    box.textContent = '';
    const pick = (k) => reg.items.find((i) => i.key === k);
    const chips = [
      ['Funding', reg.state.funding, pick('sofr_iorb') && `SOFR − IORB ${pick('sofr_iorb').value} bp`],
      ['ON RRP buffer', reg.state.buffer, pick('rrp') && bn(pick('rrp').value, false)],
      ['Reserves', pick('reserves') && bn(pick('reserves').value, false), pick('reserves') && pick('reserves').change_4w_bn != null && `${bn(pick('reserves').change_4w_bn)} over 4 weeks`],
      ['TGA vs Treasury plan', pick('tga_gap') && bn(pick('tga_gap').value), pick('tga_gap') && `plan ${bn(pick('tga_gap').target_bn, false)}`],
      ['Standing repo', pick('srf_rate') && pick('srf_rate').value.toFixed(2) + '%', pick('srf_take') && `take-up ${bn(pick('srf_take').value, false)}`],
    ];
    const cap = (t) => (typeof t === 'string' && /^[a-z]/.test(t) ? t[0].toUpperCase() + t.slice(1) : t);
    for (const [k, v, sub] of chips) {
      box.append(el('div', { class: 'kpi liq-chip' }, el('div', { class: 'k-label', text: k }), el('div', { class: 'k-val', text: cap(v) || '—' }), el('div', { class: 'k-sub', text: sub || '' })));
    }
    list.textContent = '';
    for (const s of reg.summary || []) list.append(el('li', { text: s }));
    const errs = Object.entries((status && status.errors) || {}).filter(([, v]) => v);
    meta.textContent = `As of ${reg.as_of} · built ${(reg.generated_at || '').replace('T', ' ')} CT` + (errs.length ? ` · ${errs.length} source(s) failed: ${errs.map(([k]) => k).join(', ')}` : ' · all sources answered');
  }

  function barsSvg(days) {
    const ns = 'http://www.w3.org/2000/svg';
    const W = 760, H = 170, pad = 28, mid = 92;
    const vals = days.map((d) => d.net_bn || 0);
    const max = Math.max(20, ...vals.map(Math.abs));
    const bw = (W - 2 * pad) / days.length;
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Net cash to the Treasury General Account by business day: bars above the line drain reserves, below add');
    svg.classList.add('liq-bars');
    const line = document.createElementNS(ns, 'line');
    Object.entries({ x1: pad, x2: W - pad, y1: mid, y2: mid, class: 'liq-axis' }).forEach(([k, v]) => line.setAttribute(k, v));
    svg.append(line);
    days.forEach((d, i) => {
      const v = d.net_bn;
      const x = pad + i * bw + 3;
      if (v != null) {
        const h = Math.abs(v) / max * (mid - 18);
        const r = document.createElementNS(ns, 'rect');
        r.setAttribute('x', x); r.setAttribute('width', Math.max(4, bw - 6));
        r.setAttribute('y', v >= 0 ? mid - h : mid); r.setAttribute('height', Math.max(1, h));
        r.setAttribute('class', `liq-bar ${v >= 0 ? 'drain' : 'add'} ${d.net_label === 'estimated' ? 'est' : ''} ${d.past ? 'past' : ''}`);
        const t = document.createElementNS(ns, 'title');
        t.textContent = `${d.date}: ${bn(v)} (${LAB[d.net_label] || ''})`;
        r.append(t);
        svg.append(r);
        const lab = document.createElementNS(ns, 'text');
        lab.setAttribute('x', x + (bw - 6) / 2); lab.setAttribute('y', v >= 0 ? mid - h - 4 : mid + h + 11);
        lab.setAttribute('class', 'liq-bar-val'); lab.setAttribute('text-anchor', 'middle');
        lab.textContent = Math.round(v);
        svg.append(lab);
      }
      const dl = document.createElementNS(ns, 'text');
      dl.setAttribute('x', x + (bw - 6) / 2); dl.setAttribute('y', H - 6);
      dl.setAttribute('class', 'liq-bar-date'); dl.setAttribute('text-anchor', 'middle');
      dl.textContent = d.date.slice(5);
      svg.append(dl);
    });
    return svg;
  }

  function calendarCard(cal) {
    const host = document.querySelector('#liq-calendar .liq-cal-body');
    if (!host || !cal) return;
    host.textContent = '';
    host.append(barsSvg(cal.days));
    const tb = el('tbody');
    for (const d of cal.days) {
      const ev = d.events.map((e) => el('span', { class: 'badge liq-ev liq-ev-' + e.kind, text: e.title, title: e.detail || '' }));
      const detail = d.events.filter((e) => e.kind === 'settlement').map((e) => `${bn(e.gross_bn, false)} new − ${bn(e.maturing_bn, false)} maturing: ${e.detail}`).join(' ');
      tb.append(el('tr', { class: d.past ? 'liq-past' : '' },
        el('td', { text: `${d.weekday} ${d.date.slice(5)}` }),
        el('td', {}, ev.length ? ev : '—', detail ? el('div', { class: 'muted liq-detail', text: detail }) : null),
        el('td', { class: 'num', text: bn(d.net_bn) }),
        el('td', {}, d.net_label ? badge(d.net_label) : ''),
        el('td', { class: 'num', text: d.pct_of_reserves == null ? '' : pct(d.pct_of_reserves, 2) }),
        el('td', { class: 'num', text: d.rrp_cover == null ? '' : Math.round(100 * d.rrp_cover) + '%' })));
    }
    host.append(el('div', { class: 'table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Cash calendar table' }, el('table', {},
      el('thead', {}, el('tr', {}, ...['Day', 'Events', 'Net to TGA', 'Label', '% of reserves', 'RRP can absorb'].map((h, i) => el('th', { class: i >= 2 && i !== 3 ? 'num' : '', text: h })))), tb)));
  }

  function shareSvg(daily, today) {
    const ns = 'http://www.w3.org/2000/svg';
    const rows = daily.filter((r) => r.top50 && r.top50.share_cap != null);
    const i0 = Math.max(0, rows.findIndex((r) => r.date >= today) - 60);
    const pts = rows.slice(i0, i0 + 76);
    const W = 760, H = 150, pad = 30;
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Estimated share of top-50 market cap in buyback blackout, last 60 and next 15 business days');
    const x = (i) => pad + i * (W - 2 * pad) / Math.max(1, pts.length - 1);
    const y = (v) => H - 22 - v * (H - 40);
    for (const [v, lbl] of [[0.5, '50%'], [0.3, '30%']]) {
      const g = document.createElementNS(ns, 'line');
      Object.entries({ x1: pad, x2: W - pad, y1: y(v), y2: y(v), class: 'liq-grid' }).forEach(([k, val]) => g.setAttribute(k, val));
      const t = document.createElementNS(ns, 'text');
      t.setAttribute('x', 2); t.setAttribute('y', y(v) + 4); t.setAttribute('class', 'liq-bar-date'); t.textContent = lbl;
      svg.append(g, t);
    }
    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.top50.share_cap).toFixed(1)}`).join(''));
    path.setAttribute('class', 'liq-line');
    svg.append(path);
    const ti = pts.findIndex((p) => p.date >= today);
    if (ti >= 0) {
      const m = document.createElementNS(ns, 'line');
      Object.entries({ x1: x(ti), x2: x(ti), y1: 10, y2: H - 20, class: 'liq-today' }).forEach(([k, v]) => m.setAttribute(k, v));
      const t = document.createElementNS(ns, 'text');
      t.setAttribute('x', x(ti) + 4); t.setAttribute('y', 18); t.setAttribute('class', 'liq-bar-date'); t.textContent = 'today';
      svg.append(m, t);
    }
    [0, Math.floor(pts.length / 2), pts.length - 1].forEach((i) => {
      if (!pts[i]) return;
      const t = document.createElementNS(ns, 'text');
      t.setAttribute('x', x(i)); t.setAttribute('y', H - 4); t.setAttribute('text-anchor', 'middle'); t.setAttribute('class', 'liq-bar-date');
      t.textContent = pts[i].date.slice(5);
      svg.append(t);
    });
    return svg;
  }

  function buybackCard(bb) {
    const host = document.querySelector('#liq-buybacks .liq-bb-body');
    if (!host) return;
    host.textContent = '';
    if (!bb) { host.append(el('p', { class: 'muted', text: 'Buyback windows are built in the evening run (W19 build).' })); return; }
    const today = new Date().toISOString().slice(0, 10);
    const now = (bb.daily.find((r) => r.date >= today) || {}).top50 || {};
    host.append(el('p', {}, `${now.in_blackout ?? '—'} of ${now.n ?? '—'} companies, ${now.share_cap == null ? '—' : Math.round(100 * now.share_cap) + '%'} of their market cap, are in an estimated blackout today. `,
      el('span', { class: 'muted', text: bb.rule.text + '. Rule 10b5-1 plans keep buying through blackouts.' })));
    host.append(shareSvg(bb.daily, today));
    const sel = el('select', { 'aria-label': 'Companies to show' }, el('option', { value: 'top50', text: 'Top 50 by market cap' }), el('option', { value: 'coverage', text: 'Energy coverage list' }));
    const tb = el('tbody');
    const draw = () => {
      tb.textContent = '';
      const rows = bb.companies.filter((c) => (sel.value === 'top50' ? c.rank && c.rank <= 50 : (c.role || []).includes('coverage')));
      for (const c of rows) {
        const b = c.buybacks || {};
        tb.append(el('tr', {},
          el('td', { class: 'num', text: c.rank && c.rank <= 50 ? c.rank : '' }), el('td', { text: c.ticker }), el('td', { text: c.name || '' }),
          el('td', { class: 'num', text: c.market_cap_bn == null ? '—' : bn(c.market_cap_bn, false) }),
          el('td', { class: 'num', text: b.ttm_usd == null ? '—' : bn(b.ttm_usd / 1e9, false) }),
          el('td', { class: 'num', text: c.buyback_yield_pct == null ? '—' : c.buyback_yield_pct.toFixed(2) + '%' }),
          el('td', { text: c.status_today || '' }),
          el('td', { text: c.next ? `${c.next.release} (est.)` : (c.note || '—'), title: c.next ? c.next.release_rule : '' })));
      }
    };
    sel.addEventListener('change', draw);
    draw();
    host.append(el('div', { class: 'liq-toolbar' }, sel, el('span', { class: 'muted', text: ` ${bb.universe_note}.` })),
      el('div', { class: 'table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Buyback windows table' }, el('table', {}, el('thead', {}, el('tr', {}, ...['#', 'Ticker', 'Company', 'Mkt cap', 'Buybacks, 4Q', 'Yield', 'Today', 'Next release'].map((h, i) => el('th', { class: [0, 3, 4, 5].includes(i) ? 'num' : '', text: h })))), tb)));
  }

  function studyCard(st) {
    const host = document.querySelector('#liq-study .liq-study-body');
    if (!host) return;
    host.textContent = '';
    if (!st) { host.append(el('p', { class: 'muted', text: 'The study runs in the evening build.' })); return; }
    const sel = el('select', { 'aria-label': 'Window' }, ...[['event', 'Event session and next two'], ['pre', 'Two sessions before'], ['post', 'Sessions 3–5 after'], ['swing3', '3-session swing (secondary)']].map(([v, t]) => el('option', { value: v, text: t })));
    const tableHost = el('div', { class: 'table-wrap', tabindex: '0', role: 'region', 'aria-label': 'Swing-range study results' });
    const draw = () => {
      const w = sel.value;
      const head = el('tr', {}, el('th', { text: 'Event' }), ...CONTRACTS.map((c) => el('th', { class: 'num', text: c })));
      const tb = el('tbody');
      for (const [k, name] of Object.entries(EVENTS)) {
        const tr = el('tr', {}, el('td', { text: name }));
        for (const c of CONTRACTS) {
          const t = st.tests.find((x) => x.contract === c && x.event === k && x.window === w);
          const d = t && t.discovery;
          const cls = !t ? '' : t.verdict === 'replicated' ? 'liq-rep' : t.verdict === 'not replicated' ? 'liq-norep' : t.verdict === 'too few to judge' ? 'liq-few' : '';
          tr.append(el('td', { class: 'num ' + cls, title: t ? `${t.verdict}; 2018–23 n=${d.n}${d.pct != null ? `, ${pct(d.pct, 1)}` : ''}; 2024–26 n=${t.holdout.n}${t.holdout.pct != null ? `, ${pct(t.holdout.pct, 1)}` : ''}` : '' },
            t && d.pct != null ? pct(d.pct) : '—', t && t.verdict === 'replicated' ? ' ✓' : ''));
        }
        tb.append(tr);
      }
      tableHost.textContent = '';
      tableHost.append(el('table', { class: 'liq-study-table' }, el('thead', {}, head), tb));
    };
    sel.addEventListener('change', draw);
    draw();
    const vc = Object.entries(st.verdict_counts || {}).map(([k, v]) => `${v} ${k}`).join(' · ');
    host.append(el('div', { class: 'liq-toolbar' }, sel, el('span', { class: 'muted', text: ` ${st.primary_tests} primary tests: ${vc}. Data through ${st.data_through}.` })),
      tableHost,
      el('p', { class: 'muted' }, 'Cells: ranges against matched ordinary days, 2018–2023 (discovery). ✓ = significant after Benjamini–Hochberg (q 0.10) and confirmed 2024 onward. Italic = fewer than 30 events (too few to judge). Pre-registration v', String(st.prereg_version), ' (', String(st.prereg_sha256).slice(0, 12), '). Ranges, not direction.'));
  }

  function contractsCard(brief) {
    const host = document.querySelector('#liq-contracts .liq-links');
    if (!host) return;
    host.textContent = '';
    host.append(el('a', { class: 'btn-sm', href: BASE + 'brief/latest.html', target: '_blank', rel: 'noopener', text: `Morning brief${brief ? ' ' + brief.date : ''}` }));
    for (const c of CONTRACTS) host.append(el('a', { class: 'btn-sm', href: `${BASE}contracts/${c}.html`, target: '_blank', rel: 'noopener', text: `${c} brief` }));
  }

  async function render() {
    const [reg, cal, bb, st, status, brief] = await Promise.all(['regime.json', 'calendar.json', 'buybacks.json', 'swing_study.json', 'status.json', 'brief/latest.json'].map(get));
    regimeCard(reg, status);
    calendarCard(cal);
    await new Promise((r) => setTimeout(r, 0));
    buybackCard(bb);
    await new Promise((r) => setTimeout(r, 0));
    studyCard(st);
    contractsCard(brief);
  }

  async function overview() {
    const host = document.getElementById('ov-liquidity-body');
    if (!host || host.dataset.built) return;   // written into the page at build time (no layout shift)
    const [reg, cal] = await Promise.all([get('regime.json'), get('calendar.json')]);
    host.textContent = '';
    if (!reg || !cal) { host.append(el('p', { class: 'muted', text: 'Liquidity data not built yet (W19).' })); return; }
    host.append(el('ul', { class: 'liq-summary' }, ...(reg.summary || []).slice(0, 4).map((s) => el('li', { text: s }))));
    const next = cal.days.filter((d) => !d.past && d.events.length).slice(0, 4);
    host.append(el('p', { class: 'muted' }, 'Next: ', ...next.map((d, i) => [i ? ' · ' : '', `${d.date.slice(5)} ${d.events.map((e) => e.title).join(' + ')}${d.net_bn != null ? ' ' + bn(d.net_bn) : ''}${d.net_label ? ' (' + LAB[d.net_label] + ')' : ''}`])));
  }

  window.LiquidityDesk = { render, overview };
  if (document.getElementById('panel-liquidity') && !document.getElementById('panel-liquidity').hidden) render();
})();

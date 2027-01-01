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
  const POPKEY = { known: 'lab-known', announced: 'lab-announced', estimated: 'lab-est' };
  const badge = (label) => el('span', { class: 'liq-lab liq-lab-' + (label || 'estimated'), text: LAB[label] || label || '', 'data-pop': POPKEY[label || 'estimated'] });
  const P = (node, get) => (window.EDPop ? window.EDPop.attach(node, get) : node);   // details on demand (tracker/detail_pop.js)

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
    const th = reg.thresholds || {};
    const itemRows = (...keys) => keys.map(pick).filter(Boolean).map((i) => [i.label, `${typeof i.value === 'number' ? i.value.toLocaleString('en-US') : i.value} ${i.unit} (${i.as_of})`]);
    const srcOf = (...keys) => [...new Set(keys.map(pick).filter(Boolean).map((i) => i.source))].join('; ');
    const CHIP_POP = {
      'Funding': () => ({ title: `Funding: ${reg.state.funding}`, text: 'Where secured overnight funding sits against the rate the Fed pays on reserves, and whether it is pressing the ceiling.',
        rows: [...itemRows('sofr', 'iorb', 'sofr_iorb', 'effr', 'target'), ...(pick('sofr') ? [['SOFR 1st–99th percentile', `${pick('sofr').p1}–${pick('sofr').p99}%`], ['SOFR volume', `$${pick('sofr').volume_bn} bn`]] : [])],
        method: `Bands (METHOD.md §3): SOFR − IORB below ${th.soft_bp} bp is soft, up to ${th.pressure_bp} bp firm, above that pressure. "At the ceiling" when SOFR's 99th percentile reaches the top of the range or standing repo take-up is over $1 bn.`, source: srcOf('sofr', 'iorb', 'target') }),
      'ON RRP buffer': () => ({ title: `ON RRP buffer: ${reg.state.buffer}`, text: 'Cash money funds park at the Fed. While it is large, Treasury drains come out of it instead of bank reserves.',
        rows: itemRows('rrp'), method: `Above $${th.rrp_ample_bn} bn ample, $${th.rrp_thin_bn}–${th.rrp_ample_bn} bn thin, below that drained.`, source: srcOf('rrp') }),
      'Reserves': () => ({ title: 'Reserve balances', rows: [...itemRows('reserves'), ...(pick('reserves') && pick('reserves').change_4w_bn != null ? [['Change over 4 weeks', `${pick('reserves').change_4w_bn} bn`]] : []), ...itemRows('fed_bills')],
        text: 'Banks\u2019 deposits at the Fed: the plumbing\u2019s final buffer. The H.4.1 Wednesday level is first usable two days later.', source: srcOf('reserves', 'fed_bills') }),
      'TGA vs Treasury plan': () => ({ title: 'Treasury General Account against the plan', rows: [...itemRows('tga', 'tga_gap')], text: 'A TGA below Treasury\u2019s quarter-end assumption has to be rebuilt, which drains reserves; above it, the gap can be spent down.', source: srcOf('tga', 'tga_gap') }),
      'Standing repo': () => ({ title: 'Standing repo facility', rows: itemRows('srf_rate', 'srf_take'), text: 'The Fed\u2019s ceiling facility: banks borrow against Treasuries at the minimum bid rate. Take-up means private repo costs at least as much.', source: srcOf('srf_rate', 'srf_take') }),
    };
    for (const [k, v, sub] of chips) {
      const chip = el('div', { class: 'kpi liq-chip' }, el('div', { class: 'k-label', text: k }), el('div', { class: 'k-val', text: cap(v) || '—' }), el('div', { class: 'k-sub', text: sub || '' }));
      box.append(chip);
      if (CHIP_POP[k]) P(chip, CHIP_POP[k]);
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

  // ---------------------------------------------------------------- analytics (pipeline/liquidity/analytics.py)
  const NS = 'http://www.w3.org/2000/svg';
  function sv(tag, attrs, text) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) n.setAttribute(k, v);
    if (text != null) n.textContent = text;
    return n;
  }
  // an SVG whose parts open details is a group of controls, not a single image (axe: nested-interactive)
  function svgRoot(w, h, label, cls) {
    const live = window.EDPop && /liq-stress|liq-forest/.test(cls);
    return sv('svg', { viewBox: `0 0 ${w} ${h}`, role: live ? 'group' : 'img', 'aria-label': label, class: cls });
  }
  const ord = (n) => { const v = Math.round(n); const s = ['th', 'st', 'nd', 'rd']; const m = v % 100; return v + (s[(m - 20) % 10] || s[m] || s[0]); };
  const tightWord = (s) => (s == null ? '' : s >= 80 ? 'tight' : s <= 20 ? 'easy' : 'middle');

  function gaugeSvg(g) {
    const W = 360, H = 250, cx = 180, cy = 158, r = 124;
    const lo = g.target_low - 0.15, hi = g.target_high + 0.15;
    const ang = (v) => Math.PI * (1 - (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo));
    const pt = (v, rr) => [cx + rr * Math.cos(ang(v)), cy - rr * Math.sin(ang(v))];
    const arc = (a, b, rr) => { const [x1, y1] = pt(a, rr), [x2, y2] = pt(b, rr); return `M${x1.toFixed(1)},${y1.toFixed(1)} A${rr},${rr} 0 0 1 ${x2.toFixed(1)},${y2.toFixed(1)}`; };
    const s = svgRoot(W, H, `SOFR ${g.sofr}% inside the Fed's target range ${g.target_low}–${g.target_high}%; IORB ${g.iorb}%, standing repo rate ${g.srf_min}%; 1st to 99th percentile ${g.p1}–${g.p99}%`, 'liq-gauge');
    s.append(sv('path', { d: arc(lo, hi, r), class: 'lg-track' }));
    s.append(sv('path', { d: arc(g.target_low, g.target_high, r), class: 'lg-range' }));
    if (g.p1 != null && g.p99 != null) s.append(sv('path', { d: arc(g.p1, g.p99, r - 22), class: 'lg-tail' }));
    if (g.p25 != null && g.p75 != null) s.append(sv('path', { d: arc(g.p25, g.p75, r - 22), class: 'lg-iqr' }));
    const tick = (v, cls, label, out) => {
      if (v == null) return;
      const [x1, y1] = pt(v, r + 10), [x2, y2] = pt(v, r - 34);
      s.append(sv('line', { x1, y1, x2, y2, class: cls }));
      const [tx, ty] = pt(v, r + (out ? 24 : 24));
      s.append(sv('text', { x: tx, y: ty, class: 'lg-lab', 'text-anchor': tx < cx - 10 ? 'end' : tx > cx + 10 ? 'start' : 'middle' }, label));
    };
    tick(g.target_low, 'lg-edge', `${g.target_low.toFixed(2)}`);
    tick(g.target_high, 'lg-edge', `${g.target_high.toFixed(2)}`);
    tick(g.iorb, 'lg-iorb', `IORB ${g.iorb.toFixed(2)}`);
    if (g.srf_min != null && Math.abs(g.srf_min - g.target_high) > 0.001) tick(g.srf_min, 'lg-edge', `SRF ${g.srf_min.toFixed(2)}`);
    const [nx, ny] = pt(g.sofr, r - 8);
    s.append(sv('line', { x1: cx, y1: cy, x2: nx, y2: ny, class: 'lg-needle' }));
    s.append(sv('circle', { cx, cy, r: 5, class: 'lg-hub' }));
    s.append(sv('text', { x: cx, y: cy + 36, 'text-anchor': 'middle', class: 'lg-val' }, `${g.sofr.toFixed(2)}%`));
    s.append(sv('text', { x: cx, y: cy + 56, 'text-anchor': 'middle', class: 'lg-lab' }, `SOFR on ${g.date} · target ${g.target_low.toFixed(2)}–${g.target_high.toFixed(2)}%`));
    s.append(sv('text', { x: cx, y: cy + 78, 'text-anchor': 'middle', class: 'lg-lab' }, 'inner band: middle 50% of trades · thin line: 1st–99th percentile'));
    return s;
  }

  function stressSvg(comps, cols) {
    const tw = 180, th = 118, gap = 10;
    const rows = Math.ceil(comps.length / cols);
    const W = cols * tw + (cols - 1) * gap, H = rows * th + (rows - 1) * gap;
    const ranked = comps.filter((c) => c.stress != null);
    const s = svgRoot(W, H, `Funding stress map: ${ranked.map((c) => `${c.label} ${c.value} ${c.unit}, ${ord(c.pct_rank)} percentile`).join('; ')}`, 'liq-stress');
    comps.forEach((c, i) => {
      const x = (i % cols) * (tw + gap), y = Math.floor(i / cols) * (th + gap);
      const g = sv('g', { transform: `translate(${x},${y})` });
      if (window.EDPop) P(g, () => ({ title: c.label, text: c.meaning,
        rows: [['Latest', c.value != null ? `${c.value} ${c.unit}` : null], ['As of', c.as_of], ['Percentile since ' + String(c.since || '').slice(0, 4), c.pct_rank != null ? ord(c.pct_rank) : null],
          ['Reading', c.stress != null ? `${tightWord(c.stress)} (tighter when ${c.tighter})` : null], ['Median', c.median != null ? `${c.median} ${c.unit}` : null], ['10th–90th percentile', c.p10 != null ? `${c.p10} to ${c.p90} ${c.unit}` : null], ['Observations', c.n], ['Note', c.note]],
        method: 'Share of all observations since the series starts that are at or below today\u2019s value; flipped for gauges where lower is tighter, so darker always means tighter. Not a forecast.', source: c.source }));
      else g.append(sv('title', {}, `${c.label}: ${c.meaning} Source: ${c.source}.`));
      g.append(sv('rect', { width: tw, height: th, rx: 6, class: 'ls-base' }));
      if (c.stress != null) g.append(sv('rect', { width: tw, height: th, rx: 6, class: 'ls-heat', 'fill-opacity': (0.05 + 0.4 * c.stress / 100).toFixed(3) }));
      const words = c.label.split(' ');
      let l1 = '', l2 = '';
      for (const w of words) { if ((l1 + ' ' + w).trim().length <= 24 && !l2) l1 = (l1 + ' ' + w).trim(); else l2 = (l2 + ' ' + w).trim(); }
      g.append(sv('text', { x: 10, y: 18, class: 'ls-lab' }, l1));
      if (l2) g.append(sv('text', { x: 10, y: 32, class: 'ls-lab' }, l2));
      const v = c.value == null ? '—' : `${c.unit === '$ bn' ? '$' : ''}${Number(c.value).toLocaleString('en-US', { maximumFractionDigits: 1 })}${c.unit === 'bp' ? ' bp' : c.unit === '$ bn' ? ' bn' : ''}`;
      g.append(sv('text', { x: 10, y: 60, class: 'ls-val' }, v));
      g.append(sv('text', { x: 10, y: 78, class: 'ls-sub' }, c.stress == null ? (c.note ? 'history too short to rank' : 'no data yet') : `${ord(c.pct_rank)} pct since ${String(c.since).slice(0, 4)} · ${tightWord(c.stress)}`));
      const sp = c.spark || [];
      if (sp.length > 2) {
        const vs = sp.map((p) => p[1]);
        const mn = Math.min(...vs), mx = Math.max(...vs), span = mx - mn || 1;
        const d = sp.map((p, j) => `${j ? 'L' : 'M'}${(10 + j * (tw - 20) / (sp.length - 1)).toFixed(1)},${(th - 10 - (p[1] - mn) / span * 22).toFixed(1)}`).join('');
        g.append(sv('path', { d, class: 'ls-spark' }));
      }
      s.append(g);
    });
    return s;
  }

  function stressCard(an, reg) {
    const host = document.querySelector('#liq-stress .liq-stress-body');
    if (!host) return;
    host.textContent = '';
    if (!an) { host.append(el('p', { class: 'muted', text: 'Analytics are built with the liquidity data (W19).' })); return; }
    const wrapG = el('div', { class: 'liq-stress-wrap' });
    if (an.rate_gauge && an.rate_gauge.sofr != null) {
      const g = an.rate_gauge;
      const box = el('div', { class: 'liq-gauge-box' }, gaugeSvg(g));
      wrapG.append(box);
      P(box, () => ({ title: `SOFR on ${g.date}`, text: 'Where overnight secured funding trades inside the Fed\u2019s target range. Pressing the top means reserves are getting scarce.',
        rows: [['SOFR (median)', `${g.sofr}%`], ['1st percentile', g.p1 != null ? `${g.p1}%` : null], ['25th–75th percentile', g.p25 != null ? `${g.p25}–${g.p75}%` : null], ['99th percentile', g.p99 != null ? `${g.p99}%` : null],
          ['EFFR (unsecured)', g.effr != null ? `${g.effr}%` : null], ['IORB', `${g.iorb}%`], ['Target range', `${g.target_low}–${g.target_high}%`], ['Standing repo rate', g.srf_min != null ? `${g.srf_min}%` : null]],
        method: 'SOFR is the volume-weighted median of overnight Treasury repo; the percentiles come with it from the NY Fed.', source: g.source }));
    }
    const cols = host.clientWidth && host.clientWidth < 620 ? 2 : 4;
    wrapG.append(el('div', { class: 'liq-stress-map' }, stressSvg(an.stress, cols)));
    host.append(wrapG);
    host.append(el('ul', { class: 'sr-only' }, ...an.stress.map((c) => el('li', { text: `${c.label}: ${c.value ?? 'no data'} ${c.unit}${c.stress != null ? `, ${ord(c.pct_rank)} percentile since ${c.since}, ${tightWord(c.stress)}` : ''}. ${c.meaning} Source: ${c.source}.` }))));
    const sm = an.stress_summary || {};
    host.append(el('p', { class: 'muted' }, `${sm.ranked}/${sm.of} gauges ranked. `, sm.tight && sm.tight.length ? `At the tight end (80th percentile or more): ${sm.tight.join(', ')}. ` : 'None at the tight end. ',
      'Shading deepens with the percentile, oriented so darker is tighter. Percentiles rank today against each series\u2019 own history; they are not forecasts. Hover a tile for its source.'));
  }

  function eventTilesCard(an) {
    const host = document.querySelector('#liq-events .liq-events-body');
    if (!host) return;
    host.textContent = '';
    if (!an || !an.events) return;
    const grid = el('div', { class: 'liq-ev-grid' });
    const sorted = [...an.events].filter((t) => t.event !== 'C1_scheduled_drains').sort((a, b) => (b.today - a.today) || String(a.next || '9').localeCompare(String(b.next || '9')));
    for (const t of sorted) {
      const tile = el('article', { class: 'liq-ev-tile' + (t.today ? ' today' : '') + (t.replicated.length ? ' has-rep' : '') });
      const h3 = el('h3', {}, el('span', { class: 'pop-t', text: EVENTS[t.event] || t.event }));
      tile.append(el('div', { class: 'liq-ev-top' }, h3, t.today ? el('span', { class: 'liq-lab liq-lab-known', text: 'today' }) : null));
      P(h3.firstChild, () => ({ title: EVENTS[t.event] || t.event, text: typeof t.definition === 'string' ? t.definition : JSON.stringify(t.definition),
        rows: [['Next', t.next ? `${t.next}${t.today ? ' (today)' : ''}` : 'not in view'], ['Past events since 2018', t.past_events], ['Primary tests', `${t.tests_total} (${t.tests_judged} with enough events)`],
          ...t.replicated.map((r) => [`${r.contract} ${r.window}`, `${pct(r.pct, 1)}, n ${r.n}; 2024+ ${pct(r.holdout_pct, 1)}, n ${r.n_holdout}`])],
        method: 'Outcome: the window\u2019s mean daily log(high/low) against its own baseline (median over sessions t0−62 to t0−3). Control: the median of the same outcome on ordinary sessions within 30 either side, none within 3 of any event. Replicated: Benjamini–Hochberg significant in 2018–23 with at least 30 events, and the same sign in 2024 onward with one-sided p below 0.10 and at least 10 events.', source: 'research/liquidity/prereg.yml; data/liquidity/swing_study.json' }));
      tile.append(el('div', { class: 'liq-ev-next' }, t.next ? `${t.today ? 'Today' : t.next}${t.sessions_away != null && !t.today ? ` · in ${t.sessions_away} session${t.sessions_away === 1 ? '' : 's'}` : ''}` : 'Not in view'));
      if (!t.next && t.horizon_note) tile.append(el('div', { class: 'liq-detail muted', text: t.horizon_note }));
      if (t.replicated.length) {
        const ul = el('ul', { class: 'liq-ev-rep' });
        for (const r of t.replicated) {
          const live = r.live && r.live.n ? ` · since the lock ${r.live.wider}/${r.live.n} wider` : ' · none since the lock yet';
          ul.append(el('li', { text: `${r.contract} ${r.window}: ${pct(r.pct, 1)} (95% CI ${pct(r.ci95_pct[0], 0)} to ${pct(r.ci95_pct[1], 0)}), 2024+ ${pct(r.holdout_pct, 1)}${live}` }));
        }
        tile.append(ul);
      } else {
        tile.append(el('div', { class: 'liq-detail muted', text: t.tests_judged ? `No replicated widening in ${t.tests_judged} judged tests.` : 'Too few past events to judge.' }));
      }
      tile.append(el('div', { class: 'liq-detail muted', text: `${t.past_events} past events since 2018` }));
      grid.append(tile);
    }
    host.append(grid, el('p', { class: 'muted', text: 'Dates follow the pre-registered definitions exactly (same code as the study). Percentages are range widening against matched ordinary days, never direction. \u201cSince the lock\u201d counts events after the pre-registration was locked; it adds no new test.' }));
  }

  const REG_CLS = { soft: 'st-soft', firm: 'st-firm', pressure: 'st-press', 'pressure, at the ceiling': 'st-ceil', 'firm, at the ceiling': 'st-ceil', 'soft, at the ceiling': 'st-ceil', ample: 'st-soft', thin: 'st-press', drained: 'st-ceil', unknown: 'st-unk' };
  function regimeHistoryCard(an) {
    const host = document.querySelector('#liq-regime-history .liq-rh-body');
    if (!host) return;
    host.textContent = '';
    const rh = an && an.regime_history;
    if (!rh || !rh.funding || !rh.funding.runs.length) return;
    const W = 760, H = 118, L = 70, R = 10;
    const t0 = Date.parse([rh.funding.since, rh.buffer.since].filter(Boolean).sort()[0]), t1 = Date.parse([rh.funding.current.to, rh.buffer.current.to].sort().pop());
    const x = (d) => L + (Date.parse(d) - t0) / (t1 - t0) * (W - L - R);
    const s = svgRoot(W, H, `Regime history since ${rh.funding.since}: funding is ${rh.funding.current.state} for ${rh.funding.current.n} sessions; the ON RRP buffer is ${rh.buffer.current.state} for ${rh.buffer.current.n} sessions`, 'liq-rh');
    [['Funding', rh.funding.runs, 14], ['ON RRP', rh.buffer.runs, 54]].forEach(([lab, runs, y]) => {
      s.append(sv('text', { x: 0, y: y + 16, class: 'lg-lab' }, lab));
      for (const r of runs) {
        const x1 = x(r.from), x2 = Math.max(x1 + 0.8, x(r.to) + (W - L - R) * 1.4 / ((t1 - t0) / 864e5));
        const rect = sv('rect', { x: x1.toFixed(2), y, width: (x2 - x1).toFixed(2), height: 26, class: 'rh-run ' + (REG_CLS[r.state] || 'st-unk') });
        rect.append(sv('title', {}, `${r.state}: ${r.from} to ${r.to} (${r.n} sessions)`));
        s.append(rect);
      }
    });
    for (let yr = new Date(t0).getUTCFullYear() + 1; yr <= new Date(t1).getUTCFullYear(); yr++) {
      const xx = x(`${yr}-01-01`);
      s.append(sv('line', { x1: xx, x2: xx, y1: 10, y2: 86, class: 'liq-grid' }));
      s.append(sv('text', { x: xx, y: 104, 'text-anchor': 'middle', class: 'lg-lab' }, String(yr)));
    }
    host.append(s);
    const key = (cls, t) => el('span', { class: 'rh-key' }, el('span', { class: 'rh-sw ' + cls, 'aria-hidden': 'true' }), t);
    host.append(el('div', { class: 'rh-legend' }, key('st-soft', 'soft / ample'), key('st-firm', 'firm'), key('st-press', 'pressure / thin'), key('st-ceil', 'at the ceiling / drained')));
    const f = rh.funding.current, b = rh.buffer.current;
    if (rh.funding.since > rh.buffer.since) host.append(el('p', { class: 'muted', text: `The funding row starts ${rh.funding.since}, when the Fed began paying IORB; the buffer row starts ${rh.buffer.since}.` }));
    const now = el('span', { class: 'pop-t', text: `funding ${f.state} for ${f.n} session${f.n === 1 ? '' : 's'} (since ${f.from}); ON RRP buffer ${b.state} for ${b.n} sessions (since ${b.from})` });
    host.append(el('p', { class: 'muted' }, 'Now: ', now, '. ', rh.note));
    const share = (o) => Object.entries(o.days_by_year || {}).slice(-3).map(([y, m]) => [y, Object.entries(m).map(([k, v]) => `${k} ${v}`).join(', ')]);
    P(now, () => ({ title: 'Regime spells', rows: [['Funding state', f.state], ['Funding spell', `${f.n} sessions from ${f.from}`], ['Buffer state', b.state], ['Buffer spell', `${b.n} sessions from ${b.from}`], ...share(rh.funding).map(([y, t]) => [`Funding days ${y}`, t])],
      method: `${rh.bands.funding} ${rh.bands.buffer}`, source: 'data/liquidity/analytics.json (regime_history)' }));
  }

  function forestCard(st) {
    const host = document.querySelector('#liq-forest .liq-forest-body');
    if (!host) return;
    host.textContent = '';
    if (!st) return;
    const judged = st.tests.filter((t) => t.primary && t.verdict !== 'too few to judge' && t.discovery && t.discovery.ci95_pct);
    const opts = [['sig', 'Significant'], ...CONTRACTS.map((c) => [c, c])];
    let cur = 'sig';
    const bar = el('div', { class: 'liq-toolbar', role: 'group', 'aria-label': 'Which tests to show' });
    const plot = el('div', { class: 'liq-forest-plot' });
    const draw = () => {
      const rows = judged.filter((t) => (cur === 'sig' ? t.discovery.bh_significant : t.contract === cur))
        .sort((a, b) => (a.contract + a.event + a.window).localeCompare(b.contract + b.event + b.window));
      plot.textContent = '';
      if (!rows.length) { plot.append(el('p', { class: 'muted', text: 'No judged tests here.' })); return; }
      const W = 760, L = 250, R = 20, rh = 22, top = 24, H = top + rows.length * rh + 30;
      const vals = rows.flatMap((t) => [t.discovery.ci95_pct[0], t.discovery.ci95_pct[1], t.holdout.pct ?? 0]);
      const lo0 = Math.min(-10, ...vals), hi0 = Math.max(10, ...vals);
      const raw = (hi0 - lo0) / 6, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((m) => m * mag).find((m) => m >= raw);
      const mn = Math.floor(lo0 / step) * step, mx = Math.ceil(hi0 / step) * step;
      const x = (v) => L + (v - mn) / (mx - mn) * (W - L - R);
      const s = svgRoot(W, H, `Forest plot of ${rows.length} study effects (${cur === 'sig' ? 'significant after Benjamini–Hochberg' : cur}): point = 2018–23 effect, line = 95% interval, ring = 2024 onward`, 'liq-forest');
      s.append(sv('line', { x1: x(0), x2: x(0), y1: top - 8, y2: H - 24, class: 'liq-axis' }));
      const ticks = [];
      for (let v = Math.ceil(mn / step) * step; v <= mx; v += step) ticks.push(Math.round(v));
      for (const v of ticks) {
        s.append(sv('line', { x1: x(v), x2: x(v), y1: top - 8, y2: H - 24, class: 'liq-grid' }));
        s.append(sv('text', { x: x(v), y: H - 8, 'text-anchor': 'middle', class: 'lg-lab' }, `${v > 0 ? '+' : ''}${v}%`));
      }
      rows.forEach((t, i) => {
        const y = top + i * rh + rh / 2;
        const cls = t.verdict === 'replicated' ? 'fp-rep' : t.verdict === 'not replicated' ? 'fp-norep' : 'fp-ns';
        const g = sv('g', { class: cls });
        if (window.EDPop) P(g, () => ({ title: `${t.contract} · ${EVENTS[t.event] || t.event} · ${t.window}`, text: `Verdict: ${t.verdict}.`,
          rows: [['2018–23 effect', pct(t.discovery.pct, 1)], ['95% interval', `${pct(t.discovery.ci95_pct[0], 1)} to ${pct(t.discovery.ci95_pct[1], 1)}`], ['Events 2018–23', t.discovery.n], ['p / q (BH)', `${t.discovery.p != null ? t.discovery.p.toPrecision(2) : '—'} / ${t.discovery.q_bh != null ? t.discovery.q_bh.toPrecision(2) : '—'}`],
            ['2024 onward', t.holdout.pct != null ? pct(t.holdout.pct, 1) : '—'], ['Events 2024+', t.holdout.n], ['Since the lock', t.live && t.live.n ? `${t.live.wider}/${t.live.n} wider` : 'none yet']],
          method: 'Effect: mean over events of (event outcome − median control outcome). Interval: 95% bootstrap over events, 10,000 resamples. p: two-sided sign-flip randomization, 10,000 draws; q: Benjamini–Hochberg across every primary test (research/liquidity/prereg.yml).', source: 'data/liquidity/swing_study.json' }));
        else g.append(sv('title', {}, `${t.contract} ${EVENTS[t.event] || t.event}, ${t.window}: ${pct(t.discovery.pct, 1)} (95% CI ${pct(t.discovery.ci95_pct[0], 1)} to ${pct(t.discovery.ci95_pct[1], 1)}), n=${t.discovery.n}; 2024+ ${t.holdout.pct != null ? pct(t.holdout.pct, 1) : '—'} n=${t.holdout.n}; ${t.verdict}`));
        g.append(sv('text', { x: 0, y: y + 4, class: 'fp-lab' }, `${t.contract} · ${EVENTS[t.event] || t.event} · ${t.window}`));
        g.append(sv('line', { x1: x(t.discovery.ci95_pct[0]), x2: x(t.discovery.ci95_pct[1]), y1: y, y2: y, class: 'fp-ci' }));
        g.append(sv('circle', { cx: x(t.discovery.pct), cy: y, r: 4.5, class: 'fp-pt' }));
        if (t.holdout.pct != null) g.append(sv('circle', { cx: x(t.holdout.pct), cy: y, r: 4, class: 'fp-hold' }));
        s.append(g);
      });
      plot.append(s);
    };
    for (const [k, label] of opts) {
      const b = el('button', { type: 'button', class: 'pill liq-pill', 'aria-pressed': k === cur ? 'true' : 'false', text: label });
      b.addEventListener('click', () => { cur = k; bar.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b ? 'true' : 'false')); draw(); });
      bar.append(b);
    }
    host.append(bar, plot, el('p', { class: 'muted', text: 'Dot: 2018–2023 effect (discovery) with its 95% bootstrap interval. Ring: 2024 onward (holdout). Rubric = replicated, amber = not replicated, grey = not significant after Benjamini–Hochberg. Tests with fewer than 30 events are left out.' }));
    draw();
  }

  function flowsHeatCard(an) {
    const host = document.querySelector('#liq-flows .liq-flows-body');
    if (!host) return;
    host.textContent = '';
    const fw = an && an.flows_weekly;
    if (!fw || !fw.length) return;
    const years = [...new Set(fw.map((w) => w.week.slice(0, 4)))];
    const abs = fw.map((w) => Math.abs(w.pct_reserves ?? 0)).sort((a, b) => a - b);
    const cap = abs[Math.floor(abs.length * 0.95)] || 1;
    const cw = 12.4, ch = 16, L = 44, top = 8;
    const W = L + 53 * cw + 4, H = top + years.length * (ch + 3) + 44;
    const s = svgRoot(W, H, `Weekly net Treasury settlement cash as a share of reserves, ${years[0]}–${years[years.length - 1]}: rubric weeks drained reserves, green weeks added`, 'liq-heat');
    years.forEach((yr, r) => s.append(sv('text', { x: 0, y: top + r * (ch + 3) + 12, class: 'lg-lab' }, yr)));
    for (const w of fw) {
      const d = new Date(w.week + 'T00:00:00Z');
      const yr = years.indexOf(String(d.getUTCFullYear()));
      if (yr < 0 || w.pct_reserves == null) continue;
      const jan1 = Date.UTC(d.getUTCFullYear(), 0, 1);
      const col = Math.min(52, Math.floor((d - jan1) / (7 * 864e5)));
      const k = Math.min(1, Math.abs(w.pct_reserves) / cap);
      const rect = sv('rect', { x: L + col * cw, y: top + yr * (ch + 3), width: cw - 1.5, height: ch, rx: 2, class: w.pct_reserves >= 0 ? 'hm-drain' : 'hm-add', 'fill-opacity': (0.08 + 0.85 * k).toFixed(3) });
      rect.append(sv('title', {}, `Week of ${w.week}: ${w.net_bn >= 0 ? '+' : '−'}$${Math.abs(w.net_bn).toFixed(1)} bn net to Treasury (${w.pct_reserves >= 0 ? '+' : ''}${w.pct_reserves}% of reserves) — ${w.net_bn >= 0 ? 'drained' : 'added'}`));
      s.append(rect);
    }
    ['Jan', 'Apr', 'Jul', 'Oct'].forEach((m, i) => s.append(sv('text', { x: L + i * 13 * cw, y: H - 24, class: 'lg-lab' }, m)));
    const lx = L;   // legend inside the chart so a saved image keeps it
    s.append(sv('rect', { x: lx, y: H - 16, width: 11, height: 11, rx: 2, class: 'hm-drain', 'fill-opacity': 0.85 }));
    s.append(sv('text', { x: lx + 15, y: H - 6, class: 'lg-lab' }, 'drained reserves'));
    s.append(sv('rect', { x: lx + 118, y: H - 16, width: 11, height: 11, rx: 2, class: 'hm-add', 'fill-opacity': 0.85 }));
    s.append(sv('text', { x: lx + 133, y: H - 6, class: 'lg-lab' }, 'added reserves'));
    host.append(el('div', { class: 'liq-heat-wrap', tabindex: '0', role: 'region', 'aria-label': 'Weekly settlement heatmap (scrolls sideways on small screens)' }, s));
    host.append(el('p', { class: 'muted', text: `Each cell is one week: public offerings settled minus publicly held securities maturing (TreasuryDirect and Treasury auction data), as a share of reserves that week (H.4.1). Darkest = the top 5% of weeks (±${cap.toFixed(1)}% of reserves) or more. Hover a cell for the amount.` }));
  }

  async function render() {
    const [reg, cal, bb, st, status, brief, an] = await Promise.all(['regime.json', 'calendar.json', 'buybacks.json', 'swing_study.json', 'status.json', 'brief/latest.json', 'analytics.json'].map(get));
    const tick = () => new Promise((r) => setTimeout(r, 0));   // keep each task under 50 ms
    regimeCard(reg, status);
    stressCard(an, reg);
    await tick();
    calendarCard(cal);
    eventTilesCard(an);
    await tick();
    flowsHeatCard(an);
    await tick();
    regimeHistoryCard(an);
    await tick();
    buybackCard(bb);
    await tick();
    studyCard(st);
    await tick();
    forestCard(st);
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

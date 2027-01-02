/* Mounts the EDC components (tracker/ed_components.js) into their cards when a card first becomes visible.
   app.js sends 'ed:view' from showSub(); this file also scans once at load, because a page opened on a deep
   link (#macro/risk/volatility) shows its section before this deferred script runs. Every figure comes from a
   file the desk already publishes; a missing file leaves the card's own "not available" line. */
(() => {
  if (window.EDMounts || !window.EDC) return;
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MINUS = '\u2212';
  const money = (v) => (v < 0 ? MINUS : '') + '$' + Math.abs(v).toLocaleString(undefined, { maximumFractionDigits: 1 }) + ' bn';
  const get = async (u) => { try { const r = await fetch(u, { cache: 'no-cache' }); return r.ok ? r.json() : null; } catch (_) { return null; } };
  const none = (host, what) => { host.innerHTML = `<p class="muted">Not available: ${esc(what)}.</p>`; };

  /* Money & Rates › Volatility: today's OVX and VIX percentile on the fixed regime bands (calm below the 33rd,
     stressed above the 67th), with the days spent in each band since 2018. */
  async function volBands(host) {
    const v = await get('./data/risk/volatility.json');
    if (!v || !v.latest) return none(host, 'data/risk/volatility.json');
    const L = v.latest, D = v.regime_days_since_2018 || {};
    host.innerHTML = '<div id="ed-vb-ovx"></div><div id="ed-vb-vix"></div>';
    [['ovx', 'Oil volatility (OVX)'], ['vix', 'Equity volatility (VIX)']].forEach(([k, name]) => {
      const d = D[k] || {}, p = L[k + '_pctl'];
      EDC.categoryBar($('#ed-vb-' + k), {
        title: `${name}: ${L[k] != null ? L[k].toFixed(1) : '—'}, regime ${L[k + '_regime'] || '—'}`,
        caption: `${name} percentile against its previous five years, on the calm, normal and stressed bands`,
        segments: [
          { label: 'Calm, below 33rd', value: 33, cls: 'calm', note: d.calm != null ? `${d.calm.toLocaleString()} days` : '' },
          { label: 'Normal', value: 34, cls: 'normal', note: d.normal != null ? `${d.normal.toLocaleString()} days` : '' },
          { label: 'Stressed, above 67th', value: 33, cls: 'stressed', note: d.stressed != null ? `${d.stressed.toLocaleString()} days` : '' },
        ],
        marker: p, markerLabel: p != null ? `today: ${Math.round(p * 100)}th percentile` : '',
      });
    });
    host.insertAdjacentHTML('beforeend', `<p class="muted ed-note">Days in each band since 2018. Source: <code>data/risk/volatility.json</code> (Cboe), as of ${esc(v.as_of)}.</p>`);
  }

  /* Money & Rates › Volatility: the OVX percentile for every trading day of a year, in five levels. */
  async function ovxYear(host) {
    const v = await get('./data/risk/volatility.json');
    const h = v && v.history;
    if (!h || !h.date) return none(host, 'data/risk/volatility.json');
    const days = h.date.map((d, i) => ({ date: d, value: h.ovx_pctl[i] })).filter((x) => x.value != null);
    const years = [...new Set(days.map((d) => +d.date.slice(0, 4)))].sort();
    let year = years[years.length - 1];
    host.innerHTML = `<div class="ua-controls"><label class="ua-control" for="ed-yc-year"><span>Year</span><select id="ed-yc-year">${years.map((y) => `<option${y === year ? ' selected' : ''}>${y}</option>`).join('')}</select></label></div><div class="ed-yc"></div>
      <p class="muted ed-note">Levels: below the 33rd percentile (calm), 33rd–50th, 50th–67th, 67th–90th (stressed), 90th and above. Weekends and holidays have no reading. Source: <code>data/risk/volatility.json</code>.</p>`;
    const draw = () => EDC.yearCalendar(host.querySelector('.ed-yc'), {
      days, year, levels: [0.33, 0.5, 0.67, 0.9], low: 'Calm', high: 'Stressed',
      fmt: (p) => `OVX at the ${Math.round(p * 100)}th percentile of its previous five years`,
      caption: `Oil volatility (OVX) percentile by trading day, ${year}`,
    });
    host.querySelector('select').addEventListener('change', (e) => { year = +e.target.value; draw(); });
    draw();
  }

  /* Energy › Universe › Breadth: each sector's share above its 200-day average, ranked, against the whole universe. */
  async function breadthList(host) {
    const u = await get('./data/universe/analytics.json');
    const lat = u && u.breadth && u.breadth.latest;
    if (!lat) return none(host, 'data/universe/analytics.json');
    const rows = Object.entries(lat).filter(([k]) => k !== 'All')
      .map(([k, x]) => ({ label: k, value: x.pct_above_200d, note: `${x.members} names` }))
      .filter((r) => r.value != null).sort((a, b) => b.value - a.value);
    const all = lat.All;
    EDC.barList(host, rows, {
      fmt: (v) => Math.round(v * 100) + '%', max: 1, caption: 'Share of each sector above its 200-day average',
      marker: all ? all.pct_above_200d : null, markerLabel: all ? `Whole universe: ${Math.round(all.pct_above_200d * 100)}% of ${all.members} names` : '',
    });
    host.insertAdjacentHTML('beforeend', `<p class="muted ed-note">As of ${esc((all || {}).date || u.as_of)}. Source: <code>data/universe/analytics.json</code>.</p>`);
  }

  /* Energy › Inventories: the last weeks of commercial crude against the 5-year normal for each week. */
  async function crudeTracker(host) {
    const e = await get('./data/eia/analytics.json');
    const s = e && e.surprise && e.surprise.crude_commercial;
    if (!s || !Array.isArray(s.recent)) return none(host, 'data/eia/analytics.json');
    const rows = s.recent.filter((r) => Number.isFinite(r.change) && Number.isFinite(r.norm_5y));
    const gap = rows.map((r) => (r.change - r.norm_5y) / 1000);
    const big = Math.max(1, ...gap.map(Math.abs));
    const above = gap.filter((x) => x > 0).length;
    const f = (x) => (x > 0 ? '+' : x < 0 ? MINUS : '') + Math.abs(x).toFixed(1);
    EDC.tracker(host, rows.map((r, i) => ({
      tone: gap[i] > 0 ? 'up' : gap[i] < 0 ? 'down' : 'flat', strength: Math.abs(gap[i]) / big,
      title: `Week to ${r.period}: ${f(r.change / 1000)} MMbbl against a normal ${f(r.norm_5y / 1000)}; ${f(gap[i])} MMbbl against normal`,
    })), {
      caption: `Commercial crude stocks, last ${rows.length} weeks: ${above} above the 5-year normal for the week, ${rows.length - above} below`,
      legend: `▲ stocks rose more (or fell less) than the 5-year normal for that week; ▼ the reverse. A deeper tone means a bigger gap (largest ${big.toFixed(1)} MMbbl). Hover a block for its week. Source: data/eia/analytics.json.`,
    });
  }

  /* Money & Rates › Liquidity: where the cash on the calendar ahead goes — issues and tax receipts in,
     maturing debt paid and the Treasury General Account (TGA) out. Net = the calendar's own net_bn. */
  async function cashSankey(host) {
    const c = await get('./data/liquidity/calendar.json');
    if (!c || !Array.isArray(c.days)) return none(host, 'data/liquidity/calendar.json');
    const ahead = c.days.filter((d) => !d.past), ev = ahead.flatMap((d) => d.events || []);
    const n = (x) => (typeof x === 'number' && isFinite(x) ? x : 0);
    const st = ev.filter((e) => e.kind === 'settlement');
    const gross = st.reduce((s, e) => s + n(e.gross_bn), 0), maturing = st.reduce((s, e) => s + n(e.maturing_bn), 0);
    const tax = ev.filter((e) => e.kind === 'tax').reduce((s, e) => s + n(e.net_bn), 0);
    const net = ev.reduce((s, e) => s + n(e.net_bn), 0);
    if (!gross && !tax) return none(host, 'no settlements or tax dates on the calendar ahead');
    const rolled = Math.min(gross, maturing), fromTga = Math.max(0, maturing - gross), newCash = Math.max(0, gross - maturing);
    const links = [{ from: 'iss', to: 'mat', value: rolled }];
    if (newCash) links.push({ from: 'iss', to: 'tga', value: newCash });
    if (fromTga) links.push({ from: 'tgaout', to: 'mat', value: fromTga, cls: 'from-tga' });
    if (tax > 0) links.push({ from: 'tax', to: 'tga', value: tax });
    const left = [{ id: 'iss', label: 'New Treasury issues' }];
    if (tax > 0) left.push({ id: 'tax', label: 'Tax receipts' });
    if (fromTga) left.push({ id: 'tgaout', label: 'Cash from the TGA' });
    const right = [{ id: 'mat', label: 'Maturing debt paid' }];
    if (newCash || tax > 0) right.push({ id: 'tga', label: 'Added to the TGA' });
    const labels = [...new Set(ev.map((e) => e.label).filter(Boolean))].join(', ') || 'unlabelled';
    EDC.sankey(host, { left, right, links, fmt: money,
      caption: `Next ${ahead.length} sessions: cash from new Treasury issues${tax > 0 ? ' and tax receipts' : ''} to maturing debt and the TGA; net into the TGA ${money(net)}` });
    host.insertAdjacentHTML('beforeend', `<p class="muted ed-note">Net into the TGA over the next ${ahead.length} sessions: <b>${net > 0 ? '+' : ''}${money(net)}</b> (${esc(labels)}). Above zero drains reserves or ON RRP. Source: <code>data/liquidity/calendar.json</code>, as of ${esc(c.as_of)}.</p>`);
  }

  /* Markets › Crypto: the live line over the tape. btc_tape.js sends 'ed:trade' for every trade it keeps. */
  function liveTape(host) {
    const chart = EDC.live(host, { label: 'Last trade price, five-minute window', decimals: 2, windowMs: 5 * 60e3 });
    let asset = null;
    document.addEventListener('ed:trade', (e) => {
      const d = e.detail || {};
      if (asset && d.asset !== asset) chart.reset();
      asset = d.asset;
      chart.push(d.price, d.ts);
    });
    return Promise.resolve();
  }

  /* I. Today: arrange the cards (drag, or the ▲ ▼ buttons), saved in this browser only. */
  function arrangeToday() {
    const box = $('#panel-overview'), btn = $('#ed-arrange-btn');
    if (!box || !btn || box.dataset.arr) return;
    box.dataset.arr = '1';
    const a = EDC.arrange(box, { key: 'ed-today-order', items: ':scope > .card, :scope > .two-col', title: 'h2' });
    btn.addEventListener('click', () => {
      const on = !box.classList.contains('is-arranging');
      if (on) a.on(); else a.off();
      btn.setAttribute('aria-pressed', String(on));
      btn.textContent = on ? 'Done arranging' : 'Arrange cards';
    });
    const reset = $('#ed-arrange-reset');
    if (reset) reset.addEventListener('click', a.reset);
  }

  const MOUNTS = [
    ['#ed-vol-bands-body', volBands], ['#ed-ovx-year-body', ovxYear], ['#ed-breadth-list-body', breadthList],
    ['#ed-crude-tracker-body', crudeTracker], ['#ed-cash-sankey-body', cashSankey], ['#ed-live-body', liveTape],
  ];
  const done = new Set();
  function scan() {
    MOUNTS.forEach(([sel, fn]) => {
      const host = $(sel);
      if (!host || done.has(sel) || host.offsetParent === null) return;   // mount only once it is on screen
      done.add(sel);
      Promise.resolve(fn(host)).catch((err) => { done.delete(sel); host.innerHTML = `<p class="muted">Couldn't draw this view: ${esc(err.message)}</p>`; });
    });
  }
  document.addEventListener('ed:view', () => requestAnimationFrame(scan));
  const start = () => { arrangeToday(); scan(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  window.EDMounts = { scan };
})();

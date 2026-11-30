(() => {
const buildBrief = (f, c, p, evs, cf, rc, er, sk, wr, X) => {
  wr = wr || []; X = X || {};
  const B = []; const T = (h, t) => { if (t) B.push({h, t}); }; const P = (t) => T(0, t); const bl = (t) => T(0, '- ' + t); const L = (t) => { if (t) B.push({h: 0, t, b: true}); };
  const H2 = (t, sub) => { T(2, t); if (sub) L(sub); };
  const now = new Date(); const today = d3.timeFormat('%b %-d, %Y')(now); const month = d3.timeFormat('%B %Y')(now);
  const tk = f.ticker; const name = f.name || tk; const F1 = (v) => d3.format(',.1f')(v); const P1 = (v) => d3.format('.1%')(v); const sgn = (v) => (v >= 0 ? '+' : '') + d3.format('.1%')(v);
  const bars = X.bars && X.bars.bars ? X.bars.bars : [];
  const px = bars.length ? bars[bars.length - 1][4] : p && nz(p.last_close) ? Number(p.last_close) : (c && nz(c.price) ? Number(c.price) : null);
  const asOf = bars.length ? bars[bars.length - 1][0] : p && p.as_of ? p.as_of : (c ? c.price_date : null);
  const art = splitList(f.articles)[0] || '';
  const pts5 = p && p.pts_5y ? String(p.pts_5y).split(',').map(Number).filter((v) => !isNaN(v)) : [];
  const t0 = p && p.from_5y ? new Date(p.from_5y + 'T00:00:00Z') : null, t1 = p && p.as_of ? new Date(p.as_of + 'T00:00:00Z') : null;
  const at = (iso) => { if (!pts5.length || !t0 || !t1 || !iso) return null; const t = new Date(iso + 'T00:00:00Z'); const k = Math.round((t - t0) / (t1 - t0) * (pts5.length - 1)); return k >= 0 && k < pts5.length ? pts5[k] : null; };
  let pub = c && nz(c.pub_price) ? Number(c.pub_price) : null; let pubEst = false;
  if (pub == null && f.article_date) { const b = bars.find((x) => x[0] >= f.article_date); if (b) { pub = b[4]; pubEst = true; } else { pub = at(f.article_date); pubEst = pub != null; } }
  const tgt = c && nz(c.target) ? Number(c.target) : null;
  const yr1 = bars.slice(-252).map((b) => b[4]); const lo52 = yr1.length ? d3.min(bars.slice(-252), (b) => b[3]) : null, hi52 = yr1.length ? d3.max(bars.slice(-252), (b) => b[2]) : null;
  const es = epsStats(er); const lastE = es.last;
  const src = (rc.length ? rc : er.map((r) => ({...r, revenue: r.rev_rep, revenue_real_ppi: r.rev_rep_real, net_income: null}))).filter((r) => nz(r.revenue) && nz(r.revenue_real_ppi));
  const rs = seriesStats(src, 'revenue', 'revenue_real_ppi'); const cs = seriesStats(cf, 'ocf_nominal', 'ocf_real_cpi');
  const sup = evs.filter((e) => e.read === 'Supports'), chal = evs.filter((e) => e.read === 'Challenges'), mix = evs.filter((e) => e.read === 'Mixed');
  const tag = (e) => (/SEC|8-K|10-Q|6-K|Schedule|Business Wire|PR Newswire|GlobeNewswire|release/i.test(e.source || '') ? '[V]' : '[S]');
  const deflSeries = er[0] ? er[0].ppi_series : (rc[0] ? rc[0].ppi_series : null); const baseQ = er[0] ? er[0].base_quarter : (rc[0] ? rc[0].base_quarter : null);
  const ca = X.ca && X.ca.summary && (!X.chart || !X.chart.asset || X.ca.asset_id === X.chart.asset) ? X.ca : null; const fil = X.fil || null; const rat = X.rat || null; const hist = X.hist && X.hist.rows ? X.hist.rows : []; const pat = X.pat || null; const chart = X.chart || null;

  // ---------- title ----------
  B.push({type: 'title', t: name + ' (' + tk + ') Update - ' + month, sub: today + ' - prepared from the Energy coverage tracker for Daniel'});
  if (art) P('An update to "' + art + '", published ' + (f.article_date ? d3.timeFormat('%-d %B %Y')(new Date(f.article_date + 'T00:00:00Z')) : 'earlier') + (pub != null ? ' at a share price of ' + money(pub) + (pubEst ? ' (close on or after the publication date)' : '') : '') + '.');
  else P('New coverage file: no article has been published on ' + tk + ' yet.');

  // ---------- filing walk-through (paragraph 1) and history context (paragraph 2) ----------
  let filingP1 = null, filingP2 = null, opInc = null, sankeyBlock = null, costBars = null, histChart = null, rankBars = null;
  if (fil && nz(fil.revenue && fil.revenue.cur)) {
    const R = fil.revenue.cur, Rp = fil.revenue.prior; const qn = fil.period ? 'Q' + (Math.floor((+fil.period.slice(5, 7) - 1) / 3) + 1) + ' ' + fil.period.slice(0, 4) : 'the latest quarter';
    const ops = fil.costs.filter((x) => x.section === 'operating'), non = fil.costs.filter((x) => x.section !== 'operating');
    const opCost = d3.sum(ops, (x) => x.cost); opInc = R - opCost; const opIncP = nz(Rp) && ops.every((x) => nz(x.prior)) ? Rp - d3.sum(ops, (x) => x.prior) : null;
    const ch = (a, b) => (nz(a) && nz(b) && b !== 0 ? sgn((a - b) / Math.abs(b)) : 'n/a');
    const big = ops.slice().sort((a, b) => b.cost - a.cost);
    const parts = (fil.rev_parts || []).filter((x) => nz(x.cur)); const det = (fil.rev_detail || []).filter((x) => nz(x.cur) && x.cur > 0);
    const tx = fil.tax && nz(fil.tax.cur) ? fil.tax.cur : null; const pt = fil.pretax && nz(fil.pretax.cur) ? fil.pretax.cur : null;
    const ni = fil.net_income.cur, nia = fil.ni_attr.cur, nci = nz(fil.nci && fil.nci.cur) ? fil.nci.cur : (nz(ni) && nz(nia) ? ni - nia : 0);
    const eps = fil.eps_diluted && nz(fil.eps_diluted.cur) ? fil.eps_diluted.cur : null; const sh = fil.shares_diluted && nz(fil.shares_diluted.cur) ? fil.shares_diluted.cur : null;
    const s = [];
    s.push(name + "'s " + fil.form + ' for ' + qn + ' (period ended ' + fmtDate(fil.period) + ', filed ' + fmtDate(fil.filed) + ') reports ' + fil.revenue.label.toLowerCase().replace(/:$/, '') + ' of ' + usd(R) + ', ' + ch(R, Rp) + ' on the ' + usd(Rp || 0) + ' of a year earlier.');
    if (det.length >= 2) s.push('By source: ' + det.slice(0, 6).map((x) => x.label + ' ' + usd(x.cur) + (nz(x.prior) ? ' (' + ch(x.cur, x.prior) + ')' : '')).join(', ') + '.');
    else if (parts.length) s.push('The total includes ' + parts.map((x) => x.label.toLowerCase() + ' of ' + usd(x.cur) + (nz(x.prior) ? ' (' + usd(x.prior) + ' a year ago)' : '')).join(', ') + '.');
    s.push('Operating costs came to ' + usd(opCost) + ', or ' + P1(opCost / R) + ' of revenue. Line by line: ' + big.map((x) => x.label.replace(/\s*\(.*?\)\s*/g, ' ').trim() + ' ' + usd(x.cost) + ' (' + P1(x.cost / R) + (nz(x.prior) ? ', ' + ch(x.cost, x.prior) + ' year on year' : '') + ')').join('; ') + '.');
    s.push('That leaves operating income of ' + usd(opInc) + ', a ' + P1(opInc / R) + ' margin' + (opIncP != null ? ' against ' + P1(opIncP / Rp) + ' a year earlier' : '') + '.');
    if (non.length) s.push('Below the operating line, ' + non.map((x) => x.label.toLowerCase() + ' ' + (x.cost >= 0 ? 'cost ' : 'added ') + usd(Math.abs(x.cost))).join(', ') + '.');
    if (pt != null) s.push('Pre-tax income was ' + usd(pt) + (tx != null ? '; income tax of ' + usd(tx) + ' is an effective rate of ' + P1(tx / pt) : '') + (fil.discontinued && fil.discontinued.length ? '; discontinued operations added ' + usd(d3.sum(fil.discontinued, (x) => x.cur)) : '') + '.');
    s.push('Net income was ' + usd(ni) + (nci ? ', of which ' + usd(nci) + ' belongs to non-controlling interests, leaving ' + usd(nia) + ' for ' + (/MPLX/.test(tk) ? 'unitholders' : 'common shareholders') : '') + ' (' + P1(nia / R) + ' of revenue, ' + ch(nia, fil.ni_attr.prior) + ' year on year).');
    if (eps != null) s.push('Diluted earnings were ' + fE(eps) + (/unit/i.test(fil.eps_diluted.label || '') || tk === 'MPLX' ? ' per unit' : ' per share') + (nz(fil.eps_diluted.prior) ? ' against ' + fE(fil.eps_diluted.prior) : '') + (sh ? ' on ' + d3.format(',.1f')(sh > 1e4 ? sh / 1000 : sh) + ' million diluted ' + (tk === 'MPLX' ? 'units' : 'shares') : '') + '.');
    const cy = fil.cash_ytd || {}; const cl = [];
    if (cy.ocf) cl.push('operating cash flow ' + usd(cy.ocf.ytd) + (nz(cy.ocf.prior_ytd) ? ' (' + ch(cy.ocf.ytd, cy.ocf.prior_ytd) + ')' : ''));
    if (cy.capex) cl.push('capital spending ' + usd(Math.abs(cy.capex.ytd)));
    if (cy.ocf && cy.capex) cl.push('free cash flow ' + usd(cy.ocf.ytd - Math.abs(cy.capex.ytd)));
    if (cy.buyback) cl.push('buybacks ' + usd(Math.abs(cy.buyback.ytd)));
    if (cy.dividends) cl.push((tk === 'MPLX' ? 'distributions ' : 'dividends ') + usd(Math.abs(cy.dividends.ytd)));
    if (cy.debt_repaid) cl.push('debt repaid ' + usd(Math.abs(cy.debt_repaid.ytd)));
    if (cy.debt_issued) cl.push('debt raised ' + usd(Math.abs(cy.debt_issued.ytd)));
    if (cl.length) s.push('Year to date the cash flow statement shows ' + cl.join(', ') + '.');
    if (Math.abs(fil.residual || 0) > 0.5) s.push('(The filed lines leave ' + usd(fil.residual) + ' unexplained between revenue and pre-tax income; check the statement before quoting.)');
    filingP1 = s.join(' ');
    // sankey with every line
    const outs = []; const nOut = 8; const opsS = big.filter((x) => x.cost > 0); const keep = opsS.slice(0, nOut - 1); const restOps = d3.sum(opsS.slice(nOut - 1), (x) => x.cost) + d3.sum(big.filter((x) => x.cost < 0), (x) => x.cost);
    keep.forEach((x) => outs.push([x.label.replace(/\s*\(.*?\)\s*/g, ' ').trim(), x.cost, 'cost']));
    const nonNet = d3.sum(non, (x) => x.cost) + restOps; if (Math.abs(nonNet) > 0.001) outs.push([nonNet >= 0 ? 'Other costs, net' : 'Other income, net (offset)', nonNet, 'other']);
    if (tx != null) outs.push(['Income tax', tx, 'tax']);
    if (fil.discontinued && fil.discontinued.length) outs.push(['Discontinued operations', -d3.sum(fil.discontinued, (x) => x.cur), 'other']);
    if (nci) outs.push(['Non-controlling interests', nci, 'nci']);
    outs.push(['Net income attributable', nia, 'ni']);
    const lefts = det.length >= 2 && det.every((x) => x.cur > 0) && Math.abs(d3.sum(det, (x) => x.cur) / R - 1) < 0.08 ? det.map((x) => [x.label, x.cur]) : parts.length >= 2 && parts.every((x) => x.cur > 0) && Math.abs(d3.sum(parts, (x) => x.cur) / R - 1) < 0.02 ? parts.map((x) => [x.label, x.cur]) : [];
    if (outs.every((o) => o[1] >= 0) && nia > 0) sankeyBlock = {type: 'sankey2', title: qn + ': where every dollar of revenue went ($M, from the ' + fil.form + ')', rev: R, lefts, outs};
    costBars = {type: 'hbars', title: 'Cost lines as a share of revenue: ' + qn + ' against a year earlier', fmt: (v) => d3.format('.1%')(v), series: [{name: qn, color: PC.blue}, {name: 'Year earlier', color: PC.light}], rows: big.slice(0, 10).map((x) => [x.label.replace(/\s*\(.*?\)\s*/g, ' ').trim(), [x.cost / R, nz(x.prior) && nz(Rp) ? x.prior / Rp : null]]).concat([['Operating margin', [opInc / R, opIncP != null ? opIncP / Rp : null]], ['Net margin (attributable)', [nia / R, nz(fil.ni_attr.prior) && nz(Rp) ? fil.ni_attr.prior / Rp : null]]])};
  }
  const H0_ = hist.map((r) => (nz(r.revenue) || nz(r.net_income) ? r : nz(r.rev_vendor) ? {...r, revenue: r.rev_vendor} : r)).filter((r) => nz(r.revenue) || nz(r.net_income));
  if (H0_.length > 8) {
    const H_ = H0_; const last = H_[H_.length - 1]; const bq = last.q; const b = last.ix;
    const real = (r, k, ix) => (nz(r[k]) && r.ix[ix] && b[ix] ? r[k] * b[ix] / r.ix[ix] : null);
    const rank = (k, fn) => { const v = H_.map((r) => fn(r)).filter((x) => x != null); const lv = fn(last); if (lv == null) return null; return {r: v.filter((x) => x > lv).length + 1, n: v.length, max: d3.max(v), med: d3.median(v), maxQ: H_.find((r) => fn(r) === d3.max(v)).quarter, lv}; };
    const m = [['Revenue', (r) => (nz(r.revenue) ? +r.revenue : null)], ['Revenue, constant $ (industry PPI)', (r) => real(r, 'revenue', 'PPI')], ['Net income', (r) => (nz(r.net_income) ? +r.net_income : null)], ['Net income, constant $ (CPI)', (r) => real(r, 'net_income', 'CPI')], ['Diluted EPS', (r) => (nz(r.eps_diluted) ? +r.eps_diluted : null)], ['Operating cash flow', (r) => (nz(r.ocf) ? +r.ocf : null)], ['Operating cash flow, constant $ (CPI)', (r) => real(r, 'ocf', 'CPI')]].map(([l, fn]) => [l, rank(l, fn)]).filter(([, v]) => v);
    const s = [];
    s.push('Set against all ' + H_.length + ' quarters since ' + H_[0].quarter + ', ' + last.quarter + ' ' + m.map(([l, v]) => l.replace(/^[A-Z][a-z]/, (z) => z.toLowerCase()).replace('Diluted EPS', 'diluted EPS') + ' ranks ' + ordinal(v.r) + ' of ' + v.n).slice(0, 4).join(', ') + '.');
    const ni_ = m.find(([l]) => l === 'Net income'), nir = m.find(([l]) => l === 'Net income, constant $ (CPI)');
    if (ni_) s.push('The record for net income is ' + ni_[1].maxQ + ' at ' + usd(ni_[1].max) + '; the median quarter earned ' + usd(ni_[1].med) + ', so this quarter is ' + d3.format('.1f')(ni_[1].lv / Math.max(1e-9, Math.abs(ni_[1].med))) + ' times the typical result.' + (nir ? ' In ' + bq + ' dollars (CPI) the peak is ' + nir[1].maxQ + ' at ' + usd(nir[1].max) + ' and this quarter ranks ' + ordinal(nir[1].r) + '.' : ''));
    const oc = m.find(([l]) => l === 'Operating cash flow'), ocr = m.find(([l]) => l === 'Operating cash flow, constant $ (CPI)');
    if (oc) s.push('Operating cash flow ranks ' + ordinal(oc[1].r) + ' of ' + oc[1].n + ' reported' + (ocr ? ' and ' + ordinal(ocr[1].r) + ' after inflation' : '') + '; the cash peak was ' + oc[1].maxQ + '.');
    const rv = m.find(([l]) => l === 'Revenue'), rvr = m.find(([l]) => l === 'Revenue, constant $ (industry PPI)');
    if (rv && rvr) s.push(rvr[1].r > rv[1].r + 5 ? 'Revenue looks strong as reported (' + ordinal(rv[1].r) + ') but only ' + ordinal(rvr[1].r) + ' once the industry price index is removed: much of the top line is price level.' : rvr[1].r + 5 < rv[1].r ? 'Revenue ranks higher in constant dollars (' + ordinal(rvr[1].r) + ') than as reported (' + ordinal(rv[1].r) + '): volume or mix, not price, is doing the work.' : 'Revenue ranks about the same reported and in constant dollars, so the price level is not distorting the comparison.');
    const yrs = d3.rollups(H_.filter((r) => nz(r.net_income)), (v) => ({n: v.length, s: d3.sum(v, (r) => +r.net_income)}), (r) => r.q.slice(0, 4)).filter(([, v]) => v.n === 4).sort((a, b) => b[1].s - a[1].s);
    if (yrs.length) s.push('Best full year on record: ' + yrs[0][0] + ' with ' + usd(yrs[0][1].s) + ' of net income' + (yrs.length > 2 ? '; weakest ' + yrs[yrs.length - 1][0] + ' at ' + usd(yrs[yrs.length - 1][1].s) : '') + '.');
    filingP2 = s.join(' ');
    histChart = {type: 'qbars', title: 'Net income every quarter since ' + H_[0].quarter + ' ($M): reported bars, CPI-adjusted line, latest quarter highlighted', rows: H_, val: (r) => (nz(r.net_income) ? +r.net_income : null), line: (r) => real(r, 'net_income', 'CPI'), fmt: (v) => d3.format(',.0f')(v)};
    rankBars = {type: 'hbars', title: last.quarter + ' percentile among ' + H_.length + ' quarters (100% = best on record)', fmt: (v) => d3.format('.0%')(v), series: [{name: 'Percentile', color: PC.teal}], rows: m.map(([l, v]) => [l, [v.n > 1 ? 1 - (v.r - 1) / (v.n - 1) : 1]])};
  }

  // ---------- 1. the short version ----------
  H2('The short version');
  const shortV = [];
  if (px != null && pub != null) shortV.push('Since publication the stock is ' + (px >= pub ? 'up ' : 'down ') + d3.format('.1f')(Math.abs((px / pub - 1) * 100)) + '%, from ' + money(pub) + ' to ' + money(px) + (asOf ? ' at the ' + fmtDate(asOf) + ' close' : '') + '.' + (tgt != null ? ' It sits ' + d3.format('.1f')(Math.abs((tgt / px - 1) * 100)) + '% ' + (tgt > px ? 'below' : 'above') + ' the ' + money(tgt) + ' article target.' : ''));
  if (fil && opInc != null) shortV.push('Latest filing (' + fil.form + ', ' + fmtDate(fil.period) + '): revenue ' + usd(fil.revenue.cur) + ', operating margin ' + P1(opInc / fil.revenue.cur) + ', net income to shareholders ' + usd(fil.ni_attr.cur) + (fil.eps_diluted && nz(fil.eps_diluted.cur) ? ', diluted EPS ' + fE(fil.eps_diluted.cur) : '') + '.');
  if (lastE) shortV.push('Against consensus: adjusted EPS ' + fE(lastE.eps_rep_adj) + ' vs ' + fE(lastE.eps_est) + ' expected (' + fPc(lastE.eps_surprise_pct) + '); beats in ' + es.beats + ' of the last ' + es.n8 + ' quarters.');
  if (ca) shortV.push('Your ' + (ca.chart_date ? fmtDate(ca.chart_date) + ' ' : '') + 'daily chart: ' + ca.trend + (ca.patterns && ca.patterns.length ? ' Patterns: ' + ca.patterns.map((x) => x.name.toLowerCase() + ' (' + x.status + ')').join('; ') + '.' : ''));
  (X.extraCharts || []).filter((c) => c.reading && c.reading.trend).slice(0, 4).forEach((c) => shortV.push((c.kind === 'ratio' ? tk + '/' + (c.denom_label || c.denom) : tk) + ' ' + ({D: 'daily', W: 'weekly', M: 'monthly', Y: 'yearly'})[c.tf] + ' chart: ' + c.reading.trend));
  if (pat) shortV.push('Daily chart scan (' + fmtDate(pat.asof) + '): ' + (pat.found.filter((x) => x.name !== 'Swing structure').length ? pat.found.filter((x) => x.name !== 'Swing structure').slice(0, 3).map((x) => x.name.toLowerCase() + ' (' + x.status + ')').join(', ') : 'no classical pattern found') + '; RSI ' + d3.format('.0f')(pat.rsi) + ', price ' + pat.ichi.position + '.');
  if (rat && rat.consensus) shortV.push('Street: ' + rat.consensus + (rat.n_targets ? ' from ' + rat.n_targets + ' analysts, average target ' + money(rat.target_avg) + (px ? ' (' + pct((rat.target_avg / px - 1) * 100) + ')' : '') : '') + '.');
  if (evs.length) shortV.push(evs.length + ' development' + (evs.length > 1 ? 's' : '') + ' logged since the article: ' + sup.length + ' supporting, ' + chal.length + ' challenging, ' + mix.length + ' mixed.');
  if (c && c.what_changed) shortV.push(c.what_changed);
  if (c && c.catalyst) shortV.push('Next test: ' + c.catalyst.toLowerCase().replace(/^q/, 'Q') + (c.catalyst_date ? ' on ' + fmtDate(c.catalyst_date) : '') + '.');
  B.push({type: 'callout', lines: shortV});
  if (c && c.next_step) { L('What the update has to do'); P(c.next_step); }

  // ---------- 2. the latest quarter ----------
  H2('The latest quarter, line by line', fil ? 'Every line of the ' + fil.form + ' income statement and the year-to-date cash flow statement.' : null);
  if (filingP1) {
    P(filingP1);
    if (filingP2) P(filingP2);
    if (sankeyBlock) B.push(sankeyBlock); else if (sk && nz(sk.revenue)) B.push({type: 'sankey', s: sk});
    if (costBars) B.push(costBars);
    if (histChart) B.push(histChart);
    if (rankBars) B.push(rankBars);
    if (fil.cash_ytd && Object.keys(fil.cash_ytd).length) { const cy = fil.cash_ytd; const lab = {ocf: 'Operating cash flow', capex: 'Capital spending', buyback: 'Buybacks', dividends: tk === 'MPLX' ? 'Distributions' : 'Dividends', debt_repaid: 'Debt repaid', debt_issued: 'Debt raised'};
      B.push({type: 'hbars', title: 'Year-to-date cash flow ($M): this year against last', fmt: (v) => d3.format(',.0f')(v), series: [{name: 'This year to date', color: PC.blue}, {name: 'Last year to date', color: PC.light}], rows: Object.keys(lab).filter((k) => cy[k]).map((k) => [lab[k], [Math.abs(cy[k].ytd), nz(cy[k].prior_ytd) ? Math.abs(cy[k].prior_ytd) : null]])}); }
    P('Source: ' + fil.url + ' [V]. The full statement, with every line, its year-ago value and the change, is on the "Latest filing" sheet of the reconciliation workbook.');
  } else {
    P('No 10-Q or 10-K is on file for ' + tk + ' (foreign private issuers file 20-F annual reports and 6-K releases). The income flow below is from the last results release.');
    if (sk && nz(sk.revenue)) B.push({type: 'sankey', s: sk});
    if (filingP2) { P(filingP2); if (histChart) B.push(histChart); if (rankBars) B.push(rankBars); }
  }

  // ---------- 3. against the original call ----------
  H2('Where the stock stands against the original call');
  const lv = []; if (pub != null) lv.push(['Price at publication' + (pubEst ? ' (est.)' : ''), [pub]]); if (px != null) lv.push(['Latest close', [px]]); if (tgt != null) lv.push(['Article target', [tgt]]); if (rat && nz(rat.target_avg)) lv.push(['Street average target', [rat.target_avg]]); if (lo52 != null) { lv.push(['52-week low', [lo52]]); lv.push(['52-week high', [hi52]]); }
  if (lv.length) B.push({type: 'hbars', title: 'Price levels that frame the call ($)', fmt: (v) => money(v), series: [{name: 'Price', color: PC.blue}], rows: lv});
  if (c && c.target_basis) P('The call rested on: ' + c.target_basis.replace(/\.$/, '') + '.');
  if (c && c.price_status) P(c.price_status.replace(/\.$/, '') + '.');
  if (pts5.length > 10) {
    const refs = []; if (pub != null) refs.push({v: pub, label: 'Price at publication ' + money(pub), color: PC.mute, dash: true}); if (tgt != null && tgt < d3.max(pts5) * 1.6) refs.push({v: tgt, label: 'Target ' + money(tgt), color: PC.green, dash: true});
    const lab = (i) => d3.utcFormat("%b '%y")(new Date(+t0 + (t1 - t0) * i / (pts5.length - 1)));
    B.push({type: 'lines', title: tk + ' weekly closes, ' + lab(0) + ' to ' + lab(pts5.length - 1), series: [{name: tk + ' close', color: PC.blue, vals: pts5}], labels: pts5.map((v, i) => lab(i)), refs, fmt: (v) => '$' + d3.format(',.0f')(v), mark: f.article_date ? {i: Math.round((new Date(f.article_date + 'T00:00:00Z') - t0) / (t1 - t0) * (pts5.length - 1)), label: 'Article'} : null});
  }

  // ---------- 4. technical reading ----------
  H2('The chart: latest capture and a fresh pattern scan');
  if (chart) {
    P('Chart on file: ' + (chart.source === 'upload' ? 'a daily chart you uploaded on ' + fmtDate(chart.date) : 'the charts from the article of ' + fmtDate(chart.date)) + ', ' + chart.ageDays + (chart.ageDays === 1 ? ' day' : ' days') + ' old.' + (chart.ageDays > 14 ? ' That is older than two weeks; a fresh daily capture was requested before this brief was built' + (chart.skipped ? ', and you chose to continue without one, so the scan below relies on the daily price data alone.' : '.') : ''));
    if (chart.jpeg) B.push({type: 'image', jpeg: chart.jpeg, w: chart.w, h: chart.h, title: chart.caption || 'Latest chart'});
  }
  if (ca) {
    L('What the chart shows (read from the uploaded image' + (ca.chart_date ? ', ' + fmtDate(ca.chart_date) : '') + ')');
    P(ca.summary);
    if (ca.timeframe) bl('Chart setup: ' + ca.timeframe);
    if (ca.trend) bl('Trend: ' + ca.trend);
    if (ca.patterns && ca.patterns.length) B.push({type: 'table', title: 'Patterns identified on the chart', wrap: 1, cols: [{t: 'Pattern', w: 118}, {t: 'Status', w: 86}, {t: 'Period and detail', w: 300}], rows: ca.patterns.map((x) => [x.name, x.status, (x.period ? x.period + '. ' : '') + x.detail])});
    const cpx = px || ca.close_on_chart;
    if (ca.levels && ca.levels.length && cpx) B.push({type: 'hbars', title: 'Levels drawn or implied on the chart: distance from the ' + money(cpx) + ' close', fmt: (v) => d3.format('+.1%')(v), series: [{name: 'Distance', color: PC.purple}], rows: ca.levels.slice().sort((a, b) => b.price - a.price).map((l) => [l.kind + ' ' + money(l.price) + ': ' + l.note, [l.price / cpx - 1]])});
    if (ca.targets && ca.targets.length && cpx) B.push({type: 'hbars', title: 'Measured-move objectives against the close ($)', fmt: (v) => money(v), series: [{name: 'Price', color: PC.green}], rows: ca.targets.map((t) => [t.basis.slice(0, 40) + ' (' + t.status + ')', [t.price]]).concat([['Latest close', [cpx]]])});
    if (ca.momentum) bl('Momentum on the chart: ' + ca.momentum);
    if (ca.ichimoku) bl('Ichimoku on the chart: ' + ca.ichimoku);
    if (ca.vs_scan) { L('The chart reading against the price-data scan'); P(ca.vs_scan); }
    if (ca.confidence) P('Confidence in this reading: ' + ca.confidence);
  } else if (chart && chart.source === 'upload') P('The uploaded chart had not been read when this brief was built, so only the price-data scan below is included. Rebuild after the reading arrives to add it.');
  const xc = X.extraCharts || [];
  if (xc.length) {
    const TFW = {D: 'daily', W: 'weekly', M: 'monthly', Y: 'yearly'}; const lab = (c) => tk + (c.kind === 'ratio' ? ' / ' + (c.denom_label || c.denom) : '') + ', ' + TFW[c.tf];
    const groups = [['price', 'The other timeframes'], ['ratio', 'Ratio charts: ' + tk + ' priced in hard assets and against other tickers']];
    groups.forEach(([kind, head]) => { const cs = xc.filter((c) => c.kind === kind); if (!cs.length) return; L(head);
      cs.forEach((c) => {
        if (c.jpeg) B.push({type: 'image', jpeg: c.jpeg, w: c.w, h: c.h, title: lab(c) + ' chart, uploaded ' + fmtDate(String(c.uploaded_at).slice(0, 10)) + (c.denom_note ? ' (' + c.denom + ': ' + c.denom_note + ')' : '')});
        const r = c.reading;
        if (!r) { P(lab(c) + ': this chart had not been read when the brief was built.'); return; }
        P(r.summary);
        if (r.trend) bl('Trend: ' + r.trend);
        if (r.validation && r.validation.matches === false) bl('Check: the chart title reads "' + (r.validation.seen || '?') + '", which does not match the upload settings (' + lab(c) + '). ' + (r.validation.note || ''));
        if (r.patterns && r.patterns.length) B.push({type: 'table', title: 'Patterns on the ' + lab(c) + ' chart', wrap: 1, cols: [{t: 'Pattern', w: 118}, {t: 'Status', w: 86}, {t: 'Period and detail', w: 300}], rows: r.patterns.map((x) => [x.name, x.status, (x.period ? x.period + '. ' : '') + x.detail])});
        const cp = r.close_on_chart; if (r.levels && r.levels.length && cp) B.push({type: 'hbars', title: 'Levels on the ' + lab(c) + ' chart: distance from ' + (kind === 'ratio' ? 'the latest ratio ' + d3.format(',.4~f')(cp) : money(cp)), fmt: (v) => d3.format('+.1%')(v), series: [{name: 'Distance', color: PC.purple}], rows: r.levels.slice().sort((a, b) => b.price - a.price).map((l) => [l.kind + ' ' + (kind === 'ratio' ? d3.format(',.4~f')(l.price) : money(l.price)) + ': ' + l.note, [l.price / cp - 1]])});
        if (r.momentum) bl('Momentum: ' + r.momentum); if (r.ichimoku) bl('Ichimoku: ' + r.ichimoku);
        if (r.watch && r.watch.length) r.watch.forEach((w) => bl('Watch: ' + w));
      }); });
  }
  const LY = X.layers; if (LY && LY.rows && LY.rows.length) {
    L('Price targets from the layers of patterns');
    P('Every target read off the uploaded charts, longest timeframe first. Price-chart targets are in dollars; ratio-chart targets are shown as the move they imply in the ratio, which is performance against the denominator rather than a price. Structural targets are kept apart from the near-term case.');
    B.push({type: 'table', title: 'Targets by layer', wrap: 1, cols: [{t: 'Layer', w: 96}, {t: 'Pattern', w: 130}, {t: 'Status', w: 84}, {t: 'Target', w: 70}, {t: 'Implied move', w: 64}, {t: 'Horizon', w: 60}], rows: LY.rows.map((r) => [r.layer, r.pattern, r.status, r.tgtTxt, r.moveTxt, r.horizon])});
    L('Outcomes from the layers'); (LY.outcomes || []).forEach((o) => bl(o));
  }
  P('Author\'s levels from the original work: ' + (f.technical || 'none on file') );
  if (pat) {
    P('The scan below ran on ' + pat.n + ' daily sessions of open, high, low and close to ' + fmtDate(pat.asof) + ' (Yahoo Finance' + (X.bars && X.bars.proxy ? ', ' + X.bars.proxy + ' as a proxy' : '') + '). It looks for swings of at least ' + d3.format('.1f')(pat.threshold * 100) + '% (2.5 times the average true range, minimum 5%), clusters them into support and resistance, fits a 120-session regression channel, and tests ' + pat.findings.length + ' pattern families. It runs whether or not anything is found.');
    B.push({type: 'candles', title: tk + ' daily, last 130 sessions, with 50- and 200-day averages, nearest levels' + (ca ? ', the levels read from your chart (blue)' : '') + ' and the regression channel; RSI(14) below', bars, pat, extra: ca && ca.levels ? ca.levels.map((l) => l.price) : []});
    B.push({type: 'table', title: 'Pattern scan results (' + fmtDate(pat.asof) + ')', wrap: 1, cols: [{t: 'Pattern tested', w: 120}, {t: 'Result', w: 62}, {t: 'Detail', w: 322}], rows: pat.findings.map((x) => [x.name, x.status, x.detail])});
    const nl = pat.levels.slice(0, 6); if (nl.length) B.push({type: 'hbars', title: 'Support and resistance from swing clusters (touches)', fmt: (v) => String(v), series: [{name: 'Touches', color: PC.purple}], rows: nl.map((l) => [l.kind + ' ' + money(l.price) + ' (' + d3.format('+.1%')(l.price / pat.px - 1) + ')', [l.touches]])});
    bl('RSI(14) ' + d3.format('.0f')(pat.rsi) + (pat.rsi > 70 ? ': overbought' : pat.rsi < 30 ? ': oversold' : '') + '. MACD ' + (pat.macd > pat.macd_sig ? 'above' : 'below') + ' its signal line. Average true range ' + d3.format('.1%')(pat.atrPct) + ' of price a day.');
    bl('Ichimoku (9, 26, 52): price ' + pat.ichi.position + '; the cloud is ' + pat.ichi.cloud + '; the lagging line is ' + (pat.ichi.chikou || 'n/a') + (pat.ichi.tk_cross ? '; last conversion/base cross ' + pat.ichi.tk_cross.type + ' on ' + fmtDate(pat.ichi.tk_cross.date) : '') + '.');
    if (pat.s200) bl('50-day average ' + money(pat.s50) + ', 200-day ' + money(pat.s200) + '; price is ' + d3.format('+.1%')(pat.px / pat.s200 - 1) + ' from the 200-day.');
    P('Read these as machine-drawn levels. Compare them with what you see on the uploaded chart before quoting any as support or resistance. [O]');
  } else P('No daily price data was available for a pattern scan.');

  // ---------- 5. scores ----------
  if (c && c.priority != null) {
    H2('How the tracker scores it', 'Update priority says how urgently to write; conviction says how well the call holds up.');
    B.push({type: 'stack', rows: [{label: 'Update priority ' + c.priority, parts: P_PARTS.map(([k, l]) => [l, Number(c[k]) || 0])}, {label: 'Conviction ' + c.conviction, parts: C_PARTS.map(([k, l]) => [l, Number(c[k]) || 0])}]});
    P_PARTS.forEach(([k, l], i) => bl(l + ': ' + (P_DESC[i] ? P_DESC[i][1] : ''))); C_PARTS.forEach(([k, l], i) => bl(l + ': ' + (C_DESC[i] ? C_DESC[i][1] : '')));
  }

  // ---------- 6. developments ----------
  H2('Everything that actually happened, newest first', evs.length ? null : 'No developments are logged since publication.');
  const evRows = evs.map((e) => [fmtDate(e.date), e.headline, e.read + ' ' + tag(e)]);
  const wireOnly = wr.filter((r) => !r.dev_id && (!f.article_date || r.ts.slice(0, 10) >= f.article_date)).map((r) => [fmtDate(r.ts.slice(0, 10)), r.text, (r.tier === 'Reuters' ? 'Reuters' : '@' + r.handle) + ' [S]']);
  if (evRows.length || wireOnly.length) B.push({type: 'table', cols: [{t: 'Date', w: 48}, {t: 'Event', w: 346}, {t: 'Reading', w: 110}], rows: evRows.concat(wireOnly), wrap: 1});
  P('Tags: [V] verified against a filing or company release; [S] secondary source (news, X post) - confirm before quoting.');
  if (sup.length) { L('What got better'); sup.forEach((e) => bl(e.headline.replace(/\.$/, '') + '. ' + e.context)); }
  if (chal.length) { L('What got worse'); chal.forEach((e) => bl(e.headline.replace(/\.$/, '') + '. ' + e.context)); }
  if (mix.length) { L('Cuts both ways'); mix.forEach((e) => bl(e.headline.replace(/\.$/, '') + '. ' + e.context)); }

  // ---------- 7. earnings history ----------
  H2('Earnings history: expected against reported', 'Nominal dollars. The full quarter-by-quarter table is on the "Quarterly" sheet of the workbook.');
  if (er.length) {
    P('Bars: revenue reported and estimated (right axis, $B). Lines: EPS reported (adjusted), EPS estimate, and GAAP EPS dashed (left axis).');
    B.push({type: 'eps', rows: er.slice(-20), real: false});
    const sv = er.filter((r) => nz(r.eps_surprise_pct)).slice(-20);
    if (sv.length) B.push({type: 'qbars', title: 'EPS surprise against consensus, last ' + sv.length + ' quarters (%)', rows: sv, val: (r) => Number(r.eps_surprise_pct), fmt: (v) => d3.format('+.0f')(v) + '%', signColor: true});
    if (lastE) { bl(lastE.quarter + ': EPS ' + fE(lastE.eps_rep_adj) + ' adjusted against ' + fE(lastE.eps_est) + ' expected (' + fPc(lastE.eps_surprise_pct) + '); GAAP EPS ' + fE(lastE.eps_gaap) + '.'); bl('Beat the estimate in ' + es.beats + ' of the last ' + es.n8 + ' quarters; average surprise ' + fPc(es.avgSurp) + '.');
      const g = er.filter((r) => nz(r.eps_gaap) && nz(r.eps_rep_adj)).slice(-8); if (g.length) { const gap = d3.mean(g, (r) => Number(r.eps_gaap) - Number(r.eps_rep_adj)); bl('GAAP less adjusted EPS averaged ' + fE(gap) + ' a quarter over the last ' + g.length + ' quarters: ' + (Math.abs(gap) > 0.1 ? 'the adjustments are material, so say which figure each comparison uses.' : 'the two measures run close.')); } }
  } else P('No estimate history is available for this ticker.');

  // ---------- 8. inflation stripped out ----------
  H2('The quarters with inflation stripped out', rs ? rs.last.quarter + ' revenue ranks ' + ordinal(rs.rankNom) + ' of ' + rs.n + ' as reported and ' + ordinal(rs.rankReal) + ' in constant dollars.' : null);
  if (rs) {
    P('Method: the Bureau of Labor Statistics producer price index for what this industry sells (' + (deflSeries || 'the industry series') + ' on FRED) deflates every quarter, rebased to ' + (baseQ || 'the latest quarter') + ', so eight years of results sit on one footing.');
    B.push({type: 'lines', title: 'Revenue, reported against constant ' + (baseQ || '') + ' dollars ($M)', series: [{name: 'Reported', color: PC.grey, vals: src.map((r) => Number(r.revenue))}, {name: 'Constant dollars', color: PC.blue, vals: src.map((r) => Number(r.revenue_real_ppi))}], labels: src.map((r) => r.quarter.replace(' 20', ' ')), fmt: (v) => d3.format(',.0f')(v), legend: true});
    if (er.length) { P('Earnings restated the same way (read it as a ratio: deflating per-share figures mixes a price-level change with a share-count change).'); B.push({type: 'eps', rows: er.slice(-20), real: true}); }
    const yoy = src.find((r) => r.period_end.slice(0, 4) === String(Number(rs.last.period_end.slice(0, 4)) - 1) && r.period_end.slice(5, 7) === rs.last.period_end.slice(5, 7));
    if (yoy) { const chg = (a, b) => (nz(a) && nz(b) && Number(b) !== 0 ? Number(a) / Number(b) - 1 : null); const rows = [['Revenue', [chg(rs.last.revenue, yoy.revenue), chg(rs.last.revenue_real_ppi, yoy.revenue_real_ppi)]]];
      if (nz(rs.last.net_income) && nz(yoy.net_income)) rows.push(['Net income', [chg(rs.last.net_income, yoy.net_income), chg(rs.last.net_income_real_ppi, yoy.net_income_real_ppi)]]);
      const eL = er.find((r) => r.period_end === rs.last.period_end), eP = er.find((r) => r.period_end === yoy.period_end); if (eL && eP) rows.push(['Adjusted EPS', [chg(eL.eps_rep_adj, eP.eps_rep_adj), chg(eL.eps_rep_adj_real, eP.eps_rep_adj_real)]]);
      if (nz(rs.last.ppi_index) && nz(yoy.ppi_index)) rows.push(['Industry price index', [chg(rs.last.ppi_index, yoy.ppi_index), null]]);
      B.push({type: 'hbars', title: rs.last.quarter + ' against ' + yoy.quarter + ': change reported and in constant dollars', fmt: (v) => d3.format('+.1%')(v), series: [{name: 'Reported', color: PC.grey}, {name: 'Constant dollars', color: PC.blue}], rows}); }
    const yr = d3.rollups(src, (v) => ({n: v.length, nom: d3.sum(v, (r) => Number(r.revenue)), real: d3.sum(v, (r) => Number(r.revenue_real_ppi))}), (r) => r.quarter.slice(-4)).filter(([, v]) => v.n === 4);
    if (yr.length > 2) B.push({type: 'hbars', title: 'Full-year revenue ($M): reported against constant dollars', fmt: (v) => d3.format(',.0f')(v), series: [{name: 'Reported', color: PC.grey}, {name: 'Constant dollars', color: PC.blue}], rows: yr.map(([y, v]) => [y, [v.nom, v.real]])});
    L('Caveats that must travel with these figures');
    bl('2020 is an artifact zone: collapsed index readings inflate real values for quarters in which the company lost money. Flag them, do not smooth them.');
    bl('An output-price index moves with the commodity the company sells, so for producers it partly removes the commodity cycle itself. Quote the direction of a real-terms finding with more confidence than its size.');
    if (f.deflator) bl(f.deflator);
  } else P('Not enough quarters with both reported and constant-dollar revenue to rank. ' + (f.deflator || ''));

  // ---------- 9. other inflation measures for cash flow ----------
  H2('Other ways to take inflation out of cash flow', 'Each deflator answers a different question; the choice should match the claim being made.');
  const hc = hist.filter((r) => nz(r.ocf)); const lastH = hc[hc.length - 1];
  if (hc.length > 8) {
    const b = lastH.ix; const rl = (r, k) => (r.ix[k] && b[k] ? r.ocf * b[k] / r.ix[k] : null);
    const ser = [['Reported', PC.grey, (r) => +r.ocf], ['CPI', PC.blue, (r) => rl(r, 'CPI')], ['PCE prices', PC.teal, (r) => rl(r, 'PCE')], ['GDP deflator', PC.purple, (r) => rl(r, 'GDPDEF')], ['Wages (ECI)', PC.orange, (r) => rl(r, 'ECI')], ['Industry PPI', PC.red, (r) => rl(r, 'PPI')]].filter(([, , fn]) => hc.every((r) => fn(r) != null || true));
    const DF = X.hist && X.hist.deflators; if (DF && DF.primary && !['CPI', 'PCE', 'GDPDEF', 'ECI', 'PPI'].includes(DF.primary)) ser.push(['Recommended: ' + DF.primary_label, PC.green, (r) => rl(r, DF.primary)]);
    const sl = hc.slice(-24);
    B.push({type: 'lines', title: 'Operating cash flow in ' + lastH.q + ' dollars under ' + ser.length + ' deflators ($M, last ' + sl.length + ' quarters)', series: ser.map(([n, col, fn]) => ({name: n, color: col, vals: sl.map((r) => { const v = fn(r); return v == null ? NaN : v; })})).filter((s) => s.vals.some((v) => isFinite(v))), labels: sl.map((r) => r.quarter.replace(' 20', ' ')), fmt: (v) => d3.format(',.0f')(v), legend: true});
    const first = sl[0]; const gr = ser.map(([n, , fn]) => [n, fn(first) && fn(lastH) ? fn(lastH) / fn(first) - 1 : null]).filter(([, v]) => v != null);
    B.push({type: 'hbars', title: 'Growth in quarterly operating cash flow, ' + first.quarter + ' to ' + lastH.quarter + ', by deflator', fmt: (v) => d3.format('+.0%')(v), series: [{name: 'Change', color: PC.blue}], rows: gr.map(([n, v]) => [n, [v]])});
    if (DF && DF.table && DF.table.length) { L('Which inflation measure to trust for ' + tk); P(DF.why); B.push({type: 'table', title: 'Is each deflator independent of ' + DF.commodity_label + '? Correlation of quarterly changes, ' + DF.window, wrap: 1, cols: [{t: 'Measure', w: 190}, {t: 'FRED series', w: 104}, {t: 'Correlation', w: 60}, {t: 'Verdict', w: 150}], rows: DF.table.map((x) => [x.label + (x.key === DF.primary ? ' (recommended)' : x.key === DF.secondary ? ' (cross-check)' : ''), x.series || '', x.corr == null ? 'n/a' : d3.format('+.2f')(x.corr), x.verdict])}); P('Below 0.3 the measure is independent of the commodity; 0.5 or more means a real figure built on it mostly re-expresses the ' + DF.commodity_label + ' price, so it measures volume, not value. ' + (DF.source || '')); }
    const gold = sl.map((r) => (r.ix.Gold ? r.ocf * 1000 / r.ix.Gold : NaN)); if (gold.some(isFinite)) B.push({type: 'lines', title: 'Operating cash flow measured in gold (thousand troy ounces a quarter)', series: [{name: 'OCF / gold', color: PC.yellow, vals: gold}], labels: sl.map((r) => r.quarter.replace(' 20', ' ')), fmt: (v) => d3.format(',.0f')(v), h: 110});
    const fc = hc.filter((r) => nz(r.fcf)).slice(-4); const shL = lastH.shares_dil_m || (fil && fil.shares_diluted && fil.shares_diluted.cur ? (fil.shares_diluted.cur > 1e4 ? fil.shares_diluted.cur / 1000 : fil.shares_diluted.cur) : null);
    if (fc.length === 4 && shL && px) { const ttm = d3.sum(fc, (r) => r.fcf); const mcap = px * shL; const y_ = ttm / mcap; const tips = lastH.ix.TIPS10; P('Real free cash flow yield: trailing four-quarter free cash flow of ' + usd(ttm) + ' against a market value of about ' + usd(mcap) + ' (' + money(px) + ' x ' + d3.format(',.0f')(shL) + 'M shares) is a ' + d3.format('.1%')(y_) + ' yield' + (nz(tips) ? ', against ' + d3.format('.2f')(tips) + '% on 10-year TIPS: a real spread of ' + d3.format('+.1f')(y_ * 100 - tips) + ' points' : '') + '. Free cash flow is already a real-terms yield, so it compares directly with the inflation-protected bond yield.'); }
  }
  B.push({type: 'table', title: 'Which deflator for which claim', wrap: 1, cols: [{t: 'Measure', w: 112}, {t: 'What it answers', w: 214}, {t: 'When to use it for ' + tk, w: 178}], rows: [
    ['CPI (headline or core)', 'What the cash buys a consumer or shareholder', 'Dividends and buybacks: what owners can spend'],
    ['PCE price index', 'The Fed\'s preferred consumer measure; broader basket, smaller housing weight', 'When the argument runs through Fed policy'],
    ['GDP deflator', 'Prices across the whole economy, investment included', 'Comparing cash flow with nominal GDP or sector share'],
    ['Industry PPI (output)', 'What the company\'s own products sell for', 'Separating volume and margin from price; partly removes the commodity cycle'],
    ['Input or capex PPI', 'What drilling, steel and equipment cost (oil and gas field machinery: PCU333132333132)', 'Real capex: is maintenance spending buying less every year?'],
    ['Employment cost index', 'What labour costs', 'Cash flow per unit of wage cost; field-service and refining margins'],
    ['Per unit of output', 'Cash per barrel, Mcfe or tonne processed', 'Strips price and volume together; needs production data'],
    ['Gold or silver', 'Cash flow in hard-money terms', 'The hard-asset yardstick used in the articles'],
    ['M2 money stock', 'Cash flow as a share of the money supply', 'Tests whether growth outran monetary expansion'],
    ['Real per-share', 'CPI-adjusted cash per diluted share', 'Shows whether buybacks raised each owner\'s real claim'],
    ['FCF yield vs TIPS', 'Free cash flow over market value against the 10-year real yield', 'A valuation spread that is already inflation-neutral']]});
  P('All of these are computed for every quarter since Q1 2018 on the "Quarterly" sheet of the workbook, with the base quarter in one editable cell.');

  // ---------- 10. what everyone else expects ----------
  H2('What everyone else expects', rat ? 'MarketBeat consensus and every rating action on its page, retrieved ' + fmtDate(rat.retrieved) + '.' : null);
  const rr = rat && rat.history && rat.history.length ? rat : rat && rat.tsx ? {...rat, ...rat.tsx} : rat;
  if (rr && (rr.consensus || (rr.history || []).length)) {
    const dist = rr.distribution || {}; const parts = ['Strong Buy', 'Buy', 'Hold', 'Sell'].map((k) => [k, dist[k] || 0]);
    if (d3.sum(parts, (x) => x[1]) > 0) { const tot = d3.sum(parts, (x) => x[1]); B.push({type: 'stack', rows: [{label: 'Ratings (' + tot + ' analysts, consensus ' + (rr.consensus || 'n/a') + ')', parts: parts.map(([l, v]) => [l, Math.round(v / tot * 100)])}]}); }
    if (nz(rr.target_avg)) B.push({type: 'hbars', title: 'Twelve-month price targets against the latest close ($)', fmt: (v) => money(v), series: [{name: 'Price', color: PC.blue}], rows: [['Low target', [rr.target_low]], ['Average target', [rr.target_avg]], ['High target', [rr.target_high]], ['Latest close', [px]]].concat(tgt != null ? [['Article target', [tgt]]] : [])});
    const hh = (rr.history || []).filter((x) => nz(x.pt_to)); if (hh.length >= 2 && bars.length) B.push({type: 'tscatter', title: 'Price-target actions (dots) against the share price (line)', bars, pts: hh.map((x) => ({d: x.date, v: x.pt_to, up: /raise|boost|upgrade/i.test(x.action), dn: /lower|cut|downgrade/i.test(x.action)}))});
    B.push({type: 'table', title: 'Rating actions, newest first', wrap: 1, cols: [{t: 'Date', w: 54}, {t: 'Firm', w: 120}, {t: 'Action', w: 76}, {t: 'Rating', w: 120}, {t: 'Target', w: 134}], rows: (rr.history || []).map((x) => [fmtDate(x.date) + " '" + x.date.slice(2, 4), x.firm + (x.analyst ? ' (' + x.analyst + ')' : ''), x.action, x.rating, nz(x.pt_to) ? (nz(x.pt_from) ? money(x.pt_from) + ' to ' : '') + money(x.pt_to) : '-'])});
    if (rat.note) P(rat.note);
    P('Source: ' + rat.url + ' [S]. Firms publish to clients first; MarketBeat lags by hours to days and omits some regional brokers.');
  } else P('MarketBeat lists no analyst coverage page for ' + tk + '. Check the company\'s investor relations page for covering analysts.');
  if (lastE) P('The estimate panel above comes from ' + [...new Set(er.map((r) => r.est_source).filter(Boolean))].join(' and ') + '. Investing.com, MarketBeat and LSEG/IBES often carry different consensus figures for the same quarter; name the vendor beside the number.');

  // ---------- 11. corrections ----------
  H2('Corrections and data-integrity notes', 'What to check before any figure from this brief is published.');
  if (lastE && fil && fil.revenue && lastE.period_end === fil.period && nz(lastE.rev_rep) && Math.abs(Number(lastE.rev_rep) - fil.revenue.cur) / fil.revenue.cur > 0.02) bl('Revenue differs between the estimate vendor (' + fB(lastE.rev_rep) + 'B) and the filing (' + usd(fil.revenue.cur) + '): vendors use different definitions. Use the filed figure.');
  if (rc.some((r) => r.derived)) bl('Some quarterly figures are derived as year-to-date minus the prior year-to-date from XBRL facts; restated quarters may not cross-foot to press releases.');
  if (hist.length && hist.filter((r) => nz(r.ocf) && !nz(r.capex)).length) bl('Capital spending is missing for ' + hist.filter((r) => nz(r.ocf) && !nz(r.capex)).length + ' quarters because the company tags it with its own XBRL element; free cash flow is blank there.');
  splitList(f.points).forEach(bl);

  // ---------- 12. what to watch ----------
  H2('What to watch, and what would kill the thesis');
  const watch = [];
  if (c && c.catalyst) watch.push(c.catalyst + (c.catalyst_date ? ' on ' + fmtDate(c.catalyst_date) : '') + (lastE ? '. Last quarter: ' + fE(lastE.eps_rep_adj) + ' adjusted EPS.' : '.'));
  if (ca && ca.watch) ca.watch.forEach((w) => watch.push('Chart: ' + w));
  (X.extraCharts || []).filter((c) => c.reading && c.reading.watch).slice(0, 3).forEach((c) => watch.push((c.kind === 'ratio' ? tk + '/' + (c.denom_label || c.denom) : tk) + ' ' + ({D: 'daily', W: 'weekly', M: 'monthly', Y: 'yearly'})[c.tf] + ': ' + c.reading.watch[0]));
  if (pat) pat.found.filter((x) => x.status === 'forming' && x.lv).slice(0, 2).forEach((x) => watch.push(x.name + ': ' + x.detail));
  if (tgt != null && px != null) watch.push('The ' + money(tgt) + ' target, ' + pct((tgt / px - 1) * 100) + ' from the current price.');
  if (pub != null && px != null) watch.push('The ' + money(pub) + ' publication price: ' + (px >= pub ? 'a weekly close back below it would erase the gain since the call.' : 'reclaiming it on a weekly close would put the call back in profit.'));
  chal.slice(0, 3).forEach((e) => watch.push('Risk already in view: ' + e.headline.replace(/\.$/, '') + '.'));
  B.push({type: 'numbered', items: watch.length ? watch : ['No dated catalyst is logged. Set one before writing.']});
  L('Falsification, stated so it can be checked later');
  P('The bullish case weakens if ' + (chal.length ? 'the challenges above compound' : 'new challenges appear in the log') + (rs && rs.rankReal > rs.rankNom + 5 ? ', or if the next quarter again ranks far lower in constant dollars than reported' : '') + (tgt != null ? ', or if the price breaks the levels the ' + money(tgt) + ' target was measured from' : '') + '. It strengthens if ' + (sup.length ? 'the supporting developments turn into reported numbers' : 'supporting evidence arrives') + ' and real-terms results improve alongside reported ones.');

  H2('Data still to retrieve'); splitList(f.data_next).forEach(bl);
  H2('Ratios worth computing for the next update');
  B.push({type: 'table', cols: [{t: 'Ratio', w: 150}, {t: 'How to build it', w: 214}, {t: 'Why bother', w: 140}], wrap: 1, rows: [[tk + ' / gold', 'Weekly close divided by gold in $/oz, log scale', 'The hard-asset yardstick the articles use'], [tk + ' / XLE', 'Weekly close divided by the sector ETF', 'Strips out the sector tide'], ['Real share price', 'Close divided by the industry PPI, rebased to 100', 'Shows how much of the move is price level'], ['Shareholder return yield', 'Buybacks plus dividends over market value', 'What owners actually receive']]});

  H2('How this was built');
  bl('Latest quarter: ' + (fil ? 'every line of the ' + fil.form + ' income statement and cash flow statement, read from the SEC filing (' + fil.acc + ').' : 'company results release.'));
  bl('History: SEC EDGAR XBRL quarterly facts since Q1 2018' + (rc.length ? ' (' + rc.length + ' quarters)' : '') + '; quarter values derived from year-to-date filings where needed.');
  bl('Estimates: ' + ([...new Set(er.map((r) => r.est_source).filter(Boolean))].join(', ') || 'none on file') + '. Ratings: MarketBeat. Prices: Yahoo Finance daily bars to ' + (asOf ? fmtDate(asOf) : 'the latest close') + '.');
  bl('Deflators: FRED CPIAUCSL, CPILFESL, PCEPI, GDPDEF, ECIWAG, ' + (deflSeries || 'industry PPI') + ', PCU333132333132, M2SL, DFII10; gold from COMEX front-month closes.');
  bl('Pattern scan: zigzag swings, swing-cluster levels, regression channel, double tops and bottoms, head and shoulders (and inverse), triangles and wedges, cup and handle, 55-session breakouts, 50/200-day crosses, RSI divergence, Bollinger squeeze and gaps, computed in the dashboard from the daily bars.');
  bl('Every number in a chart here is in the downloadable workbook, which uses live formulas.');
  H2('Sources');
  if (fil) bl('SEC: ' + fil.url);
  if (rat) bl('MarketBeat: ' + rat.url);
  evs.filter((e) => /^https:\/\//.test(e.url || '')).forEach((e) => bl(e.source + ': ' + e.url));
  wr.filter((r) => r.tier === 'Reuters' && /^https:\/\//.test(r.url || '')).slice(0, 12).forEach((r) => bl('Reuters: ' + r.url));
  P('Generated from the Energy coverage tracker. Research notes for the author, not investment advice.');
  return B;
};

window.buildBrief = buildBrief;
})();

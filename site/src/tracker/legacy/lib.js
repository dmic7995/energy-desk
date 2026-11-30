(() => {
const nz = (v) => v != null && v !== '' && isFinite(Number(v));
const fE = (v) => (nz(v) ? (Number(v) < 0 ? '-$' : '$') + d3.format('.2f')(Math.abs(Number(v))) : '—');
const fB = (v) => (nz(v) ? '$' + d3.format(',.2f')(Number(v) / 1000) : '—');
const usd = (v) => (v < 0 ? '-' : '') + '$' + d3.format(',.1f')(Math.abs(v)) + 'M';
const K = (real) => ({rep: real ? 'eps_rep_adj_real' : 'eps_rep_adj', est: real ? 'eps_est_real' : 'eps_est', gaap: real ? 'eps_gaap_real' : 'eps_gaap', rrep: real ? 'rev_rep_real' : 'rev_rep', rest: real ? 'rev_est_real' : 'rev_est'});
const pdfText = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[–—−]/g, '-').replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/→/g, 'to').replace(/·/g, '-').replace(/…/g, '...').replace(/[^\x20-\x7e]/g, '');
const PC = {grey: [0.55, 0.55, 0.55], yellow: [0.95, 0.72, 0.05], red: [0.84, 0.16, 0.16], blue: [0.12, 0.37, 0.68], green: [0.18, 0.58, 0.32], purple: [0.5, 0.36, 0.7], light: [0.86, 0.86, 0.86], ink: [0.1, 0.1, 0.1], mute: [0.42, 0.42, 0.42], wash: [0.95, 0.96, 0.98], teal: [0.1, 0.55, 0.55], orange: [0.9, 0.45, 0.1]};
const makePdf = (blocks, footer) => {
  const PW = 612, PH = 792, M = 54, CW = PW - 2 * M; const pages = [[]]; let y = PH - M;
  const out = (s) => pages[pages.length - 1].push(s); const newPage = () => { pages.push([]); y = PH - M; }; const need = (h) => { if (y - h < M + 8) newPage(); };
  const tw = (s, z, b) => pdfText(s).length * z * (b ? 0.54 : 0.5); const f2 = (v) => Number(v).toFixed(1);
  const txt = (x, yy, s, z, bold, rgb, al) => { const w = tw(s, z, bold); const tx = al === 'r' ? x - w : al === 'c' ? x - w / 2 : x; out((rgb || PC.ink).join(' ') + ' rg BT /' + (bold ? 'F2' : 'F1') + ' ' + z + ' Tf ' + f2(tx) + ' ' + f2(yy) + ' Td (' + pdfText(s).replace(/([\\()])/g, '\\$1') + ') Tj ET'); };
  const rect = (x, yy, w, h, rgb) => out(rgb.join(' ') + ' rg ' + f2(x) + ' ' + f2(yy) + ' ' + f2(w) + ' ' + f2(h) + ' re f');
  const line = (pts, rgb, wd, dsh) => { if (pts.length < 2) return; out(rgb.join(' ') + ' RG ' + wd + ' w ' + (dsh ? '[3 2] 0 d ' : '[] 0 d ') + pts.map((q, i) => f2(q[0]) + ' ' + f2(q[1]) + (i ? ' l' : ' m')).join(' ') + ' S'); };
  const wrap = (s, max) => { const o = []; let cur = ''; pdfText(s).split(' ').forEach((w) => { while (w.length > max) { if (cur) { o.push(cur); cur = ''; } o.push(w.slice(0, max)); w = w.slice(max); } if ((cur + ' ' + w).trim().length > max) { o.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); }); if (cur) o.push(cur); return o; };
  const fit = (s, w, z) => { let t = pdfText(s); while (t.length > 1 && tw(t, z) > w - 4) t = t.slice(0, -2) + '.'; return t; };
  const legend = (items) => { let x = M; items.forEach(([l, c, isLine]) => { if (isLine) line([[x, y + 3], [x + 12, y + 3]], c, 2); else rect(x, y, 9, 7, c); txt(x + 15, y, l, 7, false, PC.mute); x += 22 + tw(l, 7); }); y -= 12; };
  const caption = (t, h) => { if (!t) { if (h) need(h); return; } need(40 + (h || 0)); txt(M, y - 9, t, 8, true); y -= 15; };
  const epsChart = (rows, real) => {
    const k = K(real); const H = 170; need(H + 30); const top = y - 4, bot = y - H, x0 = M + 44, x1 = M + CW - 46;
    const rv = rows.flatMap((r) => [r[k.rrep], r[k.rest]]).filter(nz).map(Number), ev = rows.flatMap((r) => [r[k.rep], r[k.est], r[k.gaap]]).filter(nz).map(Number);
    const yr = d3.scaleLinear([Math.min(0, d3.min(rv) || 0), d3.max(rv) || 1], [bot, top]).nice(), ye = d3.scaleLinear([Math.min(0, d3.min(ev) || 0), Math.max(0, d3.max(ev) || 1)], [bot, top]).nice();
    ye.ticks(5).forEach((v) => { line([[x0, ye(v)], [x1, ye(v)]], v === 0 ? PC.grey : PC.light, 0.5); txt(x0 - 4, ye(v) - 2.5, fE(v), 7, false, PC.mute, 'r'); });
    yr.ticks(5).forEach((v) => txt(x1 + 4, yr(v) - 2.5, fB(v), 7, false, PC.mute));
    const band = d3.scaleBand(rows.map((r) => r.period_end), [x0, x1]).paddingInner(0.2).paddingOuter(0.1); const bw = band.bandwidth() / 2; const cx = (r) => band(r.period_end) + band.bandwidth() / 2;
    rows.forEach((r) => [[k.rrep, PC.grey, 0], [k.rest, PC.yellow, 1]].forEach(([fk, col, i]) => { if (!nz(r[fk])) return; const v = Number(r[fk]); rect(band(r.period_end) + i * bw, Math.min(yr(v), yr(0)), Math.max(0.5, bw - 0.4), Math.max(0.4, Math.abs(yr(v) - yr(0))), col); }));
    [[k.est, PC.blue, 1.4, false], [k.gaap, PC.green, 1.1, true], [k.rep, PC.red, 1.8, false]].forEach(([fk, col, wd, dsh]) => { let seg = []; rows.forEach((r) => { if (nz(r[fk])) seg.push([cx(r), ye(Number(r[fk]))]); else { line(seg, col, wd, dsh); seg = []; } }); line(seg, col, wd, dsh); });
    const step = Math.ceil(rows.length / 10); rows.forEach((r, i) => { if (i % step === 0) txt(cx(r), bot - 10, r.quarter.replace(' 20', ' '), 6.5, false, PC.mute, 'c'); });
    y = bot - 22; legend([['Revenue reported ($B)', PC.grey], ['Revenue estimate ($B)', PC.yellow], ['EPS reported (adj.)', PC.red, true], ['EPS estimate', PC.blue, true], ['GAAP EPS', PC.green, true]]); y -= 4;
  };
  const barChart = (rows) => {
    const H = 140; need(H + 30); const top = y - 4, bot = y - H, x0 = M + 54, x1 = M + CW;
    const vals = rows.flatMap((r) => [r.ocf_nominal, r.ocf_real_cpi]).filter(nz).map(Number); const ys = d3.scaleLinear([Math.min(0, d3.min(vals)), Math.max(0, d3.max(vals))], [bot, top]).nice();
    ys.ticks(5).forEach((v) => { line([[x0, ys(v)], [x1, ys(v)]], v === 0 ? PC.grey : PC.light, 0.5); txt(x0 - 4, ys(v) - 2.5, usd(v), 7, false, PC.mute, 'r'); });
    const band = d3.scaleBand(rows.map((r) => r.period_end), [x0, x1]).paddingInner(0.2).paddingOuter(0.1); const bw = band.bandwidth() / 2;
    rows.forEach((r) => [['ocf_nominal', PC.grey, 0], ['ocf_real_cpi', PC.blue, 1]].forEach(([fk, col, i]) => { if (!nz(r[fk])) return; const v = Number(r[fk]); rect(band(r.period_end) + i * bw, Math.min(ys(v), ys(0)), Math.max(0.5, bw - 0.4), Math.max(0.4, Math.abs(ys(v) - ys(0))), col); }));
    const step = Math.ceil(rows.length / 10); rows.forEach((r, i) => { if (i % step === 0) txt(band(r.period_end) + band.bandwidth() / 2, bot - 10, r.quarter.replace(' 20', ' '), 6.5, false, PC.mute, 'c'); });
    y = bot - 22; legend([['Operating cash flow, reported', PC.grey], ['CPI-adjusted (' + (rows[0] ? rows[0].base_quarter : '') + ' dollars)', PC.blue]]); y -= 4;
  };
  const lines = (b) => {
    const H = b.h || 150; caption(b.title, H + 30); need(H + 30); const top = y - 4, bot = y - H, x0 = M + 48, x1 = M + CW - 6;
    const all = b.series.flatMap((s) => s.vals).concat((b.refs || []).map((r) => r.v)).filter((v) => isFinite(v));
    const lo = d3.min(all), hi = d3.max(all); const ys = d3.scaleLinear([lo >= 0 && lo < hi * 0.25 ? 0 : lo * 0.97, hi * 1.03], [bot, top]).nice();
    const nPts = d3.max(b.series, (s) => s.vals.length); const xs = d3.scaleLinear([0, Math.max(1, nPts - 1)], [x0, x1]);
    ys.ticks(5).forEach((v) => { line([[x0, ys(v)], [x1, ys(v)]], PC.light, 0.5); txt(x0 - 4, ys(v) - 2.5, b.fmt ? b.fmt(v) : String(v), 7, false, PC.mute, 'r'); });
    (b.refs || []).forEach((r) => { if (r.v < ys.domain()[0] || r.v > ys.domain()[1]) return; line([[x0, ys(r.v)], [x1, ys(r.v)]], r.color, 0.9, r.dash); txt(x1 - 2, ys(r.v) + 3, r.label, 6.8, false, r.color, 'r'); });
    if (b.mark && b.mark.i >= 0 && b.mark.i < nPts) { const mx = xs(b.mark.i); line([[mx, bot], [mx, top]], PC.mute, 0.6, true); txt(mx + 3, top - 8, b.mark.label, 6.8, false, PC.mute); }
    b.series.forEach((s) => line(s.vals.map((v, i) => [xs(i), ys(v)]), s.color, 1.5));
    if (b.labels && b.labels.some(Boolean)) { const step = Math.ceil(b.labels.length / 9); b.labels.forEach((l, i) => { if (l && i % step === 0) txt(xs(i), bot - 10, l, 6.5, false, PC.mute, 'c'); }); y = bot - 22; } else y = bot - 10;
    if (b.legend) legend(b.series.map((s) => [s.name, s.color, true]));
    y -= 6;
  };
  const stack = (b) => {
    const cols = [PC.blue, PC.orange, PC.green, PC.purple, PC.teal]; const rh = 16; need(b.rows.length * (rh + 26) + 10);
    b.rows.forEach((r) => {
      txt(M, y - 9, r.label + ' of 100', 8.5, true); y -= 14;
      let x = M; const sc = CW / 100; rect(M, y - rh, CW, rh, PC.wash);
      r.parts.forEach(([l, v], i) => { if (v <= 0) return; rect(x, y - rh, v * sc, rh, cols[i % cols.length]); if (v * sc > 18) txt(x + v * sc / 2, y - rh + 5, String(v), 7, true, [1, 1, 1], 'c'); x += v * sc; });
      y -= rh + 4; let lx = M; r.parts.forEach(([l, v], i) => { rect(lx, y - 7, 8, 7, cols[i % cols.length]); txt(lx + 11, y - 7, l + ' ' + v, 6.8, false, PC.mute); lx += 22 + tw(l + ' ' + v, 6.8); }); y -= 16;
    });
    y -= 4;
  };
  const sankey = (s) => {
    const outs = [['Costs and expenses', Number(s.costs), PC.light, PC.grey], ['Income tax', Number(s.tax) || 0, [0.99, 0.88, 0.6], PC.yellow], ['Non-controlling and other', Math.max(0, Number(s.other) || 0), [0.82, 0.76, 0.9], PC.purple], ['Net income', Math.max(0, Number(s.net_income)), [0.72, 0.88, 0.76], PC.green]].filter((o) => o[1] > 0);
    const H = 150, gap = 7; need(H + 16); const tot = d3.sum(outs, (o) => o[1]); const sc = (H - gap * (outs.length - 1)) / tot; const xa = M + 120, xb = M + CW - 190, nw = 9, mx = (xa + xb) / 2; const top = y - 4;
    rect(xa - nw, top - tot * sc, nw, tot * sc, PC.blue); txt(xa - nw - 5, top - tot * sc / 2 - 3, 'Revenue ' + usd(Number(s.revenue)), 8, true, PC.ink, 'r');
    let ly = top, ry = top;
    outs.forEach(([l, v, fill, edge]) => { const h = v * sc; out(fill.join(' ') + ' rg ' + [xa, ly].map(f2).join(' ') + ' m ' + [mx, ly, mx, ry, xb, ry].map(f2).join(' ') + ' c ' + [xb, ry - h].map(f2).join(' ') + ' l ' + [mx, ry - h, mx, ly - h, xa, ly - h].map(f2).join(' ') + ' c h f'); rect(xb, ry - h, nw, Math.max(0.6, h), edge); txt(xb + nw + 5, ry - h / 2 - 3, l + ' ' + usd(v) + ' (' + d3.format('.0%')(v / Number(s.revenue)) + ')', 7.5, false, PC.ink); ly -= h; ry -= h + gap; });
    y = Math.min(ly, ry) - 12;
  };
  const table = (b) => {
    const z = 7.2, rh = 11.5; if (b.title) caption(b.title);
    const head = () => { need(rh * 2); let x = M; rect(M, y - rh + 2, d3.sum(b.cols, (c) => c.w), rh, [0.92, 0.92, 0.92]); b.cols.forEach((c) => { txt(c.a === 'r' ? x + c.w - 3 : x + 3, y - rh + 5, fit(c.t, c.w, z), z, true, PC.ink, c.a === 'r' ? 'r' : null); x += c.w; }); y -= rh; };
    head();
    b.rows.forEach((r) => {
      const cells = r.map((v, i) => (b.wrap && b.cols[i].a !== 'r' ? wrap(String(v), Math.max(8, Math.floor((b.cols[i].w - 6) / (z * 0.5)))) : [fit(String(v), b.cols[i].w, z)]));
      const nl = d3.max(cells, (cc) => cc.length); const h = rh + (nl - 1) * 9;
      if (y - h < M + 8) { newPage(); head(); }
      let x = M; cells.forEach((cc, i) => { const c = b.cols[i]; cc.forEach((ln, j) => txt(c.a === 'r' ? x + c.w - 3 : x + 3, y - rh + 4 - j * 9, ln, z, false, PC.ink, c.a === 'r' ? 'r' : null)); x += c.w; });
      line([[M, y - h + 1.5], [M + d3.sum(b.cols, (c) => c.w), y - h + 1.5]], PC.light, 0.4); y -= h;
    });
    y -= 8;
  };
  const callout = (b) => {
    const z = 9.2, lead = z * 1.4, max = Math.floor((CW - 22) / (z * 0.5));
    b.lines.forEach((t, k) => { const parts = wrap(t, max); const h = parts.length * lead + 6; need(h + 2); rect(M, y - h, 3, h, PC.blue); rect(M + 3, y - h, CW - 3, h, PC.wash); parts.forEach((pt, j) => txt(M + 12, y - 3 - lead * (j + 1) + 3, pt, z, k === 0, PC.ink)); y -= h + 3; });
    y -= 6;
  };
  const numbered = (b) => { const z = 9.2, lead = z * 1.38, max = Math.floor((CW - 18) / (z * 0.5)); b.items.forEach((t, k) => { wrap(t, max).forEach((pt, j) => { need(lead); y -= lead; if (j === 0) txt(M, y, (k + 1) + '.', z, true, PC.blue); txt(M + 16, y, pt, z, false); }); y -= 3; }); y -= 4; };
  const title = (b) => { y -= 20; const parts = wrap(b.t, Math.floor(CW / (19 * 0.54))); parts.forEach((pt) => { txt(M, y, pt, 19, true, PC.ink); y -= 24; }); txt(M, y + 6, b.sub, 8.5, false, PC.mute); line([[M, y - 2], [M + CW, y - 2]], PC.blue, 1.4); y -= 14; };
  const hbars = (b) => {
    const ns = b.series.length; const rh = ns > 1 ? 17 : 12; const H = b.rows.length * rh; caption(b.title, Math.min(H + 28, 300)); need(H + 28);
    const lw = 170, x0 = M + lw, x1 = M + CW - 58; const vals = b.rows.flatMap((r) => r[1]).filter((v) => v != null && isFinite(v));
    const xs = d3.scaleLinear([Math.min(0, d3.min(vals)), Math.max(0, d3.max(vals))], [x0, x1]).nice(); const top = y - 4;
    line([[xs(0), top], [xs(0), top - H]], PC.grey, 0.6);
    b.rows.forEach((r, i) => { const yy = top - i * rh; txt(x0 - 6, yy - rh / 2 - 2.5, fit(r[0], lw - 8, 7.2), 7.2, false, PC.ink, 'r');
      r[1].forEach((v, k) => { if (v == null || !isFinite(v)) return; const bh = (rh - 4) / ns; const yb = yy - 2 - (k + 1) * bh; rect(Math.min(xs(0), xs(v)), yb, Math.max(0.6, Math.abs(xs(v) - xs(0))), bh - 0.8, b.series[k].color); txt(v >= 0 ? xs(v) + 3 : xs(v) - 3, yb + bh / 2 - 2.5, b.fmt(v), 6.6, false, PC.mute, v >= 0 ? null : 'r'); }); });
    y = top - H - 8; if (ns > 1) legend(b.series.map((s) => [s.name, s.color])); y -= 4;
  };
  const qbars = (b) => {
    const H = 130; caption(b.title, H + 30); need(H + 30); const top = y - 4, bot = y - H, x0 = M + 50, x1 = M + CW - 4;
    const v = b.rows.map(b.val), ln = b.line ? b.rows.map(b.line) : []; const all = v.concat(ln).filter((x) => x != null && isFinite(x));
    const ys = d3.scaleLinear([Math.min(0, d3.min(all)), Math.max(0, d3.max(all))], [bot, top]).nice(); const band = d3.scaleBand(b.rows.map((r, i) => i), [x0, x1]).paddingInner(0.2);
    ys.ticks(5).forEach((t) => { line([[x0, ys(t)], [x1, ys(t)]], t === 0 ? PC.grey : PC.light, 0.5); txt(x0 - 4, ys(t) - 2.5, b.fmt(t), 7, false, PC.mute, 'r'); });
    v.forEach((x, i) => { if (x == null || !isFinite(x)) return; const lastI = i === v.length - 1; const col = b.signColor ? (x >= 0 ? PC.green : PC.red) : lastI ? PC.orange : PC.grey; rect(band(i), Math.min(ys(x), ys(0)), band.bandwidth(), Math.max(0.5, Math.abs(ys(x) - ys(0))), col); });
    if (ln.length) { let seg = []; ln.forEach((x, i) => { if (x != null && isFinite(x)) seg.push([band(i) + band.bandwidth() / 2, ys(x)]); else { line(seg, PC.blue, 1.4); seg = []; } }); line(seg, PC.blue, 1.4); }
    const lastV = v[v.length - 1]; if (lastV != null && !b.signColor) txt(band(v.length - 1) + band.bandwidth() / 2, Math.max(ys(lastV), ys(0)) + 4, b.fmt(lastV), 6.8, true, PC.orange, 'r');
    const step = Math.ceil(b.rows.length / 10); b.rows.forEach((r, i) => { if (i % step === 0) txt(band(i) + band.bandwidth() / 2, bot - 10, r.quarter.replace(' 20', ' '), 6.5, false, PC.mute, 'c'); });
    y = bot - 22; if (ln.length) legend([['Reported', PC.grey], ['Latest quarter', PC.orange], ['CPI-adjusted', PC.blue, true]]); y -= 4;
  };
  const sankey2 = (b) => {
    const outs = b.outs; const H = Math.max(170, outs.length * 22); caption(b.title, H + 20); const _u = 0, gap = 5; need(H + 20); const top = y - 4;
    const tot = d3.sum(outs, (o) => o[1]); const sc = (H - gap * (outs.length - 1)) / Math.max(tot, b.rev); const nw = 8;
    const hasL = b.lefts && b.lefts.length >= 2; const xl = M + 118, xa = hasL ? M + 236 : M + 120, xb = M + CW - 176; const mx = (xa + xb) / 2;
    const revH = b.rev * sc; const rt = top - Math.max(0, (H - gap * (outs.length - 1) - revH) / 2);
    const colOf = {cost: [PC.light, PC.grey], other: [[0.9, 0.86, 0.8], PC.orange], tax: [[0.99, 0.88, 0.6], PC.yellow], nci: [[0.82, 0.76, 0.9], PC.purple], ni: [[0.72, 0.88, 0.76], PC.green]};
    rect(xa - nw, rt - revH, nw, revH, PC.blue); txt(hasL ? xa - nw - 4 : xa - nw - 5, rt - revH - 10, 'Revenue ' + usd(b.rev), 8, true, PC.ink, hasL ? 'r' : 'r');
    if (hasL) { const lt = d3.sum(b.lefts, (l) => l[1]); const lsc = revH / lt; let ly = rt, ny = top; b.lefts.forEach(([l, v]) => { const h = v * lsc, hn = v * sc; out([0.8, 0.87, 0.95].join(' ') + ' rg ' + [xl, ny].map(f2).join(' ') + ' m ' + [(xl + xa) / 2, ny, (xl + xa) / 2, ly, xa - nw, ly].map(f2).join(' ') + ' c ' + [xa - nw, ly - h].map(f2).join(' ') + ' l ' + [(xl + xa) / 2, ly - h, (xl + xa) / 2, ny - hn, xl, ny - hn].map(f2).join(' ') + ' c h f'); rect(xl - nw, ny - hn, nw, Math.max(0.6, hn), PC.blue); txt(xl - nw - 4, ny - hn / 2 - 3, fit(l, 108, 7) + ' ' + usd(v), 7, false, PC.ink, 'r'); ly -= h; ny -= hn + 3; }); }
    let ly = rt, ry = top;
    outs.forEach(([l, v, k]) => { const h = v * sc; const [fill, edge] = colOf[k] || colOf.cost; out(fill.join(' ') + ' rg ' + [xa, ly].map(f2).join(' ') + ' m ' + [mx, ly, mx, ry, xb, ry].map(f2).join(' ') + ' c ' + [xb, ry - h].map(f2).join(' ') + ' l ' + [mx, ry - h, mx, ly - h, xa, ly - h].map(f2).join(' ') + ' c h f'); rect(xb, ry - h, nw, Math.max(0.6, h), edge); let yl = ry - h / 2 - 3; if (yl > lastL_ - 9) yl = lastL_ - 9; lastL_ = yl; txt(xb + nw + 5, yl, fit(l, 112, 7.2) + ' ' + usd(v) + ' (' + d3.format('.1%')(v / b.rev) + ')', 7.2, k === 'ni', PC.ink); ly -= h; ry -= h + gap; });
    y = Math.min(ly, ry, lastL_) - 14; lastL_ = 1e9;
  };
  let lastL_ = 1e9;
  const candles = (b) => {
    caption(b.title, 290); const n = 130; const bs = b.bars.slice(-n); const off = b.bars.length - bs.length; const pt = b.pat; const H = 200, RH = 46; need(H + RH + 44);
    const top = y - 4, bot = y - H, x0 = M + 40, x1 = M + CW - 52; const s50 = (pt.series ? pt.series.s50 : []).slice(-n), s200 = (pt.series ? pt.series.s200 : []).slice(-n);
    const lvls = (pt.levels || []).map((l) => l.price); const ch = pt.channel; const chL = (i) => ch.a + ch.b * (i - ch.start);
    const lo = d3.min(bs, (x) => x[3]), hi = d3.max(bs, (x) => x[2]); const ys = d3.scaleLinear([lo * 0.97, hi * 1.03], [bot, top]).nice(); const xs = d3.scaleLinear([0, bs.length - 1], [x0 + 3, x1 - 3]); const w = Math.max(1, (x1 - x0) / bs.length * 0.6);
    ys.ticks(6).forEach((t) => { line([[x0, ys(t)], [x1, ys(t)]], PC.light, 0.5); txt(x0 - 4, ys(t) - 2.5, '$' + d3.format(t >= 100 ? ',.0f' : ',.2f')(t), 7, false, PC.mute, 'r'); });
    lvls.forEach((v, k) => { if (v < ys.domain()[0] || v > ys.domain()[1]) return; const col = v > pt.px ? PC.red : PC.green; line([[x0, ys(v)], [x1, ys(v)]], col, 0.7, true); txt(x1 + 3, ys(v) - 2.5, '$' + d3.format(v >= 100 ? ',.0f' : ',.2f')(v), 6.5, false, col); });
    (b.extra || []).forEach((v) => { if (v < ys.domain()[0] || v > ys.domain()[1]) return; line([[x0, ys(v)], [x1, ys(v)]], PC.teal, 0.9, true); txt(x0 + 3, ys(v) + 2, '$' + d3.format(v >= 100 ? ',.0f' : ',.2f')(v), 6.3, true, PC.teal); });
    if (ch && ch.kind !== 'range') [0, 2, -2].forEach((m) => { const pts = []; bs.forEach((x, i) => { const gi = off + i; if (gi >= ch.start) { const v = chL(gi) + m * ch.sd; if (v > ys.domain()[0] && v < ys.domain()[1]) pts.push([xs(i), ys(v)]); } }); line(pts, PC.purple, m ? 0.7 : 0.5, m === 0); });
    bs.forEach((x, i) => { const up = x[4] >= x[1]; const col = up ? PC.green : PC.red; line([[xs(i), ys(x[3])], [xs(i), ys(x[2])]], col, 0.5); rect(xs(i) - w / 2, ys(Math.max(x[1], x[4])), w, Math.max(0.5, Math.abs(ys(x[1]) - ys(x[4]))), col); });
    [[s50, PC.blue], [s200, PC.orange]].forEach(([s, col]) => { const pts = s.map((v, i) => (v != null ? [xs(i), ys(v)] : null)).filter(Boolean); line(pts, col, 1.1); });
    (pt.pivots || []).filter((q) => q.i >= off).forEach((q) => { const xx = xs(q.i - off), yy = ys(q.p); txt(xx, q.t === 'H' ? yy + 4 : yy - 9, q.t === 'H' ? 'H' : 'L', 6, true, PC.mute, 'c'); });
    const step = Math.ceil(bs.length / 8); bs.forEach((x, i) => { if (i % step === 0) txt(xs(i), bot - 9, d3.utcFormat("%b %-d '%y")(new Date(x[0] + 'T00:00:00Z')), 6.3, false, PC.mute, 'c'); });
    const rt = bot - 18, rb = rt - RH; const rs = (pt.series ? pt.series.rsi : []).slice(-n); const yr = d3.scaleLinear([0, 100], [rb, rt]);
    rect(x0, yr(70), x1 - x0, yr(30) - yr(70), PC.wash); [30, 50, 70].forEach((t) => { line([[x0, yr(t)], [x1, yr(t)]], PC.light, 0.5); txt(x0 - 4, yr(t) - 2.5, String(t), 6.5, false, PC.mute, 'r'); });
    line(rs.map((v, i) => (v != null ? [xs(i), yr(v)] : null)).filter(Boolean), PC.purple, 1); txt(x0 + 2, rt - 7, 'RSI(14)', 6.5, true, PC.purple);
    y = rb - 10; legend([['50-day', PC.blue, true], ['200-day', PC.orange, true], ['Resistance', PC.red, true], ['Support', PC.green, true], ['Channel (2 s.d.)', PC.purple, true]].concat((b.extra || []).length ? [['From your chart', PC.teal, true]] : [])); y -= 4;
  };
  const tscatter = (b) => {
    const H = 150; caption(b.title, H + 30); need(H + 30); const top = y - 4, bot = y - H, x0 = M + 44, x1 = M + CW - 6;
    const t0 = d3.min(b.pts, (p) => p.d) < b.bars[0][0] ? d3.min(b.pts, (p) => p.d) : b.bars[0][0]; const bs = b.bars.filter((x) => x[0] >= t0);
    const xs = d3.scaleUtc([new Date(t0 + 'T00:00:00Z'), new Date(b.bars[b.bars.length - 1][0] + 'T00:00:00Z')], [x0, x1]);
    const all = bs.map((x) => x[4]).concat(b.pts.map((p) => p.v)); const ys = d3.scaleLinear([d3.min(all) * 0.95, d3.max(all) * 1.05], [bot, top]).nice();
    ys.ticks(5).forEach((t) => { line([[x0, ys(t)], [x1, ys(t)]], PC.light, 0.5); txt(x0 - 4, ys(t) - 2.5, '$' + d3.format(',.0f')(t), 7, false, PC.mute, 'r'); });
    line(bs.map((x) => [xs(new Date(x[0] + 'T00:00:00Z')), ys(x[4])]), PC.grey, 1);
    b.pts.forEach((p) => { const xx = xs(new Date(p.d + 'T00:00:00Z')), yy = ys(p.v); const col = p.up ? PC.green : p.dn ? PC.red : PC.blue; rect(xx - 2, yy - 2, 4, 4, col); });
    xs.ticks(6).forEach((t) => txt(xs(t), bot - 10, d3.utcFormat("%b '%y")(t), 6.5, false, PC.mute, 'c'));
    y = bot - 22; legend([['Share price', PC.grey, true], ['Target raised / upgrade', PC.green], ['Target cut / downgrade', PC.red], ['Other action', PC.blue]]); y -= 4;
  };
  const images = [];
  const image = (b) => { const wmax = CW, hmax = 330; const s = Math.min(wmax / b.w, hmax / b.h); const w = b.w * s, h = b.h * s; caption(b.title, h + 10); need(h + 10); images.push(b); out('q ' + f2(w) + ' 0 0 ' + f2(h) + ' ' + f2(M) + ' ' + f2(y - h) + ' cm /Im' + images.length + ' Do Q'); y -= h + 10; };
  blocks.forEach((l) => {
    if (l.type === 'eps') return epsChart(l.rows, l.real); if (l.type === 'bars') return barChart(l.rows); if (l.type === 'sankey') return sankey(l.s); if (l.type === 'table') return table(l);
    if (l.type === 'lines') return lines(l); if (l.type === 'stack') return stack(l); if (l.type === 'callout') return callout(l); if (l.type === 'numbered') return numbered(l); if (l.type === 'title') return title(l);
    if (l.type === 'hbars') return hbars(l); if (l.type === 'qbars') return qbars(l); if (l.type === 'sankey2') return sankey2(l); if (l.type === 'candles') return candles(l); if (l.type === 'tscatter') return tscatter(l); if (l.type === 'image') return image(l);
    const size = l.h === 1 ? 15 : l.h === 2 ? 12.5 : 9.2; const bold = !!l.h || !!l.b; const lead = size * 1.4; const max = Math.floor(CW / (size * (bold ? 0.56 : 0.5)));
    const bullet = !l.h && /^- /.test(l.t); const parts = wrap(l.t, max - (bullet ? 2 : 0));
    if (l.h === 2) { y -= 12; need(lead * 4); }
    parts.forEach((part, k) => { need(lead); y -= lead; txt(M + (bullet && k > 0 ? 9 : 0), y, part, size, bold, l.h === 2 ? PC.blue : PC.ink); });
    if (l.h === 2) { line([[M, y - 4], [M + 40, y - 4]], PC.blue, 1.2); y -= 6; }
    y -= l.h ? 4 : 3;
  });
  makePdf.lastPages = pages.length;
  const objs = []; const add = (s) => { objs.push(s); return objs.length; };
  add('<< /Type /Catalog /Pages 2 0 R >>'); add('');
  const F1 = add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'); const F2 = add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>');
  const imIds = images.map((im) => { let bin = ''; const u = im.jpeg; for (let i = 0; i < u.length; i += 8192) bin += String.fromCharCode.apply(null, u.subarray(i, i + 8192)); return add('<< /Type /XObject /Subtype /Image /Width ' + im.w + ' /Height ' + im.h + ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + u.length + ' >>\nstream\n' + bin + '\nendstream'); });
  const xo = imIds.length ? ' /XObject << ' + imIds.map((id, i) => '/Im' + (i + 1) + ' ' + id + ' 0 R').join(' ') + ' >>' : '';
  const kids = []; const foot = pdfText(footer || 'Energy coverage tracker - update brief').replace(/([\\()])/g, '\\$1');
  pages.forEach((pg, i) => { const stream = pg.concat(['0.42 0.42 0.42 rg BT /F1 7.5 Tf ' + M + ' 30 Td (' + foot + ') Tj ET', '0.42 0.42 0.42 rg BT /F1 7.5 Tf ' + (PW - M - 60) + ' 30 Td (Page ' + (i + 1) + ' of ' + pages.length + ') Tj ET']).join('\n'); const cid = add('<< /Length ' + stream.length + ' >>\nstream\n' + stream + '\nendstream'); kids.push(add('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + PW + ' ' + PH + '] /Resources << /Font << /F1 ' + F1 + ' 0 R /F2 ' + F2 + ' 0 R >>' + xo + ' >> /Contents ' + cid + ' 0 R >>')); });
  objs[1] = '<< /Type /Pages /Kids [' + kids.map((k) => k + ' 0 R').join(' ') + '] /Count ' + kids.length + ' >>';
  let o = '%PDF-1.4\n'; const offs = []; objs.forEach((ob, i) => { offs.push(o.length); o += (i + 1) + ' 0 obj\n' + ob + '\nendobj\n'; });
  const xref = o.length; o += 'xref\n0 ' + (objs.length + 1) + '\n0000000000 65535 f \n' + offs.map((x) => String(x).padStart(10, '0') + ' 00000 n \n').join('') + 'trailer\n<< /Size ' + (objs.length + 1) + ' /Root 1 0 R >>\nstartxref\n' + xref + '\n%%EOF\n';
  const bytes = new Uint8Array(o.length); for (let i = 0; i < o.length; i++) bytes[i] = o.charCodeAt(i) & 255; return bytes;
};
const jpegSize = (u) => { let i = 2; while (i < u.length) { if (u[i] !== 0xFF) { i++; continue; } const m = u[i + 1]; const len = (u[i + 2] << 8) + u[i + 3]; if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) return {h: (u[i + 5] << 8) + u[i + 6], w: (u[i + 7] << 8) + u[i + 8], comps: u[i + 9]}; i += 2 + len; } return null; };

const detectPatterns = (bars) => {
  // bars: [[date, open, high, low, close, volume], ...] oldest first
  const D = bars.map((b) => b[0]), O = bars.map((b) => +b[1]), H = bars.map((b) => +b[2]), L = bars.map((b) => +b[3]), C = bars.map((b) => +b[4]);
  const N = C.length, last = N - 1, px = C[last];
  const sma = (a, n) => a.map((_, i) => (i < n - 1 ? null : a.slice(i - n + 1, i + 1).reduce((s, v) => s + v, 0) / n));
  const ema = (a, n) => { const k = 2 / (n + 1); const o = []; a.forEach((v, i) => o.push(i ? v * k + o[i - 1] * (1 - k) : v)); return o; };
  const hh = (a, i, n) => Math.max(...a.slice(Math.max(0, i - n + 1), i + 1)), ll = (a, i, n) => Math.min(...a.slice(Math.max(0, i - n + 1), i + 1));
  // indicators
  const rsi = (() => { const o = Array(N).fill(null); let g = 0, l = 0; for (let i = 1; i < N; i++) { const d = C[i] - C[i - 1]; const up = Math.max(d, 0), dn = Math.max(-d, 0); if (i <= 14) { g += up / 14; l += dn / 14; if (i === 14) o[i] = 100 - 100 / (1 + g / (l || 1e-9)); } else { g = (g * 13 + up) / 14; l = (l * 13 + dn) / 14; o[i] = 100 - 100 / (1 + g / (l || 1e-9)); } } return o; })();
  const tr = C.map((c, i) => (i ? Math.max(H[i] - L[i], Math.abs(H[i] - C[i - 1]), Math.abs(L[i] - C[i - 1])) : H[i] - L[i]));
  const atr = sma(tr, 14); const atrPct = atr[last] / px;
  const s20 = sma(C, 20), s50 = sma(C, 50), s200 = sma(C, 200);
  const e12 = ema(C, 12), e26 = ema(C, 26); const macd = e12.map((v, i) => v - e26[i]); const sig = ema(macd, 9);
  const bw = C.map((_, i) => { if (i < 19) return null; const w = C.slice(i - 19, i + 1); const m = s20[i]; const sd = Math.sqrt(w.reduce((s, v) => s + (v - m) ** 2, 0) / 20); return (4 * sd) / m; });
  const tenkan = C.map((_, i) => (hh(H, i, 9) + ll(L, i, 9)) / 2), kijun = C.map((_, i) => (hh(H, i, 26) + ll(L, i, 26)) / 2);
  const spanA = C.map((_, i) => (i >= 26 ? (tenkan[i - 26] + kijun[i - 26]) / 2 : null)), spanB = C.map((_, i) => (i >= 26 ? (hh(H, i - 26, 52) + ll(L, i - 26, 52)) / 2 : null));
  const cloudTop = Math.max(spanA[last], spanB[last]), cloudBot = Math.min(spanA[last], spanB[last]);
  const ichi = {tenkan: tenkan[last], kijun: kijun[last], spanA: spanA[last], spanB: spanB[last], position: px > cloudTop ? 'above the cloud' : px < cloudBot ? 'below the cloud' : 'inside the cloud', cloud: spanA[last] >= spanB[last] ? 'bullish (Span A over Span B)' : 'bearish (Span B over Span A)', chikou: N > 26 ? (px > C[last - 26] ? 'above' : 'below') + ' the price 26 sessions ago' : null};
  let tk = null; for (let i = last; i > last - 40 && i > 26; i--) { if ((tenkan[i] - kijun[i]) * (tenkan[i - 1] - kijun[i - 1]) < 0) { tk = {date: D[i], type: tenkan[i] > kijun[i] ? 'bullish' : 'bearish'}; break; } } ichi.tk_cross = tk;
  // zigzag swings on highs/lows
  const thr = Math.max(0.05, 2.5 * atrPct);
  const piv = []; let dir = 0, ext = 0, exI = 0;
  for (let i = 1; i < N; i++) {
    if (dir >= 0) { if (H[i] >= (dir === 0 ? H[exI] : ext)) { ext = H[i]; exI = i; dir = dir || 1; } if (L[i] <= ext * (1 - thr) && dir === 1) { piv.push({i: exI, p: ext, t: 'H'}); dir = -1; ext = L[i]; exI = i; continue; } }
    if (dir <= 0) { if (L[i] <= (dir === 0 ? L[exI] : ext)) { ext = L[i]; exI = i; } if (H[i] >= ext * (1 + thr) && dir === -1) { piv.push({i: exI, p: ext, t: 'L'}); dir = 1; ext = H[i]; exI = i; } }
    if (dir === 0 && i > 5) { dir = C[i] > C[0] ? 1 : -1; ext = dir === 1 ? H[i] : L[i]; exI = i; }
  }
  const lastPiv = {i: exI, p: ext, t: dir === 1 ? 'H' : 'L', open: true};
  // support / resistance clusters
  const tol = Math.max(0.015, atrPct); const cl = [];
  piv.forEach((q) => { const c = cl.find((k) => Math.abs(k.p / q.p - 1) < tol); if (c) { c.n++; c.p = (c.p * (c.n - 1) + q.p) / c.n; c.last = Math.max(c.last, q.i); } else cl.push({p: q.p, n: 1, last: q.i}); });
  const levels = cl.filter((k) => k.n >= 2).map((k) => ({price: +k.p.toFixed(2), touches: k.n, last: D[k.last], kind: k.p > px ? 'resistance' : 'support'})).sort((a, b) => Math.abs(a.price - px) - Math.abs(b.price - px));
  // regression channel on last 120 closes
  const W = Math.min(120, N); const xs = [...Array(W).keys()], ys = C.slice(N - W);
  const mx = (W - 1) / 2, my = ys.reduce((s, v) => s + v, 0) / W; let sxy = 0, sxx = 0; xs.forEach((x, i) => { sxy += (x - mx) * (ys[i] - my); sxx += (x - mx) ** 2; });
  const slope = sxy / sxx, icp = my - slope * mx; const res = ys.map((v, i) => v - (icp + slope * i)); const sd = Math.sqrt(res.reduce((s, v) => s + v * v, 0) / W);
  const sst = ys.reduce((s, v) => s + (v - my) ** 2, 0); const r2 = 1 - res.reduce((s, v) => s + v * v, 0) / sst;
  const channel = {from: D[N - W], to: D[last], slope_pct_yr: slope / my * 252 * 100, r2, mid: icp + slope * (W - 1), upper: icp + slope * (W - 1) + 2 * sd, lower: icp + slope * (W - 1) - 2 * sd, start: N - W, a: icp, b: slope, sd};
  channel.kind = r2 < 0.45 ? 'range' : slope > 0 ? 'ascending channel' : 'descending channel';
  channel.position = (px - channel.lower) / (channel.upper - channel.lower);
  const F = []; const add = (name, status, detail, extra) => F.push({name, status, detail, ...(extra || {})});
  const fm = (v) => '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  // trend structure
  const PA = piv.concat([lastPiv]); const hs_ = PA.filter((q) => q.t === 'H').slice(-3), ls_ = PA.filter((q) => q.t === 'L').slice(-3);
  if (hs_.length >= 2 && ls_.length >= 2) { const hh_ = hs_[hs_.length - 1].p > hs_[hs_.length - 2].p, hl_ = ls_[ls_.length - 1].p > ls_[ls_.length - 2].p; add('Swing structure', 'found', hh_ && hl_ ? 'Higher highs and higher lows: an uptrend by swing structure.' : !hh_ && !hl_ ? 'Lower highs and lower lows: a downtrend by swing structure.' : hh_ ? 'Higher high but lower low: a broadening, undecided structure.' : 'Lower high but higher low: a contracting structure (coil).'); }
  // channel
  add('Regression channel (120 sessions)', channel.kind === 'range' ? 'not present' : 'found', channel.kind === 'range' ? 'No reliable trend channel: the 120-session fit explains only ' + Math.round(r2 * 100) + '% of price movement, so the stock is ranging.' : 'An ' + channel.kind + ' with a slope of ' + channel.slope_pct_yr.toFixed(0) + '% a year (fit ' + Math.round(r2 * 100) + '%). ' + (channel.position > 1 ? 'Price is above the upper band (' + fm(channel.upper) + '): stretched.' : channel.position < 0 ? 'Price is below the lower band (' + fm(channel.lower) + '): the channel is breaking.' : 'Price sits ' + Math.round(channel.position * 100) + '% of the way from the lower band (' + fm(channel.lower) + ') to the upper band (' + fm(channel.upper) + ').'));
  // double top / bottom
  const dbl = (t) => { const P = piv.concat([lastPiv]); for (let k = P.length - 1; k >= 2; k--) { const b = P[k], m = P[k - 1], a = P[k - 2]; if (a.t !== t || b.t !== t || m.t === t || b.i - a.i < 10 || last - b.i > 60) continue; if (k < P.length - 2) continue; if (Math.abs(b.p / a.p - 1) > 0.03) continue; const depth = t === 'H' ? 1 - m.p / Math.max(a.p, b.p) : m.p / Math.min(a.p, b.p) - 1; if (depth < 0.05) continue; const ext = t === 'H' ? Math.max(a.p, b.p) : Math.min(a.p, b.p); if (t === 'H' ? px > ext * 1.03 : px < ext * 0.97) continue; const conf = t === 'H' ? px < m.p : px > m.p; const tgt = t === 'H' ? m.p - (ext - m.p) : m.p + (m.p - ext); const met = conf && (t === 'H' ? px <= tgt : px >= tgt); return {a, m, b, conf, tgt, met}; } return null; };
  const dt_ = dbl('H'); add('Double top', dt_ ? (dt_.met ? 'completed' : dt_.conf ? 'confirmed' : 'forming') : 'not present', dt_ ? 'Peaks at ' + fm(dt_.a.p) + ' (' + D[dt_.a.i] + ') and ' + fm(dt_.b.p) + ' (' + D[dt_.b.i] + '); neckline ' + fm(dt_.m.p) + '. ' + (dt_.conf ? 'Price has closed below the neckline; measured objective ' + fm(dt_.tgt) + (dt_.met ? ', already reached.' : '.') : 'Not confirmed until a close below ' + fm(dt_.m.p) + '.') : 'No two comparable peaks with a 5%+ trough between them, ending in the last 60 sessions and still intact.', dt_ ? {lv: [dt_.m.p]} : null);
  const db_ = dbl('L'); add('Double bottom', db_ ? (db_.met ? 'completed' : db_.conf ? 'confirmed' : 'forming') : 'not present', db_ ? 'Lows at ' + fm(db_.a.p) + ' (' + D[db_.a.i] + ') and ' + fm(db_.b.p) + ' (' + D[db_.b.i] + '); neckline ' + fm(db_.m.p) + '. ' + (db_.conf ? 'Price has closed above the neckline; measured objective ' + fm(db_.tgt) + (db_.met ? ', already reached.' : '.') : 'Confirms on a close above ' + fm(db_.m.p) + '.') : 'No two comparable lows with a 5%+ rally between them, ending in the last 60 sessions and still intact.', db_ ? {lv: [db_.m.p]} : null);
  { const iT = F.findIndex((x) => x.name === 'Double top'), iB = F.findIndex((x) => x.name === 'Double bottom'); const T_ = F[iT], B_ = F[iB];
    if (T_.status !== 'not present' && B_.status !== 'not present') {
      if (T_.status === 'forming' && B_.status === 'forming') { const top = Math.max(dt_.a.p, dt_.b.p), bot = Math.min(db_.a.p, db_.b.p); F[iT] = {name: 'Rectangle (trading range)', status: 'forming', detail: 'Two highs near ' + fm(top) + ' and two lows near ' + fm(bot) + ' since ' + D[Math.min(dt_.a.i, db_.a.i)] + ': a range. A close above ' + fm(top) + ' or below ' + fm(bot) + ' decides it; the range height projects about ' + fm(top - bot) + ' from the break.', lv: [top, bot]}; F[iB] = {name: 'Double top / double bottom', status: 'not present', detail: 'Folded into the trading range.'}; }
      else if (T_.status === 'forming') F[iT] = {name: 'Double top', status: 'not present', detail: 'The recent highs are the neckline of the confirmed double bottom, not a separate top.'};
      else if (B_.status === 'forming') F[iB] = {name: 'Double bottom', status: 'not present', detail: 'The recent lows are the neckline of the confirmed double top, not a separate bottom.'};
    } }
  // head and shoulders
  const hns = (inv) => { const t = inv ? 'L' : 'H'; const P = piv.concat([lastPiv]); for (let k = P.length - 1; k >= 4; k--) { const [ls, n1, hd, n2, rs] = P.slice(k - 4, k + 1); if (ls.t !== t || hd.t !== t || rs.t !== t || last - rs.i > 60 || k < P.length - 2) continue; if (inv ? px < hd.p : px > hd.p) continue; const better = (x, y) => (inv ? x < y : x > y); if (!better(hd.p, ls.p * (inv ? 0.97 : 1.03)) || !better(hd.p, rs.p * (inv ? 0.97 : 1.03))) continue; if (Math.abs(rs.p / ls.p - 1) > 0.06) continue; const s = (n2.p - n1.p) / (n2.i - n1.i); if (Math.abs(s / n2.p) > 0.004) continue; const neck = n2.p + s * (last - n2.i); const conf = inv ? px > neck : px < neck; const h = Math.abs(hd.p - (n1.p + s * (hd.i - n1.i))); const tg = inv ? neck + h : neck - h; return {ls, hd, rs, neck, conf, tgt: tg, met: conf && (inv ? px >= tg : px <= tg)}; } return null; };
  const hs1 = hns(false); add('Head and shoulders', hs1 ? (hs1.met ? 'completed' : hs1.conf ? 'confirmed' : 'forming') : 'not present', hs1 ? 'Shoulders ' + fm(hs1.ls.p) + ' and ' + fm(hs1.rs.p) + ' around a ' + fm(hs1.hd.p) + ' head (' + D[hs1.hd.i] + '); neckline now ' + fm(hs1.neck) + '. ' + (hs1.conf ? 'Broken; measured objective ' + fm(hs1.tgt) + '.' : 'Bearish only on a close below the neckline.') : 'No intact three-peak sequence with a dominant middle peak ending in the last 60 sessions.', hs1 ? {lv: [hs1.neck]} : null);
  const hs2 = hns(true); add('Inverse head and shoulders', hs2 ? (hs2.met ? 'completed' : hs2.conf ? 'confirmed' : 'forming') : 'not present', hs2 ? 'Shoulders ' + fm(hs2.ls.p) + ' and ' + fm(hs2.rs.p) + ' around a ' + fm(hs2.hd.p) + ' head (' + D[hs2.hd.i] + '); neckline now ' + fm(hs2.neck) + '. ' + (hs2.conf ? 'Broken upward; measured objective ' + fm(hs2.tgt) + '.' : 'Bullish only on a close above the neckline.') : 'No intact three-trough sequence with a dominant middle low ending in the last 60 sessions.', hs2 ? {lv: [hs2.neck]} : null);
  // triangles / wedges from last pivots within 120 sessions
  const rec = piv.filter((q) => q.i >= N - 120); const ph = rec.filter((q) => q.t === 'H'), pl = rec.filter((q) => q.t === 'L');
  const fitL = (pts) => { if (pts.length < 2) return null; const n = pts.length, ax = pts.reduce((s, q) => s + q.i, 0) / n, ay = pts.reduce((s, q) => s + q.p, 0) / n; let a = 0, b = 0; pts.forEach((q) => { a += (q.i - ax) * (q.p - ay); b += (q.i - ax) ** 2; }); const m = a / b; return {m, at: (i) => ay + m * (i - ax), pct: m / ay * 100}; };
  const lh = fitL(ph), lo = fitL(pl);
  if (lh && lo) { const flat = 0.03; const up = lh.pct, dn = lo.pct; let kind = null;
    if (Math.abs(up) < flat && dn > flat) kind = 'Ascending triangle'; else if (Math.abs(dn) < flat && up < -flat) kind = 'Descending triangle'; else if (up < -flat && dn > flat) kind = 'Symmetrical triangle'; else if (up > flat && dn > flat && dn > up) kind = 'Rising wedge'; else if (up < -flat && dn < -flat && up < dn) kind = 'Falling wedge';
    if (kind) { const top = lh.at(last), bot = lo.at(last); const brk = px > top ? 'broken upward' : px < bot ? 'broken downward' : 'still inside'; const against = (kind === 'Rising wedge' && px > top) || (kind === 'Falling wedge' && px < bot) || (kind === 'Ascending triangle' && px < bot) || (kind === 'Descending triangle' && px > top); add(kind, brk === 'still inside' ? 'forming' : 'confirmed', 'Upper line now ' + fm(top) + ', lower line ' + fm(bot) + ' (' + ph.length + ' highs, ' + pl.length + ' lows since ' + D[N - 120] + '); price is ' + brk + (against ? ', against the pattern\'s usual direction, so treat it as failed.' : '.'), {lv: [top, bot], line_hi: lh, line_lo: lo}); }
    else add('Triangles and wedges', 'not present', 'Swing highs and lows over 120 sessions do not converge.'); }
  else add('Triangles and wedges', 'not present', 'Too few swings in the last 120 sessions to draw converging lines.');
  // cup and handle
  const cup = (() => { const P = piv.concat([lastPiv]); for (let k = P.length - 1; k >= 2; k--) { const r = P[k - 1 >= 0 ? k : k], c0 = P[k - 1], l0 = P[k - 2]; const L0 = l0, CU = c0, R0 = P[k]; if (!L0 || L0.t !== 'H' || CU.t !== 'L' || R0.t !== 'H') continue; const depth = 1 - CU.p / L0.p; if (depth < 0.12 || depth > 0.5 || R0.i - L0.i < 30 || Math.abs(R0.p / L0.p - 1) > 0.05 || last - R0.i > 60) continue; const after = C.slice(R0.i); const hd = 1 - Math.min(...after) / R0.p; if (hd > depth / 3 + 0.02) continue; return {L0, CU, R0, depth, hd, conf: px > Math.max(L0.p, R0.p)}; } return null; })();
  add('Cup and handle', cup ? (cup.conf ? 'confirmed' : 'forming') : 'not present', cup ? 'Rim ' + fm(cup.L0.p) + ' (' + D[cup.L0.i] + ') to ' + fm(cup.R0.p) + ' (' + D[cup.R0.i] + '), cup ' + Math.round(cup.depth * 100) + '% deep, handle pullback ' + Math.round(cup.hd * 100) + '%. ' + (cup.conf ? 'Price has cleared the rim.' : 'Breakout needs a close above ' + fm(Math.max(cup.L0.p, cup.R0.p)) + '.') : 'No rounded base of 12-50% depth with a matching right rim in the data.', cup ? {lv: [Math.max(cup.L0.p, cup.R0.p)]} : null);
  // breakouts
  const h55 = hh(H, last - 1, 55), l55 = ll(L, last - 1, 55);
  add('55-session breakout', px > h55 || px < l55 ? 'found' : 'not present', px > h55 ? 'Closed above the prior 55-session high of ' + fm(h55) + '.' : px < l55 ? 'Closed below the prior 55-session low of ' + fm(l55) + '.' : 'Inside the 55-session range ' + fm(l55) + ' to ' + fm(h55) + '.');
  // moving average crosses
  let cross = null; for (let i = last; i > last - 120 && s200[i - 1] != null; i--) { if ((s50[i] - s200[i]) * (s50[i - 1] - s200[i - 1]) < 0) { cross = {date: D[i], type: s50[i] > s200[i] ? 'Golden cross' : 'Death cross'}; break; } }
  add('50/200-day crossover', cross ? 'found' : 'not present', cross ? cross.type + ' on ' + cross.date + '. The 50-day is ' + fm(s50[last]) + ', the 200-day ' + fm(s200[last]) + '.' : s200[last] != null ? 'No cross in 120 sessions; the 50-day (' + fm(s50[last]) + ') is ' + (s50[last] > s200[last] ? 'above' : 'below') + ' the 200-day (' + fm(s200[last]) + ').' : 'Not enough history for a 200-day average.');
  // RSI divergence
  const ph2 = piv.filter((q) => q.t === 'H').slice(-2), pl2 = piv.filter((q) => q.t === 'L').slice(-2); let dv = null;
  if (ph2.length === 2 && ph2[1].p > ph2[0].p && rsi[ph2[1].i] < rsi[ph2[0].i] - 3 && last - ph2[1].i < 60) dv = 'Bearish divergence: price high ' + fm(ph2[1].p) + ' above ' + fm(ph2[0].p) + ' while RSI fell from ' + rsi[ph2[0].i].toFixed(0) + ' to ' + rsi[ph2[1].i].toFixed(0) + '.';
  if (!dv && pl2.length === 2 && pl2[1].p < pl2[0].p && rsi[pl2[1].i] > rsi[pl2[0].i] + 3 && last - pl2[1].i < 60) dv = 'Bullish divergence: price low ' + fm(pl2[1].p) + ' under ' + fm(pl2[0].p) + ' while RSI rose from ' + rsi[pl2[0].i].toFixed(0) + ' to ' + rsi[pl2[1].i].toFixed(0) + '.';
  add('RSI divergence', dv ? 'found' : 'not present', dv || 'Price and RSI(14) agree at the last two swings.');
  // squeeze
  const bwr = bw.slice(-250).filter((v) => v != null); const pctl = bwr.filter((v) => v < bw[last]).length / bwr.length;
  add('Bollinger squeeze', pctl < 0.1 ? 'found' : 'not present', 'Band width is at the ' + Math.round(pctl * 100) + (['st','nd','rd'][((Math.round(pctl * 100) + 90) % 100 - 10) % 10 - 1] && ![11,12,13].includes(Math.round(pctl * 100) % 100) ? ['st','nd','rd'][Math.round(pctl * 100) % 10 - 1] : 'th') + ' percentile of the past year' + (pctl < 0.1 ? ': volatility is compressed, which usually precedes a larger move.' : '.'));
  // gaps
  const gaps = []; for (let i = Math.max(1, N - 60); i < N; i++) { if (L[i] > H[i - 1] * 1.02) { const filled = Math.min(...L.slice(i + 1)) <= H[i - 1]; if (!filled) gaps.push('Up-gap ' + D[i] + ' above ' + fm(H[i - 1])); } if (H[i] < L[i - 1] * 0.98) { const filled = Math.max(...H.slice(i + 1)) >= L[i - 1]; if (!filled) gaps.push('Down-gap ' + D[i] + ' below ' + fm(L[i - 1])); } }
  add('Unfilled gaps (60 sessions)', gaps.length ? 'found' : 'not present', gaps.length ? gaps.join('; ') + '.' : 'None larger than 2%.');
  const found = F.filter((x) => x.status !== 'not present');
  return {asof: D[last], px, n: N, rsi: rsi[last], macd: macd[last], macd_sig: sig[last], atr: atr[last], atrPct, s50: s50[last], s200: s200[last], ichi, threshold: thr, pivots: piv.concat([lastPiv]), levels: levels.slice(0, 6), channel, findings: F, found, series: {s50, s200, rsi, spanA, spanB}};
};

Object.assign(window, {makePdf, pdfText, PC, jpegSize, detectPatterns});
})();

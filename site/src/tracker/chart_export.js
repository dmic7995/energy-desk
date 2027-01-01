/* Chart downloads: a PNG of any card that holds a chart, and a PDF of every chart in a section.
   Works on Chart.js canvases and on the desk's own SVG charts (svg[role="img"]). Each image carries the
   card's title, its source note and the export time, so a saved chart still says where it came from.
   The PDF is written here (JPEG pages, Helvetica text): no library, nothing leaves the browser. */
(() => {
  const SCALE = 2;
  const ns = 'http://www.w3.org/2000/svg';
  const CHART_SEL = 'canvas, svg:not([aria-hidden="true"])';
  const HOST_SEL = '.card, .iframe-card';
  const SKIP = '.chart-dl-skip, .ticker-strip, .ptab, .topbar';

  const css = (name, fb) => (getComputedStyle(document.documentElement).getPropertyValue(name) || '').trim() || fb;
  const theme = () => ({
    bg: css('--surface', '#FDFAF2'), ink: css('--ink', '#22190F'), muted: css('--muted', '#5A4E3E'),
    line: css('--line', '#D9CBAE'), rule: css('--rule', '#A11A1E'), accent: css('--accent', '#A11A1E'),
    serif: css('--serif', 'Georgia, serif'), sans: css('--sans', 'system-ui, sans-serif'), mono: css('--mono', 'monospace'),
  });
  const nowCT = () => {
    try {
      return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false })
        .format(new Date()).replace(',', '') + ' CT';
    } catch (_) { return new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC'; }
  };
  const slug = (s) => (s || 'chart').replace(/^[IVX]+\.\s*/, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'chart';
  const clean = (s) => (s || '').replace(/[✠†‡]/g, '').replace(/\s+/g, ' ').trim();

  const sized = (n) => { const r = n.getBoundingClientRect(); return r.width >= 120 && r.height >= 40; };
  function chartsIn(root) {
    const own = [...root.querySelectorAll(CHART_SEL)].filter((n) => !n.closest(SKIP) && !n.closest('button, a') && !(n.parentElement && n.parentElement.closest('svg')) && sized(n));
    for (const f of root.querySelectorAll('iframe')) {   // same-origin viewers (Tabula) draw on their own canvas
      try {
        const doc = f.contentDocument;
        if (doc) own.push(...[...doc.querySelectorAll('canvas, svg[role="img"]')].filter(sized));
      } catch (_) { /* another origin: not exportable */ }
    }
    return own;
  }
  function cardTitle(card) {
    const h = card.querySelector('.card-head h2, .card-head h3, h2, h3');
    const f = card.querySelector('iframe[title]');
    return clean(h ? h.textContent : f ? f.getAttribute('title') : card.id || 'Chart');
  }
  function cardNote(card) {
    const notes = [...card.querySelectorAll(':scope > p.muted, :scope > div > p.muted, .liq-meta')].map((p) => clean(p.textContent)).filter(Boolean);
    return [...new Set(notes)].join(' ');
  }
  function panelTitle(panel) {
    const id = (panel.id || '').replace('panel-', '');
    const tab = document.querySelector(`.ptab[data-tab="${id}"] .pt-long`) || document.querySelector(`.ptab[data-tab="${id}"]`);
    return clean(tab ? tab.textContent : id) || 'Section';
  }

  // ---------------------------------------------------------------- one chart to an image
  const STYLE_PROPS = ['fill', 'fill-opacity', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-dasharray', 'stroke-linecap',
    'stroke-linejoin', 'opacity', 'font-family', 'font-size', 'font-weight', 'font-style', 'text-anchor', 'dominant-baseline',
    'letter-spacing', 'visibility', 'display'];
  function inlineSvg(svg) {
    const clone = svg.cloneNode(true);
    const src = [svg, ...svg.querySelectorAll('*')];
    const dst = [clone, ...clone.querySelectorAll('*')];
    src.forEach((n, i) => {
      const cs = getComputedStyle(n);
      const style = STYLE_PROPS.map((p) => `${p}:${cs.getPropertyValue(p)}`).join(';');
      dst[i].setAttribute('style', style);
      dst[i].removeAttribute('class');
    });
    const r = svg.getBoundingClientRect();
    clone.setAttribute('xmlns', ns);
    clone.setAttribute('width', Math.round(r.width));
    clone.setAttribute('height', Math.round(r.height));
    return { text: new XMLSerializer().serializeToString(clone), w: r.width, h: r.height };
  }
  function svgImage(svg) {
    const { text, w, h } = inlineSvg(svg);
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve({ img, w, h });
      img.onerror = () => reject(new Error('could not draw the SVG'));
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(text);
    });
  }
  async function chartImage(node) {
    if (node.tagName.toLowerCase() === 'canvas') {
      const r = node.getBoundingClientRect();
      return { img: node, w: r.width, h: r.height };
    }
    return svgImage(node);
  }

  function wrap(ctx, text, maxW) {
    const words = text.split(' ');
    const lines = [];
    let cur = '';
    for (const w of words) {
      const t = cur ? cur + ' ' + w : w;
      if (ctx.measureText(t).width > maxW && cur) { lines.push(cur); cur = w; } else cur = t;
    }
    if (cur) lines.push(cur);
    return lines;
  }

  // a card's charts stacked under its title, with its source note and the export stamp
  async function cardCanvas(card) {
    const t = theme();
    const charts = chartsIn(card);
    if (!charts.length) throw new Error('no chart in this card');
    const imgs = [];
    for (const c of charts) imgs.push(await chartImage(c));
    const W = Math.max(640, Math.min(1400, Math.max(...imgs.map((i) => i.w)) + 48));
    const pad = 24;
    const measure = document.createElement('canvas').getContext('2d');
    measure.font = `13px ${t.sans}`;
    const note = cardNote(card);
    const noteLines = note ? wrap(measure, note.length > 600 ? note.slice(0, 597) + '…' : note, W - 2 * pad) : [];
    const chartH = imgs.reduce((s, i) => s + i.h * Math.min(1, (W - 2 * pad) / i.w) + 12, 0);
    measure.font = `11px ${t.mono}`;
    const stamp = wrap(measure, `Energy Desk · dmic7995.github.io/energy-desk · exported ${nowCT()} · research, not a recommendation`, W - 2 * pad);
    const H = Math.round(pad + 30 + 10 + chartH + noteLines.length * 18 + 14 + stamp.length * 15 + pad);
    const cv = document.createElement('canvas');
    cv.width = W * SCALE; cv.height = H * SCALE;
    const ctx = cv.getContext('2d');
    ctx.scale(SCALE, SCALE);
    ctx.fillStyle = t.bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = t.rule; ctx.fillRect(0, 0, W, 3);
    ctx.fillStyle = t.accent; ctx.font = `500 20px ${t.serif}`; ctx.textBaseline = 'top';
    ctx.fillText(cardTitle(card), pad, pad);
    let y = pad + 40;
    for (const i of imgs) {
      const k = Math.min(1, (W - 2 * pad) / i.w);
      ctx.drawImage(i.img, pad, y, i.w * k, i.h * k);
      y += i.h * k + 12;
    }
    ctx.fillStyle = t.muted; ctx.font = `13px ${t.sans}`;
    for (const l of noteLines) { ctx.fillText(l, pad, y); y += 18; }
    ctx.strokeStyle = t.line; ctx.beginPath(); ctx.moveTo(pad, y + 6); ctx.lineTo(W - pad, y + 6); ctx.stroke();
    ctx.font = `11px ${t.mono}`;
    stamp.forEach((l, i) => ctx.fillText(l, pad, y + 12 + i * 15));
    return cv;
  }

  function save(blob, name) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 800);
  }
  const today = () => nowCT().slice(0, 10);   // the desk's day is Central time

  async function downloadCardPng(card, btn) {
    busy(btn, true);
    try {
      const cv = await cardCanvas(card);
      await new Promise((res, rej) => {
        try { cv.toBlob((b) => (b ? (save(b, `energy-desk-${slug(cardTitle(card))}-${today()}.png`), res()) : rej(new Error('empty image'))), 'image/png'); } catch (e) { rej(e); }
      });
    } catch (e) {
      fallbackSvg(card) || alertMsg(btn, 'Could not make the image: ' + e.message);
    } finally { busy(btn, false); }
  }
  // a browser that refuses to draw an SVG into a canvas still gets the chart, as the SVG file
  function fallbackSvg(card) {
    const svg = chartsIn(card).find((n) => n.tagName.toLowerCase() === 'svg');
    if (!svg) return false;
    save(new Blob([inlineSvg(svg).text], { type: 'image/svg+xml' }), `energy-desk-${slug(cardTitle(card))}-${today()}.svg`);
    return true;
  }

  // ---------------------------------------------------------------- a minimal PDF writer (US Letter landscape)
  const WIN = { '€': 0x80, '‚': 0x82, '„': 0x84, '…': 0x85, '†': 0x86, '‡': 0x87, '‰': 0x89, '‹': 0x8B, '‘': 0x91, '’': 0x92, '“': 0x93,
    '”': 0x94, '•': 0x95, '–': 0x96, '—': 0x97, '™': 0x99, '›': 0x9B, '−': 0x2D, '≥': 0x3E, '≤': 0x3C, '÷': 0xF7, '×': 0xD7 };
  function pdfText(s) {
    let out = '';
    for (const ch of String(s)) {
      let c = WIN[ch] != null ? WIN[ch] : ch.codePointAt(0);
      if (c > 0xFF || (c >= 0x80 && c < 0xA0 && WIN[ch] == null)) c = 0x3F;
      const k = String.fromCharCode(c);
      out += k === '(' || k === ')' || k === '\\' ? '\\' + k : k;
    }
    return out;
  }
  function bytes(str) { const a = new Uint8Array(str.length); for (let i = 0; i < str.length; i++) a[i] = str.charCodeAt(i) & 0xFF; return a; }
  function b64bytes(b64) { const s = atob(b64); return bytes(s); }

  function buildPdf(pages, meta) {
    // pages: [{ jpeg: Uint8Array, w, h, title, lines: [text] }] or { textPage: [lines] }
    const PW = 792, PH = 612, M = 36;
    const objs = []; // each: Uint8Array parts
    const add = (parts) => { objs.push(parts); return objs.length; };
    const catalog = add(null), pagesId = add(null), font = add([bytes('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')]);
    const fontB = add([bytes('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')]);
    const kids = [];
    const N = pages.length;
    pages.forEach((p, i) => {
      let content = `BT /F2 13 Tf ${M} ${PH - M - 4} Td (${pdfText(meta.header)}) Tj ET\n`;
      content += `BT /F1 8 Tf ${M} ${M - 14} Td (${pdfText(`${meta.footer} · page ${i + 1} of ${N}`)}) Tj ET\n`;
      content += `0.6 w ${M} ${PH - M - 12} m ${PW - M} ${PH - M - 12} l S\n`;
      let res = `/Font << /F1 ${font} 0 R /F2 ${fontB} 0 R >>`;
      if (p.textPage) {
        let y = PH - M - 40;
        for (const [size, line] of p.textPage) { content += `BT /F${size > 11 ? 2 : 1} ${size} Tf ${M} ${y} Td (${pdfText(line)}) Tj ET\n`; y -= size + 7; if (y < M + 10) break; }
      } else {
        const img = add([bytes(`<< /Type /XObject /Subtype /Image /Width ${p.w} /Height ${p.h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${p.jpeg.length} >>\nstream\n`), p.jpeg, bytes('\nendstream')]);
        const boxW = PW - 2 * M, boxH = PH - 2 * M - 26;
        const k = Math.min(boxW / p.w, boxH / p.h);
        const dw = p.w * k, dh = p.h * k;
        content += `q ${dw.toFixed(2)} 0 0 ${dh.toFixed(2)} ${(M + (boxW - dw) / 2).toFixed(2)} ${(M + (boxH - dh)).toFixed(2)} cm /Im0 Do Q\n`;
        res += ` /XObject << /Im0 ${img} 0 R >>`;
      }
      const cs = bytes(content);
      const cid = add([bytes(`<< /Length ${cs.length} >>\nstream\n`), cs, bytes('\nendstream')]);
      kids.push(add([bytes(`<< /Type /Page /Parent ${pagesId} 0 R /MediaBox [0 0 ${PW} ${PH}] /Resources << ${res} >> /Contents ${cid} 0 R >>`)]));
    });
    objs[pagesId - 1] = [bytes(`<< /Type /Pages /Kids [${kids.map((k) => `${k} 0 R`).join(' ')}] /Count ${kids.length} >>`)];
    objs[catalog - 1] = [bytes(`<< /Type /Catalog /Pages ${pagesId} 0 R >>`)];
    const u16 = (str) => 'FEFF' + [...str].map((ch) => { const c = ch.codePointAt(0); return c > 0xFFFF ? '003F' : c.toString(16).toUpperCase().padStart(4, '0'); }).join('');
    const info = add([bytes(`<< /Title <${u16(meta.title)}> /Producer (Energy Desk chart export) /CreationDate (D:${new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)}Z) >>`)]);
    const chunks = [bytes('%PDF-1.4\n%\xE2\xE3\xCF\xD3\n')];
    let off = chunks[0].length;
    const xref = [];
    objs.forEach((parts, i) => {
      xref.push(off);
      const head = bytes(`${i + 1} 0 obj\n`), tail = bytes('\nendobj\n');
      chunks.push(head, ...parts, tail);
      off += head.length + parts.reduce((s, p) => s + p.length, 0) + tail.length;
    });
    let x = `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + xref.map((o) => String(o).padStart(10, '0') + ' 00000 n \n').join('');
    x += `trailer\n<< /Size ${objs.length + 1} /Root ${catalog} 0 R /Info ${info} 0 R >>\nstartxref\n${off}\n%%EOF\n`;
    chunks.push(bytes(x));
    return new Blob(chunks, { type: 'application/pdf' });
  }

  async function downloadPanelPdf(panel, btn) {
    const cards = chartCards(panel);
    if (!cards.length) return;
    busy(btn, true);
    const title = panelTitle(panel);
    const pages = [];
    const skipped = [];
    const contents = [[16, `${title}: chart set`], [10, `Exported ${nowCT()} from dmic7995.github.io/energy-desk. Research, not a recommendation.`], [10, '']];
    for (const card of cards) {
      try {
        const cv = await cardCanvas(card);
        const jpeg = b64bytes(cv.toDataURL('image/jpeg', 0.92).split(',')[1]);
        pages.push({ jpeg, w: cv.width, h: cv.height });
        contents.push([11, `${pages.length + 1}.  ${cardTitle(card)}`]);
      } catch (e) { skipped.push(cardTitle(card)); }
    }
    if (skipped.length) contents.push([10, ''], [10, `Not included (the browser would not draw them): ${skipped.join('; ')}`]);
    try {
      if (pages.length) {
        const blob = buildPdf([{ textPage: contents }, ...pages], { title: `Energy Desk — ${title} charts`, header: `Energy Desk — ${title}`, footer: `Exported ${nowCT()}` });
        save(blob, `energy-desk-${slug(title)}-charts-${today()}.pdf`);
      } else alertMsg(btn, 'No chart could be drawn in this browser.');
    } finally { busy(btn, false); }
  }

  // ---------------------------------------------------------------- controls
  function busy(btn, on) {
    if (!btn) return;
    btn.disabled = on;
    btn.setAttribute('aria-busy', on ? 'true' : 'false');
  }
  function alertMsg(btn, msg) {
    const live = document.getElementById('chart-dl-live');
    if (live) live.textContent = msg;
    if (btn) btn.title = msg;
  }
  function chartCards(panel) {
    const hosts = [...panel.querySelectorAll(HOST_SEL)].filter((c) => !c.closest(SKIP) && !(c.parentElement && c.parentElement.closest(HOST_SEL)));
    return hosts.filter((c) => chartsIn(c).length);
  }
  function attachCard(card) {
    if (card.dataset.chartDl) return;
    card.dataset.chartDl = '1';
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn-sm chart-dl';
    b.textContent = 'PNG';
    b.setAttribute('aria-label', `Download “${cardTitle(card)}” as a PNG image`);
    b.addEventListener('click', () => downloadCardPng(card, b));
    const head = card.querySelector(':scope > .card-head');
    if (head) head.append(b);
    else { b.classList.add('chart-dl-float'); card.classList.add('chart-dl-host'); card.append(b); }
  }
  function refresh(panel) {
    const cards = chartCards(panel);
    cards.forEach(attachCard);
    const bar = panel.querySelector(':scope > .chart-set-bar');
    if (!bar) return;
    const btn = bar.querySelector('button');
    const n = bar.querySelector('.chart-set-n');
    if (btn) btn.disabled = !cards.length;
    if (n) n.textContent = cards.length ? `${cards.length} chart card${cards.length === 1 ? '' : 's'} in this section` : 'No charts in this section yet';
  }

  function init() {
    if (!document.getElementById('chart-dl-live')) {
      const live = document.createElement('div');
      live.id = 'chart-dl-live'; live.className = 'sr-only'; live.setAttribute('aria-live', 'polite');
      document.body.append(live);
    }
    document.querySelectorAll('section.panel').forEach((panel) => {
      const bar = panel.querySelector(':scope > .chart-set-bar');
      const btn = bar && bar.querySelector('button');
      if (btn) btn.addEventListener('click', () => downloadPanelPdf(panel, btn));
      let t = null;
      const mo = new MutationObserver(() => {
        if (panel.hidden) return;
        clearTimeout(t);
        t = setTimeout(() => refresh(panel), 400);
      });
      mo.observe(panel, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden'] });
      panel.addEventListener('load', () => { if (!panel.hidden) { clearTimeout(t); t = setTimeout(() => refresh(panel), 1500); } }, true);   // iframe viewers
      if (!panel.hidden) setTimeout(() => refresh(panel), 1200);
    });
  }
  window.EDChartExport = { cardCanvas, buildPdf, downloadPanelPdf, downloadCardPng, refresh };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();

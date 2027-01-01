/* Jump-to palette (DESIGN.md §7, Preset C M6): Ctrl/⌘-K or "/" anywhere, or the "Jump to…" button.
   One list of every tab, section and sub-tab, every market series (opens Tabula) and every prepared brief.
   A native <dialog> keeps focus inside and closes on Esc; the input is a combobox over a listbox
   (aria-activedescendant), so arrow keys and Enter work without leaving the field. */
(() => {
  if (window.EDPalette) return;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let dlg = null, input = null, list = null, items = [], shown = [], active = 0, opener = null;
  const clean = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');

  function collect() {
    const A = window.EDApp, N = window.EDNav;
    if (!A || !N) return [];
    const out = [];
    const topName = {};
    document.querySelectorAll('.ptab[data-tab]').forEach((b) => {
      const long = b.querySelector('.pt-long');
      topName[b.dataset.tab] = clean(long || b);
      out.push({ kind: 'Tab', label: topName[b.dataset.tab], go: () => A.showTab(b.dataset.tab) });
    });
    const secOf = {};
    Object.entries(N.GROUPS).forEach(([g, v]) => v.secs.forEach((s) => { secOf[s] = g; }));
    const secName = {};
    document.querySelectorAll('.stab[data-parent][data-sub]').forEach((b) => {
      const p = b.dataset.parent, s = b.dataset.sub;
      if (N.GROUPS[p]) secName[s] = clean(b);
    });
    document.querySelectorAll('.stab[data-parent][data-sub]').forEach((b) => {
      const p = b.dataset.parent, s = b.dataset.sub, name = clean(b);
      const path = N.GROUPS[p] ? [topName[p], name] : secOf[p] ? [topName[secOf[p]], secName[p], name] : [topName[p], name];
      out.push({ kind: 'Section', label: path.filter(Boolean).join(' › '), go: () => A.showTab(p, s) });
    });
    const S = A.seriesMap();
    Object.entries(S).forEach(([k, s]) => out.push({ kind: 'Chart', label: `${(s.ticker || k).replace(/^S_/, '')} — ${s.name || ''}`, go: () => A.openInTabula(k, false) }));
    const st = A.state();
    ((st.briefs && st.briefs.files) || []).filter((f) => String(f.href || '').endsWith('.html')).forEach((f) =>
      out.push({ kind: 'Brief', label: `${f.ticker} brief${f.date ? ' · ' + f.date : ''}`, go: () => window.open(f.href, '_blank', 'noopener') }));
    return out;
  }

  function score(label, q) {
    const L = label.toLowerCase();
    if (!q) return 1;
    const i = L.indexOf(q);
    if (i === 0) return 100 - L.length / 100;
    if (i > 0) return (/[\s›—(]/.test(L[i - 1]) ? 80 : 60) - i / 100;
    let j = 0, gaps = 0;   // letters in order (e.g. "lqev" finds Liquidity › Events)
    for (const ch of L) { if (ch === q[j]) j++; else if (j) gaps++; if (j === q.length) return 30 - gaps / 50; }
    return -1;
  }

  function render() {
    const q = input.value.trim().toLowerCase();
    shown = items.map((it) => [score(it.label, q), it]).filter(([s]) => s > 0).sort((a, b) => b[0] - a[0]).slice(0, 40).map(([, it]) => it);
    active = Math.min(active, Math.max(0, shown.length - 1));
    list.innerHTML = shown.map((it, i) => `<li role="option" id="edp-o${i}" aria-selected="${i === active}" data-i="${i}"><span class="edp-kind">${esc(it.kind)}</span><span class="edp-label">${esc(it.label)}</span></li>`).join('')
      || '<li class="edp-none" role="presentation">Nothing matches. Try a ticker (PSX), a section (swaps) or a tab (energy).</li>';
    input.setAttribute('aria-activedescendant', shown.length ? 'edp-o' + active : '');
    const a = list.querySelector('[aria-selected="true"]');
    if (a) a.scrollIntoView({ block: 'nearest' });
  }

  function pick(i) {
    const it = shown[i];
    if (!it) return;
    dlg.close();
    it.go();
  }

  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'edp';
    dlg.setAttribute('aria-label', 'Jump to a tab, section, chart or brief');
    dlg.innerHTML = `<div class="edp-box">
        <label class="sr-only" for="edp-q">Jump to</label>
        <input id="edp-q" type="text" role="combobox" aria-expanded="true" aria-controls="edp-list" aria-autocomplete="list" autocomplete="off" spellcheck="false" placeholder="Jump to a tab, section, ticker or brief…">
        <ul id="edp-list" role="listbox" aria-label="Matches"></ul>
        <p class="edp-hint"><kbd>↑</kbd><kbd>↓</kbd> move · <kbd>Enter</kbd> open · <kbd>Esc</kbd> close</p></div>`;
    document.body.append(dlg);
    input = dlg.querySelector('input');
    list = dlg.querySelector('ul');
    input.addEventListener('input', () => { active = 0; render(); });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); active = Math.min(shown.length - 1, active + 1); render(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); active = Math.max(0, active - 1); render(); }
      else if (e.key === 'Enter') { e.preventDefault(); pick(active); }
    });
    list.addEventListener('click', (e) => { const li = e.target.closest('[data-i]'); if (li) pick(+li.dataset.i); });
    dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });   // a click on the backdrop
    dlg.addEventListener('close', () => { if (opener && opener.focus) opener.focus(); });
  }

  function open() {
    if (!dlg) build();
    if (dlg.open) return;
    opener = document.activeElement;
    items = collect();
    input.value = '';
    active = 0;
    render();
    dlg.showModal();
    input.focus();
  }

  document.addEventListener('keydown', (e) => {
    const typing = e.target.closest && e.target.closest('input, textarea, select, [contenteditable]');
    if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey) && !e.altKey) { e.preventDefault(); open(); }
    else if (e.key === '/' && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); open(); }
  });
  const btn = document.getElementById('jump-btn');
  if (btn) {
    btn.addEventListener('click', open);
    const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
    const k = btn.querySelector('kbd');
    if (k) k.textContent = mac ? '⌘K' : 'Ctrl K';
  }
  window.EDPalette = { open };
})();

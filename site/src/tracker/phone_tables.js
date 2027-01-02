/* Phones only (640px and narrower). Two jobs, both undone by CSS alone on a wider screen:
   1. A wide table becomes a list: each row shows its name, its figure and its change, and a tap opens the other
      columns under it, each with its own heading. Nothing is removed, and no value is recomputed.
   2. Filters and settings fold behind one button, so a section starts with its data.
   Cells are matched by heading text, so a table that gains or moves a column keeps working. */
(() => {
  if (window.PhoneTables) return;
  const mq = matchMedia('(max-width: 640px)');
  const main = document.querySelector('.workspace') || document.body;
  const TABLES = [   // [table, rows shown first, lead, name, figure, change]
    ['#ov-stocks-table', 8, /^ticker/i, /^company/i, /^close/i, /^1d/i],
    ['#cov-table', 20, /^ticker/i, /^company/i, /^close/i, /^1d/i],
    ['#board-table', 20, /^series/i, /^name/i, /^(last|close)/i, /^1d/i],
    ['#setups-table', 20, /^symbol/i, /^setup/i, /^close/i, /^dir/i],
    ['#briefs-table', 15, /^ticker/i, /^type/i, /^date/i, /^open/i],
    ['#queue-table', 15, /^ticker/i, /^company/i, /^status/i, /^action/i],
    ['#eia-inventories-panel table:has(.eia-group-row)', 99, /^series/i, /^unit/i, /^latest/i, /^week-over/i],
    ['#eia-inventories-panel table:not(:has(.eia-group-row))', 10, /^period/i, /^wk/i, /^(?!period|wk|5y|vs)/i, /^vs/i],
  ];
  const FOLDS = [   // [what folds, button text]
    ['#sub-markets-board > .controls', 'Filter and sort'],
    ['#sub-markets-setups > .controls', 'Filter'],
    ['#sub-coverage-portfolio > .controls', 'Filter and build'],
    ['#sub-coverage-wire > .controls', 'Filter'],
    ['#uc-controls', 'Filter and export'],
    ['#panel-briefs > .subbar', 'Filter and request'],
    ['#chart-workbench .wb-side', 'Series and settings'],
  ];
  const headText = (th) => th.textContent.replace(/[▲▼]/g, '').replace(/\s+/g, ' ').trim();
  let uid = 0;

  function dress(t, [, first, ...want]) {
    const heads = [...t.querySelectorAll('thead th')].map(headText);
    const at = want.map((re) => heads.findIndex((h) => re.test(h)));
    if (at.includes(-1)) return;
    if (!t.classList.contains('ph-table')) {
      t.classList.add('ph-table');
      t.setAttribute('role', 'table');   // display:grid would otherwise drop the table meaning for screen readers
      t.addEventListener('click', (e) => {
        if (!mq.matches || (e.target.closest('a, button, input, select, [tabindex="0"]') && !e.target.closest('.ph-tog'))) return;
        const tr = e.target.closest('tr.ph-row'), b = tr && tr.querySelector('.ph-tog');
        if (b) b.setAttribute('aria-expanded', String(tr.classList.toggle('ph-open')));
      });
    }
    const rows = [...t.tBodies].flatMap((b) => [...b.rows]);
    rows.forEach((tr) => {
      if (tr.dataset.ph) return;
      tr.dataset.ph = '1';
      tr.setAttribute('role', 'row');
      if (tr.cells.length !== heads.length) { tr.classList.add('ph-full'); return; }
      tr.classList.add('ph-row');
      [...tr.cells].forEach((c, i) => {
        c.dataset.h = heads[i];
        c.dataset.p = ['lead', 'name', 'val', 'chg'][at.indexOf(i)] || 'more';
        c.setAttribute('role', 'cell');
      });
      const lead = tr.cells[at[0]], b = document.createElement('button');
      b.type = 'button'; b.className = 'ph-tog'; b.setAttribute('aria-expanded', 'false');
      b.setAttribute('aria-label', `More about ${headText(lead)}`);
      lead.append(b);
    });
    let more = t.parentElement.querySelector(':scope > .ph-all');
    if (rows.length > first + 2) {
      if (!more) {
        more = document.createElement('button');
        more.type = 'button'; more.className = 'btn-sm ph-all';
        more.addEventListener('click', () => { t.classList.add('ph-every'); more.hidden = true; t.tBodies[0].rows[first]?.querySelector('button')?.focus({ preventScroll: true }); });
        t.after(more);
      }
      more.hidden = t.classList.contains('ph-every');
      more.textContent = `Show all ${rows.length}`;
      rows.forEach((tr, i) => tr.classList.toggle('ph-late', i >= first));
    } else {
      if (more) more.hidden = true;
      rows.forEach((tr) => tr.classList.remove('ph-late'));
    }
  }

  function inUse(box) {
    return [...box.querySelectorAll('select, input')].filter((i) => !i.closest('.ph-sort') && (i.matches('select') ? i.selectedIndex > 0 : i.type === 'checkbox' ? i.checked !== i.defaultChecked : i.type === 'search' && i.value.trim())).length;
  }
  function fold(box, text) {
    if (box.dataset.fold) return;
    box.dataset.fold = '1';
    if (!box.id) box.id = 'ph-fold-' + (++uid);
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn-ghost ph-fold-btn';
    b.setAttribute('aria-expanded', 'false'); b.setAttribute('aria-controls', box.id);
    const say = () => { const n = box.matches('.wb-side') ? 0 : inUse(box); b.textContent = n ? `${text} · ${n} on` : text; };
    say();
    b.addEventListener('click', () => b.setAttribute('aria-expanded', String(box.classList.toggle('ph-shown'))));
    box.addEventListener('input', say); box.addEventListener('change', say);
    box.classList.add('ph-fold');
    box.before(b);
  }
  function sorter() {   // the headings that sort the Board are not shown in a list, so the same choices go in a menu
    const t = document.querySelector('#board-table'), box = document.querySelector('#sub-markets-board > .controls');
    const keys = t && box ? [...t.querySelectorAll('thead th.sortable')] : [];
    if (!keys.length || box.querySelector('.ph-sort')) return;
    const l = document.createElement('label'), s = document.createElement('select');
    l.className = 'ph-sort'; l.append('Sort by ', s);
    s.append(new Option('Desk order', ''), ...keys.map((th) => new Option(headText(th), th.dataset.k)));
    s.addEventListener('change', () => { const th = s.value && t.querySelector(`thead th[data-k="${s.value}"]`); if (th) th.click(); });
    box.append(l);
  }

  function run() {
    if (!mq.matches) return;
    TABLES.forEach((c) => document.querySelectorAll(c[0]).forEach((t) => { if (t.tBodies.length) dress(t, c); }));
    FOLDS.forEach(([s, text]) => document.querySelectorAll(s).forEach((x) => fold(x, text)));
    sorter();
    document.querySelectorAll('.subtabs').forEach((r) => {   // keep the chosen pill in sight in its one-line row
      const on = r.querySelector('.stab[aria-selected="true"]');
      if (on && on.offsetParent && r.dataset.on !== on.dataset.sub) { r.dataset.on = on.dataset.sub; r.scrollLeft = on.offsetLeft - r.offsetLeft - 24; }
    });
  }
  let due = 0;
  const soon = () => { if (mq.matches && !due) due = requestAnimationFrame(() => { due = 0; run(); }); };
  new MutationObserver(soon).observe(main, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-selected', 'hidden'] });
  mq.addEventListener('change', soon);
  run();
  window.PhoneTables = { run };
})();

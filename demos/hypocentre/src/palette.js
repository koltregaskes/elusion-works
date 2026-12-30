// The command palette. Focus stays on the input for as long as it is open; the highlighted row is announced through
// aria-activedescendant, so typing and moving never fight over focus. Escape gives focus back to whatever had it.
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

// Subsequence match. Returns null, or a score (higher is better) and the matched positions for highlighting.
export function fuzzy(query, text) {
  const q = query.toLowerCase(), t = text.toLowerCase(); if (!q) return { score: 0, at: [] };
  // A run of the typed letters as they stand wins over scattered letters, and a run at the start of a word wins most.
  let run = -1; for (let i = t.indexOf(q); i >= 0; i = t.indexOf(q, i + 1)) { if (i === 0 || /[\s,(-]/.test(t[i - 1])) { run = i; break; } if (run < 0) run = i; }
  if (run >= 0) return { score: 100 + q.length * 6 + (run === 0 || /[\s,(-]/.test(t[run - 1]) ? 20 : 0) - t.length * 0.01, at: Array.from(q, (_, k) => run + k) };
  const at = []; let j = 0, score = 0, last = -2;
  for (let i = 0; i < t.length && j < q.length; i++) {
    if (t[i] !== q[j]) continue;
    score += i === last + 1 ? 6 : 1; if (i === 0 || /[\s,(-]/.test(t[i - 1])) score += 8; // runs and word starts count for more
    at.push(i); last = i; j++;
  }
  return j === q.length ? { score: score - t.length * 0.01, at } : null;
}

export function createPalette({ commands, search }) {
  const back = el('div', 'pal-back'); back.hidden = true;
  const box = el('div', 'pal'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Commands and search');
  const input = el('input', 'pal-input'); input.type = 'text'; input.id = 'palInput'; input.autocomplete = 'off'; input.spellcheck = false;
  input.setAttribute('role', 'combobox'); input.setAttribute('aria-expanded', 'true'); input.setAttribute('aria-controls', 'palList'); input.setAttribute('aria-autocomplete', 'list');
  input.setAttribute('aria-label', 'Type a command or a place'); input.placeholder = 'Type a command or a place\u2026';
  const list = el('ul', 'pal-list'); list.id = 'palList'; list.setAttribute('role', 'listbox'); list.setAttribute('aria-label', 'Results');
  const none = el('p', 'pal-none'); none.setAttribute('role', 'status');
  // A foot line says how to use it; on touch it carries the way out, since there is no Escape key.
  const foot = el('div', 'pal-foot'), keys = el('span', 'pal-keys'), close = el('button', 'pal-close', 'Close'); close.type = 'button';
  for (const [k, what] of [['\u2191', ''], ['\u2193', 'move'], ['Enter', 'run'], ['Esc', 'close']]) { keys.append(el('kbd', '', k)); if (what) keys.append(el('span', '', what)); }
  foot.append(keys, close); close.addEventListener('click', () => hide());
  const head = el('div', 'pal-head'); head.append(input);
  box.append(head, list, none, foot); back.append(box); document.body.append(back);
  let items = [], active = 0, trigger = null, open = false;

  const mark = (text, at) => { const f = document.createDocumentFragment(); let k = 0;
    for (let i = 0; i < text.length; i++) { if (at[k] === i) { f.append(el('mark', '', text[i])); k++; } else f.append(text[i]); } return f; };
  function render() {
    const q = input.value.trim();
    const cmds = commands().map(c => ({ ...c, m: fuzzy(q, c.title) })).filter(c => c.m).sort((a, b) => b.m.score - a.m.score);
    const found = q.length >= 2 ? search(q) : [];
    // When something holds what was typed as a whole, anything that only holds its letters in order is left out.
    const strict = [...cmds, ...found].some(it => it.m && it.m.score >= 100); if (strict) for (let k = cmds.length - 1; k >= 0; k--) if (cmds[k].m.score < 100) cmds.splice(k, 1);
    items = [...cmds, ...found].slice(0, 25);
    list.textContent = '';
    items.forEach((it, i) => {
      if (i === 0 || (i === cmds.length && found.length)) { const h = el('li', 'pal-group', i < cmds.length ? 'Commands' : 'Earthquakes'); h.setAttribute('role', 'presentation'); list.append(h); }
      const li = el('li', 'pal-item'); li.id = 'pal-' + i; li.setAttribute('role', 'option'); li.dataset.k = i;
      const t = el('span', 'pal-title'); t.append(mark(it.title, it.m ? it.m.at : [])); li.append(t);
      if (it.hint) li.append(el('span', 'pal-hint', it.hint)); if (it.key) li.append(el('kbd', '', it.key));
      list.append(li);
    });
    none.textContent = items.length ? '' : `Nothing matches \u201c${q}\u201d. Try a place name, such as Alaska, or a command, such as scale.`;
    setActive(0);
  }
  function setActive(i) {
    active = items.length ? (i + items.length) % items.length : -1;
    for (const li of list.querySelectorAll('.pal-item')) li.setAttribute('aria-selected', String(+li.dataset.k === active));
    if (active >= 0) { input.setAttribute('aria-activedescendant', 'pal-' + active); const li = list.querySelector('#pal-' + active), top = li.offsetTop - 30, bottom = li.offsetTop + li.offsetHeight;
      if (top < list.scrollTop) list.scrollTop = Math.max(0, top); else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight; }
    else input.removeAttribute('aria-activedescendant');
  }
  function show(from) { if (open) return; open = true; trigger = from || document.activeElement; back.hidden = false; input.value = ''; render(); input.focus(); }
  function hide(restore = true) { if (!open) return; open = false; back.hidden = true; if (restore && trigger && trigger.isConnected) trigger.focus({ preventScroll: true }); trigger = null; }
  function run(i) { const it = items[i]; if (!it) return; hide(!it.keepsFocus); it.run(); }

  input.addEventListener('input', render);
  input.addEventListener('keydown', e => {
    if (e.isComposing || e.keyCode === 229) return; // an input method is still composing: its keys are not ours
    if (e.key === 'ArrowDown') { setActive(active + 1); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { setActive(active - 1); e.preventDefault(); }
    else if (e.key === 'Enter') { run(active); e.preventDefault(); }
    else if (e.key === 'Escape') { hide(); e.preventDefault(); }
    else if (e.key === 'Tab') e.preventDefault(); // focus stays in the palette while it is open
    e.stopPropagation();
  });
  // Menus act on mouse down, and the input keeps focus.
  list.addEventListener('mousedown', e => { const li = e.target.closest('.pal-item'); e.preventDefault(); if (li) run(+li.dataset.k); });
  list.addEventListener('pointermove', e => { const li = e.target.closest('.pal-item'); if (li && +li.dataset.k !== active) setActive(+li.dataset.k); });
  back.addEventListener('mousedown', e => { if (e.target === back) { hide(); e.preventDefault(); } });
  return { show, hide, toggle: from => (open ? hide() : show(from)), get open() { return open; } };
}

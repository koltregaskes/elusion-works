/* A pure renderer. render(state) draws exactly what the state says; nothing here keeps time,
   eases or animates. All motion is computed in anim.py from the film's one timeline. */
(function () {
  const D = window.DATA, C = D.content, L = D.layout;
  const stage = document.getElementById('stage'), over = document.getElementById('over');
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const mix = (a, b, t) => a + (b - a) * t;
  const rgba = (r, g, b, a) => `rgba(${r.toFixed(1)},${g.toFixed(1)},${b.toFixed(1)},${a.toFixed(4)})`;

  const ground = el('div', 'ground'), paper = el('div', 'paper'), vig = el('div', 'vig');
  stage.append(ground, paper, vig);

  const plan = '<svg width="26" height="26" viewBox="0 0 26 26"><g fill="none" stroke="#f4f5f3" stroke-width="1.5"><path d="M1.75 1.75h22.5v22.5H1.75z"/><path d="M1.75 11h9.5M11.25 1.75v6.25M15.5 24.25V15.5h8.75"/></g><path d="M11.25 11a4.5 4.5 0 0 1 4.25 4.5" fill="none" stroke="#3fe08a" stroke-width="1.5" stroke-linecap="round"/></svg>';
  const bar = el('div', 'bar');
  const brand = el('div', 'brand', plan + '<span>' + C.brand + '</span>');
  const ask = el('div', 'ask', '<span>' + C.ask + '</span><span class="k">' + C.ask_key + '</span>');
  const meta = el('div', 'meta', '<span>' + C.summary + '</span><span>' + C.agents + '</span><span class="q"><i class="dot"></i>' + C.quiet + '</span>');
  bar.append(brand, ask, meta); stage.append(bar);


  /* previews: a quiet glimpse of each room's work, drawn as shapes (no small unreadable words) */
  const B = (x, y, w, h, cls, extra) => `<i class="${cls || 'b'}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;${extra || ''}"></i>`;
  const PV = {
    attention: () => { let h = ''; for (let k = 0; k < 4; k++) { const x = 24 + k * 92; h += B(x, 140, 80, 60, 'c') + B(x + 10, 151, 10, 10, 'o') + B(x + 10, 172, 60, 4) + B(x + 10, 182, 38, 4); } return h; },
    schedules: () => { let h = B(24, 176, 360, 1, 'r'); for (let k = 0; k < 8; k++) h += B(24 + k * 51, 170, 1, 13, 'r'); h += B(75, 150, 70, 14, 'c') + B(177, 150, 38, 14, 'c') + B(279, 150, 96, 14, 'c') + B(24, 196, 20, 4) + B(330, 196, 54, 4); return h; },
    news: () => { let h = ''; for (let k = 0; k < 3; k++) { const x = 24 + k * 172; h += B(x, 140, 160, 62, 'c') + B(x + 8, 148, 46, 46, 'img', `background-position:${k * 37}% ${k * 50}%`) + B(x + 64, 152, 84, 4) + B(x + 64, 163, 70, 4) + B(x + 64, 180, 40, 4, 'b d'); } return h; },
    games: () => { let h = ''; for (let r = 0; r < 3; r++) for (let c = 0; c < 6; c++) h += B(24 + c * 30, 140 + r * 26, 24, 20, (r === 1 && c === 2) ? 'c on' : 'c'); return h; },
    studio: () => B(24, 134, 300, 78, 'c') + B(34, 143, 5, 5, 'o') + B(44, 143, 5, 5, 'o') + B(54, 143, 5, 5, 'o') + B(24, 156, 300, 1, 'r') + B(36, 168, 110, 6) + B(36, 182, 150, 4, 'b d') + B(36, 192, 124, 4, 'b d') + B(214, 166, 96, 36, 'img', 'background-position:70% 30%') + B(344, 134, 184, 36, 'c') + B(356, 150, 96, 4) + B(344, 176, 184, 36, 'c') + B(356, 192, 70, 4),
    status: () => { let h = ''; for (let k = 0; k < 14; k++) h += B(24 + (k % 7) * 31, 142 + Math.floor(k / 7) * 31, 9, 9, 'o ag'); return h; },
    library: () => { let h = ''; const hs = [150, 132, 158, 120, 146, 160, 128, 152, 110, 140]; let x = 24; for (let s = 0; s < 2; s++) { x = 24; for (let k = 0; k < 10; k++) { const w = [16, 22, 12, 26, 18, 14, 24, 16, 28, 18][(k + s * 3) % 10], hh = hs[(k + s * 4) % 10] * 0.72; if (x + w > 240) break; h += B(x, 196 + s * 150 + (115 - hh), w, hh, 'c' + ((k + s) % 4 === 1 ? ' sp' : '')); x += w + 4; } h += B(24, 196 + s * 150 + 118, 216, 1, 'r'); } return h; },
    brief: () => { let h = B(24, 176, 360, 1, 'r'); for (let k = 0; k < 3; k++) { const y = 204 + k * 96; h += `<b class="num" style="left:24px;top:${y - 6}px">${k + 1}</b>` + B(60, y, [250, 220, 236][k], 7) + B(60, y + 22, [300, 280, 264][k], 4, 'b d') + B(60, y + 34, [190, 240, 150][k], 4, 'b d') + B(24, y + 62, 360, 1, 'r'); } return h; },
    create: () => { let h = ''; for (let k = 0; k < 6; k++) { const x = 24 + (k % 3) * 172, y = 188 + Math.floor(k / 3) * 142; h += k < 2 ? B(x, y, 160, 128, 'img big', `background-position:${k * 100}% 50%`) : (k === 2 ? B(x, y, 160, 128, 'c') + B(x, y, 160, 128, 'img big part', 'background-position:50% 50%') + B(x + 12, y + 110, 136, 3, 'r') + B(x + 12, y + 110, 52, 3, 'g') : B(x, y, 160, 128, 'c dash')); } return h; },
  };
  const tiles = {};
  for (const id of L.order) {
    const r = L.tiles[id], c = C.rooms[id];
    const t = el('div', 'tile' + (r.h > 300 ? (r.w > 300 ? ' big' : ' slim') : ''));
    t.style.cssText = `left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px`;
    const face = el('div', 'face');
    const glow = el('div', 'glow'), sill = el('div', 'sill');
    face.append(glow);
    const arc = el('div', 'arc', '<svg width="26" height="26" viewBox="0 0 26 26"><path class="leaf" d="M4 22V4"/><path class="swing" d="M4 4a18 18 0 0 1 18 18" pathLength="1" stroke-dasharray="1" /><path d="M4 22h18" opacity=".45"/></svg>');
    const st = el('div', 'st', '<i></i><span>' + c.status + '</span>');
    face.append(el('div', 'pv', PV[id] ? PV[id]() : ''), el('div', 'n', c.n), arc, el('div', 'name', c.name), el('div', 'line', c.line), st, el('div', 'handle'));
    const edge = el('div', 'edge');
    t.append(face, sill, edge, el('div', 'hinge a'), el('div', 'hinge b'));
    stage.append(t);
    tiles[id] = { t, face, glow, sill, edge, swing: arc.querySelector('.swing'), leaf: arc.querySelector('.leaf'), dot: st.querySelector('i'), handle: face.querySelector('.handle'), st };
  }
  const foot = el('div', 'foot', '<span>' + C.home + '</span><span class="r">' + C.hint + '</span>');
  stage.append(foot);

  const cursor = el('div', null);
  cursor.id = 'cursor';
  cursor.innerHTML = '<svg width="45" height="48" viewBox="-6 -5 30 32"><defs><filter id="cs" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="2.2"/></filter></defs>' +
    '<path class="sh" d="M1 0.6 L6.3 21.4 L10.5 12.6 L19.6 9.2 Z" fill="#000" opacity=".55" filter="url(#cs)" transform="translate(1.5 4)"/>' +
    '<path class="body" d="M1 0.6 L6.3 21.4 L10.5 12.6 L19.6 9.2 Z" fill="#f4f5f3" stroke="#0b0c0d" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  over.append(cursor);
  const csvg = cursor.querySelector('svg'), csh = cursor.querySelector('.sh');

  function tileStyle(o, s) {
    const a = s.a == null ? 1 : s.a, hov = s.hover || 0, pr = s.press || 0, lit = s.lit || 0;
    o.t.style.visibility = (s.hidden || a <= 0.001) ? 'hidden' : 'visible';
    o.t.style.opacity = Math.min(1, a).toFixed(4);
    const y = (s.y || 0) - 3 * hov + 1.5 * pr, sc = 1 - 0.014 * pr + 0.004 * hov;
    o.t.style.transform = `translate(${(s.x || 0).toFixed(3)}px,${y.toFixed(3)}px) scale(${sc.toFixed(5)})`;
    o.t.style.boxShadow = `0 ${(10 * hov).toFixed(2)}px ${(34 * hov).toFixed(2)}px rgba(0,0,0,${(0.5 * hov).toFixed(3)})`;
    const w = Math.min(1, lit);
    o.edge.style.borderColor = rgba(mix(255, 255, w), mix(255, 205, w), mix(255, 160, w), mix(mix(0.12, 0.34, hov), 0.46, w));
    o.glow.style.opacity = w.toFixed(4);
    o.sill.style.opacity = w.toFixed(4);
    o.face.style.filter = pr > 0.001 ? `brightness(${(1 - 0.10 * pr).toFixed(4)})` : 'none';
    o.swing.style.strokeDashoffset = (1 - hov).toFixed(4);
    o.swing.style.stroke = hov > 0.02 ? '#3fe08a' : '';
    o.leaf.style.stroke = hov > 0.5 ? '#f4f5f3' : '';
    const on = Math.max(hov, s.busy || 0);
    o.dot.style.background = on > 0.5 ? '#3fe08a' : (w > 0.5 ? '#ffcf9a' : '');
    o.dot.style.boxShadow = on > 0.5 ? '0 0 10px rgba(63,224,138,.6)' : 'none';
    o.handle.style.background = rgba(mix(255, 63, hov), mix(255, 224, hov), mix(255, 138, hov), mix(0.30, 1, hov));
  }


  /* the Daily Brief wall panel */
  const panel = document.getElementById('panel'), BR = C.brief_room;
  panel.innerHTML = '<div class="pp"></div><div class="kick"><i></i><span>' + BR.kicker + '</span><span class="sep">/</span><span>' + BR.date + '</span></div><h1></h1><div class="rule" style="top:236px"></div>';
  const ph1 = panel.querySelector('h1'), pitems = [];
  BR.items.forEach((it, k) => {
    const d = el('div', 'item'); d.style.top = (276 + k * 196) + 'px';
    d.innerHTML = '<div class="n">' + it.n + '</div><div class="h"></div><div class="b"></div>';
    panel.append(d); const r = el('div', 'rule'); r.style.cssText = `top:${276 + k * 196 + 168}px;right:520px`; panel.append(r);
    pitems.push({ d, r, n: d.querySelector('.n'), h: d.querySelector('.h'), b: d.querySelector('.b'), it });
  });
  const side = el('div', 'side');
  const stats = [['side_a', 'side_a_v'], ['side_b', 'side_b_v'], ['side_c', 'side_c_v']].map(([k, v]) => { const s = el('div', 'stat', '<div class="v">' + BR[v] + '</div><div class="k">' + BR[k] + '</div>'); s.style.marginBottom = '20px'; side.append(s); return s; });
  panel.append(side);
  const pfoot = el('div', 'foot', BR.foot); panel.append(pfoot);
  /* whole glyphs only: the first n characters are shown, the rest keep their space but are not drawn */
  function typed(node, text, p, caret) {
    const n = Math.max(0, Math.min(text.length, Math.round(p * text.length)));
    const esc = t => t.replace(/&/g, '&amp;').replace(/</g, '&lt;');
    node.innerHTML = esc(text.slice(0, n)) + (caret ? '<i class="caret"></i>' : '') + '<span class="gh">' + esc(text.slice(n)) + '</span>';
  }
  function renderPanel(P) {
    P = P || {};
    const one = v => v == null ? 1 : v;
    typed(ph1, BR.title, one(P.title), P.caret === 'title');
    pitems.forEach((o, k) => {
      const s = (P.items && P.items[k]) || {};
      o.n.style.opacity = one(s.n).toFixed(4); o.r.style.opacity = one(s.n).toFixed(4);
      typed(o.h, o.it.head, one(s.head), P.caret === 'h' + k);
      typed(o.b, o.it.body, one(s.body), P.caret === 'b' + k);
    });
    stats.forEach((s, k) => { const a = one(P.stats && P.stats[k]); s.style.opacity = a.toFixed(4); s.style.transform = `translateY(${((1 - a) * 16).toFixed(3)}px)`; });
    pfoot.style.opacity = one(P.foot).toFixed(4);
  }

  window.render = function (s) {
    if (s.layer === 'panel') { stage.style.display = 'none'; over.style.display = 'none'; panel.style.display = 'block'; document.documentElement.style.background = '#14171a'; renderPanel(s.panel); return; }
    panel.style.display = 'none';
    const layer = s.layer || 'all';
    const wall = s.wall || { s: 1, tx: 0, ty: 0 };
    stage.style.transform = `translate(${wall.tx}px,${wall.ty}px) scale(${wall.s})`;
    stage.style.display = (layer === 'overlay') ? 'none' : 'block';
    over.style.display = (layer === 'wall' || layer === 'door') ? 'none' : 'block';
    document.documentElement.style.background = (layer === 'overlay' || s.clear) ? 'transparent' : '#111315';
    const ui = s.ui || {};
    ground.style.display = s.clear ? 'none' : 'block';
    paper.style.opacity = (ui.paper == null ? 1 : ui.paper).toFixed(4);
    vig.style.opacity = (ui.vig == null ? 1 : ui.vig).toFixed(4);
    const tb = ui.bar == null ? 1 : ui.bar;
    bar.style.opacity = Math.min(1, tb).toFixed(4); bar.style.transform = `translateY(${((1 - tb) * -14).toFixed(3)}px)`;
    foot.style.opacity = Math.min(1, ui.foot == null ? 1 : ui.foot).toFixed(4);
    for (const id of L.order) tileStyle(tiles[id], (s.tiles && s.tiles[id]) || {});
    if (layer === 'door') {             // only the one tile, on nothing, for the 3D door's face
      for (const k of [ground, paper, vig, bar, foot]) k.style.display = 'none';
      for (const id of L.order) if (id !== s.door) tiles[id].t.style.visibility = 'hidden';
    } else { bar.style.display = 'flex'; foot.style.display = 'flex'; paper.style.display = 'block'; vig.style.display = 'block'; }
    const c = s.cursor;
    if (c && c.vis > 0.001) {
      cursor.style.display = 'block'; cursor.style.opacity = Math.min(1, c.vis).toFixed(4);
      cursor.style.transform = `translate(${c.x.toFixed(3)}px,${c.y.toFixed(3)}px) rotate(${(c.rot || 0).toFixed(3)}deg) scale(${(c.sx || 1).toFixed(4)},${(c.sy || 1).toFixed(4)})`;
      const lift = c.lift == null ? 1 : c.lift;
      csh.setAttribute('transform', `translate(${(1.5 * lift).toFixed(2)} ${(4 * lift).toFixed(2)})`);
    } else cursor.style.display = 'none';
  };
  window.visibleStrings = function () {
    const out = [];
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const n = walk.currentNode, p = n.parentElement, v = n.nodeValue.trim();
      if (!v || !p || p.closest('script,style')) continue;
      const cs = getComputedStyle(p);
      if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      out.push(v);
    }
    return out;
  };
  window.ready = document.fonts.ready.then(() => Promise.all(['400 16px Geist', '500 12px "Geist Mono"', '400 40px Fraunces'].map(f => document.fonts.load(f))));
})();

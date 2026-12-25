/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Scenes: screens designed in layers (tamakit/scenes.py, docs/SCENES.md). The screen is drawn as the emulator shows
   it (the 32 x 16 dots and the eight menu icons). Layers are listed top first; drag one on the screen to move it, the
   order decides what is in front. Each layer can be animated (pictures it cycles through) and moved a little every
   frame. The build merges every frame into whole-screen pictures: the cost shown is the engine's own count. */
const SCN = { sel: 0, layer: 0, f: 0, cell: 0, play: null, cost: {}, costT: null };
const scnMod = () => mod('scenes')?.params || { scenes: [] };
const scnList = () => scnMod().scenes || [];
function scnFrame(sc, f) {                 // same rules as tamakit/scenes.py frame()
  const px = Array.from({ length: 16 }, () => Array(32).fill(false));
  (sc.layers || []).forEach(L => {
    if (L.hidden) return;
    const pics = L.frames && L.frames.length ? L.frames : [L.rows]; const rows = pics[f % pics.length] || [];
    const [dx, dy] = L.move || [0, 0]; const x0 = (L.x || 0) + dx * f, y0 = (L.y || 0) + dy * f;
    rows.forEach((r, y) => [...r].forEach((ch, x) => {
      let X = x0 + x, Y = y0 + y; if (L.wrap) { X = ((X % 32) + 32) % 32; Y = ((Y % 16) + 16) % 16; }
      if (X < 0 || X > 31 || Y < 0 || Y > 15) return;
      if (ch === '#') px[Y][X] = true; else if (L.opaque) px[Y][X] = false;
    }));
  });
  return px.map(r => r.map(v => v ? '#' : '.').join(''));
}
const scnSize = rows => { const w = Math.max(...rows.map(r => r.length)), hh = rows.length; return w <= 8 && hh <= 8 ? 'small' : w <= 16 && hh <= 16 ? 'medium' : w <= 32 && hh <= 16 ? 'large' : 'too big'; };
const blank = (w, hh) => Array.from({ length: hh }, () => '.'.repeat(w));
function scnSet(fn, quiet) {
  commit(p => { ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); const m = ensureMod(p, 'scenes', { scenes: [] }); m.params.scenes = m.params.scenes || []; fn(m.params, p); }, quiet);
  scnCost();
}
function scnCost() {
  clearTimeout(SCN.costT);
  SCN.costT = setTimeout(async () => {
    const sc = scnList()[SCN.sel]; if (!sc) return;
    try { const r = await api('scenes/cost', { base: base(), scene: sc }); SCN.cost[sc.name] = r; } catch (e) { SCN.cost[sc.name] = { ok: false, error: e.message }; }
    const el = document.getElementById('scn-cost'); if (el) el.replaceWith(scnCostLine(sc));
  }, 300);
}
function scnCostLine(sc) {
  const r = SCN.cost[sc.name];
  return h('div', { id: 'scn-cost', class: r && r.ok === false ? 'err' : 'muted' }, !r ? '…' : r.ok === false ? r.error
    : `In the ROM: ${r.frames} frame${r.frames > 1 ? 's' : ''}, about ${r.words} words: ${r.pieces} distinct pieces of 4 × 8 dots (${4 * r.pieces} words, 64 pieces fit a page), ${r.drawing} words drawing them, ${r.code} words of code. Repeated tiles are almost free.`);
}
function scenesView() {
  const list = scnList(); SCN.sel = Math.min(SCN.sel, Math.max(0, list.length - 1));
  const sc = list[SCN.sel];
  const out = [h('h2', {}, 'Scenes'),
    h('p', { class: 'lead' }, 'Design whole screens in layers, the way the emulator shows them: a sea before hatching, a party, a menu picture. Drag a layer on the screen to move it; the order of the list is front to back. A scene plays until a button is pressed.'),
    h('div', { class: 'tools' }, list.map((s, i) => h('button', { class: i === SCN.sel ? 'on' : '', onclick: () => { SCN.sel = i; SCN.layer = 0; SCN.f = 0; render(); } }, s.name)),
      h('button', { id: 'scn-new', onclick: () => { let k = 1; while (list.some(s => s.name === 'scene' + k)) k++;
        scnSet(q => q.scenes.push({ name: 'scene' + k, frames: 2, hold: 8, layers: [{ name: 'background', rows: blank(32, 16) }] })); SCN.sel = list.length; SCN.layer = 0; render(); } }, '+ New scene'))];
  const bud = scnMod().budget || {};
  out.push(h('div', { class: 'tools', id: 'scn-budget' }, h('span', { class: 'muted' }, 'Tile budget for this project (pictures the layers may use):'),
    ['small', 'medium', 'large'].map(k => h('label', {}, ` ${k} (${{ small: '8 × 8', medium: '16 × 16', large: '32 × 16' }[k]}) `,
      h('input', { type: 'number', min: 0, max: 64, value: bud[k] ?? '', placeholder: 'any', style: 'width:4.5em', onchange: e => scnSet(q => { q.budget = q.budget || {}; if (e.target.value === '') delete q.budget[k]; else q.budget[k] = +e.target.value; if (!Object.keys(q.budget).length) delete q.budget; }) }))),
    scnBudgetUse()));
  if (!sc) { out.push(h('p', { class: 'muted' }, 'No scenes yet.')); return out.concat(behindPanel(), clockPanel(), calendarPanel()); }
  out.push(scnEditor(sc));
  return out.concat(backgroundsPanel(), behindPanel(), clockPanel(), calendarPanel());
}
function scnBudgetUse() {
  const used = { small: new Set(), medium: new Set(), large: new Set() };
  for (const s of scnList()) for (const L of s.layers || []) for (const pic of (L.frames && L.frames.length ? L.frames : [L.rows])) { const k = scnSize(pic); if (used[k]) used[k].add(pic.join('/')); }
  const bud = scnMod().budget || {};
  return h('span', { class: 'muted', id: 'scn-used' }, ' used: ' + ['small', 'medium', 'large'].map(k => `${used[k].size}${bud[k] != null ? '/' + bud[k] : ''} ${k}` + (bud[k] != null && used[k].size > bud[k] ? ' ✗' : '')).join(', '));
}
function scnEditor(sc) {
  const i = SCN.sel, n = sc.frames || 1; SCN.f = Math.min(SCN.f, n - 1);
  const L = sc.layers[SCN.layer] || sc.layers[0]; if (!sc.layers[SCN.layer]) SCN.layer = 0;
  const set = (fn, quiet) => scnSet(q => fn(q.scenes[i]), quiet);
  const setL = (fn, quiet) => set(s => fn(s.layers[SCN.layer]), quiet);
  // the screen, as the emulator shows it: icons above and below, 32 x 16 dots
  const S = 14, cv = h('canvas', { class: 'lcd scn-screen', id: 'scn-screen', style: 'cursor:move;touch-action:none' });
  const paint = () => { paintLcd(cv, scnFrame(sc, SCN.f), S);
    const g = cv.getContext('2d'); const l = sc.layers[SCN.layer]; if (!l || l.hidden) return;
    const pic = (l.frames && l.frames.length ? l.frames : [l.rows])[SCN.f % (l.frames?.length || 1)];
    const [dx, dy] = l.move || [0, 0]; g.strokeStyle = 'rgba(220,60,60,.8)'; g.setLineDash([4, 3]); g.lineWidth = 2;
    g.strokeRect(((l.x || 0) + dx * SCN.f) * S, ((l.y || 0) + dy * SCN.f) * S, Math.max(...pic.map(r => r.length)) * S, pic.length * S); };
  paint();
  let drag = null;
  cv.addEventListener('pointerdown', e => { const b = cv.getBoundingClientRect(); const X = Math.floor((e.clientX - b.left) / b.width * 32), Y = Math.floor((e.clientY - b.top) / b.height * 16);
    // pick the front-most layer with a dot here (else keep the selected one)
    const hit = sc.layers.map((l, k) => k).reverse().find(k => { const l = sc.layers[k]; if (l.hidden) return false; const pic = (l.frames && l.frames.length ? l.frames : [l.rows])[SCN.f % (l.frames?.length || 1)]; const [dx, dy] = l.move || [0, 0];
      const x = X - (l.x || 0) - dx * SCN.f, y = Y - (l.y || 0) - dy * SCN.f; return pic[y]?.[x] === '#' || (l.opaque && y >= 0 && y < pic.length && x >= 0 && x < pic[0].length); });
    if (hit != null && hit !== SCN.layer) { SCN.layer = hit; }
    drag = { X, Y, x: sc.layers[SCN.layer].x || 0, y: sc.layers[SCN.layer].y || 0 }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener('pointermove', e => { if (!drag) return; const b = cv.getBoundingClientRect(); const X = Math.floor((e.clientX - b.left) / b.width * 32), Y = Math.floor((e.clientY - b.top) / b.height * 16);
    const l = sc.layers[SCN.layer]; l.x = drag.x + X - drag.X; l.y = drag.y + Y - drag.Y; paint(); });
  cv.addEventListener('pointerup', () => { if (!drag) return; const l = sc.layers[SCN.layer]; const nx = l.x, ny = l.y; l.x = drag.x; l.y = drag.y; drag = null;
    if (nx !== l.x || ny !== l.y) setL(q => { q.x = nx; q.y = ny; }); else render(); });
  const icons = row => h('div', { class: 'liveicons' }, ICONS.slice(row * 4, row * 4 + 4).map((t, k) => h('span', { class: 'icon' }, liveIcon(row * 4 + k))));
  const playB = h('button', { id: 'scn-play', onclick: () => { if (SCN.play) { clearInterval(SCN.play); SCN.play = null; playB.textContent = '▶ Play'; return; }
    playB.textContent = '■ Stop'; SCN.play = setInterval(() => { if (!document.getElementById('scn-screen')) { clearInterval(SCN.play); SCN.play = null; return; } SCN.f = (SCN.f + 1) % n; paint(); fl.textContent = `frame ${SCN.f + 1} of ${n}`; }, Math.max(60, (sc.hold || 8) * 27)); } }, SCN.play ? '■ Stop' : '▶ Play');
  const fl = h('span', { class: 'mono' }, `frame ${SCN.f + 1} of ${n}`);
  const screen = h('div', { class: 'scn-left' }, h('div', { class: 'liveframe' }, icons(0), cv, icons(1)),
    h('div', { class: 'tools' }, h('button', { class: 'small', onclick: () => { SCN.f = (SCN.f + n - 1) % n; render(); } }, '◀'), fl, h('button', { class: 'small', onclick: () => { SCN.f = (SCN.f + 1) % n; render(); } }, '▶'), playB),
    h('div', { class: 'tools' }, h('label', {}, 'Frames ', h('input', { type: 'number', min: 1, max: 16, value: n, style: 'width:4em', onchange: e => set(s => { s.frames = Math.max(1, Math.min(16, +e.target.value)); }) })),
      h('label', {}, ' each shown for ', h('input', { type: 'number', min: 1, max: 255, value: sc.hold || 8, style: 'width:4.5em', onchange: e => set(s => { s.hold = Math.max(1, Math.min(255, +e.target.value)); }) }), ' ticks (27 ms)'),
      h('label', {}, h('input', { type: 'checkbox', checked: !!sc.once, onchange: e => set(s => { if (e.target.checked) s.once = true; else delete s.once; }) }), ' play once')),
    h('div', { class: 'tools' }, h('label', {}, 'Name ', h('input', { value: sc.name, style: 'width:9em', onchange: e => { const v = e.target.value.trim(); if (!/^[A-Za-z_][A-Za-z0-9_]{0,11}$/.test(v) || scnList().some((s, k) => k !== i && s.name === v)) { toast('a name: letters, digits, _ (at most 12), not used by another scene'); e.target.value = sc.name; return; }
        const old = sc.name; set(s => { s.name = v; }); commit(p => { const gm = p.modules.find(m => m.use === 'game_menu'); if (gm?.params?.games) gm.params.games = gm.params.games.map(g => g === 'MG_' + old ? 'MG_' + v : g); }, true); } })),
      h('label', {}, h('input', { type: 'checkbox', id: 'scn-menu', checked: !!mod('game_menu')?.params?.games?.includes('MG_' + sc.name), onchange: e => scnMenu(sc, e.target.checked) }), ' show it from the game menu'),
      h('button', { class: 'small', onclick: () => { if (!confirm(`Remove the scene ${sc.name}?`)) return; scnMenu(sc, false); scnSet(q => { q.scenes.splice(i, 1); }); SCN.sel = 0; render(); } }, 'Remove scene')),
    scnCostLine(sc));
  // layers, front first
  const order = sc.layers.map((l, k) => k).reverse();
  const layers = h('div', { class: 'scn-layers' }, h('h3', {}, 'Layers (front first)'),
    order.map(k => { const l = sc.layers[k]; const pic = (l.frames && l.frames.length ? l.frames : [l.rows])[0];
      return h('div', { class: 'scn-layer' + (k === SCN.layer ? ' on' : ''), 'data-k': k, onclick: e => { if (e.target.tagName === 'BUTTON' || e.target.tagName === 'INPUT') return; SCN.layer = k; render(); } },
        lcdCanvas(pic, 2), h('span', {}, l.name || 'layer ' + (k + 1), h('small', { class: 'muted' }, ` ${scnSize(pic)}${l.frames?.length > 1 ? `, ${l.frames.length} pictures` : ''}`)),
        h('button', { class: 'small', title: 'further front', disabled: k === sc.layers.length - 1, onclick: () => { set(s => { const [x] = s.layers.splice(k, 1); s.layers.splice(k + 1, 0, x); }); SCN.layer = k + 1; } }, '▲'),
        h('button', { class: 'small', title: 'further back', disabled: k === 0, onclick: () => { set(s => { const [x] = s.layers.splice(k, 1); s.layers.splice(k - 1, 0, x); }); SCN.layer = k - 1; } }, '▼'),
        h('button', { class: 'small', title: l.hidden ? 'show' : 'hide', onclick: () => set(s => { if (s.layers[k].hidden) delete s.layers[k].hidden; else s.layers[k].hidden = true; }) }, l.hidden ? '◌' : '●'),
        h('button', { class: 'small', title: 'remove', onclick: () => { if (sc.layers.length < 2) { toast('a scene keeps at least one layer'); return; } set(s => s.layers.splice(k, 1)); SCN.layer = 0; } }, '✕')); }),
    h('div', { class: 'tools' }, h('span', { class: 'muted' }, 'Add a layer:'),
      [['small', 8, 8], ['medium', 16, 16], ['large', 32, 16]].map(([t, w, hh]) => h('button', { class: 'small', onclick: () => { set(s => s.layers.push({ name: `${t} ${s.layers.length + 1}`, rows: blank(w, hh), x: 0, y: 0 })); SCN.layer = sc.layers.length - 1; render(); } }, `${t} ${w} × ${hh}`)),
      S_poseButton(sc, set)),
    h('p', { class: 'muted' }, 'Paste or drop a picture to put it in the selected layer (8 × 8, 16 × 16 or 32 × 16, at any scale).'));
  const pics = L.frames && L.frames.length ? L.frames : [L.rows]; SCN.cell = Math.min(SCN.cell, pics.length - 1);
  const ed = scnPixelEditor(pics[SCN.cell], rows => setL(l => { if (l.frames && l.frames.length) l.frames[SCN.cell] = rows; else l.rows = rows; }));
  gfxTarget({ sizes: [{ w: 8, h: 8, label: 'small layer' }, { w: 16, h: 16, label: 'medium layer' }, { w: 32, h: 16, label: 'large layer' }].map(s => Object.assign(s, { apply: rows => setL(l => { if (l.frames && l.frames.length) l.frames[SCN.cell] = rows; else l.rows = rows; }) })) });
  const num = (v, on, lo = -64, hi = 64) => h('input', { type: 'number', min: lo, max: hi, value: v, style: 'width:4.5em', onchange: e => on(Math.max(lo, Math.min(hi, +e.target.value))) });
  const props = h('div', { class: 'scn-props' }, h('h3', {}, 'Selected layer'),
    h('div', { class: 'tools' }, h('label', {}, 'Name ', h('input', { value: L.name || '', style: 'width:9em', onchange: e => setL(l => { l.name = e.target.value; }, true) })),
      h('label', {}, ' x ', num(L.x || 0, v => setL(l => { l.x = v; }))), h('label', {}, ' y ', num(L.y || 0, v => setL(l => { l.y = v; })))),
    h('div', { class: 'tools' }, h('label', { title: 'how far it moves every frame' }, 'Moves each frame: x ', num((L.move || [0, 0])[0], v => setL(l => { l.move = [v, (l.move || [0, 0])[1]]; if (!l.move[0] && !l.move[1]) delete l.move; }), -31, 31)),
      h('label', {}, ' y ', num((L.move || [0, 0])[1], v => setL(l => { l.move = [(l.move || [0, 0])[0], v]; if (!l.move[0] && !l.move[1]) delete l.move; }), -15, 15)),
      h('label', { title: 'what goes off one edge comes back at the other' }, h('input', { type: 'checkbox', checked: !!L.wrap, onchange: e => setL(l => { if (e.target.checked) l.wrap = true; else delete l.wrap; }) }), ' wraps round'),
      h('label', { title: 'its light dots hide what is behind it' }, h('input', { type: 'checkbox', checked: !!L.opaque, onchange: e => setL(l => { if (e.target.checked) l.opaque = true; else delete l.opaque; }) }), ' solid')),
    h('div', { class: 'tools' }, h('span', { class: 'muted' }, 'Pictures it cycles through:'),
      pics.map((p, k) => h('span', { class: 'gl' + (k === SCN.cell ? ' on' : ''), onclick: () => { SCN.cell = k; render(); } }, lcdCanvas(p, 2))),
      h('button', { class: 'small', title: 'add a copy of this picture: the layer then changes picture every frame', onclick: () => { setL(l => { const f = l.frames && l.frames.length ? l.frames : [l.rows]; f.splice(SCN.cell + 1, 0, f[SCN.cell].slice()); l.frames = f; l.rows = f[0]; }); SCN.cell++; } }, '+ picture'),
      pics.length > 1 ? h('button', { class: 'small', onclick: () => { setL(l => { l.frames.splice(SCN.cell, 1); l.rows = l.frames[0]; if (l.frames.length < 2) delete l.frames; }); SCN.cell = Math.max(0, SCN.cell - 1); } }, '− picture') : null),
    ed, tilePanel(L, pics, setL));
  return h('div', { class: 'scn-wrap' }, screen, h('div', { class: 'scn-right' }, layers, props));
}
function S_poseButton(sc, set) {
  if (!S.roster) return null;
  const sel = h('select', { class: 'small', onchange: e => { const [c, k] = e.target.value.split(':').map(Number); if (isNaN(c)) return;
    const fr = framesOf(c)[k]; const rows = typeof fr === 'string' ? Array.from({ length: 16 }, (_, y) => fr.slice(y * 16, y * 16 + 16)) : fr;
    set(s => s.layers.push({ name: `${charName(c)} ${k}`, rows: rows.slice(), x: 8, y: 0 })); SCN.layer = sc.layers.length - 1; render(); } },
    h('option', { value: '' }, 'a character pose …'), charIds().flatMap(c => (framesOf(c) || []).map((_, k) => h('option', { value: `${c}:${k}` }, `${charName(c)} pose ${k}`))));
  return sel;
}
function scnPixelEditor(rows, save) {
  const w = Math.max(...rows.map(r => r.length)), hh = rows.length, S = Math.max(6, Math.min(16, Math.floor(320 / w)));
  const cv = lcdCanvas(rows, S); cv.style.cursor = 'crosshair'; cv.id = 'scn-pixels';
  let cur = rows.map(r => r.padEnd(w, '.')), paintV = null;
  const at = e => { const b = cv.getBoundingClientRect(); return [Math.floor((e.clientX - b.left) / b.width * w), Math.floor((e.clientY - b.top) / b.height * hh)]; };
  const put = (x, y) => { if (x < 0 || y < 0 || x >= w || y >= hh) return; const r = [...cur[y]]; r[x] = paintV; cur[y] = r.join(''); paintLcd(cv, cur, S); };
  let last = null;
  const line = (a, b) => { const n = Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]), 1);        // every dot between two samples
    for (let k = 0; k <= n; k++) put(Math.round(a[0] + (b[0] - a[0]) * k / n), Math.round(a[1] + (b[1] - a[1]) * k / n)); };
  cv.addEventListener('pointerdown', e => { const [x, y] = at(e); paintV = cur[y]?.[x] === '#' ? '.' : '#'; put(x, y); last = [x, y]; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener('pointermove', e => { if (!paintV) return; const p = at(e); line(last, p); last = p; });
  cv.addEventListener('pointerup', () => { if (paintV) { paintV = null; save(cur.slice()); } });
  const resize = (nw, nh) => save(Array.from({ length: nh }, (_, y) => ((cur[y] || '') + '.'.repeat(64)).slice(0, nw)));
  return h('div', {}, h('div', { class: 'tools' }, h('span', { class: 'muted' }, `Draw (click or drag) · ${w} × ${hh} · size`),
    [[8, 8], [16, 16], [32, 16], [16, 8], [32, 8]].map(([a, b]) => h('button', { class: 'small' + (a === w && b === hh ? ' on' : ''), onclick: () => resize(a, b) }, `${a}×${b}`)),
    h('button', { class: 'small', onclick: () => save(cur.map(r => [...r].reverse().join(''))) }, 'mirror'),
    h('button', { class: 'small', onclick: () => save(cur.map(r => '.'.repeat(r.length))) }, 'clear')), cv);
}
function scnMenu(sc, on) {
  commit(p => {
    if (on) { ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); const gm = ensureMod(p, 'game_menu', {}); gm.params.games = gm.params.games || []; gm.params.names = gm.params.names || [];
      if (!gm.params.games.includes('MG_' + sc.name)) { gm.params.games.push('MG_' + sc.name); gm.params.names.push((sc.title || sc.name).toUpperCase().replace(/[^A-Z0-9 ]/g, '').slice(0, 5) || 'SCENE'); } }
    else { const gm = p.modules.find(m => m.use === 'game_menu'); if (!gm?.params?.games) return; const k = gm.params.games.indexOf('MG_' + sc.name); if (k < 0) return;
      gm.params.games.splice(k, 1); gm.params.names?.splice(k, 1); }
  });
}

// how many eggs the project has (eggs module, or the two-edition modules) and their names
const eggCount = () => mod('eggs')?.params?.eggs?.length || (mod('two_eggs') || mod('p2_two_eggs') ? 2 : 1);
const eggName = x => mod('eggs')?.params?.eggs?.['ABCD'.indexOf(x)]?.name || `egg ${x}`;
// ---- main-screen backgrounds: the first whose time / special day holds is drawn behind the pet
function backgroundsPanel() {
  const bgs = scnMod().backgrounds || [], names = scnList().map(s => s.name), evs = (mod('calendar')?.params?.events || []).map(e => e.name);
  const setB = fn => commit(p => { ensureMod(p, 'rules', { vars: {}, rules: [] }); const m = ensureMod(p, 'scenes', { scenes: [] }); m.params.backgrounds = m.params.backgrounds || []; fn(m.params.backgrounds); if (!m.params.backgrounds.length) delete m.params.backgrounds; });
  const row = (g, i) => {
    const kind = g.hint_for ? 'hint' : g.egg ? 'egg' : g.special_day ? 'day' : g.hours ? 'hours' : 'always';
    const secs = (mod('secrets')?.params?.secrets || []).filter(x => x.name && (x.conditions || []).some(c => ['button_code', 'previous_pet', 'generations_reached', 'streak', 'egg'].includes(c.type))).map(x => x.name);
    const hr = (v, on) => h('input', { type: 'number', min: 0, max: 23, value: v, style: 'width:4em', onchange: e => on(Math.max(0, Math.min(23, +e.target.value))) });
    return h('div', { class: 'tools bgrow' }, h('select', { onchange: e => setB(a => { a[i].scene = e.target.value; }) }, names.map(n => h('option', { value: n, selected: g.scene === n }, n))),
      h('select', { onchange: e => setB(a => { const v = e.target.value; for (const k of ['hours', 'special_day', 'egg', 'hint_for']) delete a[i][k]; if (v === 'hours') a[i].hours = [6, 20]; if (v === 'day') a[i].special_day = evs[0]; if (v === 'always') a[i].hours = [0, 24]; if (v === 'egg') a[i].egg = true; if (v === 'hint') { a[i].egg = true; a[i].hint_for = secs[0]; } }) },
        h('option', { value: 'always', selected: kind === 'hours' && g.hours[0] === 0 && g.hours[1] === 24 }, 'all day'), h('option', { value: 'hours', selected: kind === 'hours' && !(g.hours[0] === 0 && g.hours[1] === 24) }, 'between hours'),
        evs.length ? h('option', { value: 'day', selected: kind === 'day' }, 'on a special day') : null,
        h('option', { value: 'egg', selected: kind === 'egg' }, 'in place of the egg'),
        secs.length ? h('option', { value: 'hint', selected: kind === 'hint' }, 'in place of the egg, once a secret is on its way') : null),
      kind === 'egg' && eggCount() > 1 ? h('select', { class: 'bg-egg', onchange: e => setB(a => { a[i].egg = e.target.value === 'all' ? true : e.target.value; }) },
        h('option', { value: 'all', selected: g.egg === true }, 'every egg'), 'ABCD'.slice(0, eggCount()).split('').map(x => h('option', { value: x, selected: g.egg === x }, eggName(x)))) : null,
      kind === 'hint' ? h('select', { onchange: e => setB(a => { a[i].hint_for = e.target.value; }) }, secs.map(n => h('option', { value: n, selected: g.hint_for === n }, n))) : null,
      kind === 'hours' && !(g.hours[0] === 0 && g.hours[1] === 24) ? h('span', {}, ' from ', hr(g.hours[0], v => setB(a => { a[i].hours[0] = v; })), ':00 to ', hr(g.hours[1], v => setB(a => { a[i].hours[1] = v; })), ':00') : null,
      kind === 'day' ? h('select', { onchange: e => setB(a => { a[i].special_day = e.target.value; }) }, evs.map(n => h('option', { value: n, selected: g.special_day === n }, n))) : null,
      h('label', {}, h('input', { type: 'checkbox', checked: g.egg ? g.pet === true : g.pet !== false, onchange: e => setB(a => { if (a[i].egg) { if (e.target.checked) a[i].pet = true; else delete a[i].pet; } else { if (e.target.checked) delete a[i].pet; else a[i].pet = false; } }) }), g.egg ? ' egg in front' : ' pet in front'),
      i > 0 ? h('button', { class: 'small', title: 'checked earlier', onclick: () => setB(a => { const [x] = a.splice(i, 1); a.splice(i - 1, 0, x); }) }, '↑') : null,
      h('button', { class: 'small', onclick: () => setB(a => a.splice(i, 1)) }, '✕'));
  };
  return [h('h3', {}, 'Main screen backgrounds'),
    h('p', { class: 'muted' }, 'A scene drawn behind the pet on the main screen: by the time of day, on a special day (calendar below), or in place of the egg — and another one once a secret is on its way (its code pressed on the egg, the previous pet …). The first in the list that holds is shown; it plays about 4 frames a second.'),
    ...bgs.map(row),
    names.length ? h('div', { class: 'tools' }, h('button', { id: 'bg-add', onclick: () => setB(a => a.push({ scene: names[SCN.sel] || names[0], hours: [6, 20] })) }, '+ Background')) : null];
}
// ---- calendar: start date, special days, the set-the-date screen in the game menu
function calendarPanel() {
  const c = mod('calendar'), P = c?.params;
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const setC = fn => commit(p => { ensureMod(p, 'rules', { vars: {}, rules: [] }); ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); const m = ensureMod(p, 'calendar', { start: [1, 1], events: [] }); fn(m.params, p); });
  const out = [h('h3', {}, 'Calendar and special days'),
    h('p', { class: 'muted' }, 'The toy keeps no date: this adds one (moved on at midnight) and a "set the date" screen in the game menu (A month, B day, C done). Special days can show a background, and secrets can depend on them.')];
  if (!c) return out.concat(h('button', { id: 'cal-add', onclick: () => setC(q => { q.start = [1, 1]; }) }, 'Add a calendar'));
  const date = (m, d, on) => [h('select', { onchange: e => on(+e.target.value, d) }, MONTHS.map((t, k) => h('option', { value: k + 1, selected: m === k + 1 }, t))),
    h('input', { type: 'number', min: 1, max: 31, value: d, style: 'width:4em', onchange: e => on(m, Math.max(1, Math.min(31, +e.target.value))) })];
  out.push(h('div', { class: 'tools' }, 'Date at power-on: ', ...date(P.start[0], P.start[1], (m, d) => setC(q => { q.start = [m, d]; }))),
    h('div', { class: 'tools' }, h('label', {}, h('input', { type: 'checkbox', id: 'cal-menu', checked: !!mod('game_menu')?.params?.games?.includes('MG_date'), onchange: e => commit(p => {
      const gm = ensureMod(p, 'game_menu', {}); gm.params.games = gm.params.games || []; gm.params.names = gm.params.names || []; const k = gm.params.games.indexOf('MG_date');
      if (e.target.checked && k < 0) { gm.params.games.push('MG_date'); gm.params.names.push('DATE'); } if (!e.target.checked && k >= 0) { gm.params.games.splice(k, 1); gm.params.names.splice(k, 1); } }) }), ' "set the date" in the game menu')),
    ...(P.events || []).map((e, i) => h('div', { class: 'tools' }, h('input', { value: e.name, style: 'width:9em', onchange: ev => { const v = ev.target.value.trim().replace(/\W+/g, '_'); if (!/^[A-Za-z_]\w*$/.test(v)) return; setC(q => { q.events[i].name = v; }); } }),
      ...date(e.month, e.day, (m, d) => setC(q => { q.events[i].month = m; q.events[i].day = d; })), h('button', { class: 'small', onclick: () => setC(q => q.events.splice(i, 1)) }, '✕'))),
    h('div', { class: 'tools' }, h('button', { id: 'cal-day', onclick: () => setC(q => { q.events = q.events || []; let k = 1; while (q.events.some(e => e.name === 'day' + k)) k++; q.events.push({ name: k === 1 && !q.events.length ? 'birthday' : 'day' + k, month: 1, day: 1 }); }) }, '+ Special day'),
      h('button', { onclick: () => commit(p => { p.modules.splice(p.modules.findIndex(m => m.use === 'calendar'), 1); const gm = p.modules.find(m => m.use === 'game_menu'); const k = gm?.params?.games?.indexOf('MG_date'); if (k >= 0) { gm.params.games.splice(k, 1); gm.params.names.splice(k, 1); } }) }, 'Remove the calendar')));
  return out;
}

// ---- paint with tiles: 8 x 8 tiles stamped on the 8 x 8 grid. The ROM stores each 4 x 8 piece once and draws a
// piece again for one word, so a screen of repeated tiles (like the stock night shading) costs very little.
const TIL = { sel: 0 };
const TILE_PRESETS = [['dither', '#.#.#.#./.#.#.#.#'], ['light', '#...#.../......../..#...#./........'], ['dark', '###.###./#.#.#.#./.###.###/#.#.#.#.'],
  ['stripes', '########/......../......../........'], ['bricks', '########/#...#.../#...#.../#...#.../########/..#...#./..#...#./..#...#.'],
  ['waves', '..##..../.#..#.../#....#../......##'], ['dots', '......../..#...../......../......#.'], ['solid', '########']]
  .map(([n, p]) => { const r = p.split('/'); return { name: n, rows: Array.from({ length: 8 }, (_, y) => r[y % r.length]) }; });
const tileSet = () => scnMod().tiles || TILE_PRESETS;
function tilePanel(L, pics, setL) {
  const tiles = tileSet(); TIL.sel = Math.min(TIL.sel, tiles.length - 1);
  const t = tiles[TIL.sel], rows = pics[SCN.cell];
  const w = Math.max(...rows.map(r => r.length)), hh = rows.length;
  const stamp = (cur, cx, cy) => cur.map((r, y) => (y < cy * 8 || y >= cy * 8 + 8) ? r : [...r].map((ch, x) => (x < cx * 8 || x >= cx * 8 + 8) ? ch : t.rows[y - cy * 8][x - cx * 8]).join(''));
  const save = rows2 => setL(l => { if (l.frames && l.frames.length) l.frames[SCN.cell] = rows2; else l.rows = rows2; });
  const setTiles = fn => scnSet(q => { q.tiles = q.tiles || JSON.parse(JSON.stringify(TILE_PRESETS)); fn(q.tiles); });
  // the layer on its tile grid: click (or drag across) cells to stamp the chosen tile
  const S2 = 10, cv = lcdCanvas(rows, S2); cv.id = 'tile-grid'; cv.style.cursor = 'copy';
  const grid = () => { const g = cv.getContext('2d'); g.strokeStyle = 'rgba(200,60,60,.45)'; g.lineWidth = 1;
    for (let x = 0; x <= w; x += 8) { g.beginPath(); g.moveTo(x * S2 + .5, 0); g.lineTo(x * S2 + .5, hh * S2); g.stroke(); }
    for (let y = 0; y <= hh; y += 8) { g.beginPath(); g.moveTo(0, y * S2 + .5); g.lineTo(w * S2, y * S2 + .5); g.stroke(); } };
  grid();
  let cur = rows.slice(), down = false;
  const at = e => { const b = cv.getBoundingClientRect(); return [Math.floor((e.clientX - b.left) / b.width * w / 8), Math.floor((e.clientY - b.top) / b.height * hh / 8)]; };
  const put = e => { const [cx, cy] = at(e); if (cx < 0 || cy < 0 || cx * 8 >= w || cy * 8 >= hh) return; cur = stamp(cur, cx, cy); paintLcd(cv, cur, S2); grid(); };
  cv.addEventListener('pointerdown', e => { down = true; put(e); cv.setPointerCapture(e.pointerId); });
  cv.addEventListener('pointermove', e => { if (down) put(e); });
  cv.addEventListener('pointerup', () => { if (down) { down = false; save(cur.slice()); } });
  return h('div', { class: 'tilepanel' }, h('h3', {}, 'Paint with tiles'),
    h('p', { class: 'muted' }, 'Pick a tile, then click or drag on the grid. Repeated tiles cost almost nothing: the ROM keeps each 4 × 8 piece once (the game shades the screen at night the same way).'),
    h('div', { class: 'tools', id: 'tile-row' }, tiles.map((x, k) => h('span', { class: 'gl' + (k === TIL.sel ? ' on' : ''), title: x.name, onclick: () => { TIL.sel = k; render(); } }, lcdCanvas(x.rows, 3), h('small', {}, ' ' + x.name))),
      h('button', { class: 'small', onclick: () => setTiles(a => a.push({ name: 'tile ' + (a.length + 1), rows: Array(8).fill('........') })) }, '+ tile')),
    h('div', { class: 'tools' }, h('button', { id: 'tile-fill', onclick: () => { let r = rows.slice(); for (let cy = 0; cy * 8 < hh; cy++) for (let cx = 0; cx * 8 < w; cx++) r = stamp(r, cx, cy); save(r); } }, 'Fill the layer with ' + t.name),
      h('button', { onclick: () => save(rows.map(r => '.'.repeat(r.length))) }, 'Clear the layer')),
    cv,
    h('details', {}, h('summary', {}, `Edit the tile “${t.name}”`), scnPixelEditor(t.rows, r => setTiles(a => { a[TIL.sel] = { name: a[TIL.sel].name, rows: r.map(x => x.slice(0, 8).padEnd(8, '.')).slice(0, 8) }; }))));
}

// ---- the clock screen: 12-hour (with AM / PM, as the toy) or 24-hour (module clock; P1 and P2)
const STOCK_BAR = [['...', '...', '#..', '.#.', '..#', '.#.', '#..', '...'], ['...', '...', '#..', '##.', '###', '##.', '#..', '...']];
function barDots(g, save) {          // a 3 x 8 picture: click a dot to turn it on or off
  const cv = lcdCanvas(g, 12); cv.style.cursor = 'pointer'; cv.classList.add('bar-pic');
  cv.addEventListener('click', e => { const r = cv.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / r.width * 3), y = Math.floor((e.clientY - r.top) / r.height * 8);
    save(g.map((row, yy) => yy !== y ? row : [...row].map((c, xx) => xx === x ? (c === '#' ? '.' : '#') : c).join(''))); });
  return cv;
}
function clockPanel() {
  const cm = mod('clock')?.params || {}, setClk = fn => commit(p => { const m = ensureMod(p, 'clock', { hours: 12, shift: 0 }); fn(m.params);
    if (m.params.hours === 24 && !p.modules.some(x => x.use === 'no_lcd_test')) addModule(p, 'no_lcd_test', {});
    const q = m.params; if (q.hours !== 24 && !q.shift && (q.row || 'top') === 'top' && (q.bar || 'stock') === 'stock') p.modules.splice(p.modules.indexOf(m), 1); });
  const on = cm.hours === 24, names = scnList().map(x => x.name), cs = scnMod().clock || '';
  const bar = cm.bar || 'stock', kind = Array.isArray(bar) ? 'own' : bar;
  return [h('h3', {}, 'Clock'),
    h('div', { class: 'tools' }, h('label', {}, h('input', { type: 'radio', name: 'clock-h', checked: !on, onchange: () => setClk(q => { q.hours = 12; }) }), ' 12-hour with AM / PM (as the toy)'),
      h('label', {}, h('input', { type: 'radio', name: 'clock-h', id: 'clock-24', checked: on, onchange: () => setClk(q => { q.hours = 24; }) }), ' 24-hour (0-23, no AM / PM)')),
    h('div', { class: 'tools' },
      h('label', {}, 'The time in the ', h('select', { id: 'clock-row', onchange: e => setClk(q => { q.row = e.target.value; }) },
        h('option', { value: 'top', selected: (cm.row || 'top') === 'top' }, 'top half (as the toy)'), h('option', { value: 'bottom', selected: cm.row === 'bottom' }, 'bottom half'))),
      h('label', {}, ' moved ', h('input', { type: 'number', id: 'clock-shift', min: -2, max: 2, value: cm.shift || 0, style: 'width:4em', onchange: e => setClk(q => { q.shift = Math.max(-2, Math.min(2, +e.target.value)); }) }), ' columns')),
    h('div', { class: 'tools' }, 'Seconds bar (the five marks that fill over ten seconds): ',
      h('select', { id: 'clock-bar', onchange: e => setClk(q => { const v = e.target.value; q.bar = v === 'own' ? JSON.parse(JSON.stringify(STOCK_BAR)) : v; }) },
        h('option', { value: 'stock', selected: kind === 'stock' }, 'as the toy'), h('option', { value: 'hidden', selected: kind === 'hidden' }, 'hidden'), h('option', { value: 'own', selected: kind === 'own' }, 'my own marks'))),
    kind === 'own' ? h('div', { class: 'tools', id: 'clock-marks' }, 'empty mark ', barDots(bar[0], g => setClk(q => { q.bar[0] = g; })), ' filled mark ', barDots(bar[1], g => setClk(q => { q.bar[1] = g; })),
      h('span', { class: 'muted' }, ' 3 × 8 dots each, drawn 3 columns apart')) : null,
    names.length ? h('div', { class: 'tools' }, 'Scene behind the clock: ', h('select', { id: 'clock-scene', onchange: e => scnSet(q => { if (e.target.value) q.clock = e.target.value; else delete q.clock; }) },
      h('option', { value: '' }, 'none'), names.map(n => h('option', { value: n, selected: cs === n }, n)))) : null,
    h('p', { class: 'muted' }, 'The time moves by whole halves of the screen (the game draws it in 8-dot bands); in the bottom half the AM / PM mark goes above it and the seconds bar to the top right. Moving it more than 2 columns would push the seconds off the screen. The 24-hour face adds about 25 words to the main code area (it takes the room of the hidden LCD test); the rest costs nothing. A scene behind the clock shows where the clock face leaves the screen empty.')];
}

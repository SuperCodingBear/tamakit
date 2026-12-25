/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Screen mockups for the movement, animation and overlay tables, and for moves by state: the pet (and the small
   graphics drawn beside it) stepped through the scripts on a 32 x 16 screen, from the tables as the project has them.
   Step meanings (docs/TABLES.md, legacy/build_map.py): movement step = hold, flags (8 top half, 4 bottom half,
   2 facing / mirror), x as a screen offset, 2 per column (even: where the pet's left edge is; odd: moves by the signed
   value without its low bit); animation step = hold, flags (2 pose B, 8 mirror); overlay step = small graphic (bits 0-5,
   FF none; bits 6-7 hold longer), position (bit 7 lower half, the rest 2 per column). One step of hold = one screen
   update; the mockup plays 4 a second, near the game's pace. */

async function mockTables() {
  const get = async n => clone(tableData(n, await stockTable(n)));
  const [movement, animation, overlays, char_state, behaviour] = await Promise.all(['movement', 'animation', 'overlays', 'char_state', 'behaviour'].map(get));
  return { movement, animation, overlays, char_state, behaviour, ed: await edInfo() };
}

// one script: its steps in order from its entry, following "then" jumps; null when the entry is not used
const holdOf = st => st.hold != null ? st.hold : (st.glyph && st.glyph !== 'FF' ? (parseInt(st.glyph, 16) >> 6) & 3 : 0);
function scriptRunner(tab, entry) {
  const start = tab.entries?.[entry.toString(16).toUpperCase()];
  if (typeof start !== 'number' || !tab.steps[start]) return null;
  let i = start, left = holdOf(tab.steps[i]);
  return {
    get step() { return tab.steps[i]; }, index: () => i,
    tick() {                          // one screen update: count the hold down, then the next step
      if (left > 0) { left--; return false; }
      const st = tab.steps[i]; i = st.then != null ? st.then : i + 1;
      if (!tab.steps[i]) i = start;
      left = holdOf(tab.steps[i]);
      return true;
    },
  };
}

function mockPlayer(T, spec) {          // spec: {char, move, anim, overlay, poseA, poseB}
  const PX = 7, cv = h('canvas', { class: 'lcd mock' }); cv.width = 32 * PX; cv.height = 16 * PX;
  const mv = spec.move != null ? scriptRunner(T.movement, spec.move) : null;
  const an = spec.anim != null ? scriptRunner(T.animation, spec.anim) : null;
  const ov = spec.overlay != null ? scriptRunner(T.overlays, spec.overlay) : null;
  let x = 8;                            // the pet's left edge, in columns (8 = the middle)
  const frames = spec.char != null ? framesOf(spec.char) : null;
  const applyMove = () => { if (!mv) return; const v = parseInt(mv.step.x, 16);
    if (v & 1) { const d = (v & 0xFE) >= 0x80 ? (v & 0xFE) - 0x100 : (v & 0xFE); x += d / 2; } else x = v / 2; };
  applyMove();
  const info = h('div', { class: 'muted mockinfo' });
  const paint = () => {
    const css = getComputedStyle(document.documentElement), g = cv.getContext('2d');
    g.fillStyle = css.getPropertyValue('--lcd').trim(); g.fillRect(0, 0, cv.width, cv.height); g.fillStyle = css.getPropertyValue('--lcd-on').trim();
    const dot = (px, py) => { if (px >= 0 && px < 32 && py >= 0 && py < 16) g.fillRect(px * PX, py * PX, PX - 1, PX - 1); };
    const mf = mv ? mv.step.flags : 12, af = an ? an.step.flags : 0;
    if (frames) {
      const pose = (af & 2) ? spec.poseB : spec.poseA, f = frames[pose] || frames[0], mirror = !!(mf & 2) !== !!(af & 8);
      for (let yy = 0; yy < 16; yy++) {
        if (yy < 8 ? !(mf & 8) : !(mf & 4)) continue;
        for (let xx = 0; xx < 16; xx++) if (f[yy][mirror ? 15 - xx : xx] === '#') dot(x + xx, yy);
      }
    }
    if (ov) { const st = ov.step, gid = parseInt(st.glyph, 16), pos = parseInt(st.pos, 16);
      if (gid !== 0xFF) { const rows = T.ed.glyphs[(gid & 0x3F).toString(16).toUpperCase().padStart(2, '0')]; const gx = (pos & 0x7F) / 2, gy = pos & 0x80 ? 8 : 0;
        if (rows) rows.forEach((r, yy) => { for (let xx = 0; xx < 8; xx++) if (r[xx] === '#') dot(gx + xx, gy + yy); }); } }
    info.textContent = [mv ? `movement step ${mv.index()}` : null, an ? `animation step ${an.index()} (pose ${(af & 2) ? 'B' : 'A'}${af & 8 ? ', mirrored' : ''})` : null, ov ? `overlay step ${ov.index()}` : null].filter(Boolean).join(' · ');
  };
  paint();
  let timer = null;
  const tick = () => { if (!document.body.contains(cv)) return stop(); if (mv && mv.tick()) applyMove(); if (an) an.tick(); if (ov) ov.tick(); paint(); };
  const play = () => { if (!timer) timer = setInterval(tick, 250); btn.textContent = 'Pause'; };
  const stop = () => { clearInterval(timer); timer = null; btn.textContent = 'Play'; };
  const btn = h('button', { class: 'small', onclick: () => timer ? stop() : play() }, 'Pause');
  play();
  const unused = [spec.move != null && !mv ? 'movement script ' + spec.move.toString(16).toUpperCase() : null, spec.anim != null && !an ? 'animation pattern ' + spec.anim.toString(16).toUpperCase() : null,
    spec.overlay != null && !ov ? 'overlay ' + spec.overlay.toString(16).toUpperCase() : null].filter(Boolean);
  return h('div', { class: 'mockbox' }, cv, h('div', { class: 'tools' }, btn, h('button', { class: 'small', onclick: () => { stop(); tick(); } }, 'Step'), info),
    unused.length ? h('div', { class: 'note warn' }, `${unused.join(', ')}: not in use in this ROM (nothing to play)`) : null);
}

const charOptions = cur => allChars().filter(c => c.id > 0).map(c => h('option', { value: c.id, selected: c.id === cur }, `${c.id.toString(16).toUpperCase()} ${c.name}`));
const idleCell = (T, c) => { const v = T.char_state.grid?.[c.toString(16).toUpperCase()]?.['1'] || '00'; return [parseInt(v[1], 16), parseInt(v[0], 16)]; };

// the panel above each of the four editors
function mockPanel(kind) {
  const host = h('div', { class: 'panel mockpanel', id: 'mock' }, h('span', { class: 'spinner' }));
  S.mock = S.mock || { char: 3, state: 1, move: 2, anim: 4, overlay: 1 };   // a walk, a turn-round pattern: both visibly move
  const M = S.mock;
  mockTables().then(T => {
    const keys = tab => Object.keys(tab.entries || {}).filter(k => typeof tab.entries[k] === 'number').map(k => parseInt(k, 16));
    const sel = (list, cur, on, label) => h('select', { 'aria-label': label, onchange: e => { on(Number(e.target.value)); render(); } }, list.map(v => h('option', { value: v, selected: v === cur }, typeof v === 'number' ? v.toString(16).toUpperCase() : v)));
    const charSel = h('select', { 'aria-label': 'character', onchange: e => { M.char = Number(e.target.value); render(); } }, charOptions(M.char));
    let spec, ctl;
    const [pa, pb] = idleCell(T, M.char);
    if (kind === 'behaviour') {
      const cs = T.char_state.grid?.[M.char.toString(16).toUpperCase()]?.[M.state.toString(16).toUpperCase()] || '00';
      const cell = T.behaviour?.grid?.[M.char.toString(16).toUpperCase()]?.[M.state.toString(16).toUpperCase()];
      spec = null;
      if (cell) spec = { char: M.char, move: parseInt(cell[0], 16), anim: parseInt(cell[1], 16), poseA: parseInt(cs[1], 16), poseB: parseInt(cs[0], 16) };
      ctl = ['Character ', charSel, ' state ', h('select', { 'aria-label': 'state', onchange: e => { M.state = Number(e.target.value); render(); } },
        Object.entries(STATE_NAMES).map(([k, n]) => h('option', { value: k, selected: Number(k) === M.state }, `${Number(k).toString(16).toUpperCase()} ${n}`))),
        h('span', { class: 'muted' }, cell ? ` — movement script ${cell[0]}, animation pattern ${cell[1]}, poses ${cs[1]} / ${cs[0]} (click a cell below to show it)` : '')];
    } else if (kind === 'movement') { spec = { char: M.char, move: M.move, poseA: pa, poseB: pb }; ctl = ['Script ', sel(keys(T.movement), M.move, v => M.move = v, 'movement script'), ' with ', charSel]; }
    else if (kind === 'animation') { spec = { char: M.char, anim: M.anim, poseA: pa, poseB: pb }; ctl = ['Pattern ', sel(keys(T.animation), M.anim, v => M.anim = v, 'animation pattern'), ' with ', charSel, h('span', { class: 'muted' }, ` (poses ${pa} / ${pb}: its walking poses)`)]; }
    else { spec = { char: M.char, overlay: M.overlay, poseA: pa, poseB: pb }; ctl = ['Overlay ', sel(keys(T.overlays), M.overlay, v => M.overlay = v, 'overlay'), ' beside ', charSel]; }
    host.replaceChildren(h('div', { class: 'tools' }, h('b', {}, 'On the screen: '), ...ctl), spec ? mockPlayer(T, spec) : h('p', { class: 'muted' }, 'nothing to show'),
      h('div', { class: 'muted', style: 'font-size:11px' }, 'A mockup from the tables as this project has them (4 screen updates a second); Build & preview plays the real ROM.'));
  }).catch(e => host.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  return host;
}

// ---- default animations: every character in every state, as the game plays them (its own tables and art) or as this
// project has them. One shared clock steps all the small players (4 screen updates a second, like the mockup above).
const GAL = { players: [], timer: null };
function galTick() {
  GAL.players = GAL.players.filter(p => document.body.contains(p.cv));
  if (!GAL.players.length) { clearInterval(GAL.timer); GAL.timer = null; return; }
  for (const p of GAL.players) p.tick();
}
function miniPlayer(T, spec, frames, PX = 3) {
  const cv = h('canvas', { class: 'lcd mini' }); cv.width = 32 * PX; cv.height = 16 * PX;
  const mv = spec.move != null ? scriptRunner(T.movement, spec.move) : null, an = spec.anim != null ? scriptRunner(T.animation, spec.anim) : null;
  let x = 8;
  const applyMove = () => { if (!mv) return; const v = parseInt(mv.step.x, 16);
    if (v & 1) { const d = (v & 0xFE) >= 0x80 ? (v & 0xFE) - 0x100 : (v & 0xFE); x += d / 2; } else x = v / 2; };
  applyMove();
  const paint = () => {
    const css = getComputedStyle(document.documentElement), g = cv.getContext('2d');
    g.fillStyle = css.getPropertyValue('--lcd').trim(); g.fillRect(0, 0, cv.width, cv.height); g.fillStyle = css.getPropertyValue('--lcd-on').trim();
    const mf = mv ? mv.step.flags : 12, af = an ? an.step.flags : 0;
    const f = frames[(af & 2) ? spec.poseB : spec.poseA] || frames[0], mirror = !!(mf & 2) !== !!(af & 8);
    for (let yy = 0; yy < 16; yy++) { if (yy < 8 ? !(mf & 8) : !(mf & 4)) continue;
      for (let xx = 0; xx < 16; xx++) { const px = x + xx; if (f[yy][mirror ? 15 - xx : xx] === '#' && px >= 0 && px < 32) g.fillRect(px * PX, yy * PX, PX - 1 || 1, PX - 1 || 1); } }
  };
  paint();
  GAL.players.push({ cv, tick: () => { if (mv && mv.tick()) applyMove(); if (an) an.tick(); paint(); } });
  if (!GAL.timer) GAL.timer = setInterval(galTick, 250);
  return cv;
}
function stateCell(T, c, st) {             // [move, anim, poseA, poseB] of a character in a state, or null
  const C = c.toString(16).toUpperCase(), K = st.toString(16).toUpperCase();
  const cell = T.behaviour?.grid?.[C]?.[K], cs = T.char_state?.grid?.[C]?.[K];
  if (!cell || !cs) return null;
  return { move: parseInt(cell[0], 16), anim: parseInt(cell[1], 16), poseA: parseInt(cs[1], 16), poseB: parseInt(cs[0], 16) };
}
async function galTables(src) {
  const names = ['movement', 'animation', 'char_state', 'behaviour'];
  const st = await Promise.all(names.map(n => stockTable(n)));
  const out = {}; names.forEach((n, i) => { out[n] = src === 'stock' ? clone(st[i]) : clone(tableData(n, st[i])); });
  return out;
}
function defaultsGallery() {
  S.gal = S.gal || { char: 'all', src: 'stock' };
  const G = S.gal, host = h('div', { class: 'panel', id: 'gal' }, h('span', { class: 'spinner' }));
  Promise.all([galTables(G.src), G.src === 'project' ? galTables('stock') : null]).then(([T, T0]) => {
    const states = Object.keys(STATE_NAMES).map(Number).filter(s => s > 0);
    const chars = allChars().filter(c => c.id > 0 && (G.src === 'project' || c.id < 12)).filter(c => G.char === 'all' || c.id === G.char);
    const framesFor = c => G.src === 'stock' ? (S.roster[c.id]?.frames || framesOf(c.id)) : framesOf(c.id);
    const changed = (c, s) => T0 && JSON.stringify(stateCell(T, c, s)) !== JSON.stringify(stateCell(T0, c, s));
    const charSel = h('select', { id: 'gal-char', 'aria-label': 'character', onchange: e => { G.char = e.target.value === 'all' ? 'all' : Number(e.target.value); render(); } },
      h('option', { value: 'all', selected: G.char === 'all' }, 'every character'), allChars().filter(c => c.id > 0 && (G.src === 'project' || c.id < 12)).map(c => h('option', { value: c.id, selected: G.char === c.id }, c.name)));
    const srcSel = h('select', { id: 'gal-src', 'aria-label': 'source', onchange: e => { G.src = e.target.value; render(); } },
      [['stock', 'the game\'s default'], ['project', 'this project']].map(([v, t]) => h('option', { value: v, selected: G.src === v }, t)));
    const px = G.char === 'all' ? 3 : 5;
    const table = h('table', { class: 'grid gal', id: 'gal-grid' },
      h('tr', {}, h('th', {}, ''), states.map(s => h('th', {}, STATE_NAMES[s]))),
      chars.map(c => h('tr', { 'data-char': c.id }, h('th', { style: 'text-align:left;white-space:nowrap' }, c.name),
        states.map(s => { const sp = stateCell(T, c.id, s);
          return h('td', { class: changed(c.id, s) ? 'edited' : '', 'data-state': s, title: sp ? `${c.name}, ${STATE_NAMES[s]}: movement script ${sp.move.toString(16).toUpperCase()}, animation pattern ${sp.anim.toString(16).toUpperCase()}, poses ${sp.poseA} / ${sp.poseB}` : 'no animation for this state' },
            sp ? miniPlayer(T, sp, framesFor(c), px) : h('span', { class: 'muted' }, '—')); }))));
    host.replaceChildren(h('h3', { style: 'margin-top:0' }, 'Default animations'),
      h('div', { class: 'tools' }, 'Show ', charSel, ' as ', srcSel),
      h('p', { class: 'muted' }, G.src === 'stock' ? 'Each character in each state as the game\'s own tables and art have it, before any change: a mockup at the game\'s pace (Build & preview plays the real ROM). Hover a cell for its script, pattern and poses.' :
        'As this project has them (your tables and drawings); a marked cell differs from the game\'s default. Hover a cell for its script, pattern and poses.'),
      h('div', { style: 'overflow-x:auto' }, table));
  }).catch(e => host.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  return host;
}

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Translate: the text screens of the ROM (found in the emulator: tamakit/textscreens.py), each drawn from the 8 x 8
   tiles its words are made of, with your changes.
   - Click dots on the screen to redraw a tile (a tile used elsewhere changes there too: the tile row says where).
   - Drop or paste a picture: 8 x 8 = the selected cell's tile, 32 x 16 = this screen, or the text sheet (every screen,
     as "Download the text sheet" writes it) = all of them at once.
   - Screens drawn from a text string (Food, Lights, the game screen, a status page) let a cell point at another
     tile: a fresh one (a blank tile the game never draws, checked in the emulator), the blank tile, or any tile.
     That is how a word gets more letters than it had: blank cells take fresh tiles.
   Saved as the tables module's "glyphs" and "texts", so Undo, Save and Build work as everywhere. */
const TR = { data: {}, busy: '', sel: null, pos: null, stock: {}, free: {}, picking: false };
const TR_GAP = 1, TR_COLS = 4, TR_SCALE = 4;
const BLANK = Array(8).fill('........');

async function trLoad() {
  const b = base(); if (TR.data[b] || TR.busy) return;
  TR.busy = 'Playing every menu in the emulator to find the text screens (about 15 s, once per ROM) …'; render();
  try {
    TR.stock[b] = { glyphs: await stockTable('glyphs'), texts: await stockTable('texts') };
    const { job } = await api('texts/screens', { base: b }); const j = await waitJob(job);
    if (j.status !== 'done') toast(j.error || 'the text screens could not be found', 8000);
    else { TR.data[b] = j.result; TR.sel = TR.sel ?? 0; }
  } catch (e) { toast(e.message, 8000); }
  TR.busy = ''; render();
}
async function trLoadFree() {
  const b = base(); if (TR.free[b] || TR.busy) return TR.free[b];
  TR.busy = 'Checking which blank tiles the game never draws: each is drawn with a pattern and played for 20 minutes in the emulator (about 1½ minutes, once per ROM) …'; render();
  try { const { job } = await api('texts/free', { base: b }); const j = await waitJob(job); if (j.status === 'done') TR.free[b] = j.result.free; else toast(j.error || 'that did not work', 8000); }
  catch (e) { toast(e.message, 8000); }
  TR.busy = ''; render(); return TR.free[b];
}
const trStock = () => TR.stock[base()];
const trGlyphs = () => clone(tableData('glyphs', trStock().glyphs));
const trTexts = () => clone(tableData('texts', trStock().texts));
const trReserved = () => new Set(TR.data[base()]?.reserved || []);
// every place on a screen that shows a tile: its slot in a text string (when the screen has one) and the tile it shows now
function trPositions(s, X) {
  const out = [];
  for (const c of s.cells) out.push({ x: c.x, y: c.y, g: c.g, slot: null });
  for (const sl of s.slots || []) {
    if (sl.covered) continue;
    const id = X.strings[s.string]?.[sl.i] ?? sl.g, p = out.find(o => o.x === sl.x && o.y === sl.y);
    if (p) { p.slot = sl.i; p.g = id; } else out.push({ x: sl.x, y: sl.y, g: id, slot: sl.i });
  }
  return out.sort((a, b) => a.y - b.y || a.x - b.x);
}
const trTile = (G, id) => (id && id !== 'FF' && G.glyphs[id]) || BLANK;
function trAssemble(s, G, X) {
  const rows = s.rows.map(r => r.split(''));
  for (const p of trPositions(s, X)) { const t = trTile(G, p.g); for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) rows[p.y + y][p.x + x] = t[y][x]; }
  return rows.map(r => r.join(''));
}
function trWhere(g) { const X = trTexts(); return (TR.data[base()]?.screens || []).filter(s => trPositions(s, X).some(p => p.g === g)).map(s => s.name); }
function trEdited(s) {
  const G = trGlyphs(), X = trTexts(), st = trStock();
  return trPositions(s, X).some(p => p.g !== 'FF' && !same(G.glyphs[p.g], st.glyphs.glyphs[p.g])) || (s.string && !same(X.strings[s.string], st.texts.strings[s.string]));
}
function trSave(G, X) {                    // glyphs and texts in one step (one Undo)
  const st = trStock();
  commit(p => {
    for (const [name, data, stock] of [['glyphs', G, st.glyphs], ['texts', X, st.texts]]) {
      if (!data) continue;
      if (same(data, stock)) { const t = p.modules.find(m => m.use === 'tables'); if (t) { delete t.params[name]; dropModIfEmpty(p, 'tables', m => !Object.keys(m.params).length); } }
      else ensureMod(p, 'tables', {}).params[name] = clone(data);
    }
  });
  render();
}
// a fresh tile: a free blank tile no text string points at yet
function trFreshLeft(X) { const used = new Set(Object.values(X.strings).flat()); return (TR.free[base()] || []).filter(g => !used.has(g)); }
function trPoint(s, slot, id, G, X, copyFrom) {
  X.strings[s.string][slot] = id;
  if (copyFrom !== undefined) G.glyphs[id] = clone(trTile(G, copyFrom));
}

// a screen's 32 x 16 picture -> its tiles. Blank cells of a string with dots in the picture take fresh tiles when the
// free tiles are known; a tile shown twice with different dots: the first wins, and you are told.
function trApplyScreen(s, rows, G, X, report) {
  const res = trReserved(), got = {};
  for (const p of trPositions(s, X)) {
    const blk = Array.from({ length: 8 }, (_, y) => rows[p.y + y].slice(p.x, p.x + 8));
    let id = p.g;
    if (id === 'FF') {
      if (!blk.some(r => r.includes('#'))) continue;
      if (p.slot == null) continue;
      const fr = trFreshLeft(X)[0]; if (!fr) { report.noFresh++; continue; }
      trPoint(s, p.slot, fr, G, X); id = fr; report.fresh.push(fr);
    }
    if (res.has(id)) continue;
    if (got[id] && got[id].join() !== blk.join()) { report.clash.add(id); continue; }
    got[id] = blk; G.glyphs[id] = blk;
  }
}
function trReport(r) {
  const msg = [];
  if (r.fresh.length) msg.push(`fresh tile${r.fresh.length > 1 ? 's' : ''} ${r.fresh.join(', ')} for the blank cells you drew in`);
  if (r.noFresh) msg.push(`${r.noFresh} blank cell${r.noFresh > 1 ? 's' : ''} with dots left blank (${TR.free[base()] ? 'no fresh tiles left' : 'press “Give this cell a fresh tile” once to check which blank tiles are free'})`);
  if (r.clash.size) msg.push(`tile${r.clash.size > 1 ? 's' : ''} ${[...r.clash].join(', ')} drawn more than once differently: the first one was used`);
  if (msg.length) toast(msg.join('; ') + '.', 8000);
}
const trNewReport = () => ({ fresh: [], noFresh: 0, clash: new Set() });
function trSheetSize(n) { const cols = Math.min(TR_COLS, n), rows = Math.ceil(n / cols); return [cols * (32 + TR_GAP) - TR_GAP, rows * (16 + TR_GAP) - TR_GAP, cols]; }
function trDownloadSheet() {
  const sc = TR.data[base()].screens, G = trGlyphs(), X = trTexts(), [w, hh, cols] = trSheetSize(sc.length);
  const c = document.createElement('canvas'); c.width = w * TR_SCALE; c.height = hh * TR_SCALE; const g = c.getContext('2d');
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#000000';
  sc.forEach((s, i) => { const ox = (i % cols) * (32 + TR_GAP), oy = Math.floor(i / cols) * (16 + TR_GAP);
    trAssemble(s, G, X).forEach((r, y) => { for (let x = 0; x < 32; x++) if (r[x] === '#') g.fillRect((ox + x) * TR_SCALE, (oy + y) * TR_SCALE, TR_SCALE, TR_SCALE); }); });
  c.toBlob(b => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `${base().replace(/[^A-Za-z0-9 ._-]/g, '')} text sheet.png`;
    document.body.append(a); window.__trSheet = a.download; a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); });
}
function trApplySheet(rows) {
  const sc = TR.data[base()].screens, G = trGlyphs(), X = trTexts(), [, , cols] = trSheetSize(sc.length), r = trNewReport();
  sc.forEach((s, i) => { const ox = (i % cols) * (32 + TR_GAP), oy = Math.floor(i / cols) * (16 + TR_GAP);
    trApplyScreen(s, Array.from({ length: 16 }, (_, y) => rows[oy + y].slice(ox, ox + 32)), G, X, r); });
  trSave(G, X); trReport(r);
}

function translateView() {
  const b = base(), d = TR.data[b];
  const intro = [h('h2', {}, 'Translate'), h('p', { class: 'lead' }, 'The words on the screen are made of 8 × 8 tiles. Here are the text screens of this ROM, drawn from those tiles with your changes. ' +
    'Click dots to redraw, or drop a picture: 8 × 8 for the selected cell, 32 × 16 for this screen, or the text sheet for every screen at once. ' +
    'Where a word needs more letters, give its blank cells fresh tiles.')];
  if (TR.busy) return [...intro, h('p', { id: 'tr-busy' }, h('span', { class: 'spinner' }), ' ', TR.busy)];
  if (!d) { trLoad(); return [...intro, h('p', { id: 'tr-busy' }, h('span', { class: 'spinner' }), ' Loading …')]; }
  const G = trGlyphs(), X = trTexts(), res = trReserved(), sc = d.screens;
  if (!sc.length) return [...intro, h('p', {}, 'No text screens were found on this ROM. Its tiles can still be edited in Tables → Small graphics.')];
  if (TR.sel == null || TR.sel >= sc.length) TR.sel = 0;
  const s = sc[TR.sel], P = trPositions(s, X);
  const pos = TR.pos ? P.find(p => p.x === TR.pos.x && p.y === TR.pos.y) : null;
  // drop / paste targets
  const sizes = [];
  if (pos && pos.g !== 'FF' && !res.has(pos.g)) sizes.push({ w: 8, h: 8, label: 'tile ' + pos.g, apply: rows => { const G2 = trGlyphs(); G2.glyphs[pos.g] = rows; trSave(G2, null); } });
  sizes.push({ w: 32, h: 16, label: s.name + ' (its tiles)', apply: rows => { const G2 = trGlyphs(), X2 = trTexts(), r = trNewReport(); trApplyScreen(s, rows, G2, X2, r); trSave(G2, X2); trReport(r); } });
  const [sw, shh] = trSheetSize(sc.length);
  sizes.push({ w: sw, h: shh, label: 'the text sheet (every screen)', apply: trApplySheet });
  gfxTarget({ sizes });
  const cards = h('div', { class: 'cards', id: 'tr-screens' }, sc.map((x, i) => h('div', { class: 'card' + (i === TR.sel ? ' on' : '') + (trEdited(x) ? ' edited' : ''), 'data-screen': x.id,
    onclick: () => { TR.sel = i; TR.pos = null; TR.picking = false; render(); } }, lcdCanvas(trAssemble(x, G, X), 3), h('div', { class: 't' }, x.name))));
  // the big screen: text cells as they are, the rest dimmed; blank cells of the string outlined dashed
  const SC = 16, big = h('canvas', { id: 'tr-big', width: 32 * SC, height: 16 * SC, class: 'lcd', style: 'cursor:crosshair;max-width:100%' });
  const rows = trAssemble(s, G, X);
  const at = (x, y) => P.find(p => x >= p.x && x < p.x + 8 && y >= p.y && y < p.y + 8);
  setTimeout(() => {
    const g = big.getContext('2d'); g.fillStyle = '#c8d0b8'; g.fillRect(0, 0, big.width, big.height);
    for (let y = 0; y < 16; y++) for (let x = 0; x < 32; x++) { if (rows[y][x] !== '#') continue; g.fillStyle = at(x, y) ? '#1d2418' : 'rgba(29,36,24,.25)'; g.fillRect(x * SC + 1, y * SC + 1, SC - 2, SC - 2); }
    for (const p of P) { const on = pos === p; g.setLineDash(p.g === 'FF' ? [6, 5] : []);
      g.strokeStyle = on ? '#d9534f' : res.has(p.g) ? 'rgba(0,0,0,.15)' : 'rgba(40,90,200,.45)'; g.lineWidth = on ? 3 : 1.5; g.strokeRect(p.x * SC + 1, p.y * SC + 1, 8 * SC - 2, 8 * SC - 2); }
  });
  big.onclick = e => {
    const r = big.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / r.width * 32), y = Math.floor((e.clientY - r.top) / r.height * 16);
    const p = at(x, y); if (!p) return toast('That part of the screen is not text (it is drawn by the game).');
    TR.pos = { x: p.x, y: p.y }; TR.picking = false;
    if (p.g === 'FF') { render(); return toast('This cell is blank: give it a fresh tile (or another tile) below, then draw.'); }
    if (res.has(p.g)) { render(); return toast(`Tile ${p.g} is also used by the game to hide things: it cannot be changed.`); }
    const G2 = trGlyphs(), t = G2.glyphs[p.g].map(rr => rr.split('')); const xx = x - p.x, yy = y - p.y;
    t[yy][xx] = t[yy][xx] === '#' ? '.' : '#'; G2.glyphs[p.g] = t.map(rr => rr.join('')); S.keepScroll = true; trSave(G2, null);
  };
  const tiles = h('div', { class: 'tools', id: 'tr-tiles' }, P.map(p => {
    const other = p.g === 'FF' ? [] : trWhere(p.g).filter(n => n !== s.name), changed = p.g !== 'FF' && !same(G.glyphs[p.g], trStock().glyphs.glyphs[p.g]);
    return h('div', { class: 'petpic' + (pos === p ? ' on' : '') + (changed ? ' edited' : '') + (res.has(p.g) ? ' unseen' : ''), 'data-tile': p.g, 'data-x': p.x, 'data-y': p.y,
      title: p.g === 'FF' ? 'a blank cell' : other.length ? 'also on: ' + other.join(', ') : 'only on this screen', onclick: () => { TR.pos = { x: p.x, y: p.y }; TR.picking = false; render(); } },
      lcdCanvas(trTile(G, p.g), 4, 8, 8), h('div', { class: 'small muted' }, p.g === 'FF' ? 'blank' : `${p.g}${other.length ? ' · +' + other.length : ''}`));
  }));
  // what the selected cell can do
  let cellPanel = null;
  if (pos) {
    const where = pos.g === 'FF' ? [] : trWhere(pos.g).filter(n => n !== s.name);
    const line = pos.g === 'FF' ? 'This cell is blank.' : res.has(pos.g) ? `Tile ${pos.g}: the game also uses it to hide things, so it stays as it is.` :
      `Tile ${pos.g}` + (where.length ? `: also on ${where.join(', ')} — redrawing it changes it there too.` : ': only on this screen.');
    const acts = [];
    if (pos.slot != null) {
      const fresh = trFreshLeft(X), known = !!TR.free[b];
      acts.push(h('button', { id: 'tr-fresh', disabled: known && !fresh.length, title: 'a blank tile the game never draws, checked in the emulator',
        onclick: async () => { if (!TR.free[b] && !(await trLoadFree())) return; const G2 = trGlyphs(), X2 = trTexts(), fr = trFreshLeft(X2)[0];
          if (!fr) return toast('No fresh tiles left: point another cell back at the blank tile to free one.');
          trPoint(s, pos.slot, fr, G2, X2, pos.g); trSave(G2, X2); toast(`This cell now has its own tile, ${fr}` + (pos.g !== 'FF' ? `, starting as a copy of ${pos.g}.` : '. Draw in it.')); } },
        pos.g === 'FF' ? 'Give this cell a fresh tile' : 'Give this cell its own tile', known ? ` (${fresh.length} left)` : ''));
      if (pos.g !== 'FF') acts.push(h('button', { id: 'tr-blank', onclick: () => { const X2 = trTexts(); X2.strings[s.string][pos.slot] = 'FF'; trSave(null, X2); } }, 'Make it blank'));
      acts.push(h('button', { id: 'tr-other', onclick: () => { TR.picking = !TR.picking; render(); } }, 'Use another tile…'));
    }
    if (pos.g !== 'FF' && !res.has(pos.g)) acts.push(h('button', { onclick: () => { const G2 = trGlyphs(); G2.glyphs[pos.g] = clone(trStock().glyphs.glyphs[pos.g] || BLANK); trSave(G2, null); } }, `Tile ${pos.g} back to the original`));
    const picker = TR.picking && pos.slot != null ? h('div', { class: 'glyphs', id: 'tr-picker' },
      h('div', { class: 'gl', 'data-g': 'FF', title: 'the blank tile', onclick: () => { const X2 = trTexts(); X2.strings[s.string][pos.slot] = 'FF'; TR.picking = false; trSave(null, X2); } }, lcdCanvas(BLANK, 3, 8, 8), h('div', { class: 'small muted' }, 'blank')),
      ...hexKeys(G.glyphs).filter(k => !res.has(k)).map(k => h('div', { class: 'gl' + (k === pos.g ? ' on' : ''), 'data-g': k, title: 'tile ' + k + (trWhere(k).length ? ' (on ' + trWhere(k).join(', ') + ')' : ''),
        onclick: () => { const X2 = trTexts(); X2.strings[s.string][pos.slot] = k; TR.picking = false; trSave(null, X2); } }, lcdCanvas(G.glyphs[k], 3, 8, 8), h('div', { class: 'small muted' }, k)))) : null;
    cellPanel = h('div', { id: 'tr-cell' }, h('p', { class: 'muted', id: 'tr-tile-note' }, line,
      pos.slot == null ? ' This screen\'s tiles are placed by the game\'s code: they can be redrawn, not swapped.' : ''), h('div', { class: 'tools' }, ...acts), picker);
  }
  const resetScreen = () => { const G2 = trGlyphs(), X2 = trTexts(), st = trStock();
    for (const p of P) if (p.g !== 'FF' && !res.has(p.g) && st.glyphs.glyphs[p.g]) G2.glyphs[p.g] = clone(st.glyphs.glyphs[p.g]);
    if (s.string) X2.strings[s.string] = clone(st.texts.strings[s.string]);
    for (const sl of s.slots || []) { const id = X.strings[s.string]?.[sl.i]; if (id && id !== 'FF' && st.glyphs.glyphs[id]) G2.glyphs[id] = clone(st.glyphs.glyphs[id]); }
    trSave(G2, X2); };
  return [...intro,
    cards,
    h('div', { class: 'secpanel', id: 'tr-editor' }, h('h3', {}, s.name, s.string ? h('span', { class: 'muted small' }, '  · its cells can point at any tile') : null), big, tiles, cellPanel,
      h('div', { class: 'tools' },
        h('button', { onclick: resetScreen }, 'This screen back to the original'),
        h('button', { id: 'tr-sheet', onclick: trDownloadSheet }, 'Download the text sheet'),
        h('span', { class: 'muted' }, 'Edit the sheet in any paint program, keeping its size, and drop it back here.'))),
    h('p', { class: 'muted' }, 'Only the screens the emulator reached are listed. Cells are where the game puts its tiles: a word can use every cell of its screen, not more.')];
}

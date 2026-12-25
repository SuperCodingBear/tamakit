/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* TamaKit app: one page, no libraries. The Python server does the ROM work (tamakit/gui/server.py). */

const FORMAT = 'tamakit-project/1';
const S = {
  info: null, project: null, name: '', mode: 'beginner', step: 'base', tab: 'project',
  roster: null, rosterBase: null, stockSettings: null, char: 1, pose: 0, tool: 'draw',
  hist: [], fut: [], dirty: false, build: null, buildJob: null, building: false, preview: null, previewing: false,
  selMod: 0, soundInfo: null, jingle: null, previewPreset: 'hatch', checkRuns: false,
};
const ORDER = ['no_lcd_test', 'sprites', 'tables', 'sounds', 'overlay_repack', 'bank1_tables', 'two_eggs', 'p2_two_eggs', 'eggs', 'overlays_bank1', 'behind_pet', 'sleepz_fix',
  'helpers', 'game_menu', 'menus', 'cards_hilo', 'cards_p2', 'slots', 'guess_p1', 'minigame', 'care_meters', 'calendar', 'daytime', 'clock', 'scenes', 'secret_path', 'secrets', 'rules', 'roster'];
const $ = (s, el = document) => el.querySelector(s);
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'html') e.innerHTML = v; else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
};

// ------------------------------------------------------------------ server
async function api(path, body) {
  const r = await fetch('api/' + path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: 'the app did not answer' }));
  if (!r.ok || (j.error && j.ok !== false)) throw new Error(j.error || r.statusText);     // {ok: false, error} is an answer ("does not fit because ..."), not a failure
  return j;
}
async function waitJob(id, onLog) {
  for (;;) {
    // a finished job's answer is read whole: a failed build carries its error AND the problem in plain words (api() would throw it away)
    const r = await fetch('api/job?id=' + id), j = await r.json().catch(() => ({ status: 'failed', error: 'the app did not answer' }));
    if (!r.ok && !j.status) throw new Error(j.error || r.statusText);
    if (onLog) onLog(j);
    if (j.status !== 'running') return j;
    await new Promise(r => setTimeout(r, 400));
  }
}
function toast(msg, ms = 2600) { const t = $('#toast'); t.textContent = msg; t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, ms); }
function dialog(body, buttons) {
  return new Promise(res => {
    const d = $('#dlg'); $('#dlg-body').replaceChildren(body);
    $('#dlg-buttons').replaceChildren(...buttons.map(([label, val, cls]) => h('button', { value: val, class: cls || '' }, label)));
    d.onclose = () => res(d.returnValue); d.showModal();
  });
}

// ------------------------------------------------------------------ project state, undo / redo
const snap = () => JSON.stringify({ p: S.project, n: S.name });
function commit(mutate, quiet) {
  const before = snap();
  mutate(S.project);
  if (snap() === before) return;
  S.hist.push(before); if (S.hist.length > 300) S.hist.shift();
  S.fut = []; S.dirty = true; S.build = null; scheduleRoom();
  if (!quiet) { S.keepScroll = true; render(); } else updateTop();
}
function undo() { if (!S.hist.length) return; S.fut.push(snap()); restoreSnap(S.hist.pop()); }
function redo() { if (!S.fut.length) return; S.hist.push(snap()); restoreSnap(S.fut.pop()); }
function restoreSnap(s) { const o = JSON.parse(s); S.project = o.p; S.name = o.n; S.dirty = true; S.build = null; scheduleRoom(); render(); }
function newProject(base) {
  return { format: FORMAT, name: '', target: 'real12', inputs: { base }, modules: [] };
}
function mod(id) { return (S.project?.modules || []).find(m => m.use === id); }
function ensureMod(p, id, params) {
  let m = p.modules.find(x => x.use === id);
  if (m) return m;
  m = { use: id, params: params || {} };
  const rank = x => { const i = ORDER.indexOf(x); return i < 0 ? 50 : i; };
  let at = p.modules.length;
  for (let i = 0; i < p.modules.length; i++) if (rank(p.modules[i].use) > rank(id)) { at = i; break; }
  p.modules.splice(at, 0, m);
  return m;
}
// add a module and, first, the modules it requires (in the kit's order); many: another copy (minigame)
function addModule(p, id, params, many) {
  const info = S.info.modules.find(m => m.id === id);
  for (const r of info?.requires || []) if (!p.modules.some(x => x.use === r)) addModule(p, r, {});
  // P2 game features build on rows laid out by bank1_tables (one egg) or p2_two_eggs (two eggs)
  const P2GAMES = ['helpers', 'game_menu', 'slots', 'cards_p2', 'guess_p1', 'minigame', 'poop_sickness', 'p2_baby_eat_fix', 'menus'];
  if (family() === 'P2' && P2GAMES.includes(id) && !p.modules.some(x => x.use === 'bank1_tables' || x.use === 'p2_two_eggs')) { addModule(p, 'bank1_tables', {}); p.target = 'emulator16'; }
  if (!many) return ensureMod(p, id, params);
  const m = { use: id, params: params || {} }; const rank = x => { const i = ORDER.indexOf(x); return i < 0 ? 50 : i; };
  let at = p.modules.length; for (let i = 0; i < p.modules.length; i++) if (rank(p.modules[i].use) > rank(id)) { at = i; break; }
  p.modules.splice(at, 0, m); return m;
}
function dropModIfEmpty(p, id, empty) { const i = p.modules.findIndex(x => x.use === id); if (i >= 0 && empty(p.modules[i])) p.modules.splice(i, 1); }
const base = () => S.project?.inputs?.base;
const family = () => (S.info?.roms.find(r => r.id === base()) || S.info?.editions?.find(e => e.spec === base() || e.id === base()) || {}).family;

async function loadRoster() {
  if (!base()) return;
  if (S.rosterBase === base() && S.roster) return;
  S.roster = (await api('roster?base=' + encodeURIComponent(base()))).characters;
  S.stockSettings = await api('table?base=' + encodeURIComponent(base()) + '&name=settings');
  S.rosterBase = base();
  setTimeout(() => deathNow(base()), 300);               // the growth chart's death screens, fetched in the background
}
// new characters 12-13 (roster module): their record in the project, and how they look as a "character"
const NEWCH = [12, 13];
const hexId = c => c.toString(16).toUpperCase();
const newSpec = c => mod('roster')?.params?.characters?.[hexId(c)];
function charInfo(c) {
  if (c < 12) return S.roster[c];
  const sp = newSpec(c) || {}; const src = sp.copy_of ?? 7;
  return { id: c, name: sp.name || `NEW${c - 11}`, frames: S.roster[src].frames, shares: [], shared_with: null, isNew: true, copy_of: src };
}
const allChars = () => S.roster.concat(NEWCH.filter(c => newSpec(c)).map(charInfo));
function rosterReason() {          // why new characters cannot be added here, or null
  if (!['P1', 'P2'].includes(family())) return 'new characters need a P1 or P2 base';
  return null;
}
function addNewChar(src) {
  const c = NEWCH.find(k => !newSpec(k)); if (c == null) return toast('there is room for two new characters (C and D)');
  const why = rosterReason(); if (why) return toast(why);
  commit(p => {
    if (!p.modules.some(m => m.use === 'roster')) {
      if (!p.modules.some(m => m.use === 'bank1_tables' || m.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
      addModule(p, 'roster', { characters: {} }); p.target = 'emulator16';
    }
    const m = p.modules.find(x => x.use === 'roster'); m.params.characters = m.params.characters || {};
    m.params.characters[hexId(c)] = { name: `NEW${c - 11}`, copy_of: src };
  }, true);
  S.char = c; S.pose = 0;
}
function setNewChar(c, fn) {
  commit(p => { const m = p.modules.find(x => x.use === 'roster'); fn(m.params.characters[hexId(c)], m.params.characters); if (!Object.keys(m.params.characters).length) p.modules.splice(p.modules.indexOf(m), 1); }, true);
}
// frames of a character as the project has them (edited or stock)
function framesOf(c) {
  if (c >= 12) { const sp = newSpec(c); return sp?.frames || charInfo(c).frames; }
  const sp = mod('sprites'); const e = sp?.params?.characters?.[c.toString(16).toUpperCase()];
  return e?.frames ? e.frames : S.roster[c].frames;
}
// ---- linked halves: a pose's half that IS another character's half, as the toy's pose lists point at one tile.
// p.links = {"5": {"0": {"bottom": {"c": 9, "pose": 2, "half": "bottom", "mirror": false}}}}. The half is kept equal to
// its source (when the source is redrawn, the linked half follows), so the build points both at one tile and the
// edited character's own tile for it is given back. Drawing on a linked half unlinks it.
const halfRows = (f, half) => half === 'top' ? f.slice(0, 8) : f.slice(8, 16);
const withHalf = (f, half, rows) => half === 'top' ? rows.concat(f.slice(8)) : f.slice(0, 8).concat(rows);
const mirrorRows = rows => rows.map(r => r.split('').reverse().join(''));
const linkOf = (c, pose, half) => S.project?.links?.[hexId(c)]?.[pose]?.[half] || null;
function linkedRows(L) { const f = framesOf(L.c)[L.pose]; if (!f) return null; const r = halfRows(f, L.half); return L.mirror ? mirrorRows(r) : r; }
function setLink(c, pose, half, L) {
  commit(p => {
    p.links = p.links || {}; const k = hexId(c);
    if (L) ((p.links[k] = p.links[k] || {})[pose] = p.links[k][pose] || {})[half] = L;
    else if (p.links[k]?.[pose]) { delete p.links[k][pose][half]; if (!Object.keys(p.links[k][pose]).length) delete p.links[k][pose]; if (!Object.keys(p.links[k]).length) delete p.links[k]; }
    if (p.links && !Object.keys(p.links).length) delete p.links;
  }, true);
}
function setFrames(c, frames) {
  const mine = S.project?.links?.[hexId(c)] || {}; const broke = [];
  for (const [pose, hs] of Object.entries(mine)) for (const [half, L] of Object.entries(hs)) {
    const want = linkedRows(L); if (frames[pose] && want && halfRows(frames[pose], half).join() !== want.join()) broke.push([+pose, half]);
  }
  for (const [pose, half] of broke) setLink(c, pose, half, null);
  if (broke.length) toast(`The ${broke.map(([p, h]) => `${h} half of pose ${p}`).join(', ')} no longer follows the half it was linked to: it is your own drawing now.`);
  setFramesRaw(c, frames); syncLinks(c, new Set([c]));
}
function syncLinks(src, seen) {               // halves linked to src follow it (and halves linked to those, in turn)
  for (const [tk, poses] of Object.entries(S.project?.links || {})) {
    const t = parseInt(tk, 16); let f = null;
    for (const [pose, hs] of Object.entries(poses)) for (const [half, L] of Object.entries(hs)) {
      if (L.c !== src) continue; const rows = linkedRows(L); if (!rows) continue;
      f = f || framesOf(t).map(x => x.slice());
      if (f[pose] && halfRows(f[pose], half).join() !== rows.join()) f[pose] = withHalf(f[pose], half, rows);
    }
    if (f && JSON.stringify(f) !== JSON.stringify(framesOf(t)) && !seen.has(t)) { seen.add(t); setFramesRaw(t, f); syncLinks(t, seen); }
  }
}
function setFramesRaw(c, frames) {
  if (c >= 12) return setNewChar(c, sp => { if (JSON.stringify(frames) === JSON.stringify(charInfo(c).frames)) delete sp.frames; else sp.frames = frames; });
  commit(p => {
    const k = c.toString(16).toUpperCase(); const stock = JSON.stringify(S.roster[c].frames);
    if (JSON.stringify(frames) === stock) {
      const sp = p.modules.find(x => x.use === 'sprites');
      if (sp) { delete sp.params.characters[k]; dropModIfEmpty(p, 'sprites', m => !Object.keys(m.params.characters || {}).length); }
      return;
    }
    const sp = ensureMod(p, 'sprites', { characters: {} }); sp.params.characters = sp.params.characters || {};
    sp.params.characters[k] = { frames };
  }, true);
}
// settings: the tables module holds the whole decoded table once anything changes
function settingsTable() { return mod('tables')?.params?.settings || S.stockSettings; }
function recordOf(c) {
  if (c >= 12) { const sp = newSpec(c); return sp?.settings || stockRecord(sp?.copy_of ?? 7); }
  const t = settingsTable(); const r = t.characters[c];
  return r.same_as != null ? t.characters[r.same_as] : r;
}
function setSetting(c, key, value) {
  if (c >= 12) return setNewChar(c, sp => {
    const r = Object.assign({}, recordOf(c)); delete r.character; delete r.same_as; r[key] = value;
    const st = Object.assign({}, stockRecord(sp.copy_of ?? 7)); delete st.character; delete st.same_as;
    if (JSON.stringify(r) === JSON.stringify(st)) delete sp.settings; else sp.settings = r;
  });
  commit(p => {
    const tm = ensureMod(p, 'tables', {});
    tm.params.settings = tm.params.settings || JSON.parse(JSON.stringify(S.stockSettings));
    const recs = tm.params.settings.characters; let r = recs[c]; if (r.same_as != null) r = recs[r.same_as];
    r[key] = value;
    if (JSON.stringify(tm.params.settings) === JSON.stringify(S.stockSettings)) {
      delete tm.params.settings; dropModIfEmpty(p, 'tables', m => !Object.keys(m.params).length);
    }
  }, true);
}
const edited = c => c >= 12 ? !!(newSpec(c)?.frames || newSpec(c)?.settings) : !!mod('sprites')?.params?.characters?.[c.toString(16).toUpperCase()] ||
  (mod('tables')?.params?.settings && JSON.stringify(recordOf(c)) !== JSON.stringify(stockRecord(c)));
function stockRecord(c) { if (c >= 12) return stockRecord(newSpec(c)?.copy_of ?? 7); const r = S.stockSettings.characters[c]; return r.same_as != null ? S.stockSettings.characters[r.same_as] : r; }

// ------------------------------------------------------------------ drawing helpers
function lcdCanvas(rows, scale, w, hgt) {      // rows: array of strings ('#' dark) or a 512-char screen string
  const c = h('canvas', { class: 'lcd' }); paintLcd(c, rows, scale, w, hgt); return c;
}
function paintLcd(c, rows, scale = 4, w, hgt) {
  if (typeof rows === 'string') { const s = rows; rows = []; for (let y = 0; y < 16; y++) rows.push(s.slice(y * 32, y * 32 + 32)); }
  w = w || rows[0].length; hgt = hgt || rows.length;
  c.width = w * scale; c.height = hgt * scale;
  const g = c.getContext('2d'); const css = getComputedStyle(document.documentElement);
  g.fillStyle = css.getPropertyValue('--lcd').trim(); g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = css.getPropertyValue('--lcd-on').trim();
  const gap = scale >= 6 ? 1 : 0;
  rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) if (r[x] === '#') g.fillRect(x * scale, y * scale, scale - gap, scale - gap); });
}

// ------------------------------------------------------------------ sound (WebAudio square wave, as the buzzer)
let actx = null, playing = null;
function playNotes(notes, freq, tick) {
  actx = actx || new (window.AudioContext || window.webkitAudioContext)();
  if (playing) playing.forEach(o => { try { o.stop(); } catch (e) {} });
  playing = []; let t = actx.currentTime + 0.03;
  const gain = actx.createGain(); gain.gain.value = 0.08; gain.connect(actx.destination);
  for (const [p, n] of notes) {
    const d = n * tick;
    if (p !== null) { const o = actx.createOscillator(); o.type = 'square'; o.frequency.value = freq[p]; o.connect(gain); o.start(t); o.stop(t + d); playing.push(o); }
    t += d;
  }
}
async function soundInfo() { if (!S.soundInfo || S.soundInfo.base !== base()) { S.soundInfo = await api('sounds?base=' + base()); S.soundInfo.base = base(); } return S.soundInfo; }
async function playText(text) {
  const si = await soundInfo(); const r = await api('notes', { text });
  if (!r.ok) { toast(r.error); return; } playNotes(r.notes, si.freq, si.tick);
}

// ------------------------------------------------------------------ top bar
function updateTop() {
  { const q = $('#btn-quit'); if (q) q.hidden = !S.info?.desktop; }
  { const b = $('#btn-play'); if (b) { b.disabled = !S.project || S.building; b.textContent = S.building ? 'Building …' : LIVE.sid ? '↻ Restart' : '▶ Play'; } }
  $('#projname').value = S.name; $('#dirty').hidden = !S.dirty;
  $('#btn-undo').disabled = !S.hist.length; $('#btn-redo').disabled = !S.fut.length;
  $('#btn-save').disabled = !S.project; $('#btn-backups').disabled = !S.name;
  $('#mode-beginner').classList.toggle('on', S.mode === 'beginner'); $('#mode-advanced').classList.toggle('on', S.mode === 'advanced');
}
function setupTop() {
  $('#btn-undo').onclick = undo; $('#btn-redo').onclick = redo;
  $('#mode-beginner').onclick = () => { S.mode = 'beginner'; render(); };
  $('#mode-advanced').onclick = () => { S.mode = 'advanced'; render(); };
  $('#projname').oninput = e => { S.name = e.target.value.trim(); S.dirty = true; updateTop(); };
  $('#btn-save').onclick = save; $('#btn-open').onclick = openDialog; $('#btn-backups').onclick = backupsDialog;
  $('#btn-report').onclick = reportProblem; $('#btn-help').onclick = helpMenu;
  $('#btn-play').onclick = playNow;
  $('#btn-quit').onclick = async () => {
    if (S.dirty && !confirm('This project has unsaved changes. Quit anyway?')) return;
    try { await api('quit', {}); } catch (e) {}
    document.body.innerHTML = '<p style="padding:40px">TamaKit has closed. You can close this window.</p>';
  };
  document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p' && S.project) { e.preventDefault(); playNow(); } });
  document.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey) || e.target.tagName === 'TEXTAREA' || (e.target.tagName === 'INPUT' && e.target.type === 'text')) return;
    if (e.key === 'z' && !e.shiftKey) { e.preventDefault(); undo(); }
    else if (e.key === 'y' || (e.key === 'z' && e.shiftKey)) { e.preventDefault(); redo(); }
    else if (e.key === 's') { e.preventDefault(); save(); }
  });
  window.addEventListener('beforeunload', e => { if (S.dirty) { e.preventDefault(); e.returnValue = ''; } });
}
async function save() {
  if (!S.project) return;
  if (!S.name) {
    const inp = h('input', { value: 'my tamagotchi', style: 'width:100%' });
    const v = await dialog(h('div', {}, h('h3', {}, 'Save as'), inp), [['Cancel', 'no'], ['Save', 'yes', 'primary']]);
    if (v !== 'yes') return; S.name = inp.value.trim();
  }
  S.project.name = S.project.name || S.name;
  try { const r = await api('save', { name: S.name, project: S.project }); S.dirty = false; updateTop(); toast(r.backup ? 'Saved. The previous version is in Backups.' : 'Saved.'); }
  catch (e) { toast(e.message, 5000); }
}
async function openDialog() {
  const r = await api('projects');
  const pick = async (q) => {
    const j = await api('project?' + q);
    $('#dlg').close('x');
    S.project = j.project; S.name = q.startsWith('name=') ? decodeURIComponent(q.slice(5)) : '';
    S.hist = []; S.fut = []; S.dirty = false; S.build = null; S.preview = null;
    S.step = 'character'; scheduleRoom(); await loadRoster(); render();
  };
  const modIn = h('input', { type: 'file', id: 'open-mod-file', accept: '.tkmod,application/json', hidden: true, onchange: e => { const f = e.target.files[0]; e.target.value = ''; if (f) f.text().then(t => { $('#dlg').close('x'); openMod(t); }); } });
  const body = h('div', {}, h('div', { class: 'tools' }, h('button', { id: 'btn-open-mod', onclick: () => modIn.click() }, 'Open a mod file (.tkmod)…'), modIn,
      h('button', { id: 'btn-pets', title: 'Angel, Umino, Mothra, Digital Monster …: play them and redraw their pictures', onclick: () => { $('#dlg').close('x'); openPets(); } }, 'Other pets (first step)…')),
    h('h3', {}, 'Your projects'),
    h('div', { class: 'list' }, r.projects.length ? r.projects.map(p => h('div', { class: 'it', onclick: () => pick('name=' + encodeURIComponent(p.name)) },
      h('b', {}, p.name), ' ', h('span', { class: 'muted' }, `${p.base} · ${new Date(p.modified * 1000).toLocaleString()}`))) : h('div', { class: 'muted' }, 'None saved yet.')),
    h('h3', {}, 'Examples from the kit'), h('div', { class: 'list' }, r.examples.map(x => h('div', { class: 'it', onclick: () => pick('example=' + encodeURIComponent(x.path)) },
      h('span', { class: 'mono' }, x.path.replace('projects/', '')), h('div', { class: 'muted' }, x.title)))));
  await dialog(body, [['Close', 'x']]);
}
// ---- mods: one file to share (tamakit/mod.py): the project with no ROM content; opened against this computer's ROM
async function shareMod() {
  const ti = h('input', { type: 'text', id: 'mod-title', value: S.project.name || S.name || '', maxlength: 60, style: 'width:100%' });
  const au = h('input', { type: 'text', id: 'mod-author', maxlength: 60, style: 'width:100%' });
  const de = h('textarea', { id: 'mod-desc', rows: 4, maxlength: 1000, style: 'width:100%', placeholder: 'What it changes, how to find the secrets …' });
  const v = await dialog(h('div', {}, h('h3', {}, 'Share as a mod'),
    h('p', { class: 'muted' }, 'One .tkmod file with this project. It holds no ROM content: poses you changed are kept as the dots you changed, and whoever opens it needs their own copy of the ROM it was made for.'),
    h('label', {}, 'Title', ti), h('label', {}, 'By (optional)', au), h('label', {}, 'About it (optional)', de)), [['Cancel', 'x'], ['Make the file', 'ok']]);
  if (v !== 'ok') return;
  try {
    const { mod } = await api('mod/export', { project: S.project, title: ti.value, author: au.value, description: de.value });
    window.__lastMod = mod;
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(mod)], { type: 'application/json' }));
    a.download = `${(mod.title || 'mod').replace(/[^A-Za-z0-9 ._-]/g, '').trim() || 'mod'}.tkmod`; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    toast('Mod file made: give it to anyone who has the same ROM.');
  } catch (e) { toast(e.message, 9000); }
}
async function openMod(text) {
  let mod; try { mod = JSON.parse(text); } catch { return toast('That is not a TamaKit mod (.tkmod).', 6000); }
  let r; try { r = await api('mod/open', { mod }); } catch (e) { return toast(e.message, 8000); }
  if (!r.ok) return dialog(h('div', {}, h('h3', {}, r.title || 'A mod'), h('p', {}, S.info.web ? `It needs a ROM this browser does not have: ${r.missing.join(', ')}. Add that dump on the Pick a Tamagotchi page, then open the mod again.` : `It needs a ROM this computer does not have: ${r.missing.join(', ')}. Put that dump in the roms folder, then open the mod again.`)), [['Close', 'x']]);
  const v = await dialog(h('div', { id: 'mod-card' }, h('h3', {}, r.title), r.author ? h('div', { class: 'muted' }, `by ${r.author}${r.made ? ' · ' + r.made : ''}`) : null,
    r.description ? h('p', {}, r.description) : null,
    r.preview.length ? h('div', { class: 'tools' }, r.preview.map(rows => lcdCanvas(rows, rows[0].length > 16 ? 3 : 5))) : null,
    h('p', { class: 'muted' }, `For ${r.base} · ${r.size || ''} · ${r.modules.length} modules. Opening it replaces the project you have open (Undo brings it back).`)), [['Cancel', 'x'], ['Open this mod', 'ok']]);
  if (v !== 'ok') return;
  S.project = r.project; S.name = ''; S.hist = []; S.fut = []; S.dirty = true; S.build = null; S.preview = null;
  S.step = 'character'; scheduleRoom(); await loadRoster(); render(); toast(`Opened “${r.title}”. Build it to play.`);
}
async function backupsDialog() {
  if (!S.name) return;
  const r = await api('backups?name=' + encodeURIComponent(S.name));
  const body = h('div', {}, h('h3', {}, `Backups of “${S.name}”`), h('p', { class: 'muted' }, 'Each save keeps the version it replaced (the last 50). Restoring loads it here; Save to keep it.'),
    h('div', { class: 'list' }, r.backups.length ? r.backups.map(b => h('div', { class: 'it', onclick: async () => {
      const j = await api('restore', { name: S.name, id: b.id }); $('#dlg').close('x');
      commit(p => { p.modules = j.project.modules; p.inputs = j.project.inputs; p.target = j.project.target; p.name = j.project.name; });
      toast('Backup loaded. Undo goes back.');
    } }, b.when)) : h('div', { class: 'muted' }, 'No backups yet (they appear after the second save).')));
  await dialog(body, [['Close', 'x']]);
}
async function reportProblem() {
  const note = h('textarea', { rows: 4, placeholder: 'What happened? (optional)' });
  const v = await dialog(h('div', {}, h('h3', {}, 'Report a problem'),
    h('p', { class: 'muted' }, 'Makes a zip with your project, the last build’s messages, the app version and your ROMs’ fingerprints (SHA-256). It does not include any ROM contents.'), note),
    [['Cancel', 'no'], ['Make the report', 'yes', 'primary']]);
  if (v !== 'yes') return;
  try {
    const r = await api('report', { project: S.project, job: S.buildJob, note: note.value, page: { mode: S.mode, step: S.step, tab: S.tab } });
    await dialog(h('div', {}, h('h3', {}, 'Report ready'), h('p', {}, 'Saved as ', h('span', { class: 'mono' }, r.path)), h('p', {}, h('a', { href: r.download }, 'Download the zip'))), [['Close', 'x']]);
  } catch (e) { toast(e.message, 5000); }
}

// ------------------------------------------------------------------ layout
const STEPS = [['base', 'Pick a Tamagotchi'], ['character', 'Pick a character'], ['draw', 'Draw it'], ['behaviour', 'Change how it behaves'], ['secrets', 'Secret characters'], ['extras', 'Extras: eggs, clock, games'], ['export', 'Build and try it']];
const TABS = [['project', 'Project'], ['characters', 'Characters'], ['tables', 'Tables'], ['sound', 'Sound'], ['scenes', 'Scenes'], ['minigames', 'Games'], ['menus', 'Menus'], ['tree', 'Evolution tree'], ['secrets', 'Secrets'], ['translate', 'Translate'], ['chart', 'Growth chart'], ['build', 'Build & preview']];
function render() {
  updateTop(); if (typeof gfxTarget === 'function') gfxTarget(null);
  const side = $('#side'), view = $('#view');
  // an edit redraws the page: keep the place the user was looking at (and the page's height until the parts that
  // load later are back), so the view does not jump to the top
  const keep = S.keepScroll; S.keepScroll = false;
  const y = window.scrollY;
  if (keep) { view.style.minHeight = view.offsetHeight + 'px'; clearTimeout(render.t); render.t = setTimeout(() => { view.style.minHeight = ''; }, 600); }
  if (S.pets) { side.replaceChildren(h('div', { class: 'hint' }, 'Other pets: play them and redraw their pictures.')); view.replaceChildren(...petsView().filter(x => x != null)); }
  else if (S.mode === 'beginner') {
    side.replaceChildren(...STEPS.map(([k, t], i) => h('a', { class: (S.step === k ? 'on ' : '') + (stepDone(k) ? 'done' : ''), onclick: () => { if (k === 'base' || S.project) { S.step = k; render(); } } },
      h('span', { class: 'n' }, i + 1), t)), roomPanel(), h('div', { class: 'hint' }, 'Advanced mode has every editor: tables, sound, games, menus, modules.'));
    view.replaceChildren(...beginnerView().filter(x => x != null));
  } else {
    side.replaceChildren(h('div', { class: 'hint' }, base() ? `${base()} · ${S.project.target === 'real12' ? '12 KB (original size)' : '16 KB (more room)'}` : 'Open a project, or pick a Tamagotchi in Beginner mode.'),
      roomPanel(),
      ...(S.project ? (S.project.modules.map((m, i) => h('a', { class: S.tab === 'project' && S.selMod === i ? 'on' : '', onclick: () => { S.tab = 'project'; S.selMod = i; render(); } }, h('span', { class: 'mono muted' }, String(i + 1).padStart(2)), m.use))) : []));
    view.replaceChildren(...(S.project ? [h('div', { class: 'tabs' }, TABS.map(([k, t]) => h('a', { class: S.tab === k ? 'on' : '', onclick: () => { S.tab = k; render(); } }, t))), ...advancedView().filter(x => x != null)] : [h('p', { class: 'lead' }, 'No project yet. Use Open, or switch to Beginner mode and pick a Tamagotchi.')]));
  }
  if (keep) { window.scrollTo(0, y); requestAnimationFrame(() => window.scrollTo(0, y)); }
}
function stepDone(k) {
  if (!S.project) return false;
  return { base: !!base(), character: S.step !== 'base' && S.step !== 'character', draw: !!mod('sprites'), behaviour: !!mod('tables'), secrets: !!mod('secrets'), extras: !!(mod('eggs') || mod('clock') || mod('minigame')), export: !!S.build?.ok }[k];
}

// ------------------------------------------------------------------ beginner
// Extras: eggs to choose from, the clock, ready-made games (the same panels as in Advanced; every one optional)
function extrasView() {
  const added = name => S.project.modules.some(m => m.use === 'minigame' && m.params?.program?.name === name);
  return [h('h2', {}, 'Extras'),
    h('p', { class: 'lead' }, 'All optional. Eggs to choose from at the start, how the clock looks, and ready-made games for the game menu. Each one takes a little room; the Room box on the left says how much is left.'),
    eggsPanel(),
    h('div', { class: 'secpanel', id: 'extras-clock' }, ...clockPanel()),
    h('div', { class: 'secpanel', id: 'extras-games' }, h('h3', {}, 'Ready-made games'),
      h('p', { class: 'muted' }, 'Each goes in the game menu (16 KB size). Change them, or build your own, under Advanced → Games.'),
      h('div', { class: 'tools' }, Object.values(GB_PRESETS).map(g => added(g.name) ? h('span', { class: 'badge ok' }, `${g.title} added`)
        : h('button', { class: 'small extras-game', 'data-game': g.name, onclick: async () => { await gbInstall(JSON.parse(JSON.stringify(g))); render(); } }, `+ ${g.title}`)))),
    h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'secrets'; render(); } }, '← Secret characters'),
      h('button', { class: 'primary', id: 'extras-next', onclick: () => { S.step = 'export'; render(); } }, 'Build and try it →'))];
}
function beginnerView() {
  if (S.step !== 'base' && !S.project) S.step = 'base';
  if (S.step === 'base') {
    const pick = async spec => {
      if (S.project && base() !== spec && S.project.modules.length) {
        const v = await dialog(h('p', {}, 'Start a new project on ' + spec + '? (Your changes so far stay in Undo.)'), [['Cancel', 'no'], ['Start', 'yes', 'primary']]);
        if (v !== 'yes') return;
      }
      if (S.project) S.hist.push(snap());
      S.project = newProject(spec); S.dirty = true; S.build = null; S.preview = null; S.roster = null; S.ed = null; scheduleRoom();
      try { await loadRoster(); } catch (e) { toast(e.message); return; }
      S.step = 'character'; render();
    };
    const eds = S.info.editions || [];
    const fam = f => f === 'P1' ? 'Tamagotchi (P1)' : 'Tamagotchi Angel / P2';
    if (S.info.web) return [h('h2', {}, 'Pick a Tamagotchi'), h('p', { class: 'lead' }, (S.info.public ? 'Made from your own dumps of the original Bandai toys.' : 'Every edition, made from your own ROM files.') +
        ' They stay in this browser: TamaKit runs here, nothing is uploaded. The original files are never changed: every build makes a new ROM.'), webRomsPanel(),
      ...baseCards()];
    return [h('h2', {}, 'Pick a Tamagotchi'), h('p', { class: 'lead' }, (S.info.public ? 'Made from your own dumps of the original Bandai toys (in ' : 'Every edition, in Japanese or English, made from your own ROM files (in ') + S.info.roms_dir + '). The original files are never changed: every build makes a new ROM.'),
      S.info.roms.length ? null : h('div', { class: 'note bad' }, 'No usable ROMs found. Put your Tamagotchi P1 / P2 ROM files in ' + S.info.roms_dir + ', then press Look again.'),
      (S.info.skipped || []).length ? h('div', { class: 'note warn', id: 'roms-skipped' }, h('b', {}, 'Files in the ROM folder that the kit cannot use:'),
        h('ul', {}, S.info.skipped.map(x => h('li', {}, h('span', { class: 'mono' }, x.file), ': ', x.why)))) : null,
      h('div', { class: 'tools' }, h('button', { id: 'roms-rescan', onclick: async () => { try { S.info = await api('rescan', {}); render(); toast(`${S.info.roms.length} ROM${S.info.roms.length === 1 ? '' : 's'} found`); } catch (e) { toast(e.message); } } }, 'Look again'),
        h('span', { class: 'muted' }, 'after adding or renaming ROM files; no restart needed')),
      ...baseCards()];
    function baseCards() { return ['P1', 'P2'].map(f => eds.some(e => e.family === f) ? h('div', {}, h('h3', {}, fam(f)), h('div', { class: 'cards' }, eds.filter(e => e.family === f).map(e => h('div', {
        class: 'card' + (base() === e.spec || base() === e.id ? ' on' : '') + (e.ok ? '' : ' off'), 'data-spec': e.spec, title: e.ok ? (e.owned ? 'your ROM file' : 'built from your ROMs') : e.needs,
        onclick: () => e.ok ? pick(e.owned ? e.id : e.spec) : toast(e.needs) },
        h('div', { class: 't' }, e.title), h('div', { class: 's' }, e.ok ? (e.owned ? 'your ROM' : 'made from your ROMs') : 'needs another ROM'))))) : null); }
  }
  if (!S.roster) { loadRoster().then(render); return [h('p', {}, h('span', { class: 'spinner' }), ' reading the ROM ...')]; }
  if (S.step === 'character') return [h('h2', {}, 'Pick a character'), h('p', { class: 'lead' }, 'Each life stage is a character. Pick one to redraw and to change how it behaves. A dot marks the ones you changed.'),
    h('div', { class: 'cards' }, allChars().map(c => h('div', { class: 'card' + (S.char === c.id ? ' on' : '') + (edited(c.id) ? ' edited' : ''), onclick: () => { S.char = c.id; S.pose = 0; S.step = 'draw'; render(); } },
      lcdCanvas(framesOf(c.id)[0], 5), h('div', { class: 't' }, c.name, ' ', charBadge(c.id)), h('div', { class: 's' }, c.isNew ? `new · ${framesOf(c.id).length} poses` : `${c.frames.length} poses`))),
      NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-char', title: rosterReason() || 'a 13th or 14th character, reached through the evolution table',
        onclick: () => { addNewChar(S.char < 12 ? S.char : 7); if (!rosterReason()) { S.step = 'draw'; render(); } } },
        h('div', { class: 't', style: 'font-size:28px;line-height:80px' }, '+'), h('div', { class: 't' }, 'New character'), h('div', { class: 's' }, 'starts as a copy of the one picked')) : null,
      NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-blank', title: rosterReason() || 'a new character with every pose blank: draw them one at a time',
        onclick: () => { const src = S.char < 12 ? S.char : 7; addNewChar(src); if (rosterReason()) return; const c = NEWCH.filter(k => newSpec(k)).pop();
          setNewChar(c, sp => { sp.frames = charInfo(c).frames.map(() => Array(16).fill('.'.repeat(16))); }); S.char = c; S.pose = 0; S.step = 'draw'; render(); } },
        h('div', { class: 't', style: 'font-size:28px;line-height:80px' }, '□'), h('div', { class: 't' }, 'From scratch'), h('div', { class: 's' }, 'blank tiles, drawn one at a time')) : null),
    NEWCH.some(k => newSpec(k)) ? h('p', { class: 'muted' }, 'New characters appear only where the evolution table sends the pet, or as a secret: set that in Tables → Evolution or in Secret characters. They need the 16 KB (emulator) size.') : null,
    h('p', { class: 'muted' }, '✓ = fine as it is; ✗ = something needs changing before it will work (hover it, or see Room in the sidebar). Checked after every change, before you build.'),
    h('div', { class: 'tools' }, h('button', { id: 'open-chart', onclick: () => { S.step = 'chart'; render(); } }, 'See the growth chart'))];
  if (S.step === 'chart') return chartView(true);
  if (S.step === 'draw') return drawView(true);
  if (S.step === 'behaviour') return behaviourView(true);
  if (S.step === 'secrets') return secretsView();
  if (S.step === 'extras') return extrasView();
  if (S.step === 'export') return buildView(false);
  return [];
}

// in the browser: ROM files are picked here (kept in this browser's storage), and can be taken out again
function webRomsPanel() {
  const inp = h('input', { type: 'file', id: 'web-rom-input', multiple: true, hidden: true, accept: '.bin,.rom,application/octet-stream', onchange: async e => {
    const add = [];
    for (const f of e.target.files) { const b = new Uint8Array(await f.arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); add.push({ name: f.name, b64: btoa(s) }); }
    e.target.value = '';
    try { S.info = await api('webroms', { add }); render(); toast(`${S.info.roms.length} ROM${S.info.roms.length === 1 ? '' : 's'} ready`); } catch (err) { toast(err.message, 8000); } } });
  const files = S.info.rom_files || [], usable = new Set(S.info.roms.map(r => r.file)), skipped = Object.fromEntries((S.info.skipped || []).map(x => [x.file, x.why]));
  return h('div', { class: 'secpanel', id: 'web-roms' }, h('h3', { style: 'margin-top:0' }, 'Your ROM files'),
    files.length ? h('ul', {}, files.map(f => h('li', { class: usable.has(f) ? '' : 'muted' }, h('span', { class: 'mono' }, f), ': ',
      usable.has(f) ? (S.info.roms.find(r => r.file === f)?.name || 'ready') : (skipped[f] || 'not used'), ' ',
      h('button', { class: 'small', title: 'take it out of this browser', onclick: async () => { try { S.info = await api('webroms', { remove: [f] }); render(); } catch (e) { toast(e.message); } } }, 'Remove')))) :
      h('p', { class: 'muted' }, 'No ROM files yet. Add your own dumps of the Japanese P1, the Japanese P2 or the retail English P1.'),
    h('div', { class: 'tools' }, h('button', { class: 'primary', id: 'web-rom-add', onclick: () => inp.click() }, 'Add ROM files…'), inp));
}

function newCharTools(c) {           // name, starting point, remove: for characters 12-13
  if (!c.isNew) return null;
  const name = h('input', { value: c.name, maxlength: 16, style: 'width:120px', 'aria-label': 'name' });
  name.onchange = () => setNewChar(c.id, sp => { sp.name = name.value.trim() || `NEW${c.id - 11}`; });
  return h('div', { class: 'tools', id: 'newchar' }, 'Name ', name, h('span', { class: 'sep' }), 'starts as a copy of ',
    h('select', { 'aria-label': 'copy of', onchange: e => { setNewChar(c.id, sp => { sp.copy_of = Number(e.target.value); delete sp.frames; delete sp.settings; }); render(); } },
      S.roster.map(r => h('option', { value: r.id, selected: r.id === c.copy_of }, `${hexId(r.id)} ${r.name}`))),
    h('span', { class: 'muted' }, ' (its poses, settings and moves)'), h('span', { class: 'sep' }),
    h('button', { id: 'blank-tiles', title: 'every pose empty: draw them one at a time', onclick: () => { if (!confirm(`Start ${c.name} from blank tiles? Its drawings go.`)) return; setNewChar(c.id, sp => { sp.frames = charInfo(c.id).frames.map(() => Array(16).fill('.'.repeat(16))); }); S.pose = 0; render(); } }, 'Blank tiles'),
    h('button', { id: 'fill-empty', title: 'poses not drawn yet show your first drawn pose, so the pet never disappears', onclick: () => {
      const f = framesOf(c.id); const first = f.find(x => x.join('').includes('#')); if (!first) return toast('draw one pose first');
      setNewChar(c.id, sp => { sp.frames = f.map(x => x.join('').includes('#') ? x : first.slice()); }); render(); } }, 'Fill empty poses'),
    h('span', { class: 'sep' }), perEggTool(c),
    h('button', { onclick: () => { if (!confirm(`Remove ${c.name}?`)) return; setNewChar(c.id, (sp, all) => { delete all[hexId(c.id)]; }); S.char = 1; S.step = 'character'; render(); } }, 'Remove this character'));
}
function perEggTool(c) {             // two eggs: where the evolution table gives this character, egg B can get the other new one
  const eggs = S.project.modules.some(m => m.use === 'two_eggs' || m.use === 'p2_two_eggs');
  const other = NEWCH.find(k => k !== c.id && newSpec(k));
  if (!eggs || other == null) return null;
  const pe = mod('roster')?.params?.per_egg?.B || {};
  return h('label', { id: 'peregg' }, 'in egg B ', h('select', { 'aria-label': 'in egg B', onchange: e => {
    commit(p => { const m = p.modules.find(x => x.use === 'roster'); m.params.per_egg = m.params.per_egg || {}; const B = m.params.per_egg.B = m.params.per_egg.B || {};
      if (e.target.value === 'same') delete B[hexId(c.id)]; else B[hexId(c.id)] = hexId(other);
      if (!Object.keys(B).length) delete m.params.per_egg.B; if (!Object.keys(m.params.per_egg).length) delete m.params.per_egg; }, true); render(); } },
    h('option', { value: 'same', selected: !pe[hexId(c.id)] }, `${c.name} too`),
    h('option', { value: 'other', selected: pe[hexId(c.id)] === hexId(other) }, `${charInfo(other).name} instead`)));
}
function drawView(beginner) {
  const c = charInfo(S.char); const frames = framesOf(S.char).map(f => f.slice());
  if (S.pose >= frames.length) S.pose = 0;
  S.half = S.half || 'whole';
  const SCALE = 22;
  const [y0, y1] = S.half === 'top' ? [0, 8] : S.half === 'bottom' ? [8, 16] : [0, 16];   // the rows tools and drawing may change
  const big = lcdCanvas(frames[S.pose], SCALE); big.style.cursor = 'crosshair'; big.id = 'pixed';
  const shade = () => { if (S.half === 'whole') return; const g = big.getContext('2d'); g.fillStyle = 'rgba(128,128,128,0.45)'; g.fillRect(0, (S.half === 'top' ? 8 : 0) * SCALE, 16 * SCALE, 8 * SCALE); };
  shade();
  let down = false, paintVal = null, work = frames[S.pose].map(r => r.split(''));
  const at = e => { const b = big.getBoundingClientRect(); return [Math.floor((e.clientX - b.left) / (b.width / 16)), Math.floor((e.clientY - b.top) / (b.height / 16))]; };
  const paint = e => {
    const [x, y] = at(e); if (x < 0 || y < y0 || x > 15 || y >= y1) return;
    if (paintVal === null) paintVal = S.tool === 'erase' || e.button === 2 ? '.' : (S.tool === 'toggle' ? (work[y][x] === '#' ? '.' : '#') : '#');
    work[y][x] = paintVal; paintLcd(big, work.map(r => r.join('')), SCALE); shade();
  };
  big.addEventListener('contextmenu', e => e.preventDefault());
  big.addEventListener('pointerdown', e => { down = true; paintVal = null; big.setPointerCapture(e.pointerId); paint(e); });
  big.addEventListener('pointermove', e => { if (down) paint(e); });
  big.addEventListener('pointerup', () => { if (!down) return; down = false; const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = work.map(r => r.join('')); setFrames(S.char, f); render(); });
  // tools change only the chosen half (rows y0..y1); shifting up / down rolls within it
  const op = fn => () => { const f = framesOf(S.char).map(x => x.slice()); const part = f[S.pose].slice(y0, y1); const done = fn(part);
    f[S.pose] = f[S.pose].slice(0, y0).concat(done, f[S.pose].slice(y1)); setFrames(S.char, f); render(); };
  const tool = (k, t) => h('button', { class: S.tool === k ? 'on' : '', onclick: () => { S.tool = k; render(); } }, t);
  const halfBtn = (k, t) => h('button', { class: S.half === k ? 'on' : '', id: 'half-' + k, onclick: () => { S.half = k; render(); } }, t);
  const stockF = c.frames;
  const blank = Array(y1 - y0).fill('.'.repeat(16));
  const putPose = rows => { const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = rows; setFrames(S.char, f); render(); };
  gfxTarget({ sizes: [{ w: 16, h: 16, label: `pose ${S.pose}, upper and lower halves`, apply: putPose }].concat(S.half === 'whole' ? [] :
      [{ w: 16, h: 8, label: `the ${S.half} half of pose ${S.pose}`, apply: rows => { const f = framesOf(S.char)[S.pose]; putPose(S.half === 'top' ? rows.concat(f.slice(8)) : f.slice(0, 8).concat(rows)); } }]),
    sheet: fr => { const n = frames.length; if (S.char < 12 && fr.length !== n) { toast(`the picture has ${fr.length} poses; ${c.name} has ${n}`); return; }
      setFrames(S.char, fr); render(); toast(`${fr.length} poses placed`); } });
  return [h('h2', {}, beginner ? `Draw ${c.name}` : `Graphics: ${c.name}`), newCharTools(c),
    h('p', { class: 'lead' }, 'Click or drag to draw; right-click (or the eraser) to erase. Each pose is 16 × 16 dots: a top half and a bottom half. The game picks the pose; this changes how it looks. Paste (Ctrl+V) or drop a picture to place it: one pose, a half, or every pose at once.'),
    h('div', { class: 'row' },
      h('div', {}, big,
        h('div', { class: 'tools' }, 'Work on ', halfBtn('whole', 'Whole pose'), halfBtn('top', 'Top half'), halfBtn('bottom', 'Bottom half'),
          S.half !== 'whole' ? h('button', { id: 'pick-half', onclick: () => pickHalf(S.half).then(v => { if (!v) return;
            if (v.src.c === S.char && v.src.pose === S.pose) { toast('That is this half itself.'); return; }
            const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = withHalf(f[S.pose], S.half, v.rows);
            setLink(S.char, S.pose, S.half, v.src); setFrames(S.char, f); render(); toast(`Linked to ${v.who}: it uses that half's space in the ROM.`); }) }, `Use a ${S.half} half from a character…`) : null),
        linkLine(),
        h('div', { class: 'tools' }, tool('draw', 'Pencil'), tool('erase', 'Eraser'), tool('toggle', 'Flip a dot'),
          h('span', { class: 'sep' }),
          h('button', { onclick: op(f => f.map(r => r.split('').reverse().join(''))) }, 'Mirror'),
          h('button', { onclick: op(f => f.map(r => r.replace(/[#.]/g, ch => ch === '#' ? '.' : '#'))) }, 'Invert'),
          h('button', { onclick: op(f => f.map(r => r.slice(1) + r[0])) }, '←'), h('button', { onclick: op(f => f.map(r => r[15] + r.slice(0, 15))) }, '→'),
          h('button', { onclick: op(f => f.slice(1).concat([f[0]])) }, '↑'), h('button', { onclick: op(f => [f[f.length - 1]].concat(f.slice(0, f.length - 1))) }, '↓'),
          h('button', { onclick: op(() => blank.slice()) }, 'Clear'),
          h('button', { onclick: op(() => stockF[S.pose].slice(y0, y1)), title: 'Back to the original' }, 'Original')),
        h('div', { class: 'poses' }, frames.map((f, i) => h('div', { class: 'p' + (i === S.pose ? ' on' : '') + (f.join() !== (stockF[i] || []).join() ? ' edited' : '') + (f.join('').includes('#') ? '' : ' empty'), title: `pose ${i}`, onclick: () => { S.pose = i; render(); } }, lcdCanvas(f, 3)))),
        h('div', { class: 'tools' },
          h('button', { onclick: () => { if (S.pose > 0) { const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = f[S.pose - 1].slice(); setFrames(S.char, f); render(); } } }, 'Copy the pose before'),
          h('button', { onclick: () => { setFrames(S.char, stockF.map(x => x.slice())); render(); } }, 'All poses back to the original')),
        h('div', { class: 'tools' },
          h('button', { id: 'save-image', title: 'Every pose in one picture, to keep or to draw on elsewhere', onclick: () => saveCharImage(c.name, framesOf(S.char)) }, 'Save as image'),
          h('label', { class: 'button', title: 'A picture saved with "Save as image" (or laid out the same way)' }, 'Load from image',
            h('input', { type: 'file', id: 'load-image', accept: 'image/png,image/*', style: 'display:none', onchange: e => loadCharImage(e.target.files[0], frames.length).then(fr => { if (fr) { setFrames(S.char, fr); render(); toast(`${fr.length} poses loaded`); } }) })))),
      h('div', { class: 'panel' }, h('div', { class: 'muted' }, 'On the screen'), lcdScreen(frames[S.pose]),
        h('div', { class: 'muted', style: 'margin-top:10px;font-size:12px;max-width:260px' }, 'Halves that look the same, or are mirror images, share space in the ROM, also with other characters: "Use a half from a character" pools them. A blank half needs none. If a drawing does not fit, the build says how many tiles are over.'))),
    beginner ? h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'character'; render(); } }, '← Characters'), h('button', { class: 'primary', onclick: () => { S.step = 'behaviour'; render(); } }, 'Next: behaviour →')) : null];
}
function linkLine() {
  const parts = ['top', 'bottom'].map(half => { const L = linkOf(S.char, S.pose, half); if (!L) return null;
    return h('div', { class: 'linkline', 'data-half': half }, `🔗 ${half === 'top' ? 'Top' : 'Bottom'} half: linked to ${charName(L.c)}, pose ${L.pose}${L.mirror ? ' (mirrored)' : ''}: it uses that half's space in the ROM, none of its own. `,
      h('button', { class: 'small', onclick: () => { setLink(S.char, S.pose, half, null); render(); toast('Unlinked: it is your own drawing now (it keeps the same dots until you draw).'); } }, 'Unlink')); }).filter(Boolean);
  return parts.length ? h('div', { id: 'link-line' }, ...parts) : null;
}
// every distinct top or bottom half the characters use now (mirror images count once): pick one to reuse
function pickHalf(which) {
  return new Promise(res => {
    const seen = new Map();
    for (const ch of allChars()) framesOf(ch.id).forEach((f, i) => {
      const rows = which === 'top' ? f.slice(0, 8) : f.slice(8, 16); if (!rows.join('').includes('#')) return;
      const k = rows.join('/'), km = rows.map(r => r.split('').reverse().join('')).join('/');
      if (!seen.has(k) && !seen.has(km)) seen.set(k, { rows, who: `${ch.name}, pose ${i}`, src: { c: ch.id, pose: i, half: which, mirror: false } });
    });
    let chosen = null;
    const grid = h('div', { class: 'halves' }, [...seen.values()].map(v => h('div', { class: 'gl half', title: v.who, onclick: () => { chosen = v; $('#dlg').close('ok'); } }, lcdCanvas(v.rows, 3, 16, 8))));
    dialog(h('div', {}, h('h3', { style: 'margin-top:0' }, `Use a ${which} half`), h('p', { class: 'muted' }, 'The half you pick is linked: it stays the same as that character\'s half and uses its space in the ROM (no room of its own). Hover for whose it is. Drawing on it later makes it your own again.'), grid), [['Cancel', 'no']]).then(() => res(chosen));
  });
}
// image layout: one row of poses, 16 x 16 each, a 1-dot gap, drawn 4 times bigger (what `sprites export --scale 4` writes)
function saveCharImage(name, frames) {
  const s = 4, c = document.createElement('canvas'); c.width = (frames.length * 17 - 1) * s; c.height = 16 * s;
  const g = c.getContext('2d'); g.fillStyle = '#ffffff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#000000';
  frames.forEach((f, i) => f.forEach((r, y) => { for (let x = 0; x < 16; x++) if (r[x] === '#') g.fillRect((i * 17 + x) * s, y * s, s, s); }));
  c.toBlob(b => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name.replace(/[^A-Za-z0-9 ._-]/g, '').trim() + ' poses.png'; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); }, 'image/png');
}
function loadCharImage(file, want) {
  return new Promise(res => {
    if (!file) return res(null);
    const img = new Image(); img.onload = () => {
      const s = img.height / 16, n = (img.width / s + 1) / 17;
      if (!Number.isInteger(s) || s < 1 || !Number.isInteger(n)) { toast(`this picture is ${img.width} × ${img.height}: a row of 16 × 16 poses with 1-dot gaps (at any whole scale) was expected`); return res(null); }
      if (want && n !== want && S.char < 12) { toast(`the picture has ${n} poses; ${charInfo(S.char).name} has ${want}`); return res(null); }
      if (n < 1 || n > 16) { toast('1 to 16 poses'); return res(null); }
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0);
      const d = g.getImageData(0, 0, img.width, img.height).data;
      const dark = (x, y) => { const i = ((y * s + (s >> 1)) * img.width + x * s + (s >> 1)) * 4; return d[i + 3] > 127 && d[i] + d[i + 1] + d[i + 2] < 384; };
      res(Array.from({ length: n }, (_, k) => Array.from({ length: 16 }, (_, y) => Array.from({ length: 16 }, (_, x) => dark(k * 17 + x, y) ? '#' : '.').join(''))));
    };
    img.onerror = () => { toast('that file is not a picture this app can read'); res(null); };
    img.src = URL.createObjectURL(file);
  });
}
function lcdScreen(frame) {                 // the pet in the middle of the 32 x 16 screen
  const rows = []; for (let y = 0; y < 16; y++) rows.push('........' + frame[y] + '........');
  return lcdCanvas(rows, 7);
}

function behaviourView(beginner) {
  const c = charInfo(S.char); const rec = recordOf(S.char); const st = stockRecord(S.char);
  const shared = c.shared_with != null ? S.roster[c.shared_with].name : (c.shares.length ? c.shares.map(i => S.roster[i].name).join(', ') : null);
  const fields = (beginner ? S.info.friendly : Object.keys(rec).filter(k => k !== 'character').map(k => [k, k.replace(/_/g, ' '), '', 0, 9999]))
    .filter(([k]) => k in rec && !(family() === 'P2' && k.endsWith('_P1')));
  return [h('h2', {}, beginner ? `How ${c.name} behaves` : `Settings: ${c.name}`), newCharTools(c),
    h('p', { class: 'lead' }, 'These are the character’s own numbers in the ROM. Original values are marked; a dot shows what you changed.'),
    shared ? h('div', { class: 'note warn' }, `${c.name} shares these settings with ${shared} in the ROM: changes apply to both.`) : null,
    ...fields.map(([k, label, unit, lo, hi]) => {
      const v = rec[k]; const isNever = (k === 'wake_hour' || k === 'bed_hour') && v === 255;
      const out = h('span', { class: 'v' }, isNever ? 'never' : `${v} ${unit}`);
      const inp = beginner && hi - lo <= 255 ? h('input', { type: 'range', min: lo, max: hi, value: isNever ? lo : v, 'aria-label': label })
        : h('input', { type: 'number', min: 0, max: 65535, value: v, 'aria-label': label });
      inp.oninput = e => { out.textContent = `${e.target.value} ${unit}`; };
      inp.onchange = e => { setSetting(S.char, k, Number(e.target.value)); render(); };
      return h('div', { class: 'field' + (v !== st[k] ? ' changed' : '') }, h('label', {}, label, h('div', { class: 'muted', style: 'font-size:11px' }, `original: ${st[k] === 255 && unit === 'h' ? 'never' : st[k]}`)), inp, out);
    }),
    h('div', { class: 'tools' }, h('button', { onclick: () => { for (const [k] of fields) if (rec[k] !== st[k]) setSetting(S.char, k, st[k]); render(); } }, 'All back to the original')),
    behindPanel(),
    beginner ? h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'draw'; render(); } }, '← Draw'), h('button', { class: 'primary', onclick: () => { S.step = 'export'; render(); } }, 'Next: build and try it →')) : null];
}

// small graphics drawn beside the pet: in front (as the toy does) or behind it (behind_pet module); for every character
function behindPanel() {
  const host = h('div', { class: 'secpanel', id: 'behind-panel' }, h('span', { class: 'spinner' }));
  editorData().then(E => {
    const on = new Set(mod('behind_pet')?.params?.behind || []);
    const set = (g, v) => commit(p => {
      if (!p.modules.some(m => m.use === 'behind_pet')) {
        if (!p.modules.some(m => m.use === 'bank1_tables' || m.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
        addModule(p, 'behind_pet', { behind: [] }); p.target = 'emulator16';
      }
      const m = p.modules.find(x => x.use === 'behind_pet'); const b = new Set(m.params.behind || []); v ? b.add(g) : b.delete(g); m.params.behind = [...b].sort();
      if (!m.params.behind.length) p.modules.splice(p.modules.indexOf(m), 1);
    });
    host.replaceChildren(h('h3', {}, 'In front of the pet, or behind it?'),
      h('p', { class: 'muted' }, 'The toy draws these small graphics over the pet. Put one behind it and the pet stays whole: the graphic shows only around its outline. Poop behind the pet also stops the picture shifting left to make room.'),
      ...E.behind.map(site => h('div', { class: 'treerow' }, h('span', { style: 'min-width:16em' }, site.name),
        site.glyphs.map(g => h('label', { class: 'chip', title: 'graphic ' + g }, h('input', { type: 'checkbox', 'data-g': g, checked: on.has(g), onchange: e => set(g, e.target.checked) }),
          lcdCanvas(E.glyphs[g], 3), ' behind')))));
  }).catch(e => host.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  return host;
}
async function editorData() { if (!S.edData || S.edData.base !== base()) { S.edData = await api('editor?base=' + encodeURIComponent(base())); } return S.edData; }

// ------------------------------------------------------------------ build, export, preview
function buildView(advanced) {
  const target = S.project.target;
  const els = [h('h2', {}, advanced ? 'Build & preview' : 'Build and try it'),
    h('p', { class: 'lead' }, 'Building makes a new ROM from the original and your changes, then checks it. Download it for your emulator.'),
    h('div', { class: 'field' }, h('label', {}, 'ROM size'), h('select', { onchange: e => commit(p => { p.target = e.target.value; }) },
      h('option', { value: 'real12', selected: target === 'real12' }, '12 KB: the original size (emulators load it as a P1 / P2)'),
      h('option', { value: 'emulator16', selected: target === 'emulator16' }, '16 KB: more room (emulators that go by file size may take it for a 16 KB model, such as Angel, Morino or Umino)')), h('span')),
    advanced ? h('label', { style: 'display:block;margin:6px 0' }, h('input', { type: 'checkbox', checked: S.checkRuns, onchange: e => { S.checkRuns = e.target.checked; } }), ' also play it in the emulator to check it (slower)') : null,
    h('div', { class: 'tools' }, h('button', { class: 'primary', id: 'btn-build', disabled: S.building, onclick: doBuild }, S.building ? 'Building …' : 'Build')),
    h('div', { id: 'build-out' }, S.build ? buildResult(S.build) : null)];
  if (S.build?.ok) els.push(livePanel(), h('h3', {}, 'Watch a scripted run'), previewControls(), h('div', { id: 'preview-out' }, S.preview ? player(S.preview) : null));
  return els;
}
function makeRoom() {               // the modules that free bank-0 words and change nothing the player sees
  commit(p => {
    p.target = 'emulator16';
    const has = id => p.modules.some(m => m.use === id);
    if (!has('bank1_tables') && !has('p2_two_eggs')) addModule(p, 'bank1_tables', {});
    if (!has('no_lcd_test')) addModule(p, 'no_lcd_test', {});
    if (!has('overlays_bank1')) addModule(p, 'overlays_bank1', {});
    const snd = p.modules.find(m => m.use === 'sounds');
    if (snd) snd.params = Object.assign({}, snd.params, { page: 'bank1' }); else addModule(p, 'sounds', { page: 'bank1' });
  }, true);
  toast('Added: no_lcd_test, overlays_bank1, sounds in bank 1. Build again.'); render();
}
async function playNow() {          // one press from anywhere: build if anything changed since the last build, then play it live
  if (!S.project || S.building) return;
  if (S.mode === 'advanced') S.tab = 'build'; else S.step = 'export';
  if (LIVE.sid) await liveStop();
  if (!S.build?.ok) { await doBuild(); if (!S.build?.ok) { toast('The build did not go through; see the message on this page.', 6000); return; } }
  await liveStart();
  document.getElementById('live-panel')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
}
async function doBuild() {
  S.building = true; render();
  try {
    const proj = JSON.parse(JSON.stringify(S.project)); proj.name = proj.name || S.name || 'untitled';
    const { job } = await api('build', { project: proj, check: S.mode === 'advanced' && S.checkRuns });
    const j = await waitJob(job);
    S.buildJob = job; S.preview = null;
    S.build = j.status === 'done' ? j.result : { ok: false, error: j.error, problem: j.problem };
  } catch (e) { S.build = { ok: false, error: e.message }; }
  S.building = false; scheduleRoom(); render();
}
function buildResult(b) {
  if (b.problem) return problemPanel(b.problem);
  if (b.error) return h('div', { class: 'note bad' }, h('b', {}, 'The build stopped: '), b.error,
    /Bank 0 is nearly full/.test(b.error) ? h('div', { class: 'tools', style: 'margin-top:8px' }, h('button', { id: 'make-room', class: 'primary', onclick: makeRoom }, 'Free bank-0 room'),
      h('span', { class: 'muted' }, ' adds what frees room without changing the game: the hidden LCD test goes, the overlay table and the sounds move to bank 1 (16 KB)')) : null,
    /full|room|could not place/i.test(b.error) ? fitPanel() : null);
  const errs = (b.findings || []).filter(f => f.severity === 'error'), warns = (b.findings || []).filter(f => f.severity === 'warning');
  return h('div', {},
    h('div', { class: 'note ' + (b.ok ? 'ok' : 'bad') }, b.ok ? h('b', {}, 'Built and checked. ') : h('b', {}, 'Not usable yet: the checks found errors. '),
      b.ok ? (b.fits ? h('span', { class: 'badge ok' }, 'original size (12 KB)') : h('span', { class: 'badge warn' }, '16 KB: uses the extra room')) : null,
      b.ok ? h('div', { class: 'muted', style: 'margin-top:6px' }, `${b.words_changed} words changed · free: ${b.free.bank0} words in the first half, ${b.free.bank1_below_12k + b.free.above_12k} in the second`) : null,
      b.ok ? h('div', { class: 'tools' }, h('a', { href: b.rom + '&name=' + encodeURIComponent(S.name || 'tamagotchi'), download: '' }, h('button', { class: 'primary' }, 'Download the ROM')),
        h('a', { href: b.patch, download: '' }, h('button', {}, 'Patch file')), h('a', { href: b.report, download: '' }, h('button', {}, 'Build report')),
        h('button', { id: 'btn-share-mod', title: 'one file to give to others: the project and a preview, no ROM content', onclick: shareMod }, 'Share as a mod…')) : null),
    (errs.length || warns.length || S.mode === 'advanced') ? findingsTable(b.findings || []) : null,
    S.mode === 'advanced' && b.notes?.length ? h('details', {}, h('summary', {}, `${b.notes.length} notes from the modules`), h('pre', { class: 'mono', style: 'white-space:pre-wrap;font-size:12px' }, b.notes.join('\n'))) : null);
}
function findingsTable(F) {
  if (!F.length) return h('div', { class: 'muted' }, 'No findings.');
  const order = { error: 0, warning: 1, info: 2, note: 3 };
  return h('table', { class: 'findings' }, [...F].sort((a, b) => (order[a.severity] ?? 9) - (order[b.severity] ?? 9)).slice(0, 200).map(f =>
    h('tr', {}, h('td', { class: 'sev-' + f.severity }, f.severity), h('td', { class: 'mono' }, f.rule), h('td', {}, f.message, f.where ? h('span', { class: 'muted mono' }, ' @' + f.where) : null))));
}
function previewControls() {
  const sel = h('select', { onchange: e => { S.previewPreset = e.target.value; } }, Object.entries(S.info.presets).map(([k, t]) => h('option', { value: k, selected: S.previewPreset === k }, t)));
  return h('div', { class: 'tools' }, sel, h('button', { disabled: S.previewing, onclick: async () => {
    S.previewing = true; render();
    try { const { job } = await api('preview', { job: S.buildJob, preset: S.previewPreset }); const j = await waitJob(job); S.preview = j.status === 'done' ? j.result : null; if (!S.preview) toast(j.error, 6000); }
    catch (e) { toast(e.message, 6000); }
    S.previewing = false; render();
  } }, S.previewing ? 'Running the ROM …' : 'Run it'), h('span', { class: 'muted' }, 'The emulator plays the new ROM from power-on; the egg hatches after about 5 minutes of pet time (a few seconds here).'));
}
function player(pv) {
  const scr = lcdCanvas(pv.frames[0], 9); let i = 0, timer = null, speed = 1;
  const slider = h('input', { type: 'range', min: 0, max: pv.frames.length - 1, value: 0 });
  const tlab = h('span', { class: 'mono' });
  const chart = h('canvas', { class: 'timeline' });
  const show = k => { i = k; paintLcd(scr, pv.frames[i], 9); slider.value = i; tlab.textContent = `${(pv.start + i / pv.fps).toFixed(2)} s`; drawChart(chart, pv, i); };
  slider.oninput = e => { stop(); show(Number(e.target.value)); };
  const stop = () => { if (timer) clearInterval(timer); timer = null; btn.textContent = 'Play'; };
  const btn = h('button', { onclick: () => {
    if (timer) return stop();
    btn.textContent = 'Pause';
    timer = setInterval(() => { if (i >= pv.frames.length - 1) return stop(); show(i + 1); }, 1000 / (pv.fps * speed));
  } }, 'Play');
  const sp = h('select', { onchange: e => { speed = Number(e.target.value); if (timer) { stop(); btn.click(); } } }, [1, 2, 4, 8].map(v => h('option', { value: v }, `${v}×`)));
  setTimeout(() => show(0));
  return h('div', { class: 'player panel' }, scr, h('div', { class: 'ctl' }, btn, sp, slider, tlab), chart,
    h('div', { class: 'muted', style: 'font-size:12px' }, 'The chart: hunger (filled) and happiness (line), 0-4 hearts, second by second; the marker is the frame shown.'));
}
function drawChart(c, pv, i) {
  const W = c.clientWidth || 600, H = 70; c.width = W; c.height = H; const g = c.getContext('2d');
  const css = getComputedStyle(document.documentElement); const n = pv.ram.length;
  g.clearRect(0, 0, W, H); if (!n) return;
  const x = t => (t / Math.max(1, n - 1)) * (W - 2) + 1, y = v => H - 4 - Math.min(4, v / 4) / 4 * (H - 10);
  g.fillStyle = css.getPropertyValue('--line'); g.beginPath(); g.moveTo(x(0), H);
  pv.ram.forEach((r, k) => g.lineTo(x(k), y(r.hunger))); g.lineTo(x(n - 1), H); g.fill();
  g.strokeStyle = css.getPropertyValue('--accent'); g.lineWidth = 2; g.beginPath(); pv.ram.forEach((r, k) => k ? g.lineTo(x(k), y(r.happy)) : g.moveTo(x(k), y(r.happy))); g.stroke();
  g.fillStyle = css.getPropertyValue('--ink'); g.fillRect(x(i / pv.fps) - 1, 0, 2, H);
}

// ------------------------------------------------------------------ advanced
function advancedView() {
  if (!S.roster && base()) { loadRoster().then(render); return [h('p', {}, h('span', { class: 'spinner' }), ' reading the ROM ...')]; }
  switch (S.tab) {
    case 'project': return projectView();
    case 'characters': return charactersView();
    case 'tables': return tablesView();
    case 'sound': return soundView();
    case 'scenes': return scenesView();
    case 'minigames': return gamesView();
    case 'menus': return menusView();
    case 'tree': return treeView();
    case 'secrets': return secretsView();
    case 'translate': return translateView();
    case 'chart': return chartView(false);
    case 'build': return buildView(true);
  }
  return [];
}
function projectView() {
  const mods = S.project.modules; const fam = family();
  if (S.selMod >= mods.length) S.selMod = Math.max(0, mods.length - 1);
  const avail = S.info.modules.filter(m => !m.families.length || m.families.includes(fam));
  const add = h('select', {}, h('option', { value: '' }, 'Add a module …'), avail.map(m => h('option', { value: m.id }, `${m.id} — ${m.title}`)));
  add.onchange = e => { const id = e.target.value; if (!id) return; commit(p => { const exists = p.modules.some(x => x.use === id); if (!exists || id === 'minigame') addModule(p, id, {}, id === 'minigame'); }); S.selMod = S.project.modules.findIndex(x => x.use === id); render(); };
  const m = mods[S.selMod]; const info = m && S.info.modules.find(x => x.id === m.use);
  return [h('h2', {}, 'Project'), h('p', { class: 'lead' }, 'A project is the original ROM plus a list of modules, applied in this order. Every editor here writes into these modules.'),
    h('div', { class: 'row' },
      h('div', { style: 'min-width:320px;flex:1;max-width:460px' }, h('div', { class: 'mods' }, mods.map((x, i) => h('div', { class: 'm' + (i === S.selMod ? ' on' : ''), onclick: () => { S.selMod = i; render(); } },
        h('span', { class: 'i' }, i + 1), h('div', {}, h('b', {}, x.use), h('div', { class: 'muted', style: 'font-size:12px' }, (S.info.modules.find(y => y.id === x.use) || {}).title || '')),
        h('span', {}, h('button', { class: 'small', title: 'Up', onclick: e => { e.stopPropagation(); if (i) commit(p => { [p.modules[i - 1], p.modules[i]] = [p.modules[i], p.modules[i - 1]]; }); S.selMod = Math.max(0, i - 1); } }, '↑'),
          h('button', { class: 'small', title: 'Down', onclick: e => { e.stopPropagation(); if (i < mods.length - 1) commit(p => { [p.modules[i + 1], p.modules[i]] = [p.modules[i], p.modules[i + 1]]; }); S.selMod = i + 1; } }, '↓'),
          h('button', { class: 'small', title: 'Remove', onclick: e => { e.stopPropagation(); commit(p => p.modules.splice(i, 1)); } }, '✕'))))),
        mods.length ? null : h('p', { class: 'muted' }, 'No modules: this project rebuilds the original ROM.'), add),
      m ? h('div', { style: 'flex:1;min-width:360px' }, h('h3', { style: 'margin-top:0' }, m.use), h('p', { class: 'muted' }, info?.description || ''), paramsEditor(S.selMod)) : null)];
}
function paramsEditor(i) {
  const m = S.project.modules[i];
  const ta = h('textarea', { rows: 18, spellcheck: 'false' }); ta.value = JSON.stringify(m.params || {}, null, 1);
  const msg = h('div', { class: 'muted' }, 'Parameters (JSON). Defaults: ' + JSON.stringify((S.info.modules.find(x => x.id === m.use) || {}).params || {}));
  ta.oninput = () => { try { JSON.parse(ta.value); msg.className = 'muted'; msg.textContent = 'Valid JSON. Apply to keep it.'; } catch (e) { msg.className = 'err'; msg.textContent = e.message; } };
  return h('div', {}, ta, msg, h('div', { class: 'tools' }, h('button', { class: 'primary', onclick: () => {
    let v; try { v = JSON.parse(ta.value); } catch (e) { toast(e.message); return; }
    commit(p => { p.modules[i].params = v; }); toast('Applied. Build to check it.');
  } }, 'Apply')));
}
function charactersView() {
  return [h('div', { class: 'cards', style: 'grid-template-columns:repeat(auto-fill,minmax(110px,1fr));margin-bottom:18px' }, allChars().map(c => h('div', { class: 'card' + (S.char === c.id ? ' on' : '') + (edited(c.id) ? ' edited' : ''), onclick: () => { S.char = c.id; S.pose = 0; render(); } },
    lcdCanvas(framesOf(c.id)[0], 3), h('div', { class: 't', style: 'font-size:12px' }, `${c.id.toString(16).toUpperCase()} ${c.name} `, charBadge(c.id)))),
    NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-char', title: rosterReason() || 'a new character (C or D), reached through the evolution table',
      onclick: () => { addNewChar(S.char < 12 ? S.char : 7); render(); } }, h('div', { class: 't', style: 'font-size:22px' }, '+'), h('div', { class: 't', style: 'font-size:12px' }, 'New character')) : null),
    ...drawView(false), ...behaviourView(false)];
}

function soundView() {
  const sm = mod('sounds'); const prm = sm?.params || { jingles: {}, events: {}, page: 'stock' };
  const out = [h('h2', {}, 'Sound'), h('p', { class: 'lead' }, 'Each jingle is drawn on a tracker grid: the buzzer’s 8 notes, one column per tick (27 ms), a beat every 4 ticks and a bar every 16. Pick a note length and click, or play the keyboard. Play, pause, repeat and the volume are for listening here (and the .wav): the toy’s buzzer has one loudness.')];
  const box = h('div', {}, h('span', { class: 'spinner' }));
  soundInfo().then(si => {
    const jn = Object.keys(prm.jingles || {});
    const setP = fn => commit(p => { const m = ensureMod(p, 'sounds', { jingles: {}, events: {}, page: 'stock' }); m.params.jingles = m.params.jingles || {}; m.params.events = m.params.events || {}; fn(m.params); });
    box.replaceChildren(
      h('div', { class: 'field' }, h('label', {}, 'Where the jingles live'), h('select', { onchange: e => setP(q => { q.page = e.target.value; }) },
        h('option', { value: 'stock', selected: (prm.page || 'stock') === 'stock' }, 'the original place (12 KB; full)'),
        h('option', { value: 'bank1', selected: prm.page === 'bank1' }, 'moved to the second half (16 KB; ~120 words more)')), h('span')),
      h('h3', {}, 'Your jingles'),
      ...jn.map(n => {
        const setQ = fn => commit(p => { const m = ensureMod(p, 'sounds', { jingles: {}, events: {}, page: 'stock' }); m.params.jingles = m.params.jingles || {}; m.params.events = m.params.events || {}; fn(m.params); }, true);
        const rename = h('input', { value: n, style: 'width:120px', title: 'the jingle\'s name', onchange: e => { const nn = e.target.value.trim(); if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nn) || nn in prm.jingles) { toast('names: letters, digits, _ (and not one already used)'); e.target.value = n; return; }
          setP(q => { q.jingles[nn] = q.jingles[n]; delete q.jingles[n]; for (const k in q.events) if (q.events[k] === n) q.events[k] = nn; }); } });
        const head = h('div', { class: 'tools', style: 'margin-top:0' }, h('b', {}, '♪ '), rename,
          h('button', { class: 'small', onclick: () => { if (confirm(`Remove ${n}?`)) setP(q => { delete q.jingles[n]; for (const k in q.events) if (q.events[k] === n) delete q.events[k]; }); } }, 'remove'));
        return trackerRow(n, prm.jingles[n], si, t => setQ(q => { q.jingles[n] = t; }), head);
      }),
      h('div', { class: 'tools' }, h('button', { onclick: () => { let k = 1; while (('tune' + k) in (prm.jingles || {})) k++; setP(q => { q.jingles['tune' + k] = 'C7:4 F7:4 G#7:8'; }); } }, 'Add a jingle'),
        si.events.length ? h('select', { onchange: e => { const ev = si.events.find(x => x.event === e.target.value); if (!ev) return; let k = ev.event, j = 1; while (k in (prm.jingles || {})) k = ev.event + '_' + (++j); setP(q => { q.jingles[k] = ev.notes; }); } },
          h('option', { value: '' }, 'Start from an original…'), si.events.map(ev => h('option', { value: ev.event }, ev.event))) : null),
      h('h3', {}, 'Events'),
      h('table', { class: 'findings' }, si.events.map(ev => h('tr', {}, h('td', { class: 'mono' }, ev.event), h('td', {}, ev.doc),
        h('td', {}, h('button', { class: 'small', onclick: () => playText(ev.notes) }, '▶ original')),
        h('td', {}, h('select', { onchange: e => setP(q => { if (e.target.value === 'stock') delete q.events[ev.event]; else q.events[ev.event] = e.target.value; }) },
          h('option', { value: 'stock' }, 'original'), jn.map(n => h('option', { value: n, selected: prm.events?.[ev.event] === n }, n))))))));
  }).catch(e => box.replaceChildren(h('div', { class: 'note bad' }, e.message)));
  out.push(box); return out;
}
function jingleRow(name, text, si, setP) {
  const inp = h('input', { value: text, style: 'width:100%;font-family:var(--mono)', spellcheck: 'false' });
  const info = h('div', { class: 'muted', style: 'font-size:12px' });
  const roll = h('canvas', { class: 'roll', width: 640, height: 8 * 12 + 2 });
  const parse = async t => { const r = await api('notes', { text: t }); info.textContent = r.ok ? `${r.notes.length} notes · ${r.seconds.toFixed(2)} s · ${r.words} words` : r.error; info.className = r.ok ? 'muted' : 'err'; if (r.ok) drawRoll(roll, r.notes); return r; };
  parse(text);
  inp.onchange = () => setP(q => { q.jingles[name] = inp.value; });
  inp.oninput = () => parse(inp.value);
  roll.addEventListener('pointerdown', async e => {            // click: set that tick's pitch (or a rest on the lowest line)
    const r = await api('notes', { text: inp.value }); if (!r.ok) return;
    const ticks = []; for (const [p, n] of r.notes) for (let k = 0; k < n; k++) ticks.push(p);
    const b = roll.getBoundingClientRect(); const cw = 640 / Math.max(48, ticks.length + 8);
    const col = Math.floor((e.clientX - b.left) / (b.width / 640) / cw), row = Math.floor((e.clientY - b.top) / (b.height / roll.height) / 12);
    const p = row >= 8 ? null : row;                          // rows: C8 (top) ... D6
    while (ticks.length <= col) ticks.push(null);
    ticks[col] = e.button === 2 || ticks[col] === p ? null : p;
    while (ticks.length && ticks[ticks.length - 1] === null) ticks.pop();
    const notes = []; for (const t of ticks) { if (notes.length && notes[notes.length - 1][0] === t) notes[notes.length - 1][1]++; else notes.push([t, 1]); }
    inp.value = notes.map(([p, n]) => `${p === null ? '-' : si.notes[p]}:${n}`).join(' ') || 'C7:4';
    await parse(inp.value); setP(q => { q.jingles[name] = inp.value; });
  });
  roll.addEventListener('contextmenu', e => e.preventDefault());
  const rename = h('input', { value: name, style: 'width:120px', onchange: e => { const nn = e.target.value.trim(); if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nn)) { toast('names: letters, digits, _'); return; }
    setP(q => { q.jingles[nn] = q.jingles[name]; delete q.jingles[name]; for (const k in q.events) if (q.events[k] === name) q.events[k] = nn; }); } });
  return h('div', { class: 'panel', style: 'margin:8px 0' }, h('div', { class: 'tools', style: 'margin-top:0' }, rename, h('button', { class: 'small', onclick: () => playText(inp.value) }, '▶ play'),
    h('button', { class: 'small', onclick: () => setP(q => { delete q.jingles[name]; for (const k in q.events) if (q.events[k] === name) delete q.events[k]; }) }, 'remove')), inp, info, roll);
}
function drawRoll(c, notes) {
  const g = c.getContext('2d'); const css = getComputedStyle(document.documentElement);
  const ticks = notes.reduce((a, [, n]) => a + n, 0); const cw = 640 / Math.max(48, ticks + 8);
  g.clearRect(0, 0, c.width, c.height);
  g.strokeStyle = css.getPropertyValue('--line');
  for (let r = 0; r <= 8; r++) { g.beginPath(); g.moveTo(0, r * 12 + 0.5); g.lineTo(640, r * 12 + 0.5); g.stroke(); }
  let x = 0; g.fillStyle = css.getPropertyValue('--accent');
  for (const [p, n] of notes) { if (p !== null) g.fillRect(x * cw + 1, p * 12 + 2, n * cw - 2, 9); x += n; }
  g.fillStyle = css.getPropertyValue('--muted'); g.font = '9px ' + css.getPropertyValue('--mono');
  ['C8', 'G#7', 'F7', 'D7', 'C7', 'G#6', 'F6', 'D6'].forEach((t, r) => g.fillText(t, 640 - 24, r * 12 + 10));
}

function jsonModuleView(id, title, lead, defaults) {
  const m = mod(id); const ta = h('textarea', { rows: 22, spellcheck: 'false' }); ta.value = JSON.stringify(m?.params || defaults, null, 1);
  return [h('h2', {}, title), h('p', { class: 'lead' }, lead), ta, h('div', { class: 'tools' },
    h('button', { class: 'primary', onclick: () => { let v; try { v = JSON.parse(ta.value); } catch (e) { toast(e.message); return; } commit(p => { ensureMod(p, id, {}).params = v; }); toast('Applied. Build to check it.'); } }, 'Apply'),
    m ? h('button', { onclick: () => commit(p => { p.modules.splice(p.modules.indexOf(p.modules.find(x => x.use === id)), 1); }) }, 'Remove') : null)];
}

// ------------------------------------------------------------------ theme (saved in the workspace, and in the browser for a fast start)
function applyTheme(t) {
  t = ['light', 'grey', 'dark'].includes(t) ? t : 'auto';
  if (t === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = t;
  try { localStorage.setItem('tamakit.theme', t); } catch (e) {}
  const sel = $('#theme'); if (sel) sel.value = t;
}
function setupTheme() {
  applyTheme(S.info?.prefs?.theme);
  $('#theme').onchange = async e => { applyTheme(e.target.value); render(); try { await api('prefs', { theme: e.target.value }); } catch (err) { toast(err.message); } };
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (!document.documentElement.dataset.theme) render(); });   // canvases repaint
}

// ------------------------------------------------------------------ start
(async () => {
  setupTop();
  try { S.info = await api('info'); setupTheme(); } catch (e) { $('#view').replaceChildren(h('div', { class: 'note bad' }, 'The app is not answering: ' + e.message)); return; }
  render();
  // the tour, once, on the first run (not in automated browsers, where it would sit over the page; ?tour=1 forces it)
  const force = /[?&]tour=1/.test(location.search);
  if (force || !navigator.webdriver) setTimeout(() => tour(force), 500);
})();

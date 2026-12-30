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
  'helpers', 'game_menu', 'menus', 'cards_hilo', 'cards_p2', 'slots', 'guess_p1', 'minigame', 'fish_stack', 'care_meters', 'calendar', 'daytime', 'clock', 'scenes', 'secret_path', 'secrets', 'rules', 'roster'];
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
    const d = $('#dlg'); d.returnValue=''; $('#dlg-body').replaceChildren(body);
    $('#dlg-body').querySelectorAll('.it').forEach(el=>{el.tabIndex=0;el.setAttribute('role','button');el.dataset.studioKey='';});
    $('#dlg-buttons').replaceChildren(...buttons.map(([label, val, cls]) => h('button', { value: val, class: cls || '' }, label)));
    d.onclose = () => res(d.returnValue); d.showModal();
  });
}

// ------------------------------------------------------------------ project state, undo / redo
const snap = () => JSON.stringify({ p: S.project, n: S.name });
function commit(mutate, quiet) {
  if (editingArt) return mutate(S.project);
  const before = snap();
  mutate(S.project);
  if (snap() === before) return;
  S.hist.push(before); if (S.hist.length > 300) S.hist.shift();
  S.fut = []; S.dirty = true; S.build = null; if (!S.pets) scheduleRoom();
  if (!quiet) { S.keepScroll = true; render(); } else updateTop();
}
function undo() { if ((S.pets && PETS.busy) || !S.hist.length) return; S.fut.push(snap()); restoreSnap(S.hist.pop()); }
function redo() { if ((S.pets && PETS.busy) || !S.fut.length) return; S.hist.push(snap()); restoreSnap(S.fut.pop()); }
function restoreSnap(s) { const o = JSON.parse(s); S.project = o.p; S.name = o.n; S.dirty = true; S.build = null; if (S.pets) applyPetChanges(o.p.changes); else scheduleRoom(); render(); }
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
// new characters 12-15 (roster module): their record in the project, and how they look as a "character"
const NEWCH = [12, 13, 14, 15];
const hexId = c => c.toString(16).toUpperCase();
const variantSpec = c => mod('roster')?.params?.egg_b_characters?.[hexId(c)];
const useVariant = c => S.editEgg === 'B' && !!variantSpec(c);
const rosterKey = c => useVariant(c) ? 'egg_b_characters' : 'characters';
const physicalId = c => useVariant(c) ? c+16 : c;
const eggSpec = (c, egg) => (egg === 'B' && variantSpec(c)) || mod('roster')?.params?.characters?.[hexId(c)];
const newSpec = c => eggSpec(c, S.editEgg);
const eggFrames = (c, egg) => {
  if(c < 12) return framesOf(c);
  const spec=eggSpec(c,egg);
  return spec?.frames || framesOf(spec?.copy_of ?? 7);
};
const eggCharacterName = (c,egg) => c < 12 ? charName(c) : eggSpec(c,egg)?.name || 'NEW'+(c-11);
function chooseRosterEgg(egg) {
  S.editEgg=egg; S.pose=0; render();
}
function eggEditor(c) {
  if(!mod('eggs') && !mod('two_eggs') && !mod('p2_two_eggs')) return null;
  const has = c != null && variantSpec(c);
  const both = c == null || has;
  const bar=h('div',{class:'tools', id:'egg-editor'},'Edit ',
    h('button',{id:'edit-egg-a',class:(!both || S.editEgg!=='B')?'on':'',onclick:()=>chooseRosterEgg('A')},both?'Egg A':'Shared by both eggs'),
    both ? h('button',{id:'edit-egg-b',class:S.editEgg==='B'?'on':'',onclick:()=>chooseRosterEgg('B')},'Egg B') : null);
  if(c==null) bar.append(h('small',{},'Only slots with an egg B copy have separate rows.'));
  else if(!has) bar.append(h('button',{id:'split-egg',onclick:()=>{
    commit(p=>{const r=p.modules.find(m=>m.use==='roster').params;
      (r.egg_b_characters ||= {})[hexId(c)]=clone(r.characters[hexId(c)]);
    },true); chooseRosterEgg('B');
  }},'Make egg B copy'));
  else if(useVariant(c)) bar.append(h('button',{id:'join-egg',onclick:()=>{
    if(!confirm('Discard this egg B copy and use egg A for both?')) return;
    commit(p=>{const r=p.modules.find(m=>m.use==='roster').params;
      delete r.egg_b_characters[hexId(c)];
      if(!Object.keys(r.egg_b_characters).length) delete r.egg_b_characters;
    },true); chooseRosterEgg('A');
  }},'Use egg A for both'));
  return bar;
}
function charInfo(c) {
  if (c < 12) return S.roster[c];
  const sp = newSpec(c) || {}; const src = sp.copy_of ?? 7;
  return { id: c, name: sp.name || `NEW${c - 11}`, frames: framesOf(src), shares: [], shared_with: null, isNew: true, copy_of: src };
}
const allChars = () => S.roster.concat(NEWCH.filter(c => newSpec(c)).map(charInfo));
function rosterReason() {          // why new characters cannot be added here, or null
  if (!['P1', 'P2'].includes(family())) return 'new characters need a P1 or P2 base';
  return null;
}
function addNewChar(src, original = {}) {
  const c = NEWCH.find(k => !newSpec(k)); if (c == null) return toast('there is room for four new characters (C through F)');
  const why = rosterReason(); if (why) return toast(why);
  commit(p => {
    if (!p.modules.some(m => m.use === 'roster')) {
      if (!p.modules.some(m => m.use === 'bank1_tables' || m.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
      addModule(p, 'roster', { characters: {} }); p.target = 'emulator16';
    }
    const m = p.modules.find(x => x.use === 'roster'); m.params.characters = m.params.characters || {};
    m.params.characters[hexId(c)] = { name: `NEW${c - 11}`, copy_of: src, ...original };
  }, true);
  S.char = c; S.pose = 0;
}
function setNewChar(c, fn) {
  commit(p => { const m = p.modules.find(x => x.use === 'roster'); const key = hexId(c);
    fn(m.params[rosterKey(c)][key], m.params.characters);
    if (!m.params.characters[key] && m.params.egg_b_characters) delete m.params.egg_b_characters[key];
    if (!m.params.characters[key] && m.params.per_egg) {
      for (const [egg, swaps] of Object.entries(m.params.per_egg)) {
        for (const [from, to] of Object.entries(swaps)) if (from === key || to === key) delete swaps[from];
        if (!Object.keys(swaps).length) delete m.params.per_egg[egg];
      }
      if (!Object.keys(m.params.per_egg).length) delete m.params.per_egg;
    }
    if (!Object.keys(m.params.characters).length) p.modules.splice(p.modules.indexOf(m), 1); }, true);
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
const linkOf = (c, pose, half) => !useVariant(c) && S.project?.links?.[hexId(c)]?.[pose]?.[half] || null;
function linkedRows(L) { const f = framesOf(L.c)[L.pose]; if (!f) return null; const r = halfRows(f, L.half); return L.mirror ? mirrorRows(r) : r; }
function setLink(c, pose, half, L) {
  if (useVariant(c)) return;
  commit(p => {
    p.links = p.links || {}; const k = hexId(c);
    if (L) ((p.links[k] = p.links[k] || {})[pose] = p.links[k][pose] || {})[half] = L;
    else if (p.links[k]?.[pose]) { delete p.links[k][pose][half]; if (!Object.keys(p.links[k][pose]).length) delete p.links[k][pose]; if (!Object.keys(p.links[k]).length) delete p.links[k]; }
    if (p.links && !Object.keys(p.links).length) delete p.links;
  }, true);
}
// Drawing, attaching a source and refreshing all dependent halves form one undo step.
let editingArt = false;
function artEdit(fn) {
  if (editingArt) return fn();
  commit(p => {
    editingArt = true;
    const selected = S.editEgg;
    try { fn(); S.editEgg='A'; syncLinks(); } finally { editingArt = false; S.editEgg=selected; }
  }, true);
}
function setFrames(c, frames) {
  artEdit(()=>{
    const mine = (!useVariant(c) && S.project?.links?.[hexId(c)]) || {};
    for (const [pose, hs] of Object.entries(mine)) for (const [half, L] of Object.entries(hs)) {
      const want = linkedRows(L);
      if (!frames[pose] || !want || halfRows(frames[pose],half).join()!==want.join()) {
        setLink(c,pose,half,null);
        toast('Edited half unlinked. Undo restores the link and drawing.');
      }
    }
    setFramesRaw(c,frames);
  });
}
const halfKey = (c,pose,half)=>hexId(c)+'/'+pose+'/'+half;
function resolveHalf(src, blocked) {
  const seen = new Set([blocked]);
  let flip = false;
  while (src) {
    const {c,pose,half,mirror} = src;
    const id = halfKey(c,pose,half);
    if (seen.has(id) || (c>=12 && !newSpec(c)) || !framesOf(c)[pose]) return null;
    seen.add(id);
    flip = flip!==!!mirror;
    src=linkOf(c,pose,half);
    if (!src && c>=12 && !newSpec(c).frames) src={c:newSpec(c).copy_of??7,pose,half};
    if (!src) return linkedRows({c,pose,half,mirror:flip});
  }
  return null;
}
function syncLinks() {
  for (const [key,poses] of Object.entries(S.project.links || {})) {
    const c=parseInt(key,16);
    if(c>=12 && !newSpec(c)){delete S.project.links[key];continue;}
    const f=framesOf(c).slice();
    let changed=false;
    for(const [i,hs] of Object.entries(poses)) for(const [half,src] of Object.entries(hs)){
      const rows=resolveHalf(src,halfKey(c,i,half));
      if(!rows || !f[i]) {setLink(c,i,half,null);continue;}
      if(rows.join()!==halfRows(f[i],half).join()){
        f[i]=withHalf(f[i],half,rows);
        changed=true;
      }
    }
    if(changed) setFramesRaw(c,f);
  }
  if(S.project.links && !Object.keys(S.project.links).length) delete S.project.links;
}
function setFramesRaw(c, frames) {
  if (c >= 12) return setNewChar(c, sp => { sp.frames = frames; });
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
  if(scale===22){g.fillStyle="rgba(34,55,44,.13)"; for(let i=1;i<16;i++){g.fillRect(i*scale-1,0,1,c.height);g.fillRect(0,i*scale-1,c.width,1);}}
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
  const busy = !!PETS.busy;
  $('#btn-open').disabled = busy;
  $('#projname').disabled = busy || (S.pets && !S.project);
  for (const id of ['mode-beginner','mode-advanced','btn-report']) $('#' + id).hidden = !!S.pets;
  { const q = $('#btn-quit'); if (q) q.hidden = !S.info?.desktop; }
  { const b = $('#btn-play'); if (b) { b.disabled = busy || !S.project || S.building || (S.pets && !PETS.build); b.textContent = S.building ? 'Building…' : LIVE.sid ? 'Restart' : 'Play'; } }
  if(document.activeElement!==$('#projname')) $('#projname').value = S.name; $('#dirty').hidden = !S.dirty;
  $('#btn-undo').disabled = busy || !S.hist.length; $('#btn-redo').disabled = busy || !S.fut.length;
  $('#btn-save').disabled = busy || !S.project; $('#btn-backups').disabled = busy || !S.name;
  $('#mode-beginner').setAttribute('aria-pressed',S.mode==='beginner');
  $('#mode-advanced').setAttribute('aria-pressed',S.mode==='advanced');
  $('#mode-beginner').classList.toggle('on', S.mode === 'beginner'); $('#mode-advanced').classList.toggle('on', S.mode === 'advanced');
  studioTop();
}
function unsaved() { return S.dirty || (S.pets && PETS.previous?.dirty); }
function setupTop() {
  $('#btn-undo').onclick = undo; $('#btn-redo').onclick = redo;
  $('#mode-beginner').onclick = () => { S.mode = 'beginner'; if(S.step==='base')S.step='character'; render(); };
  $('#mode-advanced').onclick = () => { S.mode = 'advanced'; render(); };
  $('#projname').oninput = e => { S.name = e.target.value.trim(); S.dirty = true; updateTop(); };
  $('#btn-save').onclick = save; $('#btn-open').onclick = openDialog; $('#btn-backups').onclick = backupsDialog;
  $('#btn-report').onclick = reportProblem; $('#btn-help').onclick = helpMenu;
  $('#btn-play').onclick = playNow;
  $('#btn-quit').onclick = async () => {
    if (unsaved() && !confirm('This project has unsaved changes. Quit anyway?')) return;
    try { await api('quit', {}); } catch (e) {}
    document.body.innerHTML = '<p style="padding:40px">TamaKit has closed. You can close this window.</p>';
  };
  document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p' && S.project && !$('dialog[open]')) { e.preventDefault(); playNow(); } });
  document.addEventListener('keydown', e => {
    if (!S.project || $('dialog[open]') || !(e.ctrlKey || e.metaKey) || e.target.tagName === 'TEXTAREA' || (e.target.tagName === 'INPUT' && e.target.type === 'text')) return;
    if (e.key === 'z' && !e.shiftKey) { e.preventDefault(); undo(); }
    else if (e.key === 'y' || (e.key === 'z' && e.shiftKey)) { e.preventDefault(); redo(); }
    else if (e.key === 's') { e.preventDefault(); save(); }
  });
  window.addEventListener('beforeunload', e => { if (unsaved()) { e.preventDefault(); e.returnValue = ''; } });
}
async function save() {
  if (!S.project || (S.pets && PETS.busy)) return;
  syncPetChanges();
  if (!S.name) {
    const inp = h('input', { value: 'my tamagotchi', style: 'width:100%' });
    const v = await dialog(h('div', {}, h('h3', {}, 'Save as'), inp), [['Cancel', 'no'], ['Save', 'yes', 'primary']]);
    if (v !== 'yes') return; S.name = inp.value.trim();
  }
  S.project.name = S.project.name || S.name;
  const saving = snap();
  try { const r = await api('save', { name: S.name, project: S.project }); if (saving === snap()) S.dirty = false; updateTop(); toast(r.backup ? 'Saved. The previous version is in Backups.' : 'Saved.'); }
  catch (e) { toast(e.message, 5000); }
}
async function openDialog() {
  const r = await api('projects');
  const pick = async (q) => {
    $('#dlg').close('x');
    if(unsaved()&&!await confirmLeave())return;
    let j;try{j=await api('project?' + q);}catch(e){toast(e.message,6000);return;}
    const name = q.startsWith('name=') ? decodeURIComponent(q.slice(5)) : '';
    if (isPetProject(j.project)) return petPick(null, j.project, name, true);
    if (LIVE.sid) await liveStop();
    S.pets = false;
    S.editEgg='A'; S.project = j.project; S.name = name;
    S.hist = []; S.fut = []; S.dirty = false; S.build = null; S.preview = null;
    S.char=1; S.pose=0; S.step = 'character'; scheduleRoom(); await loadRoster(); render();
  };
  const modIn = h('input', { type: 'file', id: 'open-mod-file', accept: '.tkmod,application/json', hidden: true, onchange: e => { const f = e.target.files[0]; e.target.value = ''; if (f) f.text().then(t => { $('#dlg').close('x'); openMod(t); }); } });
  const body = h('div', {}, h('div', { class: 'tools' }, h('button', { id: 'btn-open-mod', hidden: !!S.pets, onclick: () => modIn.click() }, 'Open a mod file (.tkmod)…'), modIn,
      h('button', { id: 'btn-pets', title: 'Edit a vintage Tamagotchi or Digital Monster', onclick: () => { $('#dlg').close('x'); openPets(); } }, 'Browse virtual pets…')),
    h('h3', {}, 'Your projects'),
    h('div', { class: 'list' }, r.projects.length ? r.projects.map(p => h('div', { class: 'it', onclick: () => pick('name=' + encodeURIComponent(p.name)) },
      h('b', {}, p.name), ' ', h('span', { class: 'muted' }, `${p.base} · ${new Date(p.modified * 1000).toLocaleString()}`))) : h('div', { class: 'muted' }, 'None saved yet.')),
    h('details', {}, h('summary', {}, 'Example projects'), h('div', { class: 'list' }, r.examples.map(x => h('div', { class: 'it', onclick: () => pick('example=' + encodeURIComponent(x.path)) },
      h('span', { class: 'mono' }, x.path.replace('projects/', '')), h('div', { class: 'muted' }, x.title))))));
  await dialog(body, [['Close', 'x']]);
}
// ---- mods: one file to share (tamakit/mod.py): a canonical preset reference; opened against this computer's ROM
function eggModules(){
  const entries=(S.project?.modules||[]).filter(m=>['eggs','two_eggs','p2_two_eggs'].includes(m.use));
  return Object.fromEntries(entries.map(m=>[m.use,m.params||{}]));
}
function routeWarnings(issues){
  const rows=(issues||[]).filter(r=>r.rule==='W-EVOLUTION'||r.stock===false);
  if(!rows.length)return null;
  return h('div',{class:'note warn route-warnings',role:'status'},
    h('b',{},'Unreachable care paths'),
    h('ul',{},rows.map(r=>h('li',{},r.message))),
    h('small',{},'Review Tables → Evolution before export. Secret events and custom code may provide other routes.'));
}
async function shareMod() {
  const data=mod('tables')?.params?.evolution;
  let issues=[];
  if(data||mod('eggs')){
    try{
      const check=await api('table/check',{base:base(),name:'evolution',data:data||await stockTable('evolution'),egg_modules:eggModules()});
      issues=check.layout?.routes;
    }catch(e){toast(e.message,9000);return}
  }
  const v=await dialog(h('div',{},h('h3',{},'Share a preset reference'),routeWarnings(issues),
    h('p',{},'The file contains only the model, input fingerprint and preset ID. The recipient supplies the same ROM.'),
    h('p',{class:'muted'},'Available for unchanged Friends, Five, Seven and Eight presets. Custom edits stay in your local project.')),
    [['Cancel','x'],['Create reference','ok']]);
  if(v!=='ok')return;
  try{
    const {mod}=await api('mod/export',{project:S.project});
    saveReference(mod);
  }catch(e){toast(e.message,9000)}
}
function saveReference(ref){
  // The backend owns every byte, including the download filename.
  const name=ref.model+'-'+ref.preset+'.tkmod';
  h('a',{href:'api/reference?f='+encodeURIComponent(name),download:''}).click();
}
function privateOrigin(o){
  if(!o?.private)return null;
  const c=o.counts;
  return h('details',{class:'note',id:'private-origin'},
    h('summary',{},'Private ROM · '+o.words.toLocaleString()+' words tracked'),
    h('p',{},'In place '+(c.direct||0)+' · Copied '+(c.copied||0)+' · Derived or generated '+(c.derived||0)+' · Padding '+(c.padding||0)),
    h('p',{},'Copied words retain the input address. Computed words and edits inherit the privacy of the whole build. Keep this ROM, the local word map and pet saves private. Share a preset reference to let someone rebuild locally.'));
}
async function openMod(text) {
  let mod; try { mod = JSON.parse(text); } catch { return toast('That is not a TamaKit mod (.tkmod).', 6000); }
  if(mod?.format==='tamakit-vintage-reference/2'){
    const d=(await api('lab')).models[mod.model];
    if(!d?.original || mod.sha256!==d.original || Object.keys(mod).sort().join()!=='format,model,preset,sha256' ||
       !['standard','trio'].includes(mod.preset) || (mod.preset==='trio'&&!d.trio))return toast('Invalid vintage reference.');
    if(!S.info.pets.some(p=>p.sha256===d.original))return toast('Add the exact local ROM first.');
    return labLoad(mod.model,d,mod.preset==='trio');
  }
  if(mod?.format==='tamakit-arcade/1') return openArcade(mod);
  let r; try { r = await api('mod/open', { mod }); } catch (e) { return toast(e.message, 8000); }
  if (!r.ok) return dialog(h('div', {}, h('h3', {}, r.title || 'A mod'), h('p', {}, S.info.web ? `It needs a ROM this browser does not have: ${r.missing.join(', ')}. Add that file in the ROM library, then open the mod again.` : `It needs a ROM this computer does not have: ${r.missing.join(', ')}. Put that dump in the roms folder, then open the mod again.`)), [['Close', 'x']]);
  const v = await dialog(h('div', { id: 'mod-card' }, h('h3', {}, r.title), r.author ? h('div', { class: 'muted' }, `by ${r.author}${r.made ? ' · ' + r.made : ''}`) : null,
    r.description ? h('p', {}, r.description) : null,
    r.preview.length ? h('div', { class: 'tools' }, r.preview.map(rows => lcdCanvas(rows, rows[0].length > 16 ? 3 : 5))) : null,
    h('p', { class: 'muted' }, `For ${r.base} · ${r.size || ''} · ${r.modules.length} modules. Opening it replaces the project you have open.`)), [['Cancel', 'x'], ['Open this mod', 'ok']]);
  if (v !== 'ok'||(unsaved()&&!await confirmLeave())) return;
  if(LIVE.sid)await liveStop();
  S.editEgg='A'; S.project = r.project; S.name = ''; S.hist = []; S.fut = []; S.dirty = true; S.build = null; S.preview = null;
  S.char=1; S.pose=0; S.step = 'character'; scheduleRoom(); await loadRoster(); render(); toast(`Opened “${r.title}”. Build it to play.`);
}
async function backupsDialog() {
  if (!S.name) return;
  const r = await api('backups?name=' + encodeURIComponent(S.name));
  const body = h('div', {}, h('h3', {}, `Backups of “${S.name}”`), h('p', { class: 'muted' }, 'Each save keeps the version it replaced (the last 50). Restoring loads it here; Save to keep it.'),
    h('div', { class: 'list' }, r.backups.length ? r.backups.map(b => h('div', { class: 'it', onclick: async () => {
      const j = await api('restore', { name: S.name, id: b.id }); $('#dlg').close('x');
      if (isPetProject(j.project) || S.pets) {
        if (!S.pets || !isPetProject(j.project) || j.project.inputs.sha256 !== S.project.inputs.sha256)
          return toast('This backup uses a different ROM. Open its matching project first.', 6000);
        applyPetChanges(j.project.changes);
        render();
        return toast('Backup loaded. Undo goes back.');
      }
      commit(p => { p.modules = j.project.modules; p.inputs = j.project.inputs; p.target = j.project.target; p.name = j.project.name; });
      toast('Backup loaded. Undo goes back.');
    } }, b.when)) : h('div', { class: 'muted' }, 'No backups yet (they appear after the second save).')));
  await dialog(body, [['Close', 'x']]);
}
async function reportProblem() {
  const v=await dialog(h('div',{},h('h3',{},'Create a support summary'),
    h('p',{},'Includes Studio version, browser mode and build status. Omits files, free text, logs, ROMs and project data.')),
    [['Cancel','no'],['Create summary','yes','primary']]);
  if(v!=='yes')return;
  try {
    const r=await api('report',{job:S.buildJob});
    await dialog(h('div',{},h('h3',{},'Summary ready'),h('a',{href:r.download,download:r.path},'Download summary ZIP')), [['Close','x']]);
  }catch(e){toast(e.message,5000)}
}

// ------------------------------------------------------------------ layout
const STEPS = [['character','Characters'],['draw','Artwork'],['behaviour','Behavior'],['chart','Growth chart'],['secrets','Secrets'],['extras','Games & extras'],['export','Build & play']];
const TABS = [['project', 'Project'], ['characters', 'Characters'], ['tables', 'Tables'], ['sound', 'Sound'], ['scenes', 'Scenes'], ['minigames', 'Games'], ['menus', 'Menus'], ['tree', 'Evolution tree'], ['secrets', 'Secrets'], ['translate', 'Translate'], ['chart', 'Growth chart'], ['build', 'Build & preview']];
function render() {
  syncPetChanges();
  updateTop(); if (typeof gfxTarget === 'function') gfxTarget(null);
  const side = $('#side'), view = $('#view');
  // an edit redraws the page: keep the place the user was looking at (and the page's height until the parts that
  // load later are back), so the view does not jump to the top
  const keep = S.keepScroll; S.keepScroll = false;
  const y = window.scrollY;
  if (keep) { view.style.minHeight = view.offsetHeight + 'px'; clearTimeout(render.t); render.t = setTimeout(() => { view.style.minHeight = ''; }, 600); }
  studioView(side,view);
  if (keep) { window.scrollTo(0, y); requestAnimationFrame(() => window.scrollTo(0, y)); }
}
// ------------------------------------------------------------------ beginner
// Extras: eggs to choose from, the clock, ready-made games (the same panels as in Advanced; every one optional)
function extrasView() {
  const added = name => S.project.modules.some(m => m.use === 'minigame' && m.params?.program?.name === name);
  return [h('h2', {}, 'Games & extras'),
    h('p', { class: 'lead' }, 'Add games, customize the clock or choose which eggs can hatch. Check ROM space as you go.'),
    ['P1','P2'].includes(family())&&!mod('two_eggs')&&!mod('p2_two_eggs')?arcadePicker():null,
    studioSection('eggs','Eggs and hatchlings',eggsPanel()),
    studioSection('clock','Clock and time display',h('div', { class: 'secpanel', id: 'extras-clock' }, ...clockPanel())),
    studioSection('scenes','Custom games and scene rules',graphicEditor('portable',null,true),graphicEditor('portable'),portableDigitPanel()),
    h('details', { class: 'studio-section', id: 'extras-games' }, h('summary', {}, 'More ready-made games'),
      h('p', { class: 'muted' }, 'Each goes in the game menu (16 KB size). Change them, or build your own, under Advanced → Games.'),
      h('div',{class:'tools'}, h('button',{id:'legacy-arcade',class:'primary',onclick:()=>installCompact('arcade')},'Add REELS + BANK'), 'Keep the current menu and add the two arcade games.'),
      ...[['reels','REELS','SLOTS Deluxe · Lock three symbols with B. Try for 777.'],
          ['twenty','BANK','A draws, B banks 17 or more. Aim for 21.'],
          ['fish','FISH','Wait for a bite and press B. Catch three.'],
          ['duel','DUEL','B at the flash. Each round is faster.'],
          ['stack','STACK','Match the falling block to its base four times with B.'],
          ['echo','ECHO','Repeat the growing sequence with A and B.'],
          ['cart','CART','Jump six spikes with B. Time the jump to collect gems.'],
          ['air','AIR','B dives for treasure. A rises one level. Keep enough air to return.'],
          ['lock', 'LOCK', 'Press B to stop each reel on the left symbol. The last reel spins faster.'],
          ['dive', 'DIVE', 'B dives for pearls. A surfaces after two or more. Every extra dive risks a shark.']].map(([name, title, tip]) =>
        h('div', { class: 'tools' }, added(name) ? h('span', { class: 'badge ok' }, title + ' added') :
          h('button', { class: 'small extras-game', 'data-game': name, onclick: () => installCompact(name) }, '+ ' + title), tip)),
      h('div', { class: 'tools' }, Object.values(GB_PRESETS).map(g => added(g.name) ? h('span', { class: 'badge ok' }, `${g.title} added`)
        : h('button', { class: 'small extras-game', 'data-game': g.name, onclick: async () => { await gbInstall(JSON.parse(JSON.stringify(g))); render(); } }, `+ ${g.title}`)))),
    h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'secrets'; render(); } }, '← Secret characters'),
      h('button', { class: 'primary', id: 'extras-next', onclick: () => { S.step = 'export'; render(); } }, 'Build and try it →'))];
}
function beginnerView() {
  if (S.step !== 'base' && !S.project) S.step = 'base';
  if (S.step === 'base') return libraryView();
  if (!S.roster) { loadRoster().then(render); return [h('p', {}, h('span', { class: 'spinner' }), ' reading the ROM ...')]; }
  if (S.step === 'character') return [h('h2', {}, 'Characters'), h('p', { class: 'lead' }, 'Select a life stage to edit its artwork and behavior. A dot marks your changes.'),
    h('div', { class: 'cards' }, allChars().map(c => h('div', { class: 'card' + (S.char === c.id ? ' on' : '') + (edited(c.id) ? ' edited' : ''), onclick: () => { S.char = c.id; S.pose = 0; S.step = 'draw'; render(); } },
      lcdCanvas(framesOf(c.id)[0], 5), h('div', { class: 't' }, c.name, ' ', charBadge(c.id)), h('div', { class: 's' }, c.isNew ? `new · ${framesOf(c.id).length} poses` : `${c.frames.length} poses`))),
      NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-char', title: rosterReason() || 'a new character (C through F), reached through the evolution table',
        onclick: () => { addNewChar(S.char < 12 ? S.char : 7); if (!rosterReason()) { S.step = 'draw'; render(); } } },
        h('div', { class: 't', style: 'font-size:28px;line-height:80px' }, '+'), h('div', { class: 't' }, 'New character'), h('div', { class: 's' }, 'Copy selected character')) : null,
      NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-blank', title: rosterReason() || 'a new character with every pose blank: draw them one at a time',
        onclick: () => { const src = S.char < 12 ? S.char : 7; addNewChar(src); if (rosterReason()) return; const c = S.char;
          setNewChar(c, sp => { sp.frames = charInfo(c).frames.map(() => Array(16).fill('.'.repeat(16))); }); S.char = c; S.pose = 0; S.step = 'draw'; render(); } },
        h('div', { class: 't', style: 'font-size:28px;line-height:80px' }, '□'), h('div', { class: 't' }, 'From scratch'), h('div', { class: 's' }, 'Start with blank poses')) : null),
    NEWCH.some(k => newSpec(k)) ? h('p', { class: 'muted' }, 'New characters appear only where the evolution table sends the pet, or as a secret: set that in Tables → Evolution or in Secret characters. They need the 16 KB (emulator) size.') : null,
    h('p', { class: 'muted' }, 'Studio checks each character as you edit. Open ROM space in the sidebar for details.'),
    h('div', { class: 'tools' }, h('button', { id: 'open-chart', onclick: () => { S.step = 'chart'; render(); } }, 'See the growth chart'))];
  if (S.step === 'chart') return chartView(true);
  if (S.step === 'draw') return drawView(true);
  if (S.step === 'behaviour') return behaviourView(true);
  if (S.step === 'secrets') return secretsView();
  if (S.step === 'extras') return extrasView();
  if (S.step === 'export') return buildView(false);
  return [];
}

function newCharTools(c) {           // name, starting point, remove: for characters 12-15
  if (!c.isNew) return null;
  const name = h('input', { value: c.name, maxlength: 16, style: 'width:120px', 'aria-label': 'name' });
  name.onchange = () => setNewChar(c.id, sp => { sp.name = name.value.trim() || `NEW${c.id - 11}`; });
  return h('div', { class: 'tools', id: 'newchar' }, eggEditor(c.id), 'Name ', name, h('span', { class: 'sep' }), 'starts as a copy of ',
    h('select', { 'aria-label': 'copy of', onchange: e => { artEdit(()=>{ setNewChar(c.id, sp => { sp.copy_of = Number(e.target.value); delete sp.frames; delete sp.settings; });
      if(!useVariant(c.id) && S.project.links) delete S.project.links[hexId(c.id)]; }); render(); } },
      S.roster.map(r => h('option', { value: r.id, selected: r.id === c.copy_of }, `${hexId(r.id)} ${r.name}`))),
    h('span', { class: 'muted' }, ' (its poses, settings and moves)'), h('span', { class: 'sep' }),
    h('button', { id: 'blank-tiles', title: 'every pose empty: draw them one at a time', onclick: () => { if (!confirm(`Start ${c.name} from blank tiles? Its drawings go.`)) return; setFrames(c.id, charInfo(c.id).frames.map(() => Array(16).fill('.'.repeat(16)))); S.pose = 0; render(); } }, 'Blank tiles'),
    h('button', { id: 'fill-empty', title: 'poses not drawn yet show your first drawn pose, so the pet never disappears', onclick: () => {
      const f = framesOf(c.id); const first = f.find(x => x.join('').includes('#')); if (!first) return toast('draw one pose first');
      setFrames(c.id, f.map(x => x.join('').includes('#') ? x : first.slice())); render(); } }, 'Fill empty poses'),
    h('span', { class: 'sep' }), perEggTool(c),
    h('button', { onclick: () => { if (!confirm(`Remove slot ${hexId(c.id)} from both eggs?`)) return; artEdit(()=>setNewChar(c.id, (sp, all) => { delete all[hexId(c.id)]; })); S.char = 1; S.step = 'character'; render(); } }, variantSpec(c.id) ? 'Remove both characters' : 'Remove this character'));
}
function perEggTool(c) {             // two eggs: where the evolution table gives this character, egg B can get another character
  const eggs = S.project.modules.some(m => m.use === 'eggs' || m.use === 'two_eggs' || m.use === 'p2_two_eggs');
  const others = NEWCH.filter(k => k !== c.id && newSpec(k));
  if (!eggs || !others.length) return null;
  const pe = mod('roster')?.params?.per_egg?.B || {};
  return h('label', { id: 'peregg' }, 'Egg B outcome ', h('select', { 'aria-label': 'in egg B', onchange: e => {
    commit(p => { const m = p.modules.find(x => x.use === 'roster'); m.params.per_egg = m.params.per_egg || {}; const B = m.params.per_egg.B = m.params.per_egg.B || {};
      if (e.target.value === 'same') delete B[hexId(c.id)]; else B[hexId(c.id)] = e.target.value;
      if (!Object.keys(B).length) delete m.params.per_egg.B; if (!Object.keys(m.params.per_egg).length) delete m.params.per_egg; }, true); render(); } },
    h('option', { value: 'same', selected: !pe[hexId(c.id)] }, `${eggCharacterName(c.id,"B")} (same slot)`),
    ...others.map(other => h('option', { value: hexId(other), selected: pe[hexId(c.id)] === hexId(other) }, `${eggCharacterName(other,"B")} instead`))));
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
    if(work[y][x]===paintVal) return;
    work[y][x] = paintVal; showStroke(work.map(row=>row.join(''))); paintLcd(big, work.map(r => r.join('')), SCALE); shade();
  };
  big.addEventListener('contextmenu', e => e.preventDefault());
  big.addEventListener('pointerdown', e => { down = true; paintVal = null; big.setPointerCapture(e.pointerId); paint(e); });
  big.addEventListener('pointermove', e => { if (down) paint(e); });
  big.addEventListener('pointercancel',()=>{down=false; render();});
  big.addEventListener('pointerup', () => { if (!down) return; down = false; const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = work.map(r => r.join('')); setFrames(S.char, f); render(); });
  // tools change only the chosen half (rows y0..y1); shifting up / down rolls within it
  const op = fn => () => { const f = framesOf(S.char).map(x => x.slice()); const part = f[S.pose].slice(y0, y1); const done = fn(part);
    f[S.pose] = f[S.pose].slice(0, y0).concat(done, f[S.pose].slice(y1)); setFrames(S.char, f); render(); };
  const tool = (k, t) => h('button', { 'aria-pressed':String(S.tool===k), class: S.tool === k ? 'on' : '', onclick: () => { S.tool = k; render(); } }, t);
  const halfBtn = (k, t) => h('button', { 'aria-pressed':String(S.half===k), class: S.half === k ? 'on' : '', id: 'half-' + k, onclick: () => { S.half = k; render(); } }, t);
  const stockF = c.frames;
  const blank = Array(y1 - y0).fill('.'.repeat(16));
  const putPose = rows => { const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = rows; setFrames(S.char, f); render(); };
  gfxTarget({ sizes: [{ w: 16, h: 16, label: `pose ${S.pose}, upper and lower halves`, apply: putPose }].concat(S.half === 'whole' ? [] :
      [{ w: 16, h: 8, label: `the ${S.half} half of pose ${S.pose}`, apply: rows => { const f = framesOf(S.char)[S.pose]; putPose(S.half === 'top' ? rows.concat(f.slice(8)) : f.slice(0, 8).concat(rows)); } }]),
    sheet: fr => { const n = frames.length; if (S.char < 12 && fr.length !== n) { toast(`the picture has ${fr.length} poses; ${c.name} has ${n}`); return; }
      setFrames(S.char, fr); render(); toast(`${fr.length} poses placed`); } });
  return [h('h2', {}, beginner ? `Draw ${c.name}` : `Graphics: ${c.name}`), newCharTools(c),
    h('p', { class: 'lead' }, 'Drag to draw. Use the eraser or right-click to clear pixels. Paste or drop an image to import it.'),
    h('div', { class: 'paint-layout' },
      h('div', {class:'paint-studio panel'},
        h('div',{class:'tools brush-tools'},tool('draw','Pencil'),tool('erase','Eraser'),tool('toggle','Toggle'),h('span',{class:'muted'},'16 × 16')),
        h('div',{class:'pixel-board'},big),
        h('div', { class: 'tools half-tools' }, halfBtn('whole', 'Whole pose'), halfBtn('top', 'Top half'), halfBtn('bottom', 'Bottom half'),
          S.half !== 'whole' ? h('button', { id: 'pick-half', onclick: () => pickHalf(S.half) }, `Use a ${S.half} half from a character…`) : null),
        linkLine(),
        h('div', { class: 'tools move-tools' },
          h('button', { onclick: op(f => f.map(r => r.split('').reverse().join(''))) }, 'Mirror'),
          h('button', { onclick: op(f => f.map(r => r.replace(/[#.]/g, ch => ch === '#' ? '.' : '#'))) }, 'Invert'),
          h('button', { onclick: op(f => f.map(r => r.slice(1) + r[0])) }, '←'), h('button', { onclick: op(f => f.map(r => r[15] + r.slice(0, 15))) }, '→'),
          h('button', { onclick: op(f => f.slice(1).concat([f[0]])) }, '↑'), h('button', { onclick: op(f => [f[f.length - 1]].concat(f.slice(0, f.length - 1))) }, '↓'),
          h('button', { onclick: op(() => blank.slice()) }, 'Clear'),
          h('button', { onclick: op(() => stockF[S.pose].slice(y0, y1)), title: 'Back to the original' }, 'Original')),
        h('h3',{},'Poses'), h('div', { class: 'poses' }, frames.map((f, i) => h('div', { class: 'p' + (i === S.pose ? ' on' : '') + (f.join() !== (stockF[i] || []).join() ? ' edited' : '') + (f.join('').includes('#') ? '' : ' empty'), title: `pose ${i}`, onclick: () => { S.pose = i; render(); } }, lcdCanvas(f, 3)))),
        h('div', { class: 'tools' },
          h('button', { disabled:S.pose===0, onclick: () => { if (S.pose > 0) { const f = framesOf(S.char).map(x => x.slice()); f[S.pose] = f[S.pose - 1].slice(); setFrames(S.char, f); render(); } } }, 'Copy previous pose'),
          h('button', { onclick: () => { setFrames(S.char, stockF.map(x => x.slice())); render(); } }, 'Reset all poses')),
        h('div', { class: 'tools' },
          h('label', { class: 'button', title: 'Load a local pose sheet' }, 'Load from image',
            h('input', { type: 'file', id: 'load-image', accept: 'image/png,image/*', style: 'display:none', onchange: e => loadCharImage(e.target.files[0], frames.length).then(fr => { if (fr) { setFrames(S.char, fr); render(); toast(`${fr.length} poses loaded`); } }) })))),
      h('div', { class: 'panel art-panel' }, h('div', { class: 'muted' }, 'LCD preview'), lcdScreen(frames[S.pose]),
        studioSection('tiles','Tile use and links',artPanel()))),
    beginner ? h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'character'; render(); } }, '← Characters'), h('button', { class: 'primary', onclick: () => { S.step = 'behaviour'; render(); } }, 'Edit behavior →')) : null];
}
function linkLine() {
  const parts = ['top', 'bottom'].map(half => { const L = linkOf(S.char, S.pose, half); if (!L) return null;
    return h('div', { class: 'linkline', 'data-half': half }, `🔗 ${half === 'top' ? 'Top' : 'Bottom'} half: linked to ${charName(L.c)}, pose ${L.pose}${L.mirror ? ' (mirrored)' : ''}. `,
      h('button', { class: 'small', onclick: () => { setLink(S.char, S.pose, half, null); render(); toast('Unlinked: it is your own drawing now (it keeps the same dots until you draw).'); } }, 'Unlink')); }).filter(Boolean);
  return parts.length ? h('div', { id: 'link-line' }, ...parts) : null;
}
// Visual matches are available during a stroke. Only a completed build knows
// whether two visually identical halves occupy the same physical ROM address.
function artOptions(which, current, exactOnly=false) {
  const blocked=halfKey(S.char,S.pose,which), options=[];
  for (const ch of allChars()) framesOf(ch.id).forEach((frame,pose)=>{
    for(const half of ['top','bottom']){
      const id=halfKey(ch.id,pose,half);
      if(id===blocked) continue;
      const original=halfRows(frame,half);
      if(!original.join('').includes('#')) continue;
      const reverse=mirrorRows(original);
      for(const mirror of [false,true]){
        const rows=mirror?reverse:original;
        if(mirror && rows.join()===original.join()) continue;
        let diff=0;
        for(let y=0;y<8;y++) for(let x=0;x<16;x++) if(rows[y][x]!==current[y][x]) diff++;
        if(exactOnly && diff) continue;
        const src={c:ch.id,pose,half,mirror};
        const allowed=!!resolveHalf(src,blocked);
        const who=ch.name+' · '+pose+' '+half+(mirror?' · mirrored':'');
        options.push({src,id,rows,who,diff,allowed});
      }
    }
  });
  return options.sort((a,b)=>a.diff-b.diff || Number(b.allowed)-Number(a.allowed) || Number(a.src.mirror)-Number(b.src.mirror));
}
function pickHalf(which) {
  const current=halfRows(framesOf(S.char)[S.pose],which);
  const options=artOptions(which,current).filter(x=>x.allowed);
  const grid=h('div',{class:'tile-library'}), preview=h('div',{class:'tile-compare'});
  let choice=null;
  const filter=h('select',{'aria-label':'Source character',onchange:populate},
    h('option',{value:'*'},'All characters'), allChars().map(c=>h('option',{value:c.id},c.name)));
  const mirrored=h('input',{type:'checkbox',id:'mirror-source',onchange:populate});
  function choose(v,btn) {
    choice=v;
    for(const b of grid.children) b.setAttribute('aria-pressed',String(b===btn));
    const changes=current.map((row,y)=>[...row].map((dot,x)=>dot===v.rows[y][x]?'.':'#').join(''));
    const swatch=(label,rows)=>h('div',{},lcdCanvas(rows,6,16,8),h('small',{},label));
    preview.replaceChildren(swatch('Current',current),swatch('Proposed',v.rows),swatch(v.diff+' changed dots',changes));
  }
  function populate(){
    grid.replaceChildren();
    const seen=new Set();
    for(const o of options){
      if((filter.value!=='*' && o.src.c!==+filter.value) || (mirrored.checked && !o.src.mirror)) continue;
      const key=o.rows.join()+':'+o.src.c+':'+o.src.mirror;
      if(seen.has(key)) continue;
      seen.add(key);
      const b=h('button',{type:'button',class:'gl half',title:o.who,onclick:()=>choose(o,b)},
        lcdCanvas(o.rows,3,16,8),h('small',{},o.who),h('b',{},o.diff?o.diff+' dots':'Exact match'));
      grid.append(b);
      if(grid.children.length===1) choose(o,b);
    }
    if(!grid.children.length){choice=null;preview.textContent='No available halves for this filter.';}
    grid.scrollTop=0;
    for(const b of document.querySelectorAll('#dlg-buttons button:not([value="cancel"])')) b.disabled=!choice;
  }
  const body=h('div',{},h('h3',{},'Reuse a '+which+' half'),
    h('div',{class:'tools'},filter,h('label',{},mirrored,' Mirrored only')),
    preview,grid,h('small',{},S.editEgg==='B'?'Copied halves share ROM space while their dots match.':'Closest drawings first. Link follows future edits. Copy keeps these dots independent. Both can share storage.'));
  const buttons=[['Cancel','cancel'],['Copy once','copy']];
  if(S.editEgg!=='B') buttons.push(['Link half','link','primary']);
  const answer=dialog(body,buttons);
  populate();
  answer.then(action=>{
    if(!choice || !['link','copy'].includes(action)) return;
    const frames=framesOf(S.char).slice();
    frames[S.pose]=withHalf(frames[S.pose],which,choice.rows);
    artEdit(()=>{
      setLink(S.char,S.pose,which,action==='link'?choice.src:null);
      setFrames(S.char,frames);
    });
    S.keepScroll=true; render();
  });
}
function tileMap(art) {
  const byAddress=new Map();
  for(const [key,v] of Object.entries(art.slots)){
    if(!v) continue;
    const [id,i,half]=key.split('/'),c=parseInt(id,16);
    if(!byAddress.has(v.address)) byAddress.set(v.address,[]);
    byAddress.get(v.address).push({c,pose:Number(i),half,mirror:v.mirror,kind:v.kind});
  }
  const grid=h('div',{class:'tile-atlas'}),list=h('div',{class:'tile-users'});
  const mine=h('input',{type:'checkbox',checked:true,onchange:draw});
  const shared=h('input',{type:'checkbox',onchange:draw});
  const addr=n=>'0x'+n.toString(16).toUpperCase();
  function select(btn,address,uses){
    for(const e of grid.children) e.setAttribute('aria-pressed',String(e===btn));
    list.replaceChildren(h('b',{},addr(address)+' · '+uses[0].kind+' · 16 words'),
      h('div',{class:'tools'},uses.map(u=>h('button',{type:'button',class:'small',onclick:()=>{
        $('#dlg').close('jump'); S.editEgg=u.c>15?'B':'A'; S.char=u.c&15; S.pose=u.pose; S.half=u.half; render();
      }},eggCharacterName(u.c&15,u.c>15?'B':'A')+(u.c>15?' (B)':'')+' · '+u.pose+' '+u.half+(u.mirror?' · flipped':'')))));
  }
  function draw(){
    grid.replaceChildren();list.textContent='No tiles match this filter.';
    for(const [address,uses] of [...byAddress].sort((a,b)=>a[0]-b[0])){
      if((mine.checked && !uses.some(u=>u.c===physicalId(S.char))) || (shared.checked && uses.length===1)) continue;
      const u=uses[0], rows=halfRows(eggFrames(u.c&15,u.c>15?'B':'A')[u.pose],u.half);
      const b=h('button',{type:'button',onclick:()=>select(b,address,uses)},lcdCanvas(u.mirror?mirrorRows(rows):rows,4,16,8),
        h('small',{},addr(address)+' ×'+uses.length));
      grid.append(b);
      if(grid.children.length===1) select(b,address,uses);
    }
  }
  draw();
  dialog(h('div',{},h('h3',{},art.unique+' physical character tiles'),
    h('div',{class:'tools'},h('label',{},mine,' This character'),h('label',{},shared,' Used more than once')),
    grid,list,h('small',{},'Tiles are shown as stored. Choose a pose to see how the mirror bit affects it.')),[['Close','close']]);
}
function artPanel(draft=null){
  const r=ROOM.busy||draft?null:ROOM.rep, art=r?.art;
  const frame=draft||framesOf(S.char)[S.pose];
  const panel=h('div',{id:'art-budget','data-state':draft?'drawing':art?'ready':r?'error':'pending'});
  panel.append(h('h3',{},'Pose '+S.pose+' · tile use'));
  for(const half of ['top','bottom']){
    const rows=halfRows(frame,half), blank=!rows.join('').includes('#');
    const key=halfKey(physicalId(S.char),S.pose,half);
    const slot=art?.slots[key];
    const matches=blank?[]:artOptions(half,rows,true);
    const same=slot && matches.find(m=>art.slots[halfKey(physicalId(m.src.c),m.src.pose,m.src.half)]?.address===slot.address);
    const match=same||matches[0];
    const kind={stock:'Original',replacement:'Replacement',new:'New tile',copy:'Stock copy'};
    const label=slot ? kind[slot.kind]+(slot.mirror?' · flipped':'') : blank?'Blank · 0 words':match?'Matching dots':'Unique dots';
    const detail=slot ? '0x'+slot.address.toString(16).toUpperCase().padStart(4,'0')+' · 16 words'+
      (slot.uses>1?' across '+slot.uses+' halves':'') : '';
    const note=match?(same?'Shared with ':slot?'Same dots at another address · ':'Matches ')+match.who:'';
    panel.append(h('div',{class:'art-half','data-part':half},
      h('div',{},h('small',{},half==='top'?'Top':'Bottom'),lcdCanvas(rows,4,16,8)),
      h('div',{},h('b',{},label),h('small',{},detail),h('small',{},note),
        h('button',{class:'small',disabled:!!draft,onclick:()=>pickHalf(half)},'Find a match'))));
  }
  const info=h('div',{class:'art-total','aria-live':'polite'});
  if(art){
    const occupied=new Set(), owned=new Set();
    for(const [key,v] of Object.entries(art.slots)) if(v){
      (key.startsWith(hexId(physicalId(S.char))+'/')?occupied:owned).add(v.address);
    }
    const own=[...occupied].filter(a=>!owned.has(a)).length;
    info.append(h('b',{},'Character '+hexId(S.char)+' · '+occupied.size+(occupied.size===1?' tile':' tiles')),
      h('small',{},own+' exclusive · '+(occupied.size-own)+' shared with other characters'));
    if(art.pool) info.append(h('small',{},art.pool.left+' of '+art.pool.pool+' replacement slots free'));
    if(mod('roster')) info.append(h('small',{},NEWCH.filter(c=>newSpec(c)).map(hexId).join(' + ')+' art · '+16*(art.added+art.copies)+' extra words'),
      h('small',{},art.added+(art.added===1?' new tile':' new tiles')+' · '+art.copies+(art.copies===1?' stock copy':' stock copies')));
    info.append(h('b',{},'Free words by bank'),
      ...(r.areas||[]).map(a=>h('small',{class:'art-bank'},a.title+' · '+a.free+' free · largest run '+a.largest)),
      h('small',{},'Each unique half uses 16 words. Linked and mirrored halves can share a tile.'),
      h('button',{class:'small',id:'tile-map',onclick:()=>tileMap(art)},'Browse all tiles'));
  } else if(r){
    info.append(h('b',{},'Build blocked'),h('small',{},r.tiles?.error||r.problem?.what||'Check the room panel.'));
  } else info.textContent=draft?'Release to check ROM placement.':'Checking tile addresses and free space…';
  panel.append(info,h('small',{class:'muted'},'Replacement tiles use existing slots. Extra art includes copies needed on remapped pages. Free words include code and settings.'));
  return panel;
}
function refreshArt(){
  const old=$('#art-budget');
  if(old && old.dataset.state!=='drawing') old.replaceWith(artPanel());
}
function showStroke(frame){
  const old=$('#art-budget');
  if(old) old.replaceWith(artPanel(frame));
}
// image layout: one row of poses, 16 x 16 each, a 1-dot gap, drawn 4 times bigger (what `sprites export --scale 4` writes)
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
// Tiny two-frame LCD illustrations. Only fixed drawing commands enter the SVG.
function gamePreview(name) {
  const art = {
    SLOTS:['Brake three reels','M0 0H31V15H0ZM10 0V15M21 0V15M2 5H7L4 11M13 5H18L15 11','M23 2H28L25 8','M23 5H28L25 11'],
    '21':['Time your draw','M5 4H10V7H5V11H10M13 5L15 4V11M20 8H24M22 6V10','M27 4H30V11H27ZM27 7H30','M27 5L29 4V11'],
    BEAM:['Line up the shot','M13 14H19L16 11ZM16 10V8','M3 3H9V6H3Z','M13 3H19V6H13ZM16 7V5'],
    BOLT:['Match the lock','M20 2H26V6H20ZM22 2V0H24V2','M5 10H10V14H5ZM10 12H15V14','M20 10H25V14H20ZM25 12H30V14'],
    FISH:['Hook and reel','M2 1H17V7Q17 11 14 8M2 12H6M26 9H30','M18 11L24 8V14ZM24 11L27 9V13Z','M9 9L15 6V12ZM9 9L6 7V11Z'],
    STACK:['Land each floor','M6 14H24V12H6ZM7 10H22V8H7Z','M1 5H14V3H1Z','M8 5H21V3H8Z'],
    RUSH:['Dodge traffic','M7 0V16M24 0V16M16 1V4M16 7V10M16 13V15','M10 10H13V14H10ZM19 1H22V5H19Z','M19 10H22V14H19ZM10 5H13V9H10Z'],
    'HI-LO':['Guess higher or lower','M2 4H7V7H2V11H7M13 10V5H19V10ZM15 7V8M17 7V8','M24 7L27 4L30 7M27 4V11','M24 8L27 11L30 8M27 4V11']
  };
  const [caption,base,a,b] = art[name];
  return h('span',{class:'game-thumb'},h('span',{'aria-hidden':'true',html:
    '<svg viewBox="-1 -1 34 18" fill="none" stroke="currentColor" shape-rendering="crispEdges">'+
    '<path d="'+base+'"/><path class="frame-a" d="'+a+'"/><path class="frame-b" d="'+b+'"/></svg>'}),
    h('span',{},h('b',{},name),h('small',{},caption)));
}

function vintageCatalogue(model,redo) {
  const cards = h('div',{class:'game-grid'});
  const panel = h('div',{class:'secpanel',id:'native-catalogue'},
    h('h3',{},'Game catalogue · '+model.toUpperCase()),
    h('p',{},'Keep the original activities. Pick one arcade for the diagnostic space. Changing packs replaces the current arcade and its edits. Character art uses fixed slots.'),
    cards,h('button',{disabled:!PETS.slots,onclick:()=>{PETS.slots=false;redo();}},'Stock only'),
    h('p',{class:'hint'},'Sizes include menu hooks. Build checks for conflicts with your edits. Use the editors below to customise a pack.'));
  const current = PETS.slots;
  api('pets/catalogue',{model}).then(packs=>{
    for (const pack of packs) {
      const active = JSON.stringify(pack.game)===JSON.stringify(current) ||
        (current==='menu' && pack.names[0]==='SLOTS');
      cards.append(h('button',{class:'game-card','aria-pressed':String(active),disabled:!!pack.error || active,
        onclick:()=>{ PETS.slots=pack.game; redo(); }},
        ...pack.names.map(gamePreview),h('small',{},pack.error || (active?'Installed':'Install')+' · '+pack.words+' words')));
    }
  }).catch(e=>cards.textContent=e.message);
  return panel;
}

function arcadePicker() {
  const games = ['SLOTS','21','BEAM','BOLT','FISH','STACK','RUSH'];
  if (family()==='P1') games.push('HI-LO');
  const installed = mod('game_menu')?.params?.names?.slice(1) || [];
  const stock = family()==='P2'?'HI-LO':'GUESS';
  const boxes = games.map(name=>h('input',{type:'checkbox',value:name,checked:installed.includes(name),onchange:update}));
  const goals = {};
  const comparisons = [];
  const cards = boxes.map(box=>{
    const name = box.value;
    const field = name==='FISH'?'catches':name==='STACK'?'floors':null;
    if (field) {
      const goal = mod('fish_stack')?.params?.[field] ?? (field==='catches'?5:6);
      goals[field] = h('select',{'aria-label':field,onchange:update},[3,4,5,6,7,8].map(x=>h('option',{selected:x===goal,value:x},x+' '+field)));
    }
    const compare = h('button',{class:'small',onclick:()=>without(name,compare)},'Compare without');
    comparisons.push(compare);
    return h('div',{class:'game-card'},h('label',{},box,gamePreview(name)),field && goals[field],compare);
  });
  const status = h('p',{}), budget = h('div',{id:'game-budget','aria-live':'polite'});
  const apply = h('button',{id:'apply-games',class:'primary',onclick:install},'Apply to project');
  const selected = ()=>boxes.filter(b=>b.checked).map(b=>b.value);
  const request = names=>({project:S.project,games:names,floors:+goals.floors.value,catches:+goals.catches.value});
  const cache = new Map();
  function measure(names) {
    const data = request(names), key = JSON.stringify(data);
    if (!cache.has(key)) cache.set(key,api('five/measure',data).catch(e=>{cache.delete(key);throw e;}));
    return cache.get(key);
  }
  let timer, version=0;
  const free = r=>r.areas.reduce((sum,a)=>sum+a.free,0);
  async function without(name,button) {
    const ticket = version;
    const list = selected();
    button.textContent='Checking…';
    try {
      const [full,less] = await Promise.all([measure(list),measure(list.filter(x=>x!==name))]);
      if (version!==ticket) return;
      const delta = less.ok && full.ok ? free(less)-free(full) : null;
      button.textContent = !less.ok?'Still too large':delta===null?'Fits without '+name:
        (delta>=0?'Frees '+delta:'Costs '+(-delta))+' words';
      button.title = less.ok ? less.areas.map(a=>a.area+' · '+a.free+' free').join(' / ') : less.error;
    } catch(e) { if(version===ticket) button.textContent=e.message; }
  }
  function update() {
    clearTimeout(timer);
    const ticket=++version, list=selected(), n=list.length;
    comparisons.forEach((b,i)=>{b.hidden=!boxes[i].checked;b.textContent='Compare without';});
    goals.floors.disabled=!list.includes('STACK');
    goals.catches.disabled=!list.includes('FISH');
    apply.disabled=n>7 || S.building || !!LIVE.sid;
    status.textContent=n>7?'Choose up to seven extras alongside '+stock+'.':
      (n+1)+' of 8 games · '+stock+' stays installed. '+(n?'Uses 16 KB and removes the LCD test.':'Keeps the current ROM size and layout modules.');
    budget.replaceChildren();
    if (n>7) return;
    budget.textContent='Checking your project…';
    timer=setTimeout(async()=>{
      if (!budget.isConnected) return;
      try {
        const r=await measure(list);
        if(ticket!==version) return;
        if(!r.ok) {budget.textContent=r.error;apply.disabled=true;return;}
        budget.replaceChildren(h('strong',{},'Fits · '+free(r)+' words free'),
          h('div',{class:'game-grid'},r.areas.map((a,i)=>h('div',{},
            h('small',{},['Bank 0','Bank 1 · lower','Bank 1 · upper'][i]),
            h('meter',{min:0,max:a.size,value:a.size-a.free,'aria-label':a.title+' used'}),
            h('small',{},a.free+' free · largest gap '+a.largest)))),
          ...r.roster.map(t=>h('small',{},t)),
          r.tiles?.left!=null?h('small',{},r.tiles.left+' replacement tiles free'):document.createTextNode(''));
      } catch(e) { if(ticket===version) budget.textContent=e.message; }
    },350);
  }
  function preset(names) { boxes.forEach(b=>b.checked=names.includes(b.value));update(); }
  async function install() {
    const before=snap(),ticket=version,list=selected();
    apply.disabled=true;
    try {
      const r=await measure(list);
      if(!r.ok) return toast(r.error,6500);
      const project=await api('five/select',request(list));
      if(ticket!==version || before!==snap() || !apply.isConnected) return;
      commit(p=>{delete p.placement; Object.assign(p,project);});
      toast('Game selection applied. Undo restores your previous project.');
    } catch(e) { toast(e.message,6500); }
    finally { if(ticket===version) apply.disabled=S.building || !!LIVE.sid; }
  }
  update();
  return h('div',{class:'secpanel',id:'arcade-picker'},
    h('h3',{},'Game catalogue · '+base()),
    h('p',{},'Keep your character and evolution edits. Choose fewer games to leave room for extra characters C through F. How much fits depends on their poses and shared tiles.'),
    h('div',{class:'tools'},h('button',{onclick:()=>preset(games.slice(0,7))},'Eight-game preset'),
      h('button',{onclick:()=>preset(['SLOTS','RUSH'])},'More room for characters'),
      h('button',{onclick:()=>preset([])},'Stock only')),
    h('div',{class:'game-grid'},cards),status,budget,
    h('p',{class:'hint'},'Each comparison rebuilds this selection without one game. Shared code means savings can overlap. Applying removes unchecked games and their edits.'),apply);
}

function buildView(advanced) {
  const target = S.project.target;
  const els = [h('h2', {}, advanced ? 'Build & preview' : 'Build & play'),
    h('p', { class: 'lead' }, 'Building makes a new ROM from the original and your changes, then checks it. Download it for your emulator.'),
    h('div', { class: 'build-settings panel' }, h('label', {for:'build-size'}, 'ROM size'), h('select', { id:'build-size', onchange: e => commit(p => { p.target = e.target.value; }) },
      h('option', { value: 'real12', selected: target === 'real12' }, '12 KB · Original size'),
      h('option', { value: 'emulator16', selected: target === 'emulator16' }, '16 KB · Expanded')),
      h('button', { class: 'primary', id: 'btn-build', disabled: S.building, onclick: () => doBuild() }, S.building ? 'Building…' : 'Build ROM')),
    target==='emulator16'?h('small',{class:'muted'},'If your emulator identifies this as another model, select P1 or P2 manually.'):null,
    advanced ? h('label', { style: 'display:block;margin:6px 0' }, h('input', { type: 'checkbox', checked: S.checkRuns, onchange: e => { S.checkRuns = e.target.checked; } }), ' also play it in the emulator to check it (slower)') : null,
    ['P1','P2'].includes(family()) && !mod('two_eggs') && !mod('p2_two_eggs') ? studioSection('games','Choose games and check available space',arcadePicker()) : null,
    !S.info.web && ['P1','P2'].includes(family()) ? h('details', { class: 'studio-section' },
      h('summary', {}, 'Build a separate arcade preset · 16 KB'),
      h('p', {}, (family() === 'P2' ? 'HI-LO' : 'GUESS') + ', SLOTS, 21, BEAM and BOLT. Seven adds FISH and STACK. Eight adds RUSH. These presets use the selected base without your project edits.'),
      h('button', { id: 'build-eight', class:'primary', disabled: S.building || !!LIVE.sid, onclick: () => doBuild('eight') }, 'Build eight games'),
      h('button', { id: 'build-seven', disabled: S.building || !!LIVE.sid, onclick: () => doBuild('seven') }, 'Build seven games'),
      h('button', { id: 'build-five', disabled: S.building || !!LIVE.sid, onclick: () => doBuild(true) }, 'Build five games')) : null,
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
  if (S.pets) {
    if (PETS.busy) return;
    if (!PETS.build) {
      const action=$('#pets-build');
      if(!action || action.disabled){toast('Make an edit and check that it fits before building.');return;}
      return petBuild();
    }
    if (LIVE.sid) await liveStop();
    await liveStart();
    $('#live-panel')?.scrollIntoView({ block: 'center' });
    return;
  }
  if (S.mode === 'advanced') S.tab = 'build'; else S.step = 'export';
  if (LIVE.sid) await liveStop();
  if (!S.build?.ok) { await doBuild(); if (!S.build?.ok) { toast('The build did not go through; see the message on this page.', 6000); return; } }
  await liveStart();
  document.getElementById('live-panel')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
}
async function doBuild(five = false) {
  S.building = true; render();
  try {
    const proj = JSON.parse(JSON.stringify(S.project)); proj.name = proj.name || S.name || 'untitled';
    const { job } = (five === true || five === 'seven' || five === 'eight') ? await api('five/build', {base: base(), seven: five === 'seven', eight: five === 'eight'}) : await api('build', { project: proj, check: S.mode === 'advanced' && S.checkRuns });
    const j = await waitJob(job);
    S.buildJob = job; S.preview = null;
    S.build = j.status === 'done' ? j.result : { ok: false, error: j.error, problem: j.problem };
  } catch (e) { S.build = { ok: false, error: e.message }; }
  S.building = false; scheduleRoom(); render();
}
function buildResult(b) {
  if (b.five) return h('div', {class:'note'},privateOrigin(b.origin),
    h('b', {}, b.five.base + ' · 16 KB · Free words by bank ' + b.five.free.join(' / ')),
    h('p', {}, 'A moves the arrow, B plays and C leaves. B brakes reels or adds the visible number. In BEAM, A moves and B fires. The star speeds up every three moves. In BOLT, A moves and B turns the key.'),
    b.five.games.FISH ? h('p', {}, 'SLOTS · Allow one or two symbols after B, occasionally a full turn. C or 15 seconds idle settles the spin and scores it. FISH · B casts, hooks at ! and reels. A eases tension. STACK · B drops, A reverses. Land six floors.') : null,
    b.five.games.RUSH ? h('p', {}, 'RUSH · A steers left, B steers right. Dodge eight waves of traffic.') : null,
    h('a', {href:b.rom, download:b.five.base + (b.five.games.RUSH ? '-Eight.bin' : b.five.games.FISH ? '-Seven.bin' : '-Five.bin')}, 'Save private 16 KiB ROM'));
  if (b.problem) return problemPanel(b.problem);
  if (b.error) return h('div', { class: 'note bad' }, h('b', {}, 'The build stopped: '), b.error,
    /Bank 0 is nearly full/.test(b.error) ? h('div', { class: 'tools', style: 'margin-top:8px' }, h('button', { id: 'make-room', class: 'primary', onclick: makeRoom }, 'Free bank-0 room'),
      h('span', { class: 'muted' }, ' adds what frees room without changing the game: the hidden LCD test goes, the overlay table and the sounds move to bank 1 (16 KB)')) : null,
    /full|room|could not place/i.test(b.error) ? fitPanel() : null);
  const errs = (b.findings || []).filter(f => f.severity === 'error'), warns = (b.findings || []).filter(f => f.severity === 'warning');
  return h('div', {},
    routeWarnings(b.findings),
    h('div', { class: 'note ' + (b.ok ? 'ok' : 'bad') }, b.ok ? h('b', {}, 'Built and checked. ') : h('b', {}, 'Not usable yet: the checks found errors. '),
      b.ok ? (b.fits ? h('span', { class: 'badge ok' }, 'original size (12 KB)') : h('span', { class: 'badge warn' }, '16 KB: uses the extra room')) : null,
      b.ok ? h('div', { class: 'muted', style: 'margin-top:6px' }, `${b.words_changed} words changed · free: ${b.free.bank0} words in the first half, ${b.free.bank1_below_12k + b.free.above_12k} in the second`) : null,
      b.ok && b.packing?.layouts > 1 ? h('div', {class:'muted'}, `${b.packing.layouts} layouts checked · ${b.packing.linked_words} linked words · ${b.packing.saved_words} saved over first fit`) : null,
      b.ok ? h('div', { class: 'tools' }, h('a', { href: b.rom, download: '' }, h('button', { class: 'primary' }, 'Save private ROM')),
        h('button', { id: 'btn-share-mod', title: 'Create a reference to a built-in preset', onclick: shareMod }, 'Share preset…')) : null),
    privateOrigin(b.origin), b.rom_map ? romMap(b.rom_map, 'Built ROM', b.inspection) : null,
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
    NEWCH.some(k => !newSpec(k)) ? h('div', { class: 'card' + (rosterReason() ? ' off' : ''), id: 'add-char', title: rosterReason() || 'a new character (C through F), reached through the evolution table',
      onclick: () => { addNewChar(S.char < 12 ? S.char : 7); render(); } }, h('div', { class: 't', style: 'font-size:22px' }, '+'), h('div', { class: 't', style: 'font-size:12px' }, 'New character')) : null),
    ...drawView(false), ...behaviourView(false)];
}

function soundView() {
  const sm = mod('sounds'); const prm = sm?.params || { jingles: {}, events: {}, page: 'stock' };
  const out = [h('h2', {}, 'Sound'), h('p', { class: 'lead' }, 'Each jingle is drawn on a tracker grid: the buzzer’s 8 notes, one column per tick (27 ms), a beat every 4 ticks and a bar every 16. Pick a note length and click, or play the keyboard. Play, pause, repeat and the volume are for listening here: the toy’s buzzer has one loudness.')];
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
  setupTop(); setupStudio();
  try { S.info = await api('info'); setupTheme(); $('#btn-lab').disabled=false; $('#btn-workshop').disabled=false; } catch (e) { $('#view').replaceChildren(h('div', { class: 'note bad' }, 'The app is not answering: ' + e.message)); return; }
  render();
  if (/[?&]tour=1/.test(location.search)) setTimeout(() => tour(true), 500);
})();

// Rows contain 64 words. Each horizontal rule marks a new 256-word page.
function romMap(ranges, title, analysis = null) {
  const colors = {stock:'#45586d', free:'#27c6a2', candidate:'#ffbd55', owned:'#69aaff', game:'#f18ccc', held:'#b498f9'};
  const labels = {stock:'Original', free:'Allocator free', candidate:'Possible filler', owned:'Edits', game:'Arcade', held:'Reserved'};
  const hex = n => n.toString(16).toUpperCase().padStart(4,'0');
  const cells = [], totals = {};
  for (const range of ranges) {
    const [start,n,kind] = range;
    for (let i=start;i<start+n;i++) cells[i] = range;
    totals[kind] = (totals[kind] || 0) + n;
  }
  const detail = h('output', {class:'mono', id:'rom-address','aria-live':'polite'});
  const banks = h('div',{class:'rom-banks'});
  const canvases = [];
  const trace = analysis?.ticks || {}, baseline = analysis?.old || {};
  const incoming = {}, outgoing = {}, twins = {};
  for (const [from,to] of analysis?.edges || []) { (incoming[to] ||= []).push(from); outgoing[from]=[to]; }
  for (const group of analysis?.copies || []) for(const i of group) twins[i]=group;
  const panel = h('div',{class:'rom-inspect'});
  const uncertain=new Set();
  for(const [a,n] of analysis?.unmapped||[]) for(let i=a;i<a+n;i++)uncertain.add(i);
  const mode=h('select',{'aria-label':'Colour ROM by',onchange:()=>paint()},
    h('option',{value:'owner'},'Ownership'),h('option',{value:'diff'},'Changed words'),h('option',{value:'unknown'},'No known path'),h('option',{value:'repeat'},'Repeated sequences'),
    Object.keys(trace).length ? h('option',{value:'ticks'},analysis?.scenario || 'Boot activity · 12 s') : null);
  const addr=h('input',{placeholder:'hex',size:5,maxLength:4,'aria-label':'Hex word address',
    onchange:e=>{if(/^[0-9a-f]{1,4}$/i.test(e.target.value))inspect(parseInt(e.target.value,16));}});
  const controls=analysis ? h('div',{class:'tools'},mode,'Go to',addr,
    h('span',{class:'muted small'},Object.keys(baseline).length+' changes · '+analysis.copies.length+' repeated six-word patterns · '+analysis.holes.length+' possible gaps · candidate words '+analysis.before+' → '+analysis.holes.reduce((n,h)=>n+h[1],0))) : null;
  let current = 0;
  function inspect(i) {
    if (!cells[i]) return;
    current = i;
    const [a,n,,name] = cells[i];
    detail.textContent = '0x'+hex(i)+' · byte 0x'+hex(i*2)+' · '+name+' · '+hex(a)+'–'+hex(a+n-1)+' ('+n+' words)';
    const related = [...(incoming[i]||[]),...(outgoing[i]||[])];
    if(analysis){
      if(document.activeElement!==addr)addr.value=hex(i);
      const links=(label,items=[])=>items.length?h('div',{class:'tools'},label,items.slice(0,12).map(v=>h('button',{class:'small',onclick:()=>inspect(v)},hex(v)))):null;
      panel.replaceChildren(h('div',{class:'mono'},(baseline[i]?baseline[i]+' → ':'')+analysis.code[i]+
        (mode.value==='ticks'?' · '+(trace[i]||0)+' clock ticks':'')),
        ...[links('From',incoming[i]),links('To',outgoing[i]),links('Same next six words',twins[i]?.filter(v=>v!==i))].filter(Boolean));
    }
    canvases.forEach(({canvas,base,pixels}) => {
      const ctx = canvas.getContext('2d');
      ctx.putImageData(pixels,0,0);
      ctx.strokeStyle='#57e9f4';ctx.lineWidth=1;
      for(const j of related)if(j>=base && j<base+4096)ctx.strokeRect(j%64*8+.5,Math.floor((j-base)/64)*8+.5,7,7);
      if (i<base || i>=base+4096) return;
      ctx.strokeStyle='#fff'; ctx.lineWidth=2;
      ctx.strokeRect(i%64*8+1,Math.floor((i-base)/64)*8+1,6,6);
    });
  }
  for (let base=0;base<cells.length;base+=4096) {
    const size=Math.min(4096,cells.length-base);
    const name='Bank '+base/4096;
    const canvas=h('canvas',{width:512,height:size/8,tabindex:0,'aria-label':name+' ROM map. Use arrows to move by word or row.',
      onkeydown:e=>{
        const step={ArrowLeft:-1,ArrowRight:1,ArrowUp:-64,ArrowDown:64}[e.key];
        if(step){ e.preventDefault(); e.stopPropagation(); inspect(current+step); }
      },onfocus:()=>{ if(current<base || current>=base+size) inspect(base); }});
    const point=e=>{
      const r=canvas.getBoundingClientRect();
      inspect(base+Math.floor((e.clientX-r.left)*64/r.width)+64*Math.floor((e.clientY-r.top)*size/64/r.height));
    };
    canvas.addEventListener('pointermove',point);
    canvas.addEventListener('click',point);
    const ctx=canvas.getContext('2d');
    ctx.fillStyle='#142131'; ctx.fillRect(0,0,512,canvas.height);
    let spare=0, longest=0, run=0;
    for(let j=0;j<size;j++){
      const kind=cells[base+j][2];
      ctx.fillStyle=colors[kind];
      ctx.fillRect(j%64*8,Math.floor(j/64)*8,7,j%256>=192?6:7);
      if(j%256===0) run=0;
      if(kind==='free'||kind==='candidate'){ spare++; longest=Math.max(longest,++run); }
      else run=0;
    }
    canvases.push({canvas,base,pixels:ctx.getImageData(0,0,512,canvas.height)});
    banks.append(h('div',{},h('b',{},name+' · '+hex(base)+'–'+hex(base+size-1)),
      h('div',{class:'muted small'},spare+(totals.candidate?' possible':' free')+' · largest within a page '+longest),canvas));
  }
  function paint(){
    const peak=Math.log1p(Math.max(1,...Object.values(trace)));
    for (const item of canvases){
      const {canvas,base}=item,ctx=canvas.getContext('2d');
      for(let j=0;j<canvas.height*8;j++){
        const i=base+j;
        ctx.fillStyle=mode.value==='unknown'?(uncertain.has(i)?'#f2bf55':'#334556'):
          mode.value==='repeat'?(twins[i]?'#bc94ee':'#334556'):
          mode.value==='diff'?(baseline[i]?'#ff8eb6':'#334556'):
          mode.value==='ticks'?(trace[i]?'hsl('+Math.round(186-164*Math.log1p(trace[i])/peak)+' 85% 60%)':'#334556'):colors[cells[i][2]];
        ctx.fillRect(j%64*8,Math.floor(j/64)*8,7,j%256>=192?6:7);
      }
      item.pixels=ctx.getImageData(0,0,512,canvas.height);
    }
    inspect(current);
  }
  const jumps=h('select',{'aria-label':'Inspect a ROM region',onchange:e=>inspect(Number(e.target.value))},
    h('option',{value:0},'Jump to region…'),ranges.filter(r=>r[2]!=='stock').map(([a,n,,name])=>h('option',{value:a},hex(a)+' · '+name+' ('+n+')')));
  inspect((ranges.find(r=>r[2]==="game"||r[2]==="owned")||ranges[0])[0]);
  return h('details',{class:'secpanel rom-map'},h('summary',{},'ROM map · '+title+' · '+cells.length.toLocaleString()+' words'),
    h('div',{class:'tools'},Object.entries(totals).map(([k,n])=>h('span',{},h('i',{style:'background:'+colors[k]}),labels[k]+' '+n))),
    h('p',{class:'muted small'},'Each square is one word. Four rows make a page. Hover, tap or use the arrow keys.'+
      (totals.candidate?' Amber gaps may still be used by indirect jumps. The allocator leaves them alone.':'')),
    controls,jumps,detail,panel,banks,analysis?h('p',{class:'muted small'},'Cyan outlines show direct references. Indirect jumps may also reach a word. Activity shows time spent at each address, from blue to orange. Gold marks runs of six or more words with no direct path from startup, interrupt vectors or observed execution. Purple marks repeated sequences. These are research leads only. Previews show original instructions until built.'):null);
}

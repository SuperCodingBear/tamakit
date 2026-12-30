'use strict';
// Persist only editor inputs. The survey, emulator results and UI selections are
// regenerated from the exact source ROM when a project is opened.
const PET_FORMAT = 'tamakit-vintage-project/1';
function isPetProject(p) {
  return p.format === PET_FORMAT || (p.format === 'tamakit-pet/1' && p.inputs?.sha256 && p.changes);
}
function emptyPetChanges() {
  return {
    bank_link: false, p1_lcd:null, player_art: null, stock_pack: false, split_times: null, relocate: false, slots: false, form_art: null, edits: {}, care: { rules: {}, chars: {} }, ptexts: {}, atexts: {},
    aed: { poses: {}, evolution: null, secret: null, settings: {}, cells: {}, glyphs: {}, sound: {} },
    ued: { evolution: null, settings: {}, secret: null, text: null },
    med: { evolution: null, text: {}, sound: {}, settings: {}, secret: null }
  };
}
const PETS = { list: [], busy: '', ...emptyPetChanges() };
const petKeys = Object.keys(emptyPetChanges());
function applyPetChanges(changes) {
  const copy = { ...emptyPetChanges(), ...JSON.parse(JSON.stringify(changes)) };
  // Legacy linked projects predate selectable LCD wiring. Keep their save hashes.
  if(changes.bank_link && !Object.hasOwn(changes,'p1_lcd'))copy.p1_lcd=false;
  for (const key of petKeys) PETS[key] = copy[key];
  PETS.build = null;
  PETS.ptexterr = PETS.ptextnote = PETS.atexterr = PETS.atextnote = '';
}
function syncPetChanges() {
  if (!S.pets || !S.project || PETS.busy) return;
  const next = JSON.stringify(Object.fromEntries(petKeys.map(k => [k, PETS[k]])));
  if (next === JSON.stringify(S.project.changes)) return;
  commit(p => { p.changes = JSON.parse(next); }, true);
  PETS.build = null;
}
function enterPets() {
  if (S.pets) return;
  clearTimeout(ROOM.t);
  PETS.previous = Object.fromEntries(['project','name','dirty','hist','fut','buildJob'].map(k => [k, S[k]]));
  Object.assign(S, { pets: true, project: null, name: '', dirty: false, hist: [], fut: [], buildJob: null });
  PETS.survey = PETS.file = PETS.build = null;
}
async function openPets() {
  if (PETS.busy) return;
  if (LIVE.sid) await liveStop();
  PETS.list = (await api('pets')).pets;
  enterPets(); render();
}
async function closePets() {
  if (PETS.busy || (S.dirty && !await confirmLeave())) return;
  if (LIVE.sid) await liveStop();
  Object.assign(S, PETS.previous, { pets: false });
  if (S.project) scheduleRoom();
  render();
}
async function confirmLeave() {
  return (await dialog(h('p', {}, 'Discard unsaved changes to this project?'), [['Stay', 'x'], ['Discard', 'ok']])) === 'ok';
}
async function petPick(file, project = null, name = '', confirmed = false) {
  if (PETS.busy || (!confirmed && S.pets && S.dirty && !await confirmLeave())) return;
  if (LIVE.sid) await liveStop();
  PETS.busy = 'Reading the ROM and checking its pictures in the emulator…';
  try {
    const { pets } = await api('pets');
    const source = pets.find(p => project ? p.sha256 === project.inputs.sha256 : p.file === file);
    if (!source) throw Error(project ? 'Missing original ROM for ' + project.inputs.base + ' (SHA-256 ' + project.inputs.sha256 + '). Add it and reopen the project.' : 'ROM not found. Rescan the folder.');
    enterPets();
    PETS.list = pets;
    render();
    const { job } = await api('pets/survey', { file: source.file });
    const j = await waitJob(job);
    if (j.status !== 'done') throw Error(j.error || 'Could not read that ROM.');
    if (j.result.sha256 !== source.sha256) throw Error('ROM changed while opening. Please rescan.');
    const fresh = project || { format: PET_FORMAT, name: '', inputs: { base: source.id, sha256: source.sha256 }, changes: emptyPetChanges() };
    fresh.format = PET_FORMAT;
    fresh.changes = {...emptyPetChanges(), ...fresh.changes};
    applyPetChanges(fresh.changes);
    Object.assign(PETS, { file: source.file, survey: j.result, tab: 'chars', formIndex: 0, fin: 0, sel: null, all: false, asel: null, acell: null, aglyph: null });
    Object.assign(S, { project: fresh, name, dirty: false, hist: [], fut: [], buildJob: null });
  } catch (e) { toast(e.message, 9000); }
  finally { PETS.busy = ''; render(); }
}
async function petBuild() {
  if (PETS.busy) return;
  try {
    await runPetBuild();
  } catch (e) { PETS.busy = ''; render(); toast(e.message, 8000); }
}
async function runPetBuild() {
  PETS.busy = 'building, then running the original and the edited copy side by side (about half a minute) …'; PETS.build = null; render();
  const { job } = await api('pets/build', petPayload());
  const j = await waitJob(job); PETS.busy = '';
  if (j.status !== 'done') { toast(j.error || 'the build failed', 8000); render(); return; }
  PETS.build = j.result; S.buildJob = job; PETS.tab='build';render();window.scrollTo(0,0);
}

function petPayload() {
  return { file: PETS.file, sha256: S.project.inputs.sha256, bank_link:PETS.bank_link, p1_lcd:PETS.p1_lcd, player_art:PETS.player_art, stock_pack:PETS.stock_pack, split_times:PETS.split_times, relocate:PETS.relocate, slots: PETS.slots, form_art: PETS.form_art, edits: PETS.edits, angel: PETS.survey && PETS.survey.angel ? PETS.aed : undefined,
    mapped: PETS.survey && PETS.survey.mapped && (PETS.med.evolution || PETS.med.secret || Object.keys(PETS.med.text).length || Object.keys(PETS.med.sound).length || Object.keys(PETS.med.settings || {}).length) ?
      { key: PETS.survey.mapped.key, evolution: PETS.med.evolution, text: Object.keys(PETS.med.text).length ? PETS.med.text : null, sound: Object.keys(PETS.med.sound).length ? PETS.med.sound : null,
        settings: Object.keys(PETS.med.settings || {}).length ? PETS.med.settings : null, secret: PETS.med.secret || null } : undefined,
    care: careCount() ? PETS.care : undefined,
    umino: PETS.survey && PETS.survey.umino ? { evolution: PETS.ued.evolution, settings: Object.keys(PETS.ued.settings).length ? PETS.ued.settings : null, secret: PETS.ued.secret, text: PETS.ued.text, sound: PETS.ued.sound && Object.keys(PETS.ued.sound).length ? PETS.ued.sound : null } : undefined };
}
function petsView() {
  const top = h('div', { class: 'tools' }, h('button', { onclick: closePets }, '← Back'));
  const intro = h('h2', {}, PETS.survey ? ({build:'Build & play',chars:'Characters',evo:'Evolution',settings:'Settings',set:'Settings',care:'Care and games',text:'Text',sound:'Sound',pics:'Pictures'}[PETS.tab]||PETS.survey.name) : 'Choose a virtual pet');
  if (PETS.busy) return [h('section',{class:'loading-pet'},h('span',{class:'spinner'}),h('p',{id:'pets-busy',role:'status'},PETS.busy))];
  const list = PETS.list || [];
  const pick = h('div', { class: 'cards', id: 'pets-list' }, list.length ? list.map(p => h('div', { class: 'card' + (PETS.file === p.file ? ' on' : ''), onclick: () => petPick(p.file) },
      h('b', {}, p.name), h('div', { class: 'muted' }, p.file), h('div', { class: 'muted small' }, p.confidence))) :
    [h('p', {}, 'No other pets in the roms folder. Put a 16,384-byte dump there (your own copy), then open this page again.')]);
  const s = PETS.survey;
  if(!s)return [top,intro,pick];
  const out=[intro];
  const map = PETS.build?.rom_map || (['tamakit-duo/1','tamakit-scene/1'].includes(PETS.slots?.format) ? null : PETS.slots?.format==='tamakit-graphics/1' ? s.menu_map : PETS.slots?.format ? s.rom_map : PETS.slots === 'menu' ? s.menu_map : PETS.slots === 'power' ? s.power_map : PETS.slots && s.game_map) || s.rom_map;
  if (s.form_art) out.push(vintageRoom());
  else if (map) out.push(romMap(map, PETS.build ? 'Built ROM' : PETS.slots ? 'Game preview only' : 'Original ROM', PETS.build?.inspection || s.inspection));
  const pics = s.pictures.filter(p => PETS.all || p.seen);
  const nA = s.angel ? Object.keys(PETS.aed.poses).length + Object.keys(PETS.aed.settings).length + (PETS.aed.evolution ? 1 : 0) + (PETS.aed.secret ? 1 : 0) + Object.keys(PETS.aed.cells).length + Object.keys(PETS.aed.glyphs).length + Object.keys(PETS.aed.sound || {}).length : 0;
  const nE = Number(PETS.p1_lcd===true) + Number(!!PETS.form_art) + Number(!!PETS.slots) + Object.keys(PETS.edits).length + nA + careCount() + (s.mapped ? (PETS.med.evolution ? 1 : 0) + (PETS.med.secret ? 1 : 0) + Object.keys(PETS.med.text).length + Object.keys(PETS.med.sound).length + Object.keys(PETS.med.settings || {}).length : 0) + (s.umino ? (PETS.ued.evolution ? 1 : 0) + Object.keys(PETS.ued.settings).length + (PETS.ued.secret ? 1 : 0) + (PETS.ued.text ? 1 : 0) + Object.keys(PETS.ued.sound || {}).length : 0);
  PETS.hasEdits=!!nE;
  if(!PETS.build)$('#btn-play').disabled=!nE;
  const extras=s.mapped?.extras;
  const tabs=[['chars','Characters'],['evo','Evolution']];
  if(!s.mapped||extras?.settings)tabs.push([s.angel?'settings':'set','Settings']);
  if(s.care)tabs.push(['care','Care and games']);
  if(!s.mapped||extras?.text)tabs.push(['text','Text']);
  if(!s.mapped||extras?.sound)tabs.push(['sound','Sound']);
  tabs.push(['pics','Pictures'],['build','Build & play']);
  out.push(h('div',{class:'pet-tools',id:s.angel?'angel-tabs':s.umino?'umino-tabs':'mapped-tabs','data-pet':s.mapped?.key},
    tabs.map(([k,t])=>{
      const button=studioLink(k,t,PETS.tab===k,()=>{PETS.tab=k;render();});
      button.dataset.tab=k;return button;
    })));
  if(PETS.tab==='build'){
    out.push(h('p',{class:'lead'},nE?'Build a private copy, then play it here or save it for your emulator. Your original file stays unchanged.':'Edit a character, a label or a game to enable building.'),
      petBuildBar(nE),...petResult());
    return out;
  }
  if(PETS.tab==='chars'&&s.form_art)out.push(formEditor());
  if(PETS.tab!=='pics'){
    const panels=PETS.tab==='care'?petCare(s.care):s.angel?angelView(s.angel):s.umino?uminoView(s.umino):mappedView(s.mapped);
    return [...out,...panels,petBuildBar(nE),...petResult()];
  }
  out.push(h('h3', {}, `${s.name}: ${s.pictures.filter(p => p.seen).length} pictures seen on screen`),
    h('p', { class: 'muted' }, `A picture here is a run of graphic words (8 dots a column). Only the ones whose dots appeared on screen in a ${Math.round(s.seen_secs / 60)}-minute run are shown; ` +
      'the others may be pictures not reached yet, or data that only looks like one (editing data can change how the pet behaves).'),
    h('label', {}, h('input', { type: 'checkbox', id: 'pets-all', checked: PETS.all, onchange: e => { PETS.all = e.target.checked; render(); } }), ' show every run, not only the ones seen on screen'),
    h('div', { class: 'tools', id: 'pets-pics' }, pics.map(p => {
      const rows = PETS.edits[p.addr] || p.rows;
      const c = lcdCanvas(rows, 4, rows[0].length, 8); c.title = `0x${p.addr.toString(16).toUpperCase().padStart(4, '0')}, ${rows[0].length} columns${p.seen ? '' : ' (not seen on screen)'}`;
      return h('div', { class: 'petpic' + (PETS.sel === p.addr ? ' on' : '') + (PETS.edits[p.addr] ? ' edited' : '') + (p.seen ? '' : ' unseen'), 'data-addr': p.addr, onclick: () => { PETS.sel = p.addr; render(); } }, c);
    })));
  if (PETS.sel != null) out.push(petEditor(s.pictures.find(p => p.addr === PETS.sel)));
  out.push(petBuildBar(nE)); out.push(...petResult());
  return out;
}
function petBuildBar(nE) {
  return h('div', { class: 'tools' },
    h('button', { class: 'primary', id: 'pets-build', disabled: !nE, onclick: petBuild }, nE ? `Build with ${nE} change${nE > 1 ? 's' : ''}` : 'Change something to build'),
    nE ? h('button', { onclick: () => { applyPetChanges(emptyPetChanges()); render(); } }, 'Undo all') : null);
}
function petResult() {
  const out = [], b = PETS.build;
  if (b) {
    const shown = Object.entries(b.check.shown);
    out.push(h('div', { class: 'secpanel', id: 'pets-result' }, h('h3', {}, 'Built'),
      h('ul', {}, shown.map(([a, t]) => h('li', { class: t == null ? 'bad' : 'good' }, `0x${Number(a).toString(16).toUpperCase().padStart(4, '0')}: ` +
        (t == null ? 'not seen on screen in the check run. The build may still be right, but this is not confirmed.' : `the new picture is on screen at ${t} s.`)))),
      (b.bad || []).length ? h('ul', { id: 'pets-bad' }, b.bad.map(n => h('li', { class: 'bad' }, n))) : null,
      (b.notes || []).length ? h('ul', { id: 'pets-notes' }, b.notes.map(n => h('li', { class: 'good' }, n))) : null,
      b.runs === false ? h('p', { class: 'bad' }, 'In the check run the screen stopped changing near the end: the build may have stopped working.') : null,
      h('p', { class: 'muted' }, `${b.words} words changed. Screens differ from the original in ${b.check.differ} of ${b.check.secs} seconds.`),
      h('div', { class: 'tools' }, privateOrigin(b.origin), h('a', { href: b.rom, download: '' }, h('button', {}, 'Save private ROM')))),
      livePanel());
  }
  return out;
}

function petEditor(p) {
  const rows = (PETS.edits[p.addr] || p.rows).map(r => r.split(''));
  const W = rows[0].length, sc = 18;
  const changedColumns = rows[0].filter((_,x)=>rows.some((r,y)=>r[x]!==p.rows[y][x])).length;
  const c = h('canvas', { id: 'pets-edit', width: W * sc, height: 8 * sc, class: 'lcd', style: 'cursor:crosshair' });
  const paint = () => { const g = c.getContext('2d'); g.fillStyle = '#c8d0b8'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#1d2418';
    rows.forEach((r, y) => r.forEach((v, x) => { if (v === '#') g.fillRect(x * sc + 1, y * sc + 1, sc - 2, sc - 2); })); };
  const save = () => { const now = rows.map(r => r.join('')); if (now.join() === p.rows.join()) delete PETS.edits[p.addr]; else PETS.edits[p.addr] = now; PETS.build = null; };
  c.onclick = e => { const r = c.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / sc), y = Math.floor((e.clientY - r.top) / sc);
    if (rows[y] && rows[y][x]) { rows[y][x] = rows[y][x] === '#' ? '.' : '#'; paint(); save(); S.keepScroll = true; render(); } };
  setTimeout(paint);
  const op = f => () => { const n = f(rows.map(r => r.join(''))); n.forEach((r, y) => { rows[y] = r.split(''); }); save(); S.keepScroll = true; render(); };
  return h('div', { class: 'secpanel', id: 'pets-editor' }, h('h3', {}, `Picture at 0x${p.addr.toString(16).toUpperCase().padStart(4, '0')} (${W} × 8)`),
    h('div', {id:'fixed-art-cost'}, W+' fixed words · '+changedColumns+(changedColumns===1?' column':' columns')+' changed · 0 extra words'),
    h('p', { class: 'muted' }, 'Click dots to turn them on or off. The size stays the same: the pet\'s code draws exactly this many columns.'), c,
    h('div', { class: 'tools' },
      h('button', { onclick: op(r => r.map(x => x.split('').reverse().join(''))) }, 'Mirror'),
      h('button', { id: 'pets-invert', onclick: op(r => r.map(x => x.replace(/./g, ch => ch === '#' ? '.' : '#'))) }, 'Invert'),
      h('button', { onclick: op(() => p.rows) }, 'Back to the original')));
}

// ---- pets mapped with the shared rule engine (tamakit/petrules.py, tamakit/petmaps.py): Characters and Evolution
// Settings of a mapped pet: one row per record (characters that share one are on one row), one input per field
function mappedSettings(S2, redo) {
  const ed = PETS.med.settings = PETS.med.settings || {};
  const val = (r, f) => (ed[r.key] && f.key in ed[r.key]) ? ed[r.key][f.key] : r.values[f.key];
  const put = (r, f, v) => { const o = r.values[f.key]; ed[r.key] = ed[r.key] || {};
    if (String(v) === String(o)) delete ed[r.key][f.key]; else ed[r.key][f.key] = f.kind === 'time' ? v : Number(v);
    if (!Object.keys(ed[r.key]).length) delete ed[r.key]; redo(); };
  const cell = (r, f) => {
    if (!(f.key in r.values)) return h('td', {}, '—');
    const v = val(r, f), changed = ed[r.key] && f.key in ed[r.key];
    const inp = f.kind === 'choice' ? h('select', { onchange: e => put(r, f, e.target.value) }, f.options.map(([n, t]) => h('option', { value: n, selected: String(n) === String(v) }, t)))
      : h('input', { type: f.kind === 'time' ? 'time' : 'number', value: v, min: f.min, max: f.max, style: 'width:7em', onchange: e => put(r, f, e.target.value) });
    return h('td', { class: changed ? 'changed' : '' }, inp);
  };
  return [h('p', { class: 'hint' }, S2.about + ' Each change is made in place in the record; the build reads it back through the game\'s own code.'),
    h('table', { id: 'pet-settings', class: 'grid' }, [h('tr', {}, [h('th', {}, 'Characters')].concat(S2.fields.map(f => h('th', {}, f.label))))]
      .concat(S2.rows.map(r => h('tr', { 'data-row': r.key }, [h('td', {}, r.label)].concat(S2.fields.map(f => cell(r, f))))))),
    Object.keys(ed).length ? h('button', { onclick: () => { PETS.med.settings = {}; redo(); } }, 'Back to the original settings') : null];
}
// Care and game rules of any mapped pet (tamakit/petcare.py): one table of rules, one of values by character.
// A value several characters share is kept under the first of them, so it shows (and changes) on every row that has it.
function careCount() { return Object.keys(PETS.care.rules).length + Object.keys(PETS.care.chars).length; }
function portableDigitPanel() {
  const button=h('button',{id:'open-digits',onclick:async()=>{
    try {
      const games = await Promise.all(['chase','relay','vault'].map(async id=>
        (await api('gamefile?path=games/digits/'+id+'.json')).program));
      button.replaceWith(digitEditor('portable', null, games));
    } catch(e) { toast(e.message); }
  }},'Create a custom LCD game');
  return h('div',{class:'tools'},button);
}
function digitEditor(model, redo, presets) {
  const portable=model==='portable';
  const active = !portable && PETS.slots?.format === 'tamakit-digits/1';
  const games = presets || PETS.survey.digit_games || [];
  if (!games.length) return null;
  const panel = h('details',{class:'secpanel',open:active || portable});
  const source = h('textarea',{id:'digit-source',rows:13,spellcheck:'false','aria-label':'Game rules',style:'width:100%;box-sizing:border-box;font:14px/1.45 monospace'});
  const help = h('p'), status = h('p',{role:'status',id:'digit-fit'});
  function load(g) {
    source.value = JSON.stringify(g, null, 1);
    help.textContent = g.about || '';
    status.textContent = '';
  }
  load(active ? PETS.slots : games[0]);
  const use = h('button',{class:'primary',id:'apply-digits',onclick:async()=>{
    const survey = PETS.survey;
    try {
      const game = JSON.parse(source.value);
      use.disabled=true;
      const result = await api('pets/digits',{model,game});
      if (survey !== PETS.survey || !panel.isConnected) return;
      if (portable) return await installCompact(result.program);
      PETS.slots = game;
      redo();
      toast(game.title+' fits in '+result.used+' words. Build to run it.',5000);
    } catch(e) { status.textContent = e.message; }
    finally {use.disabled=false;}
  }},portable ? 'Add to game menu' : 'Check fit and install');
  const file=h('input',{type:'file',accept:'.json',hidden:true,onchange:async()=>{
    try {
      const g=JSON.parse(await file.files[0].text());
      await api('pets/digits',{model:'portable',game:g});
      load(g);
    } catch(e) { status.textContent=e.message; }
    finally { file.value=''; }
  }});


  panel.append(h('summary',{},active ? 'Custom LCD game · '+PETS.slots.title : 'Create a custom LCD game'),
    h('p',{},portable ? 'Add one game to the 16 KB menu. C exits the game. Save the project locally for later pets.' : 'Use the hidden test area for one game. Normal startup keeps your pet’s original game and training. Hold A at reset or choose Play arcade. C starts a fresh pet.'),
    h('div',{class:'tools'},games.map(g=>h('button',{onclick:()=>load(g)},g.title))),
    help, source, file,
    h('p',{class:'hint'},'x, y and z are the three digits. s is hidden. Edit the four starting values in init. A and B run once per press. tick runs between presses. Arithmetic wraps from 9 to 0.'),
    h('div',{class:'tools'},use,h('button',{onclick:()=>file.click()},'Load rules'),active ? h('button',{onclick:()=>{PETS.slots=false;redo();}},'Remove custom game'):null),status);
  return panel;
}

function petCare(C) {
  const E = PETS.care, redo = () => { PETS.build = null; S.keepScroll = true; render(); };
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.round(+v || 0)));
  const home = (r, f) => String(Math.min(+r.key, ...((r.shared || {})[f] || [])));
  const cur = (r, f) => { const e = E.chars[home(r, f)]; return e && f in e ? e[f] : r.values[f]; };
  const put = (r, f, v) => { const k = home(r, f), e = E.chars[k] = E.chars[k] || {};
    if (v === r.values[f]) delete e[f]; else e[f] = v;
    if (!Object.keys(e).length) delete E.chars[k]; redo(); };
  const nameOf = k => (C.rows.find(r => r.key === String(k)) || {}).label || k;
  const model = PETS.survey.slots_model;
  const gameRule = key => key.startsWith('game_') || key === 'play_points';
  const conflict = Object.keys(E.rules).some(gameRule);
  const digital = model?.startsWith('digi-');
  const inCare = h('div',{},
    h('h3',{},'Arcade during care'),
    h('label',{},h('input',{type:'checkbox',id:'vintage-menu',checked:PETS.slots==='menu',onchange:e=>{PETS.slots=e.target.checked?'menu':false;redo();}}),' Keep original activities and add graphical SLOTS + 21'),
    h('p',{},digital ? 'Highlight training with three presses of A. B trains as usual. C opens the arcade and pauses the pet clock.' : model==='tamaotch' ? 'Open training and press A three times to cycle past the original lessons.' : 'On the game icon, tap B for the original game or hold B through the intro (about three seconds) for SLOTS.'),
    h('p',{},'A switches games and resets the round. B stops one reel or adds the moving digit. C resumes care. No care rewards. Replaces hidden diagnostics.'));
  const picker = digital || model === 'tamaotch' ? h('div', {class:'secpanel'},inCare,
    h('h3', {}, 'Power-on arcade'),
    h('label', {}, h('input',{type:'checkbox', id:'vintage-slots',checked:PETS.slots===true,
      onchange:e=>{ PETS.slots=e.target.checked; redo(); }}), digital ? ' Replace the hidden LCD and link tests with graphical SLOTS + 21' : ' Replace the hidden LCD test with graphical SLOTS + 21'),
    h('p', {}, digital ? 'Choose Play arcade or hold A at power-on. Normal Play keeps the original training game. Arcade scores have no effect on your pet.' : 'After building, choose Play arcade or hold A at power-on. Normal Play keeps all three lessons. Arcade scores have no effect on your pet.'),
    h('p', {}, 'A switches games and clears the score. C returns to a fresh pet startup.'),
    h('p', {}, h('b',{},'SLOTS · '), 'B stops each picture reel from left to right. Match three symbols or aim for 777.'),
    h('p', {}, h('b',{},'21 · '), 'Press B to add the moving lower digit to your total. Hit exactly 21 before you go over.'))
    : model ? h('div', { class: 'secpanel' },
    ['angel','morino'].includes(model) ? inCare : ['mothra','umino'].includes(model) ? h('div',{},
      h('h3',{},'Three games on the game icon'),
      h('label',{}, h('input',{type:'checkbox',id:'vintage-menu',checked:PETS.slots==='menu',onchange:e=>{PETS.slots=e.target.checked?'menu':false;redo();}}),model === 'umino' ? ' Keep Chest and add graphical SLOTS + 21' : ' Keep Guess and add graphical SLOTS + 21'),
      h('p',{},model === 'umino' ? 'This replaces the hidden LCD test. On the game icon, A cycles through 1 Chest, 2 SLOTS and 3 Twenty-one. B starts. C leaves.' : 'This replaces the hidden LCD test. Select the game icon. A cycles through 1 Guess, 2 SLOTS and 3 Twenty-one. B starts. C leaves.'),
      h('p',{},model === 'umino' ? 'B stops a reel or adds the lower digit to the total. Press B after the result to choose another game. Only Chest affects care and can trigger the squid.' : 'SLOTS uses Mothra’s own pictures. B stops one reel at a time. A pair earns one heart, a triple earns two. 777 fills happiness and three skulls empty it. In 21, B adds the right digit to the total. Hit 21 for two hearts.')) : null,
    h('h3', {}, 'Power-on arcade'),
    h('label', {}, h('input', {id:'vintage-power', type:'checkbox', checked:PETS.slots === 'power',
      onchange:e=>{ PETS.slots=e.target.checked ? 'power' : false; redo(); }}),
      model === 'mothra' ? ' Keep the original game and replace the LCD test with numerical SLOTS + 21' : ' Keep the original game and replace the LCD test with graphical SLOTS + 21'),
    h('p', {}, 'Choose Play arcade or hold A at power-on. Normal Play keeps the original game and rewards. Arcade scores have no effect on your pet.'),
    h('p', {}, 'B locks each reel in SLOTS. Aim for 777. A switches games and resets the score. In 21, B adds the lower digit to the total. Reach exactly 21. C starts a fresh pet.'),
    h('h3', {}, 'Game icon replacement'),
    h('label', {}, h('input', { id: 'vintage-slots', type: 'checkbox', checked: PETS.slots === true,
      disabled: conflict, onchange: e => { PETS.slots = e.target.checked; redo(); } }),
      model === 'umino' ? ' Replace the chest game with SLOTS + 21' : model === 'mothra' ? ' Replace the guessing game with SLOTS + 21' : ' Replace ' + (model === 'angel' ? 'Clouds' : 'the guessing game') + ' with SLOTS'),
    conflict ? h('p', { class: 'note warn' }, 'Return the edited game rules below to their original values to enable game replacement.') : null,
    typeof PETS.slots === 'string' ? null : ['mothra','umino'].includes(model) ? h('div', {},
      model === 'umino' ? h('p', {class:'note warn'}, 'Each stop or draw has a 3 in 256 chance of a squid. It empties happiness and dirties the tank.') : null,
      h('p', {}, 'A switches between 777 and 21. B starts. C cancels.'),
      h('p', {}, h('b', {}, 'SLOTS · '), 'Press B to stop each reel. A pair earns one heart, a triple earns two and 777 fills happiness.'),
      h('p', {}, h('b', {}, '21 · '), (model === 'umino' ? 'A draws 1–8. B banks the top number. Your last draw appears below. ' : 'A draws 1–8. B banks the total above the heart. The last digit shows your draw. ') + 'Bank 17–19 for one heart or 20 for two. Exactly 21 fills happiness. Going over wins nothing.')) :
    h('div', {}, h('p', {}, 'Press B to stop each reel. C cancels. Match two for one happy heart or three for two. 777 fills happiness.'),
    h('p', { class: 'muted' }, (model === 'angel' ? 'Two skulls cost one heart. Three empty happiness. A reel can coast one extra step.' :
      'Two hollow diamonds cost one heart. Three empty happiness. A finished game still adds two evolution points.')))) : null;
  const paired = PETS.slots?.format==='tamakit-duo/1';
  const drift=paired && PETS.slots.title===FORM_TRIO.title;
  const pairPanel=model && h('div',{class:'secpanel'},
    h('h3',{},paired?PETS.slots.title:FORM_DUO.title),
    h('p',{},digital?'Highlight Training and press C. B still trains.':
      model==='mothra'?'Highlight Game and press C. B still starts Guess.':
      model==='umino'?'Choose 2 at the chest menu. Choose 1 for the original game.':
      model==='tamaotch'?'Press A past the third lesson.':'Hold B on Game through the intro. Tap B for the original.'),
    h('p',{},(drift?'A cycles through 1 BEAM, 2 BOLT and 3 DRIFT.':'A selects 1 for BEAM or 2 for BOLT.')+' B starts. Move with A and hit B when your symbol lines up with the digit. C leaves.'),
    drift?h('p',{},'DRIFT advances the ship automatically. Tap A to catch the next lane sooner. Each hit moves the target.'):
      (digital||model==='tamaotch')?h('small',{},'To add DRIFT, install BEAM + BOLT and enable bank linking in Characters.'):null,
    h('p',{class:'hint'},'BEAM changes direction. BOLT alternates between pairs of lanes. Reach 9 without missing. This selection replaces any other added arcade.'),
    h('button',{id:'add-duo',class:'primary',onclick:()=>{
      PETS.slots=paired?false:{format:'tamakit-duo/1',title:'BEAM + BOLT'};redo();
    }},paired?'Remove '+PETS.slots.title:'Install BEAM + BOLT'));
  return [model ? vintageCatalogue(model,redo) : null,
    model?studioSection('pack','BEAM, BOLT and arcade controls',pairPanel):null,
    model?studioSection('custom','Custom games and scene rules',graphicEditor(model,redo,true),graphicEditor(model,redo),digitEditor(model,redo)):null,
    PETS.slots?.format||!picker ? null : studioSection('power','Extra arcade options and startup modes',picker),
    h('h3',{},'Care rules'),  h('p', { class: 'hint' }, 'How the pet is cared for and how its game is won, changed in place in the game\'s own code. Every build plays each change in the emulator: one step below the number, where nothing may happen, and at it.'),
    C.rules.length ? h('table', { class: 'grid', id: 'pet-care-rules' }, h('tr', {}, h('th', {}, 'Rule'), h('th', {}, 'Value')), C.rules.filter(r => digital || PETS.slots !== true || !gameRule(r.key)).map(r => {
      const v = r.key in E.rules ? E.rules[r.key] : r.value;
      return h('tr', { 'data-rule': r.key }, h('td', {}, r.label, r.about ? h('div', { class: 'muted small rule-about' }, r.about[0].toUpperCase() + r.about.slice(1) + (r.about.endsWith('.') ? '' : '.')) : null), h('td', { class: r.key in E.rules ? 'changed' : '' },
        h('input', { type: 'number', min: r.min, max: r.max, value: v, style: 'width:5em', 'aria-label': r.label, onchange: e => { const n = clamp(e.target.value, r.min, r.max); if (n === r.value) delete E.rules[r.key]; else E.rules[r.key] = n; redo(); } }),
        ' ' + r.unit, r.key in E.rules ? h('span', { class: 'muted' }, ` (was ${r.value})`) : null)); })) : null,
    h('h4', {}, 'By character'),
    h('table', { class: 'grid', id: 'pet-care-chars' }, h('tr', {}, h('th', {}, 'Character'), C.fields.map(f => h('th', {}, f.label))), C.rows.map(r => h('tr', { 'data-char': r.key }, h('td', {}, r.label), C.fields.map(f => {
      if (!(f.key in r.values)) return h('td', { class: 'muted' }, '—');
      const v = cur(r, f.key), sh = (r.shared || {})[f.key] || [];
      return h('td', { class: v !== r.values[f.key] ? 'changed' : '' }, h('input', { type: 'number', min: f.min, max: f.max, value: v, style: 'width:5em', 'data-field': f.key, 'aria-label': `${r.label}: ${f.label}`,
        title: sh.length ? 'Shared with ' + sh.map(nameOf).join(', ') + ': they change together' : '', onchange: e => put(r, f.key, clamp(e.target.value, f.min, f.max)) }), sh.length ? h('span', { class: 'muted', title: 'Shared with ' + sh.map(nameOf).join(', ') }, ' =') : null); })))),
    C.rows.some(r => Object.keys(r.shared || {}).length) ? h('p', { class: 'muted small' }, '= marks a value several characters share in the ROM: changing it changes all of them.') : null,
    careCount() ? h('button', { id: 'care-reset', onclick: () => { PETS.care = { rules: {}, chars: {} }; redo(); } }, 'Back to the original care') : null];
}
const mname = (M, n) => M.names && M.names[n] ? `${M.names[n]} (${n})` : `Character ${n}`;
function mappedView(M) {
  if (PETS.tab === 'evo') return mappedEvo(M);
  const X = M.extras || {}, redo = () => { PETS.build = null; S.keepScroll = true; render(); };
  if (PETS.tab === 'sound' && X.sound) return petSound(X.sound, PETS.med.sound, redo);
  if (PETS.tab === 'set' && X.settings) return mappedSettings(X.settings, redo);
  if (PETS.tab === 'text' && X.text) {
    const apply = async texts => {
      if (!texts) { PETS.med.text = {}; PETS.ptexterr = PETS.ptextnote = ''; redo(); return; }
      try { const r = await api('pets/text', { file: PETS.file, texts }); if (r.error) throw new Error(r.error);
        PETS.med.text = Object.fromEntries(Object.entries(texts).filter(([k, v]) => v)); PETS.ptexterr = ''; PETS.ptextnote = 'The kit lays each word out at build time; the build checks each one on screen.'; }
      catch (e) { PETS.ptexterr = e.message; }
      redo(); };
    if (!Object.keys(PETS.ptexts).length) PETS.ptexts = { ...PETS.med.text };
    return [h('p', { class: 'muted' }, `The ${M.title}'s words, found by touring its menus in the emulator and matching each screen to the ROM. ` +
        'A word is drawn in the kit\'s own small font where the original sits, in the same room.'),
      X.text.note ? h('p', { class: 'hint', id: 'mapped-words-note' }, X.text.note) : null,
      petWords('mapped-words', X.text.words, X.text.english, n => X.text.sizes[n], apply)];
  }
  const ev = PETS.med.evolution || M.evolution;
  const reached = {}; ev.forEach(b => b.rules.forEach((r, k) => { if (r.becomes != null) (reached[r.becomes] = reached[r.becomes] || []).push(`${mname(M, b.character)} rule ${k + 1}`); }));
  return [h('h3',{},'Original roster'),h('p',{class:'muted'},'These previews come from the emulator. Edit the artwork in Pictures or change growth paths in Evolution. Names are matched from fan care sheets where available.'),
    h('div', { class: 'cards', id: 'mapped-chars' }, M.characters.map(c => h('div', { class: 'card', 'data-slot': c.slot },
      h('b', {}, c.name || `Character ${c.slot}`), h('div', { class: 'muted small' }, `${c.slot}${c.stage ? ': ' + c.stage : ''}`),
      h('div', { class: 'tools' }, (c.screens || []).map(sc => lcdCanvas(sc, 3, 32, 16))),
      h('div', { class: 'muted small' }, reached[c.slot] ? 'from ' + reached[c.slot].join(', ') : 'no rule leads here'))))];
}
function mappedEvo(M) {
  const ev = PETS.med.evolution || JSON.parse(JSON.stringify(M.evolution));
  const set = () => { PETS.med.evolution = ev; PETS.build = null; S.keepScroll = true; render(); };
  const words = { '==': 'is', '>=': 'is at least', '<': 'is below', '!=': 'is not' };
  const all = cb => ev.forEach(b => b.rules.forEach(r => cb(r)));
  const num = c => c.at == null ? h('b', { title: 'fixed in the code' }, c.value ? 'yes' : 'no') : h('input', { type: 'number', min: 0, max: 99, value: c.value, style: 'width:56px', 'data-at': c.at,
    onchange: e => { const v = Math.max(0, +e.target.value || 0); all(r => r.conditions.forEach(x => { if (x.at === c.at) x.value = v; })); set(); } });   // shared constants change everywhere
  const becomes = r => r.then == null ? h('span', { class: 'muted' }, 'stays') :
    h('select', { class: 'mapped-becomes', onchange: e => { const v = +e.target.value; all(x => { if (x.then === r.then) x.becomes = v; }); set(); } },   // shared outcomes too
      M.outcomes.map(o => h('option', { value: o, selected: r.becomes === o }, mname(M, o))));
  return [h('p', { class: 'muted' }, (M.about ? M.about + ' ' : '') + 'The game tests a character\'s rules from the top and takes the first that matches. ' +
      'You can change the numbers and what the pet becomes. A number or outcome that several rules share in the code changes in all of them. Every build plays each rule out in the emulator.'),
    ...ev.map(b => h('div', { class: 'secpanel', 'data-character': b.character }, h('h3', {}, `${mname(M, b.character)}${b.stage ? ': ' + b.stage : ''}`),
      h('table', { class: 'grid' }, h('tr', {}, ['Rule', 'If', 'Becomes'].map(t => h('th', {}, t))),
        b.rules.map((r, k) => h('tr', { 'data-rule': k }, h('td', {}, k + 1),
          h('td', {}, r.conditions.length ? r.conditions.flatMap((c, ci) => [ci ? ' and ' : '', (M.inputs[c.input] || c.input) + (c.at == null ? ': ' : ' ' + words[c.test] + ' '), num(c)]) : 'otherwise'),
          h('td', {}, becomes(r))))))),
    PETS.med.evolution ? h('button', { onclick: () => { PETS.med.evolution = null; render(); } }, 'Back to the original rules') : null,
    mappedSecret(M)];
}
// one clock secret where it fits (tamakit/mdsecret.py, tamakit/tamaotch.py write_clock_secret)
function mappedSecret(M) {
  const X = M.extras || {}, SV = X.secret;
  if (!SV) return h('p', { class: 'muted', id: 'mapped-no-secret' }, 'Clock secret: no spare run on this dump is large enough for one.');
  const have = SV.current, S2 = PETS.med.secret, cur = S2 || have, HS = SV.hours || Array.from({ length: 24 }, (_, k) => k);
  const pick = (v, f) => h('select', { class: 'mapped-secret-char', onchange: e => f(+e.target.value) }, SV.chars.map(n => h('option', { value: n, selected: n === v }, mname(M, n))));
  const upd = (k, v) => { PETS.med.secret = Object.assign({}, cur, { [k]: v }); PETS.build = null; S.keepScroll = true; render(); };
  return h('div', { id: 'mapped-secret', style: 'margin-top:18px' }, h('h3', {}, 'Clock secret'),
    h('p', { class: 'muted' }, 'One secret fits in the spare room: if the pet would become a character at a chosen hour, it becomes another instead. Every build runs the new code on the kit CPU, at the hour and an hour later.'),
    !cur ? h('button', { id: 'mapped-secret-add', onclick: () => { PETS.med.secret = { becomes: SV.chars[1], hour: SV.hours ? SV.hours[0] : 4, instead: SV.chars[SV.chars.length - 1] }; PETS.build = null; S.keepScroll = true; render(); } }, 'Add a clock secret') :
      h('div', { style: 'line-height:2.2' }, 'If it would become ', pick(cur.becomes, v => upd('becomes', v)), ' at ',
        h('select', { id: 'mapped-secret-hour', onchange: e => upd('hour', +e.target.value) }, HS.map(k => h('option', { value: k, selected: k === cur.hour }, `${k}:00`))),
        ', it becomes ', pick(cur.instead, v => upd('instead', v)), ' instead.', SV.hours ? h('span', { class: 'muted' }, ` This pet only evolves while awake, so the hour is ${HS[0]}:00-${HS[HS.length - 1]}:00.`) : null,
        cur.becomes === cur.instead ? h('span', { style: 'color:var(--bad)' }, ' Pick a different character.') : null),
    S2 ? h('button', { onclick: () => { PETS.med.secret = null; render(); } }, have ? 'Back to the dump\'s secret' : 'Remove the secret') : null);
}

// ---- Tamagotchi Umino (tamakit/umino.py, docs/UMINO_MAP.md): characters as the game draws them, the evolution rules
const uname = (U, n) => U.names && U.names[n] ? `${U.names[n]} (${n})` : `Character ${n}`;
function uminoView(U) {
  if (PETS.tab === 'evo') return uminoEvo(U);
  if (PETS.tab === 'set') return uminoSettings(U);
  if (PETS.tab === 'text') return uminoText(U);
  if (PETS.tab === 'sound') { PETS.ued.sound = PETS.ued.sound || {}; return petSound(U.sound || [], PETS.ued.sound, () => { PETS.build = null; S.keepScroll = true; render(); }); }
  const ev = PETS.ued.evolution || U.evolution;
  const reached = {}; ev.forEach(b => b.rules.forEach((r, k) => { if (r.becomes != null) (reached[r.becomes] = reached[r.becomes] || []).push(`${uname(U, b.character)} rule ${k + 1}`); }));
  return [h('h3',{},'Original roster'),h('p',{class:'muted'},'The baby always grows into character 1. Edit later paths in Evolution. Slots 10–14 are available for custom forms. Names follow the Gotchi Garden care sheet.'),
    h('div', { class: 'cards', id: 'umino-chars' }, U.characters.map(c => h('div', { class: 'card', 'data-slot': c.slot },
      h('b', {}, c.name || `Character ${c.slot}`), h('div', { class: 'muted small' }, `${c.slot}: ${c.stage}`),
      h('div', { class: 'tools' }, (c.screens || []).map(sc => lcdCanvas(sc, 3, 32, 16))),
      h('div', { class: 'muted small' }, c.slot === 0 ? 'from the egg' : c.slot === 1 ? 'from the baby (fixed)' : reached[c.slot] ? 'from ' + reached[c.slot].join(', ') : 'no rule leads here'))))];
}
function petWords(id, names, english, cellsOf, apply) {
  // typed words for a pet's labels: the kit lays each out in its own font (tamakit/pettext.py)
  PETS.ptexts = PETS.ptexts || {};
  return h('div', { class: 'secpanel', id }, h('h3', {}, 'Type the words'),
    h('p', { class: 'muted' }, 'Type a word for each label and the kit draws it in its own small font, sharing glyphs where it safely can. Every build tours the menus in the emulator and checks each word on screen.'),
    h('div', { class: 'tools' }, h('button', { id: id + '-english', onclick: () => { PETS.ptexts = Object.assign({}, english); apply(PETS.ptexts); } }, 'Use the English set'),
      h('button', { onclick: () => { PETS.ptexts = {}; apply(null); } }, 'Back to the original')),
    names.map(n => h('div', { class: 'tools' }, h('label', { style: 'min-width:150px' }, n),
      h('input', { type: 'text', 'data-word-label': n, value: PETS.ptexts[n] || '', placeholder: (english[n] || '') + ' (' + (typeof cellsOf(n) === 'number' ? cellsOf(n) + ' cells' : cellsOf(n)) + ')',
        onchange: e => { PETS.ptexts[n] = e.target.value.toUpperCase(); apply(PETS.ptexts); } }))),
    PETS.ptexterr ? h('p', { class: 'bad', id: id + '-error' }, PETS.ptexterr) : null,
    PETS.ptextnote ? h('p', { class: 'muted' }, PETS.ptextnote) : null);
}
function uminoText(U) {
  const T = U.text, ed = PETS.ued.text;
  const apply = async texts => {
    if (!texts) { PETS.ued.text = null; PETS.ptexterr = PETS.ptextnote = ''; PETS.build = null; render(); return; }
    try { const r = await api('pets/text', { file: PETS.file, texts }); if (r.error) throw new Error(r.error);
      PETS.ued.text = { cells: r.cells, lengths: r.lengths, glyphs: r.glyphs, units: r.units || {} }; PETS.ptextnote = r.notes.join(' '); PETS.ptexterr = ''; }
    catch (e) { PETS.ptexterr = e.message; }
    PETS.build = null; S.keepScroll = true; render(); };
  const cols = g => (ed && ed.glyphs[g]) || T.glyphs[g].cols;
  const preview = L => {
    const n = ed && ed.lengths[L.name] != null ? ed.lengths[L.name] : L.length;
    const gs = U.cellsOf[L.name].slice(0, n).map(([c, g]) => ed && ed.cells[c] != null ? ed.cells[c] : g);
    const cs = gs.flatMap(cols), w = Math.max(cs.length, 1);
    return lcdCanvas(Array.from({ length: 8 }, (_, y) => cs.map(v => v >> y & 1 ? '#' : '.').join('') || '.'), 4, w, 8);
  };
  return [h('p', { class: 'muted' }, 'The Umino\'s labels, found by touring the menus in the emulator. Its text has 14 glyphs of 8 columns between all the labels (a glyph number is one nibble), so English words are short and packed two letters to a glyph; the same letter pair is drawn once. A shorter word draws fewer glyphs. The age unit is a picture of its own (8 columns), drawn twice in the ROM.'),
    petWords('umino-words', T.labels.map(l => l.name).concat((T.units || []).map(u => u.name)), U.english, n => U.cellsOf[n] ? U.cellsOf[n].length : '8 columns', apply),
    h('div', { id: 'umino-labels' }, T.labels.map(L => h('div', { class: 'tools', 'data-label': L.name }, h('b', { style: 'min-width:150px' }, L.name), preview(L))),
      (T.units || []).map(u => { const cs = (ed && ed.units && ed.units[u.name]) || u.cols;
        return h('div', { class: 'tools', 'data-label': u.name }, h('b', { style: 'min-width:150px' }, u.name),
          lcdCanvas(Array.from({ length: 8 }, (_, y) => cs.map(v => v >> y & 1 ? '#' : '.').join('')), 4, cs.length, 8)); }))];
}
function uminoEvo(U) {
  const ev = PETS.ued.evolution || JSON.parse(JSON.stringify(U.evolution));
  const set = () => { PETS.ued.evolution = ev; PETS.build = null; S.keepScroll = true; render(); };
  const words = { '==': 'is', '>=': 'is at least', '<': 'is below' };
  const name = k => (U.inputs[k] || k).split(' (')[0];
  const num = (b, c) => h('input', { type: 'number', min: 0, max: c.input === 'weight' ? 99 : 15, value: c.value, style: 'width:56px', 'data-at': c.at,
    onchange: e => { const v = Math.max(0, Math.min(c.input === 'weight' ? 99 : 15, +e.target.value || 0));
      b.rules.forEach(r => r.conditions.forEach(x => { if (x.at === c.at) x.value = v; })); set(); } });   // a shared constant changes everywhere it is used
  return [h('p', { class: 'muted' }, 'When the evolution timer runs out, the game tests the character\'s rules from the top and takes the first that matches. ' +
      'Care mistakes are ignored hunger or happiness calls; discipline mistakes are ignored discipline calls; the weight is the status page\'s. ' +
      'You can change the numbers and what the pet becomes (characters 1–9, or stays). Every build checks each rule in the emulator. ' +
      'An adult\'s rules (character 5) are tested after its first period as an adult, which starts with no care mistakes.'),
    ...ev.map((b, bi) => h('div', { class: 'secpanel', 'data-character': b.character }, h('h3', {}, `${uname(U, b.character)}: ${b.stage}`),
      h('table', { class: 'grid' }, h('tr', {}, ['Rule', 'If', 'Becomes'].map(t => h('th', {}, t))),
        b.rules.map((r, k) => h('tr', { 'data-rule': k }, h('td', {}, k + 1),
          h('td', {}, r.conditions.length ? r.conditions.flatMap((c, ci) => [ci ? ' and ' : '', name(c.input) + ' ' + words[c.test] + ' ', num(b, c)]) : 'otherwise'),
          h('td', {}, h('select', { class: 'umino-becomes', onchange: e => { r.becomes = e.target.value === '' ? null : +e.target.value; set(); } },
            [h('option', { value: '', selected: r.becomes == null }, 'stays'), ...Array.from({ length: 9 }, (_, i) => h('option', { value: i + 1, selected: r.becomes === i + 1 }, uname(U, i + 1)))]))))))),
    PETS.ued.evolution ? h('button', { onclick: () => { PETS.ued.evolution = null; render(); } }, 'Back to the original rules') : null,
    uminoSecret(U)];
}
function uminoSecret(U) {
  const have = U.secret, S2 = PETS.ued.secret, cur = S2 || have;
  const pick = (v, lo, f) => h('select', { class: 'umino-char', onchange: e => f(+e.target.value) }, Array.from({ length: 10 - lo }, (_, k) => h('option', { value: k + lo, selected: k + lo === v }, uname(U, k + lo))));
  const upd = (k, v) => { PETS.ued.secret = Object.assign({}, cur, { [k]: v }); PETS.build = null; S.keepScroll = true; render(); };
  return h('div', { id: 'umino-secret', style: 'margin-top:18px' }, h('h3', {}, 'Clock secret'),
    h('p', { class: 'muted' }, 'One secret fits in the spare room: if the pet would become a character when an evolution happens during a chosen hour (evolutions happen as an hour starts), it becomes another instead. ' +
      'It works on the rule evolutions (not the baby\'s first step); the secret character is 1–9. Every build checks it in the emulator, at the hour and an hour later.'),
    !cur ? h('button', { id: 'umino-secret-add', onclick: () => { PETS.ued.secret = { becomes: 2, hour: 10, instead: 9 }; PETS.build = null; S.keepScroll = true; render(); } }, 'Add a clock secret') :
      h('div', { style: 'line-height:2.2' }, 'If it would become ', pick(cur.becomes, 2, v => upd('becomes', v)), ' at ',
        h('select', { id: 'umino-secret-hour', onchange: e => upd('hour', +e.target.value) }, Array.from({ length: 24 }, (_, k) => h('option', { value: k, selected: k === cur.hour }, `${k}:00`))),
        ', it becomes ', pick(cur.instead, 1, v => upd('instead', v)), ' instead.',
        cur.becomes === cur.instead ? h('span', { style: 'color:var(--bad)' }, ' Pick a different character.') : null),
    S2 ? h('button', { onclick: () => { PETS.ued.secret = null; render(); } }, have ? 'Back to the dump\'s secret' : 'Remove the secret') : null);
}
function uminoSettings(U) {
  const ed = PETS.ued.settings;
  return [h('p', { class: 'muted' }, 'Each character\'s record, which the game loads when it evolves. Hours are 24-hour. "Awake hours to the next evolution" counts down on each hour while the pet is awake; ' +
      'adults use it too (their next check). Kuragetchi\'s record is also the baby\'s table entry. The record\'s other values are not identified yet and are left alone.'),
    h('table', { class: 'grid', id: 'umino-settings' }, h('tr', {}, [h('th', {}, 'Character'), ...U.fields.map(f => h('th', {}, f.label))]),
      Object.keys(U.settings).map(sl => h('tr', { 'data-slot': sl }, h('td', {}, uname(U, +sl)), ...U.fields.map(f => {
        const v = ed[sl] && ed[sl][f.field] != null ? ed[sl][f.field] : U.settings[sl][f.field];
        return h('td', {}, h('input', { type: 'number', min: f.field === 'evolve_hours' ? 1 : f.lo, max: f.hi, value: v, style: 'width:64px', 'data-field': f.field,
          class: ed[sl] && ed[sl][f.field] != null ? 'changed' : '',
          onchange: e => { const n = Math.max(f.field === 'evolve_hours' ? 1 : f.lo, Math.min(f.hi, +e.target.value || 0));
            if (n === U.settings[sl][f.field]) { if (ed[sl]) { delete ed[sl][f.field]; if (!Object.keys(ed[sl]).length) delete ed[sl]; } }
            else (ed[sl] = ed[sl] || {})[f.field] = n;
            PETS.build = null; S.keepScroll = true; render(); } }));
      })))),
    Object.keys(ed).length ? h('button', { onclick: () => { PETS.ued.settings = {}; render(); } }, 'Back to the original settings') : null];
}

// ---- Angel Tamagotchi (tamakit/angel.py, docs/ANGEL_MAP.md): every pose as the game draws it, evolution, settings
function angelView(A) {
  if (PETS.tab === 'evo') return angelEvo(A);
  if (PETS.tab === 'settings') return angelSettings(A);
  if (PETS.tab === 'text') return angelText(A);
  if (PETS.tab === 'sound') return petSound(A.sound || [], PETS.aed.sound, () => { PETS.build = null; S.keepScroll = true; render(); });
  const out = [h('p', { class: 'muted' }, 'Each pose is drawn by running the Angel\'s own code, so this is what the game shows. A pose is 16 × 16 dots. Poses are grouped by the character seen drawing them, labelled with the state (idle, eating, asleep, game …); a pose can belong to more than one character. ' +
    'Bandai filled this ROM to the last word, so a redrawn pose has to pack into its picture\'s own space: a drawing no busier than the original usually fits, and the build says exactly how far over one is.')];
  for (const c of A.characters) {
    const key = c.slot == null ? 'unseen' : String(c.slot);
    out.push(h('h3', {}, c.slot == null ? c.name : `${c.name} (slot ${c.slot})`), h('div', { class: 'tools angel-poses', 'data-slot': key }, c.poses.map(pn => {
      const P = A.poses[pn], rows = PETS.aed.poses[pn] || P.rows, cv = lcdCanvas(rows, 4, 16, 16), lab = (c.labels || {})[pn] || '';
      cv.title = `pose ${hex2(pn)}` + (lab ? ` (${lab})` : '') + (P.drawable ? '' : ' (no picture of its own)');
      return h('div', { class: 'petpic' + (PETS.asel === pn && PETS.agrp === key ? ' on' : '') + (PETS.aed.poses[pn] ? ' edited' : ''), 'data-pose': pn,
        onclick: () => { PETS.asel = pn; PETS.agrp = key; S.keepScroll = true; render(); } }, cv, h('div', { class: 'muted small' }, hex2(pn) + (lab ? ' ' + lab : '')));
    })));
    if (PETS.asel != null && PETS.agrp === key) out.push(angelPoseEditor(A.poses[PETS.asel]));
  }
  return out;
}
function angelPoseEditor(P) {
  const rows = (PETS.aed.poses[P.pose] || P.rows).map(r => r.split('')), sc = 16;
  const c = h('canvas', { id: 'angel-edit', width: 16 * sc, height: 16 * sc, class: 'lcd', style: 'cursor:crosshair' });
  const paint = () => { const g = c.getContext('2d'); g.fillStyle = '#c8d0b8'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#1d2418';
    rows.forEach((r, y) => r.forEach((v, x) => { if (v === '#') g.fillRect(x * sc + 1, y * sc + 1, sc - 2, sc - 2); })); };
  const save = () => { const now = rows.map(r => r.join('')); if (now.join() === P.rows.join()) delete PETS.aed.poses[P.pose]; else PETS.aed.poses[P.pose] = now; PETS.build = null; };
  c.onclick = e => { const r = c.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / sc), y = Math.floor((e.clientY - r.top) / sc);
    if (rows[y] && rows[y][x]) { rows[y][x] = rows[y][x] === '#' ? '.' : '#'; paint(); save(); S.keepScroll = true; render(); } };
  setTimeout(paint);
  const op = f => () => { const n = f(rows.map(r => r.join(''))); n.forEach((r, y) => { rows[y] = r.split(''); }); save(); S.keepScroll = true; render(); };
  return h('div', { class: 'secpanel', id: 'angel-editor' }, h('h3', {}, `Pose ${hex2(P.pose)}`),
    P.drawable ? h('p', { class: 'muted' }, `Its picture has ${P.room} words of its own.` + (P.shared_with.length ? ` Poses ${P.shared_with.map(hex2).join(', ')} use the same picture and change with it.` : '')) :
      h('p', { class: 'bad' }, 'This pose has no picture of its own (it draws nothing or a shared second layer), so it cannot be redrawn.'),
    c, h('div', { class: 'tools' }, h('button', { onclick: op(r => r.map(x => x.split('').reverse().join(''))) }, 'Mirror'),
      h('button', { onclick: op(() => P.rows) }, 'Back to the original')));
}
function angelEvo(A) {
  const br = PETS.aed.evolution || JSON.parse(JSON.stringify(A.evolution));
  const names = Object.fromEntries(A.characters.map(c => [c.slot, c.name]));
  const set = () => { PETS.aed.evolution = br; PETS.build = null; S.keepScroll = true; render(); };
  const num = (v, max, f) => h('input', { type: 'number', min: 0, max, value: v, style: 'width:56px', onchange: e => f(Math.max(0, Math.min(max, +e.target.value || 0))) });
  return [h('p', { class: 'muted' }, 'When the evolution timer runs out, the game reads the rules of the pet\'s branch from the top and takes the first that matches: ' +
    'at least this many care mistakes (RAM 0x042) and at least this many tens of heart points (RAM 0x047; the number beside the heart on the age page). Confirmed in the emulator by patch tests.'),
    h('table', { class: 'grid', id: 'angel-evo' }, h('tr', {}, ['Branch', 'Care mistakes ≥', 'Heart points, tens ≥', 'Next branch', 'Becomes'].map(t => h('th', {}, t))),
      br.flatMap(b => b.same_as != null ? [h('tr', {}, h('td', {}, b.branch), h('td', { colspan: 4, class: 'muted' }, `same rules as branch ${b.same_as}`))] :
        b.rules.map((r, k) => h('tr', { 'data-branch': b.branch, 'data-rule': k }, h('td', {}, k ? '' : b.branch),
          h('td', {}, num(r.min_care_mistakes, 15, v => { r.min_care_mistakes = v; set(); })), h('td', {}, num(r.min_0x047, 15, v => { r.min_0x047 = v; set(); })),
          h('td', {}, h('select', { onchange: e => { r.next_branch = +e.target.value; set(); } }, [...br.map(x => x.branch), 15].map(v => h('option', { value: v, selected: v === r.next_branch }, v === 15 ? 'final' : v)))),
          h('td', {}, h('select', { class: 'angel-char', onchange: e => { r.character = +e.target.value; set(); } }, Array.from({ length: 15 }, (_, v) => h('option', { value: v, selected: v === r.character }, names[v] || `Character ${v}`)))))))),
    PETS.aed.evolution ? h('button', { onclick: () => { PETS.aed.evolution = null; render(); } }, 'Back to the original rules') : null,
    angelSecret(A, names)];
}
// one clock-time secret fits the Angel's spare words (tamakit/angel.py write_clock_secret, docs/ANGEL_MAP.md "Clock secret")
function angelSecret(A, names) {
  const [h0, h1] = A.secret_hours || [8, 15], have = A.secret;
  const S2 = PETS.aed.secret, cur = S2 || have;
  const pick = (v, f) => h('select', { class: 'angel-char', onchange: e => f(+e.target.value) }, Array.from({ length: 15 }, (_, k) => h('option', { value: k, selected: k === v }, names[k] || `Character ${k}`)));
  const upd = (k, v) => { PETS.aed.secret = Object.assign({}, cur, { [k]: v }); PETS.build = null; S.keepScroll = true; render(); };
  return h('div', { id: 'angel-secret', style: 'margin-top:18px' }, h('h3', {}, 'Clock secret'),
    h('p', { class: 'muted' }, `One secret fits in the ROM's spare room: if the pet would evolve into a character during a chosen hour (${h0}:00 to ${h1}:59), it becomes another character instead. ` +
      'Character 14 has no rule leading to it in the original, so it makes a good secret. Tested in the emulator: at the secret hour the pet becomes the secret character and lives on as it; at other hours it evolves as normal.'),
    !cur ? h('button', { id: 'angel-secret-add', onclick: () => { PETS.aed.secret = { becomes: 3, hour: 13, instead: 14 }; PETS.build = null; S.keepScroll = true; render(); } }, 'Add a clock secret') :
      h('div', { style: 'line-height:2.2' }, 'If it would become ', pick(cur.becomes, v => upd('becomes', v)), ' between ',
        h('select', { id: 'angel-secret-hour', onchange: e => upd('hour', +e.target.value) }, Array.from({ length: h1 - h0 + 1 }, (_, k) => h('option', { value: h0 + k, selected: h0 + k === cur.hour }, `${h0 + k}:00 and ${h0 + k}:59`))),
        ', it becomes ', pick(cur.instead, v => upd('instead', v)), ' instead.',
        cur.becomes === cur.instead ? h('span', { style: 'color:var(--bad)' }, ' Pick a different character.') : null),
    have && !S2 ? h('p', { class: 'muted' }, 'This dump already has this secret; change it above.') : null,
    S2 ? h('button', { onclick: () => { PETS.aed.secret = null; render(); } }, have ? 'Back to the dump\'s secret' : 'Remove the secret') : null);
}
function angelSettings(A) {
  const F = [['wake_hour', 'Wakes at', 23], ['bed_hour', 'Sleeps at', 23], ['hunger_interval_min', 'Hunger drops every (min)', 255], ['happy_interval_min', 'Happiness drops every (min)', 255], ['evolution_or_lifespan_min', 'Evolves after (min)', 4095]];
  const names = Object.fromEntries(A.characters.map(c => [c.slot, c.name]));
  return [h('p', { class: 'muted' }, 'Each character\'s record, copied to RAM 0x230 when it appears. Only the fields checked against play are editable; characters sharing a record change together.'),
    h('table', { class: 'grid', id: 'angel-settings' }, h('tr', {}, [h('th', {}, 'Character'), ...F.map(f => h('th', {}, f[1]))]),
      A.settings.filter(x => !x.shared_with.some(o => o < x.slot)).map(x => h('tr', { 'data-slot': x.slot },
        h('td', {}, (names[x.slot] || `Character ${x.slot}`) + (x.shared_with.length ? ` (with ${x.shared_with.map(o => names[o] || o).join(', ')})` : '')),
        ...F.map(([k, , max]) => h('td', {}, x[k] === 255 && max === 23 ? h('span', { class: 'muted' }, 'none') : h('input', { type: 'number', min: 0, max, style: 'width:64px', 'data-field': k,
          value: (PETS.aed.settings[x.slot] || {})[k] ?? x[k], onchange: e => { (PETS.aed.settings[x.slot] = PETS.aed.settings[x.slot] || {})[k] = Math.max(0, Math.min(max, +e.target.value || 0)); PETS.build = null; S.keepScroll = true; render(); } }))))))];
}

function petSound(list, ed, set) {
  // a pet's jingles, edited in place (tamakit/petsound.py): the same number of notes, each with a new pitch and length
  const NOTES = ['C8', 'G#7', 'F7', 'D7', 'C7', 'G#6', 'F6', 'D6'];
  return [h('p', { class: 'muted' }, 'Each jingle as the ROM holds it, edited where it sits: it keeps its number of notes, and each note gets a pitch (' +
      NOTES.join(' ') + ', or - for a rest) and a length in ticks (27 ms each), like C7:4. Every build plays each changed jingle in the emulator and checks it note by note.'),
    h('table', { class: 'grid', id: 'pet-sound' }, h('tr', {}, ['Jingle', 'Where', 'Notes'].map(t => h('th', {}, t))),
      list.map(j => { const key = j.at.toString(16).toUpperCase().padStart(2, '0'), cur = ed[key] != null ? ed[key] : j.notes;
        return h('tr', { 'data-jingle': key }, h('td', {}, h('b', {}, j.name)), h('td', { class: 'muted small' }, j.heard),
          h('td', {}, h('input', { type: 'text', value: cur, style: 'width:420px', class: ed[key] != null && ed[key] !== j.notes ? 'changed' : '',
            onchange: e => { const v = e.target.value.trim(); if (!v || v === j.notes) delete ed[key]; else ed[key] = v; set(); } }),
            h('div', { class: 'muted small' }, `${j.count} note${j.count === 1 ? '' : 's'}`))); })),
    Object.keys(ed).length ? h('button', { onclick: () => { for (const k of Object.keys(ed)) delete ed[k]; set(); } }, 'Back to the original sound') : null];
}
function angelText(A) {
  const T = A.text, G = Object.fromEntries(T.glyphs.map(g => [g.glyph, g]));
  const cols = g => PETS.aed.glyphs[g] || (G[g] ? G[g].cols : []);
  const glyphCanvas = (g, sc) => { const c = cols(g), w = Math.max(c.length, 1); return lcdCanvas(Array.from({ length: 8 }, (_, y) => c.map(v => v >> y & 1 ? '#' : '.').join('') || '.'), sc, w, 8); };
  const cellGlyph = c => PETS.aed.cells[c.word] ?? c.glyph;
  const out = [];
  if (A.words) {
    PETS.atexts = PETS.atexts || {};
    const apply = async texts => {
      try { const r = await api('pets/text', { file: PETS.file, texts });
        if (r.error) throw new Error(r.error);
        PETS.aed.cells = Object.fromEntries(Object.entries(r.cells).map(([k, v]) => [+k, v])); PETS.aed.glyphs = Object.fromEntries(Object.entries(r.glyphs).map(([k, v]) => [+k, v]));
        PETS.atextnote = r.notes.join(' '); PETS.atexterr = ''; }
      catch (e) { PETS.atexterr = e.message; }
      PETS.build = null; S.keepScroll = true; render(); };
    out.push(h('div', { class: 'secpanel', id: 'angel-words' }, h('h3', {}, 'Type the words'),
      h('p', { class: 'muted' }, 'Type a word for each label and the kit draws it in its own small font across the label\'s cells, sharing glyphs where it safely can. Typing replaces the cell and glyph changes below. Every build shows the screens in the emulator.'),
      h('div', { class: 'tools' }, h('button', { id: 'angel-english', onclick: () => { PETS.atexts = Object.assign({}, A.english); apply(PETS.atexts); } }, 'Use the English set'),
        h('button', { onclick: () => { PETS.atexts = {}; PETS.aed.cells = {}; PETS.aed.glyphs = {}; PETS.atextnote = PETS.atexterr = ''; PETS.build = null; render(); } }, 'Back to the original')),
      A.words.map(w => h('div', { class: 'tools' }, h('label', { style: 'min-width:150px' }, w.name),
        h('input', { type: 'text', 'data-word-label': w.name, value: PETS.atexts[w.name] || '', placeholder: (A.english[w.name] || '') + ' (' + w.cells.length + ' cells)',
          onchange: e => { PETS.atexts[w.name] = e.target.value.toUpperCase(); apply(PETS.atexts); } }))),
      PETS.atexterr ? h('p', { class: 'bad', id: 'angel-words-error' }, PETS.atexterr) : null,
      PETS.atextnote ? h('p', { class: 'muted' }, PETS.atextnote) : null));
  }
  out.push(h('p', { class: 'muted' }, 'The Angel\'s labels, found by touring every menu in the emulator. Each cell shows one glyph: click a cell to point it at another glyph (or a blank), or pick a glyph below to redraw it. A redrawn glyph changes everywhere it is used, and keeps its width.'));
  for (const L of T.labels) out.push(h('div', { class: 'tools angel-label', 'data-label': L.name }, h('b', { style: 'min-width:150px' }, L.name), L.cells.map(c => {
    const g = cellGlyph(c), on = PETS.acell === c.word;
    return h('div', { class: 'petpic' + (on ? ' on' : '') + (PETS.aed.cells[c.word] != null ? ' edited' : ''), 'data-word': c.word, onclick: () => { PETS.acell = on ? null : c.word; S.keepScroll = true; render(); } },
      g === 0xFF ? h('div', { class: 'muted small', style: 'width:32px;height:32px' }, 'blank') : glyphCanvas(g, 4), h('div', { class: 'muted small' }, g === 0xFF ? 'FF' : hex2(g)));
  })));
  out.push(h('h3', {}, PETS.acell != null ? `Pick the glyph for cell ${PETS.acell.toString(16).toUpperCase()}` : 'Glyphs (pick one to redraw it)'),
    h('div', { class: 'tools', id: 'angel-glyphs' }, [h('div', { class: 'petpic', 'data-glyph': 255, onclick: () => pickGlyph(0xFF) }, h('div', { class: 'muted small', style: 'width:32px;height:32px' }, 'blank'), h('div', { class: 'muted small' }, 'FF')),
      ...T.glyphs.map(g => h('div', { class: 'petpic' + (PETS.aglyph === g.glyph ? ' on' : '') + (PETS.aed.glyphs[g.glyph] ? ' edited' : ''), 'data-glyph': g.glyph, title: g.used_by.length ? 'used by ' + g.used_by.join(', ') : 'not used by these labels', onclick: () => pickGlyph(g.glyph) },
        glyphCanvas(g.glyph, 3), h('div', { class: 'muted small' }, hex2(g.glyph))))]));
  function pickGlyph(g) {
    if (PETS.acell != null) { const cell = T.labels.flatMap(l => l.cells).find(c => c.word === PETS.acell);
      if (g === cell.glyph) delete PETS.aed.cells[PETS.acell]; else PETS.aed.cells[PETS.acell] = g; PETS.acell = null; }
    else PETS.aglyph = g === 0xFF ? null : g;
    PETS.build = null; S.keepScroll = true; render();
  }
  if (PETS.aglyph != null && PETS.acell == null) {
    const g = G[PETS.aglyph], c = cols(PETS.aglyph).slice(), sc = 20, cv = h('canvas', { id: 'angel-glyph-edit', width: c.length * sc, height: 8 * sc, class: 'lcd', style: 'cursor:crosshair' });
    const paint = () => { const x2 = cv.getContext('2d'); x2.fillStyle = '#c8d0b8'; x2.fillRect(0, 0, cv.width, cv.height); x2.fillStyle = '#1d2418';
      c.forEach((v, x) => { for (let y = 0; y < 8; y++) if (v >> y & 1) x2.fillRect(x * sc + 1, y * sc + 1, sc - 2, sc - 2); }); };
    cv.onclick = e => { const r = cv.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / sc), y = Math.floor((e.clientY - r.top) / sc);
      if (x < c.length && y < 8) { c[x] ^= 1 << y; if (c.join() === g.cols.join()) delete PETS.aed.glyphs[g.glyph]; else PETS.aed.glyphs[g.glyph] = c.slice(); PETS.build = null; S.keepScroll = true; render(); } };
    setTimeout(paint);
    out.push(h('div', { class: 'secpanel', id: 'angel-glyph-editor' }, h('h3', {}, `Glyph ${hex2(g.glyph)} (${c.length} columns)`),
      h('p', { class: 'muted' }, (g.used_by.length ? 'Used by ' + g.used_by.join(', ') + '. ' : 'Not used by the labels above; other screens may use it. ') + (g.overlaps.length ? `It shares columns with glyph ${g.overlaps.map(hex2).join(', ')}.` : '')),
      cv, PETS.aed.glyphs[g.glyph] ? h('button', { onclick: () => { delete PETS.aed.glyphs[g.glyph]; render(); } }, 'Back to the original') : null));
  }
  return out;
}

async function openArcade(data){
  const source=(await api('pets')).pets.find(p=>p.sha256===data.sha256);
  if(!source || (![true,'menu','power'].includes(data.install) && !['tamakit-digits/1','tamakit-graphics/1','tamakit-scene/1','tamakit-duo/1'].includes(data.install?.format))) return toast('Missing source ROM or invalid arcade selection.');
  const linked=data.install?.format===FORM_DUO.format && (data.bank_link===true||data.install.title===FORM_TRIO.title);
  const ship=linked ? data.player_art??null : null;
  if(ship!==null && (!Array.isArray(ship)||ship.length!==8||ship.some(row=>typeof row!=='string'||!/^[.#]{8}$/.test(row))))return toast('Invalid player drawing.');
  if(data.install?.format) {
    try { await api(['tamakit-scene/1','tamakit-duo/1'].includes(data.install.format)?'pets/scene':data.install.format==='tamakit-graphics/1'?'pets/graphics':'pets/digits',{model:source.id.toLowerCase(),game:data.install,bank_link:linked,player_art:ship}); }
    catch(e) { return toast(e.message,7000); }
  }
  const project={format:PET_FORMAT,inputs:{base:source.id,sha256:source.sha256},changes:{...emptyPetChanges(),slots:data.install,bank_link:linked,p1_lcd:linked && typeof data.p1_lcd==="boolean"?data.p1_lcd:null,player_art:ship}};
  await petPick(null, project);
  if(S.project===project){PETS.tab='care';S.dirty=true;render();}
}

// The same JSON can be moved between Extras and any vintage Care tab.
function graphicEditor(model,redo,scene=false) {
  const endpoint=scene?'pets/scene':'pets/graphics';
  const format=scene?'tamakit-scene/1':'tamakit-graphics/1';
  const portable=model==='portable', project=S.project;
  const current=portable ? (scene?project.scene:project.graphics) : PETS.slots?.format===format ? PETS.slots : null;
  const source=h('textarea',{id:scene?'scene-source':'graphics-source',rows:14,spellcheck:'false','aria-label':'Graphical game source',style:'width:100%;box-sizing:border-box;font:14px/1.45 monospace'});
  const status=h('p',{role:'status'});
  const load=g=>{source.value=JSON.stringify(g,null,2);status.textContent='';};
  if(current) load(current);
  const compile=async game=>{
    if(scene&&!portable&&PETS.bank_link){
      if(!game)game=(await api(endpoint,{model,relocate:true})).game;
      const r=await api('pets/room',{...petPayload(),slots:game});
      return {game,used:r.game};
    }
    return api(endpoint,{model,relocate:!portable&&PETS.relocate,game});
  };
  const check=()=>compile(source.value.trim()?JSON.parse(source.value):undefined);
  const panel=h('details',{},h('summary',{},'Edit or transfer the rules and pictures'),
    h('p',{},scene?'Use up to four counters and two rows of four lanes. A and B run actions. Tick runs between presses. Edit the example or load a scene file. P1/P2 use custom artwork. On vintage builds, enable bank 1 linking to use your own 8 × 8 sprites. The live placement check shows what fits.':'The first reel starts at zero. Choose 0–4 for the others. Step 1 or 3 advances every moving symbol and digit. Targets run from 11 to 91 in tens. The five 8 × 16 pictures apply to P1/P2. Other pets use their own tiles.'),
    source);
  panel.ontoggle=async()=>{if(panel.open&&!source.value){
    try{const r=await check();if(!source.value) load(r.game);}catch(e){status.textContent=e.message;}
  }};
  const file=h('input',{type:'file',accept:'.json',hidden:true,onchange:async()=>{
    try{const game=JSON.parse(await file.files[0].text());await compile(game);load(game);}
    catch(e){status.textContent=e.message;}finally{file.value='';}
  }});
  panel.append(file,h('div',{class:'tools'},h('button',{onclick:()=>file.click()},'Load JSON')));
  const add=h('button',{id:scene?'add-scene':'add-arcade',class:'primary',onclick:async()=>{
    try{
      add.disabled=true;
      const result=await check();
      if(!add.isConnected || project!==S.project)return;
      if(portable) return await installCompact(result.programs,result.game);
      PETS.slots=result.game;redo();toast('Graphical arcade fits in '+result.used+' words. Build to play.');
    }catch(e){status.textContent=e.message;}finally{add.disabled=false;}
  }},scene?(current?'Recompile scene':'Install scene') : current?'Recompile pair': 'Add SLOTS + 21');
  return h('div',{class:'secpanel'},h('h3',{},scene?'Scene compiler':'Graphical arcade'),
    h('p',{},(scene?(current?.about || 'BEAM · A changes lane. B fires when aligned. C exits.')+' ':'B locks the next reel or adds the moving digit. Match three symbols or reach the target exactly. ')+
      (scene && portable?'Keeps the stock game in the 16 KB menu.':scene && model==='mothra'?'C on the game icon opens the scene. B starts Guess.':scene && model==='umino'?'Select 2 at the chest game.':portable?'Keeps the stock game in the 16 KB menu. Recompiling replaces edits to the two generated programs.':
      model.startsWith('digi-')?'C on the training icon opens the arcade. B trains.':
      model==='tamaotch'?'Cycle past the third lesson with A.':
      ['angel','morino'].includes(model)?'Hold B through the game intro for the arcade. Tap for the original game.':'Choose a game on the game icon with A and B.')),
    panel,h('div',{class:'tools'},add,scene&&!portable?h('button',{id:'install-kick',onclick:()=>installKick()},'Install KICK + enable relocation'):null,current&&!portable?h('button',{onclick:()=>{PETS.slots=false;redo();}},scene?'Remove scene':'Remove pair'):null),status);
}

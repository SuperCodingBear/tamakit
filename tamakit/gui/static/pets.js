/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Other pets on the same chip family, first step (tamakit/otherpets.py, docs/OTHER_PETS.md): pick a 16 KB dump from the
   roms folder, see the pictures the emulator showed on screen, redraw them dot by dot (same size), then build: a patched
   copy (only the pictures' dots change), its patch log, a check that each new picture appears on screen, and Play. */
const PETS = { list: null, file: null, survey: null, edits: {}, sel: null, all: false, build: null, busy: '' };

async function openPets() {
  if (S.project && S.dirty && !(await confirmLeave())) return;
  S.pets = true; PETS.busy = 'looking in the roms folder …'; render();
  try { PETS.list = (await api('pets')).pets; } catch (e) { toast(e.message, 6000); PETS.list = []; }
  PETS.busy = ''; render();
}
function closePets() { if (LIVE.sid) liveStop(); S.pets = false; render(); }
async function confirmLeave() { return (await dialog(h('p', {}, 'Leave this project? Unsaved changes stay in its backups.'), [['Stay', 'x'], ['Leave', 'ok']])) === 'ok'; }

async function petPick(f) {
  if (LIVE.sid) await liveStop();
  Object.assign(PETS, { file: f, survey: null, edits: {}, sel: null, build: null, busy: 'running it for 10 minutes of pet time to see which pictures it draws (once per dump) …' }); render();
  const { job } = await api('pets/survey', { file: f });
  const j = await waitJob(job);
  PETS.busy = '';
  if (j.status !== 'done') { toast(j.error || 'that did not work', 8000); render(); return; }
  PETS.survey = j.result; render();
}
async function petBuild() {
  PETS.busy = 'building, then running the original and the edited copy side by side (about half a minute) …'; PETS.build = null; render();
  const { job } = await api('pets/build', { file: PETS.file, edits: PETS.edits });
  const j = await waitJob(job); PETS.busy = '';
  if (j.status !== 'done') { toast(j.error || 'the build failed', 8000); render(); return; }
  PETS.build = j.result; S.buildJob = job; render();
}

function petsView() {
  const top = h('div', { class: 'tools' }, h('button', { onclick: closePets }, '← Back to the Tamagotchi P1/P2 editor'));
  const intro = h('div', {}, h('h2', {}, 'Other pets (first step)'),
    h('p', { class: 'muted' }, 'For 16 KB dumps of other pets on the same chip family: Angel, Umino, Mothra, Digital Monster and more. ' +
      'You can play them and redraw the pictures they draw on screen. Evolutions, games and secrets need each pet\'s own map, which the kit does not have yet. Builds are for emulators.'));
  if (PETS.busy) return [top, intro, h('p', { class: 'lead', id: 'pets-busy' }, PETS.busy)];
  const list = PETS.list || [];
  const pick = h('div', { class: 'cards', id: 'pets-list' }, list.length ? list.map(p => h('div', { class: 'card' + (PETS.file === p.file ? ' on' : ''), onclick: () => petPick(p.file) },
      h('b', {}, p.name), h('div', { class: 'muted' }, p.file), h('div', { class: 'muted small' }, p.confidence))) :
    [h('p', {}, 'No other pets in the roms folder. Put a 16,384-byte dump there (your own copy), then open this page again.')]);
  const out = [top, intro, pick];
  const s = PETS.survey; if (!s) return out;
  const pics = s.pictures.filter(p => PETS.all || p.seen);
  const nE = Object.keys(PETS.edits).length;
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
  out.push(h('div', { class: 'tools' },
    h('button', { class: 'primary', id: 'pets-build', disabled: !nE, onclick: petBuild }, nE ? `Build with ${nE} redrawn picture${nE > 1 ? 's' : ''}` : 'Redraw a picture to build'),
    nE ? h('button', { onclick: () => { PETS.edits = {}; PETS.build = null; render(); } }, 'Undo all') : null));
  const b = PETS.build;
  if (b) {
    const shown = Object.entries(b.check.shown);
    out.push(h('div', { class: 'secpanel', id: 'pets-result' }, h('h3', {}, 'Built'),
      h('ul', {}, shown.map(([a, t]) => h('li', { class: t == null ? 'bad' : 'good' }, `0x${Number(a).toString(16).toUpperCase().padStart(4, '0')}: ` +
        (t == null ? 'not seen on screen in the check run. The build may still be right, but this is not confirmed.' : `the new picture is on screen at ${t} s.`)))),
      h('p', { class: 'muted' }, `${b.words} words changed (only their dots). Screens differ from the original in ${b.check.differ} of ${b.check.secs} seconds.`),
      h('div', { class: 'tools' }, h('a', { href: b.rom, download: '' }, h('button', {}, 'Download ROM')), h('a', { href: b.patch, download: '' }, h('button', {}, 'Patch log')))),
      livePanel());
  }
  return out;
}

function petEditor(p) {
  const rows = (PETS.edits[p.addr] || p.rows).map(r => r.split(''));
  const W = rows[0].length, sc = 18;
  const c = h('canvas', { id: 'pets-edit', width: W * sc, height: 8 * sc, class: 'lcd', style: 'cursor:crosshair' });
  const paint = () => { const g = c.getContext('2d'); g.fillStyle = '#c8d0b8'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#1d2418';
    rows.forEach((r, y) => r.forEach((v, x) => { if (v === '#') g.fillRect(x * sc + 1, y * sc + 1, sc - 2, sc - 2); })); };
  const save = () => { const now = rows.map(r => r.join('')); if (now.join() === p.rows.join()) delete PETS.edits[p.addr]; else PETS.edits[p.addr] = now; PETS.build = null; };
  c.onclick = e => { const r = c.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / sc), y = Math.floor((e.clientY - r.top) / sc);
    if (rows[y] && rows[y][x]) { rows[y][x] = rows[y][x] === '#' ? '.' : '#'; paint(); save(); S.keepScroll = true; render(); } };
  setTimeout(paint);
  const op = f => () => { const n = f(rows.map(r => r.join(''))); n.forEach((r, y) => { rows[y] = r.split(''); }); save(); S.keepScroll = true; render(); };
  return h('div', { class: 'secpanel', id: 'pets-editor' }, h('h3', {}, `Picture at 0x${p.addr.toString(16).toUpperCase().padStart(4, '0')} (${W} × 8)`),
    h('p', { class: 'muted' }, 'Click dots to turn them on or off. The size stays the same: the pet\'s code draws exactly this many columns.'), c,
    h('div', { class: 'tools' },
      h('button', { onclick: op(r => r.map(x => x.split('').reverse().join(''))) }, 'Mirror'),
      h('button', { id: 'pets-invert', onclick: op(r => r.map(x => x.replace(/./g, ch => ch === '#' ? '.' : '#'))) }, 'Invert'),
      h('button', { onclick: op(() => p.rows) }, 'Back to the original')));
}

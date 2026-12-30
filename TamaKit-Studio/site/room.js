'use strict';
/* Room before you build: after every change the server does a dry build (about 0.1 s, no emulator) and says how much
   room each part of the ROM has left, who uses it, the evolution table's room, and for each character whether
   something leads to it and whether anything names it in a problem. A failed build's problem comes in plain words
   with what to do; the fixes that need no thought are one click (add a module that frees room, or the 16 KB size). */
const ROOM = { rep: null, t: null, busy: false, open: false, seq: 0 };

function scheduleRoom() {
  clearTimeout(ROOM.t);
  const my = ++ROOM.seq;
  ROOM.busy = true;
  if (!S.project || !base()) { ROOM.busy=false; ROOM.rep = null; return; }
  ROOM.t = setTimeout(async () => {
    paintRoom();
    try { const r = await api('room', { project: S.project }); if (my === ROOM.seq) ROOM.rep = r; }
    catch (e) { if (my === ROOM.seq) ROOM.rep = { ok: false, problem: { title: 'Could not check the room', what: e.message, todo: [] }, areas: [], characters: [] }; }
    if (my === ROOM.seq) { ROOM.busy = false; paintRoom(); refreshArt(); document.querySelectorAll('[data-charbadge]').forEach(el => el.replaceWith(charBadge(Number(el.dataset.charbadge)))); }
  }, 350);
}

function meter(free, size) {
  const used = Math.max(0, size - free), pct = size ? Math.round(100 * used / size) : 0;
  return h('div', { class: 'meter' + (free < 40 ? ' low' : '') }, h('div', { class: 'fill', style: `width:${pct}%` }));
}

function roomPanel() {
  const r = ROOM.rep;
  const box = h('div', { class: 'roombox', id: 'room-box' });
  if (!S.project || !base()) return box;
  const head = ROOM.busy && !r ? h('div', { class: 'muted' }, 'Checking the room …')
    : !r ? null
    : r.ok ? h('div', { class: 'room-ok', id: 'room-status' }, '✓ Ready to build', ROOM.busy ? h('span', { class: 'muted' }, ' · checking …') : null)
    : h('div', { class: 'room-bad', id: 'room-status', title: r.problem?.what || '' }, '✗ ', r.problem?.title || 'Will not build yet', h('a', { class: 'muted', tabindex:0, role:'button', 'aria-expanded':String(ROOM.open), onclick: () => { ROOM.open = true; paintRoom(); } }, ' why?'), ROOM.busy ? h('span', { class: 'muted' }, ' · checking …') : null);
  box.append(h('div', { class: 'roomhead' }, h('b', {}, 'ROM space'), h('a', { class: 'muted', tabindex:0, role:'button', 'aria-expanded':String(ROOM.open), onclick: () => { ROOM.open = !ROOM.open; paintRoom(); } }, ROOM.open ? 'less' : 'details')), head || '');
  if (!r) return box;
  for (const a of r.areas || []) {
    box.append(h('div', { class: 'roomrow', title: a.title }, h('span', {}, { bank0: 'Main code', bank1: 'Second area', high: '16 KB area' }[a.area]),
      meter(a.free, a.size), h('span', { class: 'mono' + (a.free < 40 ? ' warnc' : '') }, `${a.free} free`)));
    if (ROOM.open) box.append(h('div', { class: 'roomused muted' }, `${a.title}: ${a.free} of ${a.size} words free in ${a.pieces} pieces (biggest ${a.largest}).`,
      a.used_by.length ? h('ul', {}, a.used_by.slice(0, 8).map(u => h('li', {}, `${u.title}: ${u.words} words`))) : ' Nothing added there yet.'));
  }
  const e = r.evolution;
  if (e && !e.error) box.append(h('div', { class: 'roomrow', title: 'Evolution table' }, h('span', {}, 'Evolution'), meter(Math.max(0, e.room - e.need), e.room),
    h('span', { class: 'mono' + (e.need > e.room ? ' warnc' : '') }, `${e.rules}/${e.room / 2} rules`)));
  if (e && !e.error && e.need > e.room && ROOM.open) box.append(h('div', { class: 'roomused muted' }, `More rules than the game's own table holds (${e.room / 2}): the build gives the table more room, using about ${e.moved_words - e.room} words of the main code area.`));
  const problems=(e?.routes||[]).filter(x=>!x.stock);
  if(problems.length){
    box.append(h('div',{class:'warnc',id:'room-routes'},problems.length+' care path warning'+(problems.length===1?'':'s')+' · Tables → Evolution'));
    if(ROOM.open)for(const x of problems)box.append(h('div',{class:'roomused'},x.message));
  }
  if (r.tiles && r.tiles.error) {
    const over = /(\d+) too many/.exec(r.tiles.error);
    box.append(h('div', { class: 'roomrow warnc', title: r.tiles.error }, h('span', {}, 'Drawings'), h('span', {}, ''), h('span', {}, over ? `${over[1]} tile${over[1] > 1 ? 's' : ''} over` : 'do not fit')));
    if (ROOM.open) box.append(h('div', { class: 'roomused warnc' }, r.tiles.error));
  }
  if (r.tiles && !r.tiles.error) box.append(h('div', { class: 'roomrow', title: 'Tile slots for the characters you redrew: identical, mirrored and linked halves share one; blank halves need none' },
    h('span', {}, 'Drawings'), meter(r.tiles.left, r.tiles.pool), h('span', { class: 'mono' + (r.tiles.left < 2 ? ' warnc' : '') }, `${r.tiles.left} tiles free`)));
  if (r.tiles && !r.tiles.error && ROOM.open) box.append(h('div', { class: 'roomused muted' }, `Your redrawn characters use ${r.tiles.used} of the ${r.tiles.pool} tile slots open to them (their own, plus unused ones). A half linked to another character's, or the same as one, uses none.`));
  const bad = (r.characters || []).filter(c => !c.ok);
  if (bad.length) box.append(h('div', { class: 'roomrow warnc' }, `${bad.length} character${bad.length > 1 ? 's' : ''} need${bad.length > 1 ? '' : 's'} attention`));
  if (!r.ok && r.problem && ROOM.open) box.append(problemPanel(r.problem, true));
  return box;
}
function paintRoom() { const old = document.getElementById('room-box'); if (old) old.replaceWith(roomPanel()); }

function problemPanel(pr, small) {
  const act = t => t.action ? h('button', { class: small ? 'small' : 'primary', onclick: () => doFix(t.action) },
    t.action.add ? 'Add it' : t.action.target ? 'Use 16 KB' : 'Do it') : null;
  return h('div', { class: 'note bad problem', id: small ? null : 'build-problem' },
    h('b', {}, pr.title), h('div', { style: 'margin:6px 0' }, pr.what),
    pr.todo?.length ? h('div', {}, h('div', { class: 'muted' }, 'What you can do:'),
      h('ul', { class: 'todo' }, pr.todo.map(t => h('li', {}, t.text, ' ', act(t))))) : null,
    !small && pr.title === 'Not enough room' ? fitPanel() : null,
    !small && pr.raw && pr.raw !== pr.what ? h('details', {}, h('summary', { class: 'muted' }, 'the message from the builder'), h('div', { class: 'mono muted' }, pr.raw)) : null);
}
function doFix(a) {
  commit(p => {
    if (a.target) p.target = a.target;
    if (a.add && !p.modules.some(m => m.use === a.add)) {
      if (a.add === 'bank1_tables' || a.add === 'overlays_bank1') p.target = 'emulator16';
      addModule(p, a.add, {});
    }
  }, true);
  toast(a.add ? `Added "${a.add}". Build again (the room above updates now).` : 'Now 16 KB (emulators). Build again.'); render();
}

function charBadge(c) {
  const st = (ROOM.rep?.characters || []).find(x => x.character === c);
  if (!st) return h('span', { 'data-charbadge': c, class: 'cbadge none' });
  return h('span', { 'data-charbadge': c, class: 'cbadge ' + (st.ok ? 'ok' : 'bad'),
    title: st.ok ? 'Fine. Reached by: ' + (st.reached_by.join('; ') || 'nothing') : st.problems.join(' · ') }, st.ok ? '✓' : '✗');
}

// make it fit: the server builds the project with each way out (a room-maker added, 16 KB, a thing left out; then every
// room-maker at once, alone and with one thing left out) and says which build; Apply takes that project
const FIT = { busy: false, res: null, for: null };
function fitPanel() {
  const key = JSON.stringify(S.project);
  if (FIT.for !== key) { FIT.res = null; }
  const run = async () => {
    FIT.busy = true; FIT.res = null; FIT.for = key; render();
    try { const { job } = await api('fit', { project: S.project }); const j = await waitJob(job); FIT.res = j.status === 'done' ? j.result : { error: j.error }; }
    catch (e) { FIT.res = { error: e.message }; }
    FIT.busy = false; render();
  };
  const apply = o => { commit(p => { const q = JSON.parse(JSON.stringify(o.project)); for (const k of Object.keys(p)) delete p[k]; Object.assign(p, q); }, true);
    FIT.res = null; FIT.for = null; toast(`${o.label}. Build again.`); render(); };
  const r = FIT.res, ok = r?.options?.filter(o => o.fits) || [], no = r?.options?.filter(o => !o.fits) || [];
  return h('div', { class: 'fitbox', id: 'fit-box', style: 'margin-top:8px' },
    !r ? h('div', { class: 'tools' }, h('button', { id: 'fit-run', class: 'primary', disabled: FIT.busy, onclick: run }, FIT.busy ? 'Trying each way …' : 'Find what makes it fit'),
      h('span', { class: 'muted' }, ' builds the project with each way out and lists the ones that fit')) :
    r.error ? h('div', { class: 'muted' }, r.error) :
    r.fits_now ? h('div', {}, 'It fits as it is now: build again.') :
    h('div', {},
      ok.length ? h('div', {}, h('div', { class: 'muted' }, 'These fit (most room kept first):'),
        h('ul', { class: 'todo', id: 'fit-ok' }, ok.map(o => h('li', {}, h('b', {}, o.label), h('span', { class: 'muted' }, ` — ${o.words}`), ' ', h('button', { class: 'small fit-apply', onclick: () => apply(o) }, 'Apply')))))
        : h('div', {}, 'Nothing tried makes it fit. Leave out more than one thing, or use fewer pictures.'),
      no.length ? h('details', {}, h('summary', { class: 'muted' }, `${no.length} tried that still do not fit`),
        h('ul', { class: 'muted' }, no.map(o => h('li', {}, o.label, ': ', o.why || 'still does not fit')))) : null));
}

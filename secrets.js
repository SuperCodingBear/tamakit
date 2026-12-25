/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Secret characters: the secrets module as a guided editor. The stage board shows every character in its slot
   (baby, child, teens, adults, secrets) from the project's own evolution table; each secret is one plain sentence
   (worded by the server from the real names); a new secret is made in five short steps, and its conditions are
   picked from a tree ("Tama should evolve based on..." -> what -> when it counts -> how many). The rare meal has its
   own panel with its four pictures. Limits are listed on their own, apart from the warnings. */

const SEC = { draft: null, trees: {}, check: null, checkKey: '', rareOpen: false, pic: 0 };
const SEC_EMPTY = () => ({ secrets: [], rare_meal: null });
const secDesign = () => mod('secrets')?.params || SEC_EMPTY();
function setDesign(fn) {
  commit(p => {
    if (!p.modules.some(m => m.use === 'secrets')) {
      if (!p.modules.some(m => m.use === 'bank1_tables' || m.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
      addModule(p, 'secrets', SEC_EMPTY()); p.target = 'emulator16';
    }
    const m = p.modules.find(x => x.use === 'secrets'); m.params = Object.assign(SEC_EMPTY(), m.params); fn(m.params);
    if (!m.params.secrets.length && !m.params.rare_meal) {
      p.modules.splice(p.modules.indexOf(m), 1);
      const r = p.modules.find(x => x.use === 'rules');          // rules added only for the secrets go with them
      if (r && !(r.params?.rules || []).length && !p.modules.some(x => x.use === 'secret_path')) p.modules.splice(p.modules.indexOf(r), 1);
    }
  });
}
const nameOf = c => c === 0 ? 'Egg' : (charInfo(c)?.name || `character ${c}`).replace(' (secret)', '');
const newNames = () => Object.fromEntries(NEWCH.filter(c => newSpec(c)).map(c => [c, charInfo(c).name]));
const charIdsAll = () => [...Array(11).keys()].map(i => i + 1).concat(NEWCH.filter(c => newSpec(c)));

function charCard(c, opts = {}) {
  const info = charInfo(c); const fr = framesOf(c); const pic = fr[(c < 12 ? info.idle : 0) || 0] || fr[0];
  return h('div', { class: 'secchar' + (opts.on ? ' on' : '') + (opts.secret ? ' secret' : ''), 'data-c': c, ...(opts.branch != null ? { 'data-b': opts.branch } : {}), title: opts.title || '', onclick: opts.onclick },
    lcdCanvas(pic, 3), h('div', { class: 'nm' }, opts.label || nameOf(c)));
}
// where a character is on more than one branch (Tongaritchi 1 / 2), one choice per branch; else the character
let SEC_EVO = null;
function fromChoices(ids, either = true) {
  const bi = SEC_EVO ? branchInfo(SEC_EVO, nameOf) : {}; const by = {};
  for (const [b, v] of Object.entries(bi)) for (const c of v.chars) (by[c] = by[c] || []).push(+b);
  const out = [];
  for (const c of ids) {
    if ((by[c] || []).length > 1) {
      if (either) out.push({ c, f: c, label: `${nameOf(c)} (either)`, why: `on either branch: ${by[c].map(b => bi[b].label).join(' or ')}` });
      for (const b of by[c]) out.push({ c, f: { character: c, branch: b }, label: bi[b].chars.length > 1 ? `${nameOf(c)} (${bi[b].label})` : bi[b].label, why: `reached ${bi[b].why}` });
    }
    else out.push({ c, f: c, label: nameOf(c), why: '' });
  }
  return out;
}
const sameFrom = (a, b) => typeof a === 'object' || typeof b === 'object' ? JSON.stringify(a) === JSON.stringify(b) : a === b;
const hasFrom = (list, f) => list.some(x => sameFrom(x, f));
function branchWords(t) {                    // "Tongaritchi on branch 3" -> "Tongaritchi 2", as on the board
  if (!SEC_EVO) return t; const bi = branchInfo(SEC_EVO, nameOf);
  for (const [b, v] of Object.entries(bi)) for (const c of v.chars) t = t.split(`${nameOf(c)} on branch ${b}`).join(v.chars.length > 1 ? `${nameOf(c)} (${v.label})` : v.label);
  return t;
}
const fromName = f => typeof f === 'object' ? fromLabel(f, SEC_EVO) : nameOf(f);

// stages from the evolution table (first depth a character is reached at); characters only secrets reach go last
async function stageColumns() {
  const data = await chartData(); const was = JSON.stringify(SEC_EVO); SEC_EVO = data.evo; const g = gcGraph(data.evo, {}, []);
  if (was !== JSON.stringify(SEC_EVO) && was !== 'null') setTimeout(render, 0);         // the quick form's choices follow the table
  else if (was === 'null') setTimeout(() => { const q = document.getElementById('sec-quick'); if (q) q.replaceWith(quickPanel()); }, 0);
  const depth = {}; for (const n of g.nodes) if (n.c > 0 && (depth[n.c] == null || n.depth < depth[n.c])) depth[n.c] = n.depth;
  const d = secDesign(); for (const s of d.secrets) if (depth[s.character] == null) depth[s.character] = 5;
  for (const c of charIdsAll()) if (depth[c] == null) depth[c] = 5;
  const cols = [['Baby', 1], ['Child', 2], ['Teen', 3], ['Adult', 4], ['Secret', 5]].map(([t, k]) => [t, charIdsAll().filter(c => Math.min(depth[c], 5) === k)]);
  return cols;
}

async function refreshCheck() {
  const d = secDesign(); const key = base() + JSON.stringify(d) + JSON.stringify(newNames());
  if (SEC.checkKey === key) return SEC.check;
  SEC.check = await api('secrets/check', { base: base(), design: d, new: newNames() }); SEC.checkKey = key; return SEC.check;
}

// the old secret_path module: moved into the secrets list as a secret with "then" steps (the same lines, tested in the emulator)
function convertPaths() {
  commit(p => {
    const paths = p.modules.filter(m => m.use === 'secret_path'); if (!paths.length) return;
    let sec = p.modules.find(m => m.use === 'secrets');
    if (!sec) { sec = { use: 'secrets', params: { secrets: [] } }; p.modules.splice(p.modules.indexOf(paths[0]), 0, sec); }
    sec.params.secrets = sec.params.secrets || [];
    const first = p.modules.indexOf(paths[0]) < p.modules.indexOf(sec);       // the path came first: it keeps going first
    const conv = paths.map(m => pathToSecret(m.params || {}));
    sec.params.secrets = first ? conv.concat(sec.params.secrets) : sec.params.secrets.concat(conv);
    p.modules = p.modules.filter(m => m.use !== 'secret_path');
  }, true);
  toast('The secret paths are secrets now, with their steps (Secrets list).'); render();
}
function pathToSecret(q) {                 // the same as tamakit/secret_engine.from_secret_path
  const c = q.conditions || {}, path = q.path || [], conds = [];
  if (c.care_mistakes_max != null) conds.push({ type: 'care_mistakes', during: 'whole_life', op: '<=', value: +c.care_mistakes_max });
  if (c.discipline_mistakes_max != null) conds.push({ type: 'discipline_mistakes', during: 'whole_life', op: '<=', value: +c.discipline_mistakes_max });
  if (c.snacks_max != null) conds.push({ type: 'snacks', during: 'this_stage', op: '<=', value: +c.snacks_max });
  const s = { name: q.name || 'secret path', character: path[0]?.character, from: [q.from ?? 1], conditions: conds };
  if (path.length > 1) {
    s.then = path.slice(1).map((st, k, a) => Object.assign({ character: st.character }, 'branch' in st && (k === a.length - 1 || st.branch !== 15) ? { branch: st.branch } : {}));
    if ((path[0].branch ?? 15) !== 15) s.branch = path[0].branch;
  } else if ('branch' in (path[0] || {})) s.branch = path[0].branch;
  return s;
}
function secretsView() {
  const d = secDesign();
  const board = h('div', { class: 'stageboard' }, h('span', { class: 'spinner' }));
  const secTargets = new Set(d.secrets.map(s => s.character));
  stageColumns().then(cols => board.replaceChildren(...cols.map(([t, ids]) => h('div', { class: 'stagecol' }, h('div', { class: 'stagehd' }, t),
    (t === 'Secret' ? ids.map(c => ({ c, f: c, label: nameOf(c), why: '' })) : fromChoices(ids, false)).map(o => charCard(o.c, { secret: secTargets.has(o.c) || t === 'Secret', label: o.label, branch: typeof o.f === 'object' ? o.f.branch : null,
      title: t === 'Secret' ? 'make a secret into this character' : `make a secret that grows out of ${o.label}${o.why ? ' (' + o.why + ')' : ''}`,
      onclick: () => { startDraft(t === 'Secret' ? { character: o.c } : { from: [o.f] }); render(); } }))))))
    .catch(e => board.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  const status = h('div', { id: 'sec-status' });
  refreshCheck().then(ck => {
    status.replaceChildren(...[
      ck.problem ? h('div', { class: 'note bad', id: 'sec-error' }, h('b', {}, 'This design cannot be built: '), ck.problem) : null,
      ...ck.warnings.map(w => h('div', { class: 'note warn' }, w))].filter(Boolean));
    document.querySelectorAll('.secline .sentence').forEach((e, i) => { if (ck.sentences[i]) e.textContent = branchWords(ck.sentences[i]); });
  }).catch(e => status.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  return [h('h2', {}, 'Secret characters'),
    h('p', { class: 'lead' }, 'Every character in its slot, by stage. Click a character to make a secret that grows out of it, or a character in the Secret column to make it a secret. Secrets are checked in order: the first whose conditions hold wins, as in the evolution table.'),
    board,
    S.project.modules.some(m => m.use === 'secret_path') ? h('div', { class: 'note warn', id: 'sec-paths-old' }, 'This project has secret paths of the older kind (they know only care mistakes, discipline mistakes and snacks). ',
      h('button', { class: 'small', id: 'sec-paths-convert', onclick: convertPaths }, 'Move them into this list'),
      h('span', { class: 'muted' }, ' — they become secrets with steps, behave the same, and can then use any condition; their order is kept.')) : null,
    quickPanel(),
    SEC.draft ? draftPanel() : null,
    h('h3', {}, 'Secrets in this project'),
    d.secrets.length ? h('div', { id: 'sec-list' }, d.secrets.map((s, i) => h('div', { class: 'secline' },
      charCard(s.character, { secret: true }),
      h('div', { class: 'sentence' }, s.name ? s.name + ': ' : '', '…'),
      h('div', { class: 'tools' },
        h('button', { class: 'sec-edit', onclick: () => { SEC.draft = { i, s: draftOf(s), step: 4 }; render(); document.getElementById('sec-draft')?.scrollIntoView({ block: 'start', behavior: 'smooth' }); } }, 'Edit'),
        i > 0 ? h('button', { title: 'checked earlier', onclick: () => setDesign(q => { const [x] = q.secrets.splice(i, 1); q.secrets.splice(i - 1, 0, x); }) }, '↑') : null,
        h('button', { class: 'sec-remove', onclick: () => { if (SEC.draft?.i === i) SEC.draft = null; else if (SEC.draft?.i > i) SEC.draft.i--; setDesign(q => q.secrets.splice(i, 1)); } }, 'Remove'),
        h('button', { class: 'sec-watch', title: 'Build, then play a run in the emulator that meets this secret\'s conditions by itself, and see whether it appears', disabled: SEC.watching != null, onclick: () => watchSecret(i) }, SEC.watching === i ? 'Running …' : '▶ Watch it happen')),
      SEC.watch?.i === i ? watchResult(SEC.watch) : null))) : h('p', { class: 'muted' }, 'None yet.'),
    h('div', { class: 'tools' }, h('button', { class: 'primary', id: 'sec-new', onclick: () => { startDraft({}); render(); } }, '+ New secret')),
    status,
    rarePanel(),
    limitsBox()];
}

// one line: from X, with Y care mistakes and Z% discipline, it becomes S (two conditions on an ordinary secret)
const QUICK = { from: null, to: null, cop: '<=', care: 0, during: 'this_stage', dop: '>=', disc: 4 };
function quickPanel() {
  const Q = QUICK, ids = charIdsAll();
  const sel = (key, opts, id) => h('select', { id, onchange: e => { Q[key] = isNaN(+e.target.value) ? e.target.value : +e.target.value; } },
    opts.map(([v, t]) => h('option', { value: v, selected: Q[key] === v }, t)));
  const chars = (key, id) => sel(key, [[null, 'choose …']].concat(ids.map(c => [c, nameOf(c)])), id);
  const froms = fromChoices(ids);
  const fromSel = h('select', { id: 'quick-from', onchange: e => { Q.from = e.target.value === '' ? null : JSON.parse(e.target.value); } },
    [h('option', { value: '' }, 'choose …')].concat(froms.map(o => h('option', { value: JSON.stringify(o.f), selected: Q.from != null && sameFrom(Q.from, o.f) }, o.label))));
  const ops = [['<=', 'at most'], ['==', 'exactly'], ['>=', 'at least']];
  return h('div', { class: 'secpanel', id: 'sec-quick' }, h('h3', {}, 'Quick secret: care and discipline'),
    h('div', { class: 'treerow' }, 'From ', fromSel, ' it becomes ', chars('to', 'quick-to')),
    h('div', { class: 'treerow' }, 'with ', sel('cop', ops, 'quick-cop'), ' ',
      h('input', { type: 'number', id: 'quick-care', min: 0, max: 15, value: Q.care, style: 'width:4em', onchange: e => { Q.care = Math.max(0, Math.min(15, +e.target.value)); } }),
      ' care mistakes ', sel('during', [['this_stage', 'in this stage'], ['whole_life', 'in its whole life']], 'quick-during')),
    h('div', { class: 'treerow' }, 'and discipline ', sel('dop', [['>=', 'at least'], ['==', 'exactly'], ['<=', 'at most']], 'quick-dop'), ' ',
      sel('disc', [0, 1, 2, 3, 4].map(v => [v, PCT(v)]), 'quick-disc'), ' when it evolves'),
    h('div', { class: 'tools' }, h('button', { class: 'primary', id: 'quick-add', onclick: () => {
      if (!Q.from || !Q.to) return toast('Choose who it grows out of and what it becomes.');
      if ((typeof Q.from === 'object' ? Q.from.character : Q.from) === Q.to) return toast('A character cannot grow into itself.');
      const sec = { name: `${fromName(Q.from)}: ${OPWORD[Q.cop]} ${Q.care} care, discipline ${OPWORD[Q.dop]} ${PCT(Q.disc)}`, character: Q.to, from: [Q.from], conditions: [
        { type: 'care_mistakes', during: Q.during, op: Q.cop, value: Q.care }, { type: 'discipline_meter', op: Q.dop, value: Q.disc }] };
      setDesign(q => q.secrets.push(sec)); toast('Secret added: edit it below to add more conditions.'); } }, 'Add secret'),
      h('span', { class: 'muted' }, 'Read at the moment of its normal evolution. The toy\'s status page shows discipline in quarters: 0, 25, 50, 75 or 100%.')));
}

// a secret as the editor needs it: the design leaves out what is the default (a normal-evolution trigger, final)
const draftOf = s => Object.assign({ name: '', character: null, from: [], trigger: { type: 'evolve' }, conditions: [], branch: 15 }, JSON.parse(JSON.stringify(s)));
function startDraft(pre) {
  const s = draftOf(pre);
  SEC.draft = { i: -1, s, step: s.character == null ? 1 : s.from.length ? 3 : 2 }; SEC.trees['sec-tree'] = {};
}

// ------------------------------------------------------------------ the five steps of a secret
function draftPanel() {
  const D = SEC.draft, s = D.s;
  const set = fn => { fn(s); render(); };
  const steps = ['Who is the secret?', 'It grows out of', 'When does it happen?', 'Tama should evolve based on …', 'After that'];
  const nav = h('div', { class: 'secsteps' }, steps.map((t, i) => h('a', { class: D.step === i + 1 ? 'on' : '', onclick: () => { D.step = i + 1; render(); } }, `${i + 1}. ${t}`)));
  let body;
  if (D.step === 1) body = [h('div', { class: 'secgrid' }, charIdsAll().map(c => charCard(c, { on: s.character === c, onclick: () => set(x => { x.character = c; x.from = x.from.filter(f => (typeof f === 'object' ? f.character : f) !== c); D.step = x.from.length ? 3 : 2; }) }))),
    NEWCH.some(c => !newSpec(c)) ? h('p', { class: 'muted' }, 'A brand-new character? Add it in Characters (up to two), then pick it here.') : null];
  else if (D.step === 2) body = [h('p', { class: 'muted' }, 'Pick one or more. Its usual evolution is replaced only when the conditions hold.'),
    h('div', { class: 'secgrid' }, fromChoices(charIdsAll().filter(c => c !== s.character)).map(o => charCard(o.c, { on: hasFrom(s.from, o.f), label: o.label, branch: typeof o.f === 'object' ? o.f.branch : null, title: o.why,
      onclick: () => set(x => { x.from = hasFrom(x.from, o.f) ? x.from.filter(f => !sameFrom(f, o.f)) : x.from.concat([o.f]); }) }))),
    h('p', { class: 'muted' }, 'A character with a number (Tongaritchi 1, Tongaritchi 2) is on two branches of the evolution table: it looks the same but was reached differently (hover for how). Pick the one you mean, or both.'),
    h('div', { class: 'tools' }, h('button', { disabled: !s.from.length, onclick: () => { D.step = 3; render(); } }, 'Next'))];
  else if (D.step === 3) {
    const tr = s.trigger, kind = tr.type !== 'time' ? 'evolve' : 'minutes_in_stage' in tr ? 'stage' : 'alive';
    const n = tr.minutes_alive || tr.minutes_in_stage || 240;
    const setT = (k, v) => set(x => { x.trigger = k === 'evolve' ? { type: 'evolve' } : { type: 'time', [k === 'stage' ? 'minutes_in_stage' : 'minutes_alive']: v };
      if (k !== 'evolve') x.conditions = x.conditions.filter(c => c.type !== 'evolves_at'); });
    const mins = k => h('input', { type: 'number', min: 1, max: 4095, value: kind === k ? n : 240, style: 'width:6em', disabled: kind !== k, onchange: e => setT(k, +e.target.value) });
    const hm = v => ` = ${Math.floor(v / 60)} h ${v % 60} min`;
    // characters that never evolve again (every rule that makes them ends the line): their secrets need a timed trigger
    const finals = typeof SEC_EVO !== 'undefined' && SEC_EVO ? s.from.map(f => typeof f === 'object' ? f.character : f).filter(c => {
      const made = SEC_EVO.branches.flatMap(b => b.entries || []).filter(e => e.character === c); return made.length && made.every(e => e.next_branch === 15); }) : [];
    body = [h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-when', checked: kind === 'evolve', onchange: () => setT('evolve') }), ' At its normal evolution (when its evolution timer runs out)'),
      finals.length && kind === 'evolve' ? h('div', { class: 'note bad', id: 'sec-final-note' }, `${finals.map(charName).join(' and ')} ${finals.length > 1 ? 'are' : 'is'} at the end of the line: ${finals.length > 1 ? 'they do' : 'it does'} not evolve again, so this would never happen. Pick “after it has been … for” below.`) : null,
      h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-when', id: 'sec-timed', checked: kind === 'alive', onchange: () => setT('alive', 240) }),
        ' As soon as the pet is ', mins('alive'), ' minutes old (since hatching)', kind === 'alive' ? h('span', { class: 'muted' }, hm(n)) : null),
      h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-when', id: 'sec-staged', checked: kind === 'stage', onchange: () => setT('stage', 240) }),
        ' After it has been this character for ', mins('stage'), ' minutes (counted from its last evolution: works for adults too)', kind === 'stage' ? h('span', { class: 'muted' }, hm(n)) : null),
      h('div', { class: 'tools' }, h('button', { onclick: () => { D.step = 4; render(); } }, 'Next'))];
  } else if (D.step === 4) body = [condChips(s.conditions, i => set(x => x.conditions.splice(i, 1))),
    condTree(c => set(x => x.conditions.push(c)), { timed: s.trigger.type === 'time', secret: true }),
    h('div', { class: 'tools' }, h('button', { onclick: () => { D.step = 5; render(); } }, 'Next'))];
  else body = [h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-after', checked: s.branch === 15 && !s.then?.length, onchange: () => set(x => { x.branch = 15; delete x.then; }) }), ' It stays this character (final)'),
    h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-after', id: 'sec-after-path', checked: !!s.then?.length, onchange: () => set(x => { x.then = [{ character: charIdsAll().find(c => c > 1 && c !== x.character) || 2 }]; x.branch = 15; }) }),
      ' It goes on down a set line: one character at each evolution after this, whatever the evolution table says'),
    s.then?.length ? h('div', { class: 'tools', id: 'sec-then', style: 'margin-left:24px' }, nameOf(s.character), ...s.then.flatMap((st, k) => [' → ',
      h('select', { class: 'sec-then-step', onchange: e => set(x => { x.then[k].character = +e.target.value; }) }, charIdsAll().filter(c => c > 0).map(c => h('option', { value: c, selected: st.character === c }, nameOf(c)))),
      h('button', { class: 'small', title: 'take this step out', onclick: () => set(x => { x.then.splice(k, 1); if (!x.then.length) delete x.then; }) }, '✕')]),
      s.then.length < 6 ? h('button', { class: 'small', id: 'sec-then-add', onclick: () => set(x => { x.then.push({ character: x.then[x.then.length - 1].character }); }) }, '+ step') : null,
      h('span', { class: 'muted' }, ' (the last stays final)')) : null,
    h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'sec-after', checked: s.branch !== 15 && !s.then?.length, onchange: () => set(x => { x.branch = 0; delete x.then; }) }), ' It evolves again, by branch ',
      h('select', { onchange: e => set(x => { x.branch = +e.target.value; }) }, [0, 1, 2, 3, 4, 5, 6].map(b => h('option', { value: b, selected: s.branch === b }, String(b)))),
      h('span', { class: 'muted' }, ' of the evolution table (or another secret that grows out of it)')),
    h('p', {}, 'Name (for you, not shown on the toy): ', h('input', { value: s.name || '', placeholder: 'e.g. Turnaround', onchange: e => { s.name = e.target.value; } }))];
  const ready = s.character != null && s.from.length;
  return h('div', { class: 'secpanel secdraft', id: 'sec-draft' }, h('h3', {}, D.i < 0 ? 'New secret' : 'Edit secret'), nav, ...body,
    h('div', { class: 'tools', style: 'margin-top:12px' },
      h('button', { class: 'primary', id: 'sec-save', disabled: !ready, onclick: () => { const x = JSON.parse(JSON.stringify(s)); if (!x.name) delete x.name; if (x.trigger.type === 'evolve') delete x.trigger;
        setDesign(q => { if (D.i < 0) q.secrets.push(x); else q.secrets[D.i] = x; }); SEC.draft = null; SEC.trees['sec-tree'] = {}; render(); } }, 'Save secret'),
      h('button', { onclick: () => { SEC.draft = null; SEC.trees['sec-tree'] = {}; render(); } }, 'Cancel')));
}

// ------------------------------------------------------------------ conditions: chips and the picking tree
const OPWORD = { '<=': 'at most', '>=': 'at least', '==': 'exactly', '<': 'fewer than', '>': 'more than', '!=': 'not' };
const DURWORD = { this_stage: 'in this stage', earlier_stages: 'in earlier stages', whole_life: 'in its whole life' };
const NOUNS = { care_mistakes: 'care mistakes', discipline_mistakes: 'discipline mistakes', meals: 'meals', snacks: 'snacks', lights_on_nights: 'nights with the lights left on', weight: 'weight', age_days: 'age (days)', times_sick: 'times sick',
  games: 'games played', cures: 'times nursed back to health', cleanings: 'clean-ups', scoldings: 'scoldings that counted', lights_off_nights: 'nights with the lights turned off',
  hunger_hearts: 'hunger hearts', happy_hearts: 'happy hearts', discipline_meter: 'discipline meter', poop_on_screen: 'poops on screen' };
const PREFWORD = { snacks_over_meals: 'more snacks than meals', meals_over_snacks: 'more meals than snacks', snacks_over_games: 'more snacks than games', games_over_snacks: 'more games than snacks', meals_over_games: 'more meals than games', games_over_meals: 'more games than meals' };
const PCT = v => `${[0, 25, 50, 75, 100][v] ?? v}%`;       // the discipline meter: 0-4 quarters, as the toy's status page shows it
function condWords(c) {
  const t = c.type, n = () => `${OPWORD[c.op]} ${c.value}`;
  if (t === 'discipline_meter') return `discipline ${c.op === '==' ? 'exactly' : OPWORD[c.op]} ${PCT(c.value)} right then`;
  if (NOUNS[t] && c.during !== undefined) return (c.op === '==' || c.op === '<=') && c.value === 0 ? `no ${NOUNS[t]} ${DURWORD[c.during]}` : `${n()} ${NOUNS[t]} ${DURWORD[c.during]}`;
  if (['hunger_hearts', 'happy_hearts', 'discipline_meter', 'poop_on_screen'].includes(t)) return `${n()} ${NOUNS[t]} right then`;
  if (t === 'sick_now') return c.value ? 'it is sick right then' : 'it is not sick right then';
  if (t === 'sound_off') return c.value ? 'the sound is off' : 'the sound is on';
  if (t === 'egg') return `it hatched from egg ${c.value}`;
  if (t === 'prefers') return `${PREFWORD[c.value]} ${DURWORD[c.during || 'this_stage']}`;
  if (t === 'button_code') return `the code ${c.code.split('').join(' ')} was pressed ` + { egg: 'before the egg hatched', this_stage: 'in this stage', whole_life: 'during its life' }[c.during || 'egg'];
  if (t === 'evolves_at') return c.value === 'night' ? 'its evolution comes at night (while asleep)' : 'its evolution comes by day';
  if (t === 'hour') return `between ${c.from}:00 and ${c.to}:00`;
  if (t === 'rare_meal') return c.value === false ? 'it never ate the rare meal' : 'it ate the rare meal';
  if (t === 'previous_pet') return `the previous pet was ${nameOf(c.character)}`;
  if (t === 'generations_reached') return `${n()} earlier pets reached ${nameOf(c.character)}`;
  if (t === 'streak') return `${n()} pets in a row reached ${nameOf(c.character)}`;
  return `${NOUNS[t] || t} ${n()}`;
}
function condShort(c) {           // for the growth chart's arrows
  const t = c.type, o = { '<=': '≤', '>=': '≥', '==': '=', '<': '<', '>': '>', '!=': '≠' }[c.op];
  const sh = { care_mistakes: 'care', discipline_mistakes: 'disc.', meals: 'meals', snacks: 'snacks', lights_on_nights: 'lights on', games: 'games', cures: 'cures', cleanings: 'cleans', scoldings: 'scolds', lights_off_nights: 'lights off' };
  if (t === 'button_code') return 'code';
  if (t === 'discipline_meter') return `disc. ${o}${PCT(c.value)}`;
  if (t === 'prefers') return PREFWORD[c.value].replace('more ', '>').replace(' than ', '/');
  if (['hunger_hearts', 'happy_hearts', 'discipline_meter', 'poop_on_screen'].includes(t)) return `${{ hunger_hearts: 'hunger', happy_hearts: 'happy', discipline_meter: 'disc. meter', poop_on_screen: 'poop' }[t]} ${o}${c.value}`;
  if (t === 'sick_now') return c.value ? 'sick' : 'not sick';
  if (t === 'sound_off') return c.value ? 'sound off' : 'sound on';
  if (t === 'egg') return `egg ${c.value}`;
  const du = { this_stage: '', earlier_stages: ' before', whole_life: ' life' };
  if (sh[t]) return `${o}${c.value} ${sh[t]}${du[c.during] || ''}`;
  if (t === 'hearts_answered' || t === 'hearts_ignored') return `${o}${c.value} ${{ hunger: 'hunger ♥', happy: 'happy ♥', any: '♥' }[c.meter || 'any']}${c.heart && c.heart !== 'any' ? c.heart : ''} ${t === 'hearts_answered' ? 'cared' : 'ignored'}${du[c.during] || ''}`;
  if (t === 'meter') return `${c.name} ${o}${c.value}`;
  if (t === 'special_day') return c.name;
  if (t === 'date') return `${c.day}/${c.month}`;
  if (t === 'evolves_at') return c.value;
  if (t === 'hour') return `${c.from}-${c.to}h`;
  if (t === 'rare_meal') return c.value === false ? 'no rare meal' : 'rare meal';
  if (t === 'previous_pet') return `after ${nameOf(c.character)}`;
  if (t === 'generations_reached' || t === 'streak') return `${o}${c.value} gen. ${nameOf(c.character)}`;
  return `${t} ${o}${c.value}`;
}
function condChips(list, remove) {
  return h('div', { class: 'chips', id: 'sec-chips' }, list.length ? list.map((c, i) => h('span', { class: 'chip' }, condWords(c), h('a', { title: 'remove', onclick: () => remove(i) }, ' ×')))
    : h('span', { class: 'muted' }, 'No conditions yet: every pet that gets here would become it.'));
}
// the tree: kind -> (when it counts) -> how many; each level is a row of choices
function condTree(add, opt) {
  const id = opt.id || 'sec-tree';
  const T = SEC.trees[id] || (SEC.trees[id] = {}); const pre = id === 'sec-tree' ? 'sec' : 'rm';
  const pick = (k, v) => { if (k === 'kind') SEC.trees[id] = { kind: v }; else T[k] = v; render(); };
  const row = (label, items, key) => h('div', { class: 'treerow' }, h('span', { class: 'muted' }, label + ' '),
    items.map(([v, t]) => h('button', { class: T[key] === v ? 'on' : '', 'data-v': v, onclick: () => pick(key, v) }, t)));
  const kinds = [['care_mistakes', 'Care mistakes'], ['discipline', 'Discipline (%)'], ['discipline_mistakes', 'Discipline mistakes (calls not answered)'], ['food', 'Food'], ['games', 'Games played'],
    ['care', 'Care given'], ['hearts', 'Hearts lost and given back'], ['lights', 'Lights at night'], ['now', 'How it is right then'], ['prefers', 'What it got more of'], ['code', 'A button code'], ['calendar', 'A special day or date'], ['meter', 'A care meter'],
    ['time', 'Time of day'], ['rare_meal', 'The rare meal'], ['body', 'Weight, age or sickness'], ['generations', 'Earlier generations']]
    .filter(([k]) => !(k === 'rare_meal' && !opt.secret));
  const out = [row(opt.secret ? 'Tama should evolve based on' : 'It appears based on', kinds, 'kind')];
  const done = c => { SEC.trees[id] = {}; add(c); };
  const amount = (fixedType, maxv, extra) => {
    const num = h('input', { type: 'number', min: 0, max: maxv, value: T.n ?? 0, style: 'width:5em', id: pre + '-n', onchange: e => { T.n = +e.target.value; } });
    return [row('How many?', [['none', 'None'], ['<=', 'At most'], ['>=', 'At least'], ['==', 'Exactly']], 'op'),
      T.op && T.op !== 'none' ? h('div', { class: 'treerow' }, num) : null,
      T.op ? h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => {
        const c = Object.assign({ type: fixedType }, extra || {}, { op: T.op === 'none' ? '==' : T.op, value: T.op === 'none' ? 0 : Math.min(maxv, +(T.n ?? 0)) }); if (T.during && !extra) c.during = T.during; done(c); } }, 'Add condition')) : null];
  };
  const during = () => row('Counted', [['this_stage', 'in this stage'], ['earlier_stages', 'in earlier stages'], ['whole_life', 'in its whole life']], 'during');
  const k = T.kind;
  if (['care_mistakes', 'discipline_mistakes'].includes(k)) { out.push(during()); if (T.during) out.push(...amount(k, 15)); }
  if (k === 'discipline') {
    out.push(row('Discipline right then', [['>=', 'At least'], ['<=', 'At most'], ['==', 'Exactly']], 'op'));
    if (T.op) out.push(row('', [0, 1, 2, 3, 4].map(v => [String(v), PCT(v)]), 'pc'));
    if (T.op && T.pc) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'discipline_meter', op: T.op, value: +T.pc }) }, 'Add condition')));
  }
  if (k === 'games') { out.push(during()); if (T.during) out.push(...amount('games', 255)); }
  if (k === 'care') { out.push(row('Which?', [['cures', 'Nursed back to health (medicine)'], ['cleanings', 'Poop cleaned up'], ['scoldings', 'Discipline calls answered (scolded when it called for nothing)']], 'care')); if (T.care) { out.push(during()); if (T.during) out.push(...amount(T.care, 15)); } }
  if (k === 'hearts') {                     // a heart dropped and care gave it back (or another went first): every stage, every heart
    out.push(row('Which?', [['hearts_answered', 'Lost, then given back by care'], ['hearts_ignored', 'Lost while an earlier one was still not given back']], 'hk'));
    if (T.hk) out.push(row('Hearts', [['hunger', 'Hunger (given back by meals)'], ['happy', 'Happy (snacks, games)'], ['any', 'Either']], 'meter'));
    if (T.hk && T.meter) out.push(row('Which heart', [['any', 'Any'], ['4', '4th (the first to go)'], ['3', '3rd'], ['2', '2nd'], ['1', '1st (the last one)']], 'heart'));
    if (T.hk && T.meter && T.heart) out.push(row('Counted', [['this_stage', 'in this stage'], ['whole_life', 'in its whole life']], 'during'));
    if (T.hk && T.meter && T.heart && T.during) out.push(...amount(T.hk, 255, { meter: T.meter, heart: T.heart === 'any' ? 'any' : +T.heart, during: T.during }));
  }
  if (k === 'meter') {
    const ms = (mod('care_meters')?.params?.meters || []).map(m => m.name);
    if (!ms.length) out.push(h('p', { class: 'muted' }, 'Add a care meter first (Menus page, "Care meters").'));
    else { out.push(row('Which meter?', ms.map(n => [n, n]), 'mt')); if (T.mt) out.push(...amount('meter', 15, { name: T.mt })); }
  }
  if (k === 'calendar') {                  // needs the calendar module (Scenes page)
    const evs = (mod('calendar')?.params?.events || []).map(e => e.name);
    if (!mod('calendar')) out.push(h('p', { class: 'muted' }, 'Add a calendar first (Scenes page, "Calendar and special days").'));
    else {
      out.push(row('Which?', evs.map(n => [n, n]).concat([['__date', 'a date …']]), 'ev'));
      if (T.ev && T.ev !== '__date') out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'special_day', name: T.ev }) }, 'Add condition')));
      if (T.ev === '__date') { const m = h('input', { type: 'number', min: 1, max: 12, value: 1, style: 'width:4em', id: pre + '-m' }), d = h('input', { type: 'number', min: 1, max: 31, value: 1, style: 'width:4em', id: pre + '-d' });
        out.push(h('div', { class: 'tools' }, 'month ', m, ' day ', d, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'date', month: +m.value, day: +d.value }) }, 'Add condition'))); }
    }
  }
  if (k === 'lights') { out.push(row('Which?', [['lights_on_nights', 'Nights the lights stayed on'], ['lights_off_nights', 'Nights the lights were turned off']], 'lt')); if (T.lt) { out.push(during()); if (T.during) out.push(...amount(T.lt, 15)); } }
  if (k === 'now') {
    out.push(row('Which?', [['hunger_hearts', 'Hunger hearts'], ['happy_hearts', 'Happy hearts'], ['poop_on_screen', 'Poop on screen'], ['sick_now', 'Sick'], ['sound_off', 'Sound off'], ['egg', 'Which egg it hatched from']], 'now'));
    if (['hunger_hearts', 'happy_hearts', 'discipline_meter', 'poop_on_screen'].includes(T.now)) out.push(...amount(T.now, 4, {}));
    if (T.now === 'sick_now' || T.now === 'sound_off') { out.push(row('', [['yes', 'Yes'], ['no', 'No']], 'yn')); if (T.yn) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: T.now, value: T.yn === 'yes' }) }, 'Add condition'))); }
    if (T.now === 'egg') { const ne = mod('eggs') ? mod('eggs').params.eggs.length : 2; out.push(row('', 'ABCD'.slice(0, ne).split('').map(x => [x, mod('eggs')?.params.eggs['ABCD'.indexOf(x)]?.name || `Egg ${x}`]), 'eg')); if (T.eg) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'egg', value: T.eg }) }, 'Add condition'))); }
  }
  if (k === 'prefers') {
    out.push(row('More …', [['snacks_over_meals', 'snacks than meals'], ['meals_over_snacks', 'meals than snacks'], ['snacks_over_games', 'snacks than games'], ['games_over_snacks', 'games than snacks'], ['meals_over_games', 'meals than games'], ['games_over_meals', 'games than meals']], 'pf'));
    if (T.pf) { out.push(row('Counted', [['this_stage', 'in this stage'], ['whole_life', 'in its whole life']], 'during')); if (T.during) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'prefers', value: T.pf, during: T.during }) }, 'Add condition'))); }
  }
  if (k === 'code') {
    const code = T.code || '';
    out.push(h('div', { class: 'treerow' }, h('span', { class: 'muted' }, 'Press: '), ['A', 'B', 'C'].map(x => h('button', { 'data-v': x, onclick: () => { if (code.length < 8) { T.code = code + x; render(); } } }, x)),
      h('span', { class: 'mono', id: pre + '-code', style: 'min-width:8em;font-size:16px;letter-spacing:.2em' }, code || '—'), h('button', { onclick: () => { T.code = code.slice(0, -1); render(); } }, '⌫')));
    out.push(h('p', { class: 'muted' }, 'A, B and C are the toy\'s three buttons, left to right. They still do their usual jobs while the code is pressed.'));
    if (code.length >= 2) { out.push(row('When', [['egg', 'before the egg hatches'], ['this_stage', 'in this stage'], ['whole_life', 'any time in its life']], 'during'));
      if (T.during) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'button_code', code, during: T.during }) }, 'Add condition'))); }
  }
  if (k === 'food') { out.push(row('Which?', [['meals', 'Meals eaten'], ['snacks', 'Snacks (candy) eaten']], 'food')); if (T.food) { out.push(during()); if (T.during) out.push(...amount(T.food, 255)); } }
  if (k === 'time') {
    out.push(row('When?', (opt.timed ? [] : [['day', 'Its evolution comes by day'], ['night', 'Its evolution comes at night (timer ran out while asleep)']]).concat([['hours', 'Between set hours']]), 'when'));
    if (T.when === 'day' || T.when === 'night') out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'evolves_at', value: T.when }) }, 'Add condition')));
    if (T.when === 'hours') {
      const hs = (key, v) => h('select', { onchange: e => { T[key] = +e.target.value; } }, [...Array(24).keys()].map(x => h('option', { value: x, selected: (T[key] ?? v) === x }, `${x}:00`)));
      out.push(h('div', { class: 'treerow' }, 'from ', hs('hf', 18), ' to ', hs('ht', 6), ' ', h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'hour', from: T.hf ?? 18, to: T.ht ?? 6 }) }, 'Add condition')));
    }
  }
  if (k === 'rare_meal') {
    out.push(row('', [['yes', 'It ate the rare meal'], ['no', 'It never ate it']], 'rm'));
    if (T.rm) out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => { done({ type: 'rare_meal', value: T.rm === 'yes' }); if (!secDesign().rare_meal) { SEC.rareOpen = true; toast('Set up the rare meal below: when it appears and what it looks like.'); } } }, 'Add condition')));
  }
  if (k === 'body') { out.push(row('Which?', [['weight', 'Weight'], ['age_days', 'Age (days)'], ['times_sick', 'Times sick']], 'body')); if (T.body) out.push(...amount(T.body, T.body === 'times_sick' ? 15 : 99, {})); }
  if (k === 'generations') {
    out.push(row('Which?', [['previous_pet', 'The previous pet was …'], ['generations_reached', 'Earlier pets that reached …'], ['streak', 'Pets in a row that reached …']], 'gen'));
    if (T.gen) {
      out.push(h('div', { class: 'treerow' }, h('span', { class: 'muted' }, 'Character '), h('select', { id: pre + '-genc', onchange: e => { T.gc = +e.target.value; render(); } }, charIdsAll().map(c => h('option', { value: c, selected: (T.gc ?? 11) === c }, nameOf(c))))));
      if (T.gen === 'previous_pet') out.push(h('div', { class: 'tools' }, h('button', { class: 'primary', id: pre + '-add', onclick: () => done({ type: 'previous_pet', character: T.gc ?? 11 }) }, 'Add condition')));
      else {
        out.push(...amount(T.gen, 15, { character: T.gc ?? 11 }));
      }
    }
  }
  return h('div', { class: 'condtree', id }, out);
}

// ------------------------------------------------------------------ the rare meal
function rarePanel() {
  const rm = secDesign().rare_meal;
  if (!rm && !SEC.rareOpen) return h('div', { class: 'secpanel' }, h('h3', {}, 'Rare meal'),
    h('p', { class: 'muted' }, 'A special meal that appears once in a life, always when the pet is hungry (on one of its hunger calls), for a set time. A secret can then depend on whether it was eaten.'),
    h('button', { id: 'rm-add', onclick: () => setDesign(q => { q.rare_meal = { from: [], conditions: [], hunger_call: { pick: 'nth', n: 1 }, minutes: 15 }; }) }, '+ Add a rare meal'));
  const R = rm || { from: [], conditions: [], hunger_call: { pick: 'nth', n: 1 }, minutes: 15 };
  const setR = fn => setDesign(q => { q.rare_meal = q.rare_meal || R; fn(q.rare_meal); });
  const hc = R.hunger_call || { pick: 'nth', n: 1 };
  const pics = R.pictures || RARE_DEFAULT;
  gfxTarget({ sizes: [{ w: 8, h: 8, label: 'rare meal picture ' + (SEC.pic + 1), apply: rows => setR(q => { const P = (q.pictures || RARE_DEFAULT).map(x => x.slice()); P[SEC.pic] = rows; q.pictures = P; }) },
    { w: 35, h: 8, label: 'all four rare meal pictures', apply: rows => setR(q => { q.pictures = [0, 1, 2, 3].map(k => rows.map(r => r.slice(9 * k, 9 * k + 8))); }) }] });
  const ed = h('div', { class: 'picgrid' }, pics.map((p, k) => {
    const cv = h('canvas', { width: 8 * 12, height: 8 * 12, class: 'pix' + (SEC.pic === k ? ' on' : ''), title: ['whole', 'first bite', 'second bite', 'last bite'][k] });
    const g = cv.getContext('2d'); const paint = () => { for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = p[y][x] === '#' ? '#222' : '#e8ecd8'; g.fillRect(x * 12, y * 12, 11, 11); } };
    paint();
    cv.onclick = e => { SEC.pic = k; const r = cv.getBoundingClientRect(); const x = Math.floor((e.clientX - r.left) / (r.width / 8)), y = Math.floor((e.clientY - r.top) / (r.height / 8));
      setR(q => { const P = (q.pictures || RARE_DEFAULT).map(a => a.slice()); const row = P[k][y].split(''); row[x] = row[x] === '#' ? '.' : '#'; P[k][y] = row.join(''); q.pictures = P; }); };
    return h('div', {}, cv, h('div', { class: 'muted', style: 'font-size:12px' }, ['whole', '1st bite', '2nd bite', 'last bite'][k]));
  }));
  return h('div', { class: 'secpanel', id: 'rm-panel' }, h('h3', {}, 'Rare meal'),
    h('p', { class: 'muted' }, 'It replaces the meal for a while, once per life, starting on a hunger call (so the pet is always hungry when it appears). It looks like the pictures below while it is eaten.'),
    h('p', {}, h('b', {}, 'Who can get it: '), h('span', { class: 'muted' }, R.from.length ? '' : 'any character (pick some to limit it)')),
    h('div', { class: 'secgrid' }, charIdsAll().map(c => charCard(c, { on: R.from.includes(c), onclick: () => setR(q => { q.from = q.from.includes(c) ? q.from.filter(f => f !== c) : q.from.concat(c); }) }))),
    h('p', {}, h('b', {}, 'When: '),
      h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'rm-when', checked: hc.pick === 'nth', onchange: () => setR(q => { q.hunger_call = { pick: 'nth', n: 1 }; }) }), ' on hunger call number ',
        h('input', { type: 'number', min: 1, max: 15, value: hc.n || 1, style: 'width:4em', disabled: hc.pick !== 'nth', onchange: e => setR(q => { q.hunger_call = { pick: 'nth', n: +e.target.value }; }) })),
      h('label', { class: 'radio' }, h('input', { type: 'radio', name: 'rm-when', checked: hc.pick === 'random', onchange: () => setR(q => { q.hunger_call = { pick: 'random', of: 3 }; }) }), ' on one of the first ',
        h('select', { disabled: hc.pick !== 'random', onchange: e => setR(q => { q.hunger_call = { pick: 'random', of: +e.target.value }; }) }, [1, 2, 3, 4].map(n => h('option', { value: n, selected: hc.of === n }, String(n)))), ' hunger calls, picked at random (it always comes)')),
    h('p', { class: 'muted' }, 'If the conditions do not hold on that call, it comes on the next hunger call where they do.'),
    h('p', {}, h('b', {}, 'For '), h('input', { type: 'number', id: 'rm-min', min: 1, max: 255, value: R.minutes || 15, style: 'width:5em', onchange: e => setR(q => { q.minutes = +e.target.value; }) }), ' minutes, then it is gone for good.'),
    h('p', {}, h('b', {}, 'Only if: ')), condChips(R.conditions || [], i => setR(q => q.conditions.splice(i, 1))),
    condTree(c => setR(q => { q.conditions = (q.conditions || []).concat(c); }), { timed: true, secret: false, id: 'rm-tree' }),
    h('p', {}, h('b', {}, 'How it looks '), h('span', { class: 'muted' }, '(click the squares; 8 × 8, drawn where the meal is)')), ed,
    h('div', { class: 'tools' }, h('button', { onclick: () => setR(q => { delete q.pictures; }) }, 'Default pictures'),
      h('button', { id: 'rm-remove', onclick: () => { SEC.rareOpen = false; setDesign(q => { q.rare_meal = null; q.secrets.forEach(s => s.conditions = (s.conditions || []).filter(c => c.type !== 'rare_meal')); }); } }, 'Remove the rare meal')));
}
const RARE_DEFAULT = [
  ['...##...', '....#...', '.######.', '########', '##.#####', '########', '.######.', '..####..'],
  ['...##...', '....#...', '.####...', '#####...', '##.###..', '########', '.######.', '..####..'],
  ['........', '........', '........', '####....', '##.##...', '#####...', '.####...', '..###...'],
  ['........', '........', '........', '........', '........', '##......', '.##.....', '..#.....']];

function limitsBox() {
  return h('details', { class: 'secpanel limits', id: 'sec-limits' }, h('summary', {}, 'Limits (what the toy can hold)'),
    h('ul', {},
      h('li', {}, 'Up to 12 secrets in one design; the first whose conditions hold wins.'),
      h('li', {}, 'Counts per stage go up to 15 (mistakes, nights with the lights on); meals and snacks up to 255.'),
      h('li', {}, 'A timed secret: up to 4095 minutes after hatching (about 68 hours).'),
      h('li', {}, 'The rare meal: one per design, a window of 1-255 minutes; its pictures replace the meal\'s while it is eaten.'),
      h('li', {}, 'Earlier generations: the toy keeps 6 values through the reset after a death (the previous pet, and counts for up to 5 characters). A new battery starts them afresh.'),
      h('li', {}, 'Button codes: 2-8 presses of A, B and C, up to the toy\'s room; presses made while a screen is busy count once (as the toy sees them).'),
      h('li', {}, 'Hearts are read in whole hearts (0-4); discipline in quarters (0, 25, 50, 75, 100%).'),
      h('li', {}, 'Not yet: the rare meal on two-egg ROMs; games won (each game rewards in its own way).'),
      h('li', {}, 'Needs the 16 KB target (set automatically).')));
}

// ---- watch a secret happen: build if needed, then a scripted emulator run that meets its conditions by itself
async function watchSecret(i) {
  SEC.watching = i; SEC.watch = null; render();
  try {
    if (!S.build?.ok || !S.buildJob) {
      const proj = JSON.parse(JSON.stringify(S.project)); proj.name = proj.name || S.name || 'untitled';
      const { job } = await api('build', { project: proj, check: false }); const j = await waitJob(job);
      if (j.status !== 'done') { SEC.watch = { i, error: 'The project does not build yet: ' + (j.problem?.title || j.error) }; return; }
      S.buildJob = job; S.build = j.result;
    }
    const r = await api('secrets/watch', { job: S.buildJob, index: i }); const j = await waitJob(r.job);
    SEC.watch = j.status === 'done' ? { i, plan: r.plan, run: j.result } : { i, error: j.error };
  } catch (e) { SEC.watch = { i, error: e.message }; }
  finally { SEC.watching = null; render(); }
}
function watchResult(w) {
  if (w.error) return h('div', { class: 'note bad', style: 'grid-column:1/-1' }, w.error);
  const last = w.run.ram[w.run.ram.length - 1], got = last ? last.character : null;
  const seen = []; for (const r of w.run.ram) if (r.character && r.character !== seen[seen.length - 1]) seen.push(r.character);
  const line = w.plan.line || [w.plan.expect], along = line.every((c, k) => seen.indexOf(c) >= 0 && (k === 0 || seen.indexOf(c) > seen.indexOf(line[k - 1])));
  const ok = got === w.plan.expect && along;
  return h('div', { class: 'secwatch', style: 'grid-column:1/-1' },
    h('div', { class: 'note ' + (ok ? 'ok' : 'bad') }, ok ? (line.length > 1 ? `It works: the pet went ${line.map(charName).join(' → ')}, one step per evolution.` : `It works: at the end of the run the pet is ${charName(got)}.`) : `The secret did not appear: the pet ended as ${got == null ? '?' : charName(got)}. The steps below are what the run set up; check the conditions, or that nothing earlier in the list takes the pet first.`),
    h('details', { open: !ok }, h('summary', {}, 'What the run did (times are seconds of pet time)'),
      h('ul', {}, w.plan.steps.map(t => h('li', {}, t))),
      h('p', { class: 'muted' }, 'It sets the counters (meals, games, mistakes …) straight in memory rather than doing each action, then makes the pet evolve; button codes are really pressed. The counting of each action is tested separately.')),
    player(w.run));
}

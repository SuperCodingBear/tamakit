'use strict';
/* Visual editors (M12): tables, menus and minigames. They write exactly the project data the JSON views write;
   the JSON stays one click away on each tab. Uses h, S, api, commit, mod, ensureMod, dropModIfEmpty, base, family,
   lcdCanvas, paintLcd, toast, dialog and render from app.js. */

const STATE_NAMES = { 0: 'egg / none', 1: 'walk', 2: 'eat', 3: 'sleep', 4: 'poop', 5: 'play', 6: 'no', 7: 'happy', 8: 'angry', 9: 'sick', 10: 'dying' };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const hex2 = n => n.toString(16).toUpperCase().padStart(2, '0');
const hexKeys = o => Object.keys(o).sort((a, b) => parseInt(a, 16) - parseInt(b, 16));
const charName = c => (c >= 12 && typeof charInfo === 'function' && S.roster ? charInfo(c).name : S.roster?.[c]?.name) || `character ${c}`;
const charIds = () => Array.from({ length: 12 }, (_, c) => c).concat(NEWCH.filter(c => typeof newSpec === 'function' && newSpec(c)));

async function edInfo() {
  if (!S.ed || S.ed.base !== base()) S.ed = await api('editor?base=' + encodeURIComponent(base()));
  return S.ed;
}
async function stockTable(name) {
  S.stockTables = S.stockTables || {}; const k = base() + '/' + name;
  if (!S.stockTables[k]) S.stockTables[k] = await api(`table?base=${encodeURIComponent(base())}&name=${name}`);
  return S.stockTables[k];
}
function glyphCanvas(ed, id, scale = 3) {               // a stock small graphic (00-3F); FF and others: blank
  const g = ed.glyphs[typeof id === 'number' ? hex2(id) : String(id).toUpperCase()];
  return lcdCanvas(g || Array(8).fill('........'), scale, 8, 8);
}
function pickGlyph(ed, current) {                       // palette dialog: one of the 64 small graphics, or blank
  return new Promise(res => {
    let chosen = null;
    const cell = (id, cv) => h('div', { class: 'gl' + (id === current ? ' on' : ''), title: id === 255 ? 'blank (FF)' : hex2(id), onclick: () => { chosen = id; $('#dlg').close('ok'); } }, cv);
    const grid = h('div', { class: 'glyphs' }, cell(255, lcdCanvas(Array(8).fill('........'), 4, 8, 8)),
      hexKeys(ed.glyphs).filter(k => !(ed.reserved_glyphs || []).includes(k)).map(k => cell(parseInt(k, 16), glyphCanvas(ed, k, 4))));
    dialog(h('div', {}, h('h3', { style: 'margin-top:0' }, 'Pick a small graphic'), grid), [['Cancel', 'no']]).then(() => res(chosen));
  });
}
function statusLine() { return h('div', { class: 'status muted', id: 'edstatus' }, ''); }
function setStatus(ok, text) { if (!ok) clearTimeout(tcheckT); const e = $('#edstatus'); if (e) { e.className = 'status ' + (ok ? 'ok' : 'err'); e.textContent = text; } }
function jsonSwitch(key) {
  S.json = S.json || {};
  return h('div', { class: 'mode small-mode', role: 'group' },
    h('button', { class: S.json[key] ? '' : 'on', onclick: () => { S.json[key] = false; render(); } }, 'Visual'),
    h('button', { class: S.json[key] ? 'on' : '', onclick: () => { S.json[key] = true; render(); } }, 'JSON'));
}

// ================================================================== tables
const TABLES = [['settings', 'Settings'], ['evolution', 'Evolution'], ['char_state', 'Poses by state'], ['behaviour', 'Moves by state'],
  ['movement', 'Movement steps'], ['animation', 'Animation steps'], ['overlays', 'Overlay steps'], ['texts', 'Texts'], ['glyphs', 'Small graphics']];
let tcheckT = null;
function tableData(name, stock) { return mod('tables')?.params?.[name] || stock; }
// characters 12-15 (added in Characters) have their settings, poses by state and moves by state in the roster
// module, not in the game's tables: the editors show them as rows like any other, and their edits go back there
const NEW_ROW_TABLES = ['settings', 'char_state', 'behaviour'];
const newIds = () => (typeof NEWCH !== 'undefined' ? NEWCH.filter(c => newSpec(c)) : []);
function withNewRows(name, data, stock) {
  if (!NEW_ROW_TABLES.includes(name) || !newIds().length) return [data, stock];
  const d = clone(data), st = clone(stock);
  for (const c of newIds()) {
    const sp = newSpec(c), src = sp.copy_of ?? 7, k = c.toString(16).toUpperCase();
    if (name === 'settings') {
      const row = r => { let x = r.characters.find(y => y.character === src); if (x?.same_as != null) x = r.characters.find(y => y.character === x.same_as); return x; };
      const from = row(stock); const mine = Object.assign({}, from, sp.settings || {}, { character: c }); delete mine.same_as;
      d.characters.push(mine); st.characters.push(Object.assign({}, from, { character: c }));
    } else {
      const srcRow = stock.grid[src.toString(16).toUpperCase()]; const keys = Object.keys(srcRow);
      const cells = sp[name]; d.grid[k] = Object.fromEntries(keys.map((s2, i) => [s2, cells ? cells[parseInt(s2, 16)] : srcRow[s2]]));
      st.grid[k] = clone(srcRow);
    }
  }
  return [d, st];
}
function splitNewRows(name, data, stock) {
  if (!NEW_ROW_TABLES.includes(name)) return [data, stock, {}];
  const d = clone(data), st = clone(stock), mine = {};
  if (name === 'settings') {
    for (const r of d.characters.filter(r => r.character >= 12)) { const x = Object.assign({}, r); delete x.character; mine[r.character] = x; }
    d.characters = d.characters.filter(r => r.character < 12); st.characters = st.characters.filter(r => r.character < 12);
  } else for (const k of Object.keys(d.grid)) if (parseInt(k, 16) >= 12) {
    mine[parseInt(k, 16)] = Array.from({ length: 16 }, (_, i) => d.grid[k][i.toString(16).toUpperCase()] ?? '00'); delete d.grid[k]; delete st.grid[k];
  }
  return [d, st, mine];
}
// wide tables are shown 4 columns at a time (the last page has what is left): no sideways scrolling
function pager(key, items, label) {
  S.tpage = S.tpage || {}; const pages = []; for (let i = 0; i < items.length; i += 4) pages.push(items.slice(i, i + 4));
  const at = Math.min(S.tpage[key] || 0, pages.length - 1);
  const go = k => { S.tpage[key] = k; render(); };
  const bar = h('div', { class: 'tools pager' }, h('button', { class: 'small', disabled: at === 0, onclick: () => go(at - 1) }, '◀'),
    pages.map((pg, k) => h('button', { class: k === at ? 'on' : '', title: pg.map(label).join(', '), onclick: () => go(k) }, `${label(pg[0])} … ${label(pg[pg.length - 1])}`)),
    h('button', { class: 'small', disabled: at === pages.length - 1, onclick: () => go(at + 1) }, '▶'));
  return [bar, pages[at] || []];
}
// rows of Poses by state / Moves by state that follow another character's row (project.shared[table][char] = source)
const sharedOf = name => S.project?.shared?.[name] || {};
function applyShared(name, data) {
  for (const [c, src] of Object.entries(sharedOf(name))) if (data.grid?.[c] && data.grid[src]) data.grid[c] = clone(data.grid[src]);
}
function putTable(name, data0, stock0, structural) {
  if (data0.grid) applyShared(name, data0);
  const [data, stock, mine] = splitNewRows(name, data0, stock0);
  commit(p => {
    const ros = p.modules.find(x => x.use === 'roster');
    for (const [c, v] of Object.entries(mine)) { const sp = ros?.params?.[rosterKey(Number(c))]?.[Number(c).toString(16).toUpperCase()]; if (sp) sp[name] = v; }
    if (same(data, stock)) { const t = p.modules.find(x => x.use === 'tables'); if (t) { delete t.params[name]; dropModIfEmpty(p, 'tables', m => !Object.keys(m.params).length); } }
    else ensureMod(p, 'tables', {}).params[name] = clone(data);
  }, !structural);
  checkTable(name, data);
}
function checkTable(name, data) {
  clearTimeout(tcheckT);
  const timer = tcheckT = setTimeout(async () => {
    const r = await api('table/check', { base: base(), name, data, egg_modules: name==='evolution'?eggModules():undefined });
    if(timer!==tcheckT)return;
    if (name === 'evolution') {
      const before = JSON.stringify(EVO_LAYOUT); EVO_LAYOUT = r.layout || null;
      setStatus(r.ok, r.ok ? (r.layout && !r.layout.fits ? 'Fits once the build gives the table more room (see above).' : r.changed ? `Fits: ${r.changed} word${r.changed > 1 ? 's' : ''} of the ROM change.` : 'Same as the original.') : 'Not yet: the rows marked ✗ say why.');
      if (before !== JSON.stringify(EVO_LAYOUT) && S.table === 'evolution') render();
      return;
    }
    setStatus(r.ok, r.ok ? (r.changed ? `Fits: ${r.changed} word${r.changed > 1 ? 's' : ''} of the ROM change.` : 'Same as the original.') : r.error);
  }, 250);
}
function tablesView() {
  S.table = S.table || 'settings';
  const tm = mod('tables');
  const out = [h('div', { class: 'tools', style: 'justify-content:space-between' }, h('h2', { style: 'margin:0' }, 'Tables'), jsonSwitch('tables')),
    h('p', { class: 'lead' }, 'The game’s own data, decoded. Only what you change is written; a change that does not fit is refused with the room there is. A dot marks edited tables.'),
    h('div', { class: 'tools' }, TABLES.map(([n, t]) => h('button', { class: S.table === n ? 'on' : '', onclick: () => { S.table = n; render(); } }, t + (tm?.params?.[n] ? ' ●' : ''))))];
  if (NEW_ROW_TABLES.includes(S.table) && newIds().some(variantSpec)) out.push(eggEditor(null));
  if (S.json?.tables) return out.concat(tablesJsonView());
  const box = h('div', {}, h('span', { class: 'spinner' }));
  const cached = S.ed && S.ed.base === base() && S.stockTables?.[base() + '/' + S.table];
  (cached ? { then: f => { try { f([S.ed, cached]); } catch (err) { box.replaceChildren(h('div', { class: 'note bad' }, err.message)); } return { catch: () => {} }; } }
          : Promise.all([edInfo(), stockTable(S.table)])).then(([ed, stock]) => {
    const [data, stockR] = withNewRows(S.table, clone(tableData(S.table, stock)), stock);
    box.replaceChildren(...[statusLine(), ...TABLE_EDITORS[S.table](ed, data, stockR),
      NEW_ROW_TABLES.includes(S.table) && newIds().length ? h('p', { class: 'muted' }, `New characters (${newIds().map(c => charName(c)).join(', ')}) are in this table too: their rows start as a copy of the character they were made from.`) : null,
      tm?.params?.[S.table] ? h('div', { class: 'tools' }, h('button', { onclick: () => putTable(S.table, stock, stock, true) }, 'This table back to the original')) : null].filter(Boolean));
    if (tm?.params?.[S.table] || S.table === 'evolution') checkTable(S.table, splitNewRows(S.table, data, stockR)[0]);
  }).catch(e => box.replaceChildren(h('div', { class: 'note bad' }, e.message)));
  out.push(box);
  if (['char_state', 'behaviour'].includes(S.table)) out.push(daytimeCard());
  return out;
}
// ------------------------------------------------------------------ evolution: who is on which branch, in words
// A branch is a list of rules the pet is on. The same character can be on two branches (P2's Tongaritchi after a
// child with many discipline mistakes, or with few): those are told apart as "Tongaritchi 1" / "Tongaritchi 2", with
// the mistakes that lead there.
function ruleWhen(es, k) {          // when rule k of a branch is the one taken: its minimums, minus what the rules above take
  const e = es[k]; let careLo = e.min_care_mistakes, discLo = e.min_discipline_mistakes, careHi = null, discHi = null;
  for (const q of es.slice(0, k)) {
    if (q.min_care_mistakes <= careLo && q.min_discipline_mistakes > discLo) discHi = Math.min(discHi ?? 99, q.min_discipline_mistakes);
    else if (q.min_discipline_mistakes <= discLo && q.min_care_mistakes > careLo) careHi = Math.min(careHi ?? 99, q.min_care_mistakes);
  }
  const part = (lo, hi, what) => hi != null && hi - 1 <= lo ? (hi - 1 === lo ? `${lo} ${what}` : null)
    : hi != null ? (lo ? `${lo}-${hi - 1} ${what}` : `fewer than ${hi} ${what}`) : lo ? `${lo}+ ${what}` : null;
  return [part(careLo, careHi, 'care mistakes'), part(discLo, discHi, 'discipline mistakes')].filter(Boolean).join(', ') || 'any number of mistakes';
}
function branchInfo(evo, name = charName) {
  const info = {}; const by = {};
  for (const b of evo.branches) info[b.branch] = { chars: b.branch === 0 ? [1] : [], ways: b.branch === 0 ? ['hatching'] : [] };
  for (const b of evo.branches) (b.entries || []).forEach((e, k) => {
    if (e.next_branch === 15 || !info[e.next_branch]) return;
    const to = info[e.next_branch]; if (!to.chars.includes(e.character)) to.chars.push(e.character);
    to.ways.push(`from branch ${b.branch} with ${ruleWhen(b.entries, k)}`);
  });
  for (const [k, v] of Object.entries(info)) for (const c of v.chars) (by[c] = by[c] || []).push(+k);
  for (const [k, v] of Object.entries(info)) {
    v.label = v.chars.map(c => by[c].length > 1 ? `${name(c)} ${by[c].indexOf(+k) + 1}` : name(c)).join(' / ') || (k == 0 ? name(1) : 'no one yet');
    v.why = v.ways.join('; ');
  }
  return info;          // {branch: {chars, label: "Tongaritchi 2", why: "from branch 1 with 3+ care mistakes, ..."}}
}
// a secret's "grows out of" in the same words: a character, or one character on one branch
function fromLabel(f, evo) {
  if (typeof f !== 'object') return charName(f);
  const bi = evo ? branchInfo(evo)[f.branch] : null;
  return bi && bi.chars.length ? bi.label : `${charName(f.character)} (branch ${f.branch})`;
}

let EVO_LAYOUT = null;
function evolutionEditor(ed, data, stock) {
  const info = branchInfo(data); const sec = (mod('secrets')?.params?.secrets) || [];
  const charSel = (v, on) => h('select', { onchange: e => on(Number(e.target.value)) }, charIds().concat(charIds().includes(v) ? [] : [v]).map(c => h('option', { value: c, selected: c === v }, `${c.toString(16).toUpperCase()} ${charName(c)}`)));
  const brSel = (v, on) => h('select', { onchange: e => on(Number(e.target.value)) }, data.branches.map(b => h('option', { value: b.branch, selected: b.branch === v }, `branch ${b.branch}: ${info[b.branch].label}`)), h('option', { value: 15, selected: v === 15 }, 'final (no more evolving)'));
  const num = (v, on) => { const i = h('input', { type: 'number', min: 0, max: 15, value: v, style: 'width:60px' }); i.onchange = () => { const n = Number(i.value); if (n >= 0 && n <= 15) on(n); else i.value = v; }; return i; };
  const put = structural => { putTable('evolution', data, stock, structural); };
  const L = EVO_LAYOUT;
  const routes=L?.routes||[];
  const legacy=data.branches.find(b=>b.branch===5)?.entries;
  const oldFriends=legacy?.length===6&&legacy.every((r,i)=>
    r.character===[15,14,13,12,10,9][i]&&r.next_branch===15&&
    r.min_care_mistakes===[4,3,2,1,0,0][i]&&r.min_discipline_mistakes===(i===4?6:0));
  const upgrade=oldFriends?h('div',{class:'note',id:'legacy-friends'},
    'Earlier four-character preset detected. Use care counts 3, 4, 5 and 6+ with at least 7 discipline mistakes. Only the four custom rules on branch 5 will change. ',
    h('button',{id:'fix-friends',onclick:()=>{
      for(const r of legacy.slice(0,4)){r.min_care_mistakes=r.character-9;r.min_discipline_mistakes=7}
      put(true);
    }},'Update four thresholds')):null;
  const probsOf = b => (L?.branches || []).find(x => x.branch === b)?.problems || [];
  const ruleProb = (b, k) => probsOf(b).filter(p => p.startsWith(`rule ${k + 1} `));
  const branchProb = b => probsOf(b).filter(p => !/^rule \d+ /.test(p));
  const meter = L ? h('div', { class: 'note ' + (L.problems?.length ? 'bad' : L.fits ? 'ok' : 'warn'), id: 'evo-room' },
      h('b', {}, `${L.need / 2} rules`), ` in ${data.branches.length} branches. The game's own table holds ${L.room / 2} rules (all ${stock.branches.reduce((n, b) => n + (b.entries || []).length, 0)} of the original game's use it). `,
      L.problems?.length ? h('span', {}, h('b', {}, 'Fix the rows marked ✗ first.')) : L.fits ? 'Everything fits in the table.'
        : `More than that: the build gives the table more room, using about ${L.moved_words - L.room} words of the main code area (see Room in the sidebar for what is left).`) : null;
  const secretRows = b => {
    const mine = sec.map((s, i) => [s, i]).filter(([s]) => (s.from || []).some(f => typeof f === 'object' ? f.branch === b.branch : info[b.branch].chars.includes(f)));
    if (!mine.length) return null;
    return h('div', { class: 'evo-secrets' }, h('div', { class: 'muted' }, 'Checked before these rules (from Secret characters):'),
      mine.map(([s, i]) => h('div', { class: 'evo-secret' }, '★ ', h('b', {}, s.name || `secret ${i + 1}`), ` → ${charName(s.character)} when its conditions hold`,
        h('a', { onclick: () => { if (S.mode === 'advanced') S.tab = 'secrets'; else S.step = 'secrets'; render(); } }, ' edit')))); };
  const rows = b => (b.entries || []).map((e, k) => {
    const rp = ruleProb(b.branch, k);
    const issue=routes.find(x=>x.branch===b.branch&&(x.rule===k+1||x.rule==null));
    return h('tr', { class: rp.length ? 'bad' : '' },
      h('td', { class: 'mark', title: rp.join(' ') || issue?.message || 'No table conflict detected' }, rp.length ? '✗' : issue ? (issue.stock?'ⓘ':'⚠') : '✓'),
      h('td', {}, num(e.min_care_mistakes, v => { e.min_care_mistakes = v; put(true); })),
      h('td', {}, num(e.min_discipline_mistakes, v => { e.min_discipline_mistakes = v; put(true); })),
      h('td', {}, charSel(e.character, v => { e.character = v; put(true); })),
      h('td', {}, S.roster && (e.character < 12 || newSpec(e.character)) ? lcdCanvas(framesOf(e.character)[0], 2) : null),
      h('td', {}, brSel(e.next_branch, v => { e.next_branch = v; put(true); })),
      h('td', { class: 'muted small' }, rp.length ? rp.map(x => x.replace(/^rule \d+ /, '')).join(' ') : issue?.message||`taken with ${ruleWhen(b.entries, k)}`),
      h('td', {}, h('button', { class: 'small', title: 'Up', onclick: () => { if (k) { [b.entries[k - 1], b.entries[k]] = [b.entries[k], b.entries[k - 1]]; put(true); } } }, '↑'),
        h('button', { class: 'small', title: 'Remove', onclick: () => { if (b.entries.length > 1) { b.entries.splice(k, 1); put(true); } else setStatus(false, 'a branch needs at least one rule'); } }, '✕')));
  });
  return [
    h('details', { class: 'howto', open: !S.evoHowSeen }, h('summary', { onclick: () => { S.evoHowSeen = true; } }, 'How the evolution table works'),
      h('ul', {},
        h('li', {}, 'Every pet is on a ', h('b', {}, 'branch'), '. The baby is on branch 0. Each rule that the pet takes says which character it becomes and which branch it is on next.'),
        h('li', {}, 'When the pet evolves, the game reads the rules of its branch ', h('b', {}, 'from the top'), ' and takes the first one whose minimums it has reached: care mistakes and discipline mistakes made so far in its life.'),
        h('li', {}, 'So put the strictest rules (most mistakes) first, and end every branch with a rule for 0 and 0: the game has no "nothing matched" case.'),
        h('li', {}, 'The same character can be on two branches (for example Tongaritchi 1 and Tongaritchi 2): it looks the same, but it evolves by different rules. The labels say how each is reached.'),
        h('li', {}, `Room: the game's own table holds 21 rules, and the original game uses all of them. More rules (or a new branch) still work: the build gives the table more room from the main code area, which is shown under Room in the sidebar. A branch can hold at most 6 rules (the game copies a branch into a small memory space to read it).`),
        h('li', {}, 'Secret characters are checked before the table, when their conditions hold; they are listed under the branch they take over (edit them in Secret characters).'))),
    meter,routeWarnings(routes),upgrade,
    h('p',{class:'muted'},'This check follows hatch branches, rule order and both lifetime counters. It does not simulate survival or secret events. ⓘ marks an inherited stock conflict.'),
    ...data.branches.map(b => h('div', { class: 'panel evo-branch' + (probsOf(b.branch).length ? ' bad' : ''), style: 'margin:10px 0', id: `evo-b${b.branch}` },
      h('div', { class: 'evo-head' }, h('b', {}, `Branch ${b.branch}: ${info[b.branch].label}`),
        h('span', { class: 'muted' }, ` · ${(b.entries || []).length} of 6 rules${info[b.branch].why ? ' · reached ' + info[b.branch].why : ''}`)),
      branchProb(b.branch).length ? h('div', { class: 'note bad' }, branchProb(b.branch).join(' ')) : null,
      b.same_as != null ? h('div', { class: 'muted' }, `uses the rules of branch ${b.same_as}`) :
      h('table', { class: 'grid evo' }, h('tr', {}, h('th', {}, ''), h('th', {}, 'care mistakes ≥'), h('th', {}, 'discipline mistakes ≥'), h('th', {}, 'becomes'), h('th', {}, ''), h('th', {}, 'then on'), h('th', {}, ''), h('th', {}, '')),
        rows(b)),
      b.same_as == null ? h('div', { class: 'tools' }, h('button', { class: 'small', disabled: (b.entries || []).length >= 6, title: (b.entries || []).length >= 6 ? 'a branch holds 6 rules' : '',
        onclick: () => { const last = b.entries[b.entries.length - 1]; b.entries.splice(b.entries.length - 1, 0, Object.assign(clone(last), { min_care_mistakes: 1 })); put(true); } }, '+ rule')) : null,
      secretRows(b))),
    h('div', { class: 'tools' }, h('button', { id: 'evo-new-branch', disabled: data.branches.length >= 15, onclick: () => {
      const n = data.branches.length; data.branches.push({ branch: n, entries: [{ min_care_mistakes: 0, min_discipline_mistakes: 0, next_branch: 15, character: 5 }] }); put(true);
      toast(`Branch ${n} added. Point a rule at it ("then on: branch ${n}") so a pet can get there.`); } }, '+ new branch'),
      h('span', { class: 'muted' }, 'a new line for a character to follow: point a rule of another branch at it'))];
}

const TABLE_EDITORS = {
  settings(ed, data, stock) {
    const fams = family(); const F = Object.keys(ed.settings_fields).filter(k => k !== 'unused' && !(fams === 'P2' && k.endsWith('_P1')));
    const label = k => k.replace(/_P1$/, '').replace(/_min$/, ' (min)').replace(/_/g, ' ');
    const [bar, cols] = pager('settings', F, label);
    const owners = data.characters.filter(r => r.same_as == null && r.character < 12).map(r => r.character);
    const shareSel = r => {
      const c = r.character; if (c >= 12) return h('em', { class: 'muted', title: 'added characters keep their own settings' }, 'own');
      const users = data.characters.filter(x => x.same_as === c).map(x => charName(x.character));
      return h('select', { title: 'Share another character\'s settings: the ROM keeps one copy for both, and editing either changes both', onchange: ev => {
        const v = ev.target.value;
        if (v === 'own') { const src = data.characters.find(x => x.character === r.same_as); Object.assign(r, clone(src), { character: c }); delete r.same_as; }
        else {
          if (users.length) { setStatus(false, `${users.join(', ')} use${users.length > 1 ? '' : 's'} ${charName(c)}'s settings: give ${users.length > 1 ? 'them' : 'it'} their own first.`); ev.target.value = r.same_as ?? 'own'; return; }
          for (const k of Object.keys(r)) if (k !== 'character') delete r[k]; r.same_as = Number(v);
        }
        putTable('settings', data, stock, true);
      } }, h('option', { value: 'own', selected: r.same_as == null }, 'own values'), owners.filter(o => o !== c).map(o => h('option', { value: o, selected: r.same_as === o }, 'same as ' + charName(o))));
    };
    const rows = data.characters.map(r => {
      const c = r.character, sr = stock.characters.find(x => x.character === c);
      const head = h('td', { class: 'who' }, S.roster ? lcdCanvas(framesOf(c)[0], 2) : null, h('span', {}, charName(c)), h('div', {}, shareSel(r)));
      if (r.same_as != null) return h('tr', {}, head, h('td', { colspan: cols.length, class: 'muted' }, `uses the settings of ${charName(r.same_as)}: one copy in the ROM for both (edit ${charName(r.same_as)} to change both)`));
      return h('tr', {}, head, cols.map(k => {
        const inp = h('input', { type: 'number', min: 0, max: ed.settings_fields[k].max, value: r[k], class: r[k] !== sr?.[k] ? 'changed' : '', title: `${label(k)} — original ${sr?.[k]}${k.endsWith('_hour') ? ' (255 = never)' : ''}` });
        inp.onchange = () => {
          const v = Number(inp.value); if (!Number.isInteger(v) || v < 0 || v > ed.settings_fields[k].max) { setStatus(false, `${label(k)}: 0-${ed.settings_fields[k].max}`); inp.value = r[k]; return; }
          r[k] = v; inp.className = v !== sr?.[k] ? 'changed' : ''; putTable('settings', data, stock);
        };
        return h('td', {}, inp);
      }));
    });
    return [bar, h('table', { class: 'grid settings' }, h('tr', {}, h('th', {}, ''), cols.map(k => h('th', {}, label(k)))), rows),
      h('p', { class: 'muted' }, 'Hours: 0-23, 255 = never. Weights are shown as on the screen. Bold cells differ from the original; hover for the original value.')];
  },
  evolution(ed, data, stock) { return evolutionEditor(ed, data, stock); },
  char_state(ed, data, stock) { return cellGrid(ed, data, stock, 'char_state', 'Each cell: the two poses a character shows in a state (pose A, low digit; pose B, high digit; the animation alternates them). Click a pose number to change it.', true); },
  behaviour(ed, data, stock) { return [mockPanel('behaviour'), defaultsGallery()].concat(cellGrid(ed, data, stock, 'behaviour', 'Each cell: the movement script (high digit, see Movement steps) and animation pattern (low digit, see Animation steps) a character uses in a state. Click a cell to show it on the screen above.', false)); },
  movement(ed, data, stock) { return [mockPanel('movement')].concat(stepTable(ed, data, stock, 'movement', [['hold', 'num', 15, 'frames to hold'], ['flags', 'num', 15, 'draw flags'], ['x', 'hex', 255, 'x (screen offset; even = absolute)']], 'Movement scripts move the pet across the screen. Each script starts at a step and runs down the list; a step with “then” jumps. Flags: 8 draw the top half, 4 the bottom half, 2 face the other way. x: even = where the pet\'s left edge is (2 per column, 10 = the middle); odd = move by that much (FB = 3 columns left).')); },
  animation(ed, data, stock) { return [mockPanel('animation'), defaultsGallery()].concat(stepTable(ed, data, stock, 'animation', [['hold', 'num', 15, 'frames to hold'], ['flags', 'num', 15, 'flags (2 pose B, 8 mirror)']], 'Animation patterns pick pose A or B and mirror over time. Flags: 2 = pose B, 8 = mirrored.')); },
  overlays(ed, data, stock) { return [mockPanel('overlays')].concat(stepTable(ed, data, stock, 'overlays', [['glyph', 'glyph', 255, 'graphic (low 6 bits; FF none)'], ['pos', 'hex', 255, 'screen position']], 'Overlays are the small graphics drawn beside the pet (sweat, sun, Z…). Position: 2 per column, add 80 for the lower half (30 = top, column 24).')); },
  texts(ed, data, stock) {
    return [h('p', { class: 'muted' }, 'Texts are rows of small graphics. Click a slot to pick another graphic. Each text keeps its length.'),
      ...Object.entries(data.strings).map(([at, ids]) => h('div', { class: 'tools', style: 'align-items:center' }, h('span', { class: 'mono muted', style: 'width:70px' }, at),
        ids.map((id, k) => h('div', { class: 'gl' + (id !== stock.strings[at][k] ? ' changed' : ''), title: id, onclick: async () => {
          const g = await pickGlyph(ed, parseInt(id, 16)); if (g == null) return; ids[k] = hex2(g); putTable('texts', data, stock, true);
        } }, glyphCanvas(ed, id, 4)))))];
  },
  glyphs(ed, data, stock) {
    S.glyph = S.glyph || '00';
    const cur = data.glyphs[S.glyph].map(r => r.split(''));
    const big = lcdCanvas(data.glyphs[S.glyph], 24); big.style.cursor = 'crosshair';
    gfxTarget({ sizes: [{ w: 8, h: 8, label: 'small graphic ' + S.glyph, apply: rows => { data.glyphs[S.glyph] = rows; putTable('glyphs', data, stock, true); render(); } }] });
    let paintV = null;
    const at = e => { const b = big.getBoundingClientRect(); return [Math.floor((e.clientX - b.left) / (b.width / 8)), Math.floor((e.clientY - b.top) / (b.height / 8))]; };
    const paint = e => { const [x, y] = at(e); if (x < 0 || y < 0 || x > 7 || y > 7) return; if (paintV == null) paintV = cur[y][x] === '#' ? '.' : '#'; cur[y][x] = paintV; paintLcd(big, cur.map(r => r.join('')), 24); };
    big.addEventListener('pointerdown', e => { paintV = null; big.setPointerCapture(e.pointerId); paint(e); });
    big.addEventListener('pointermove', e => { if (paintV != null) paint(e); });
    big.addEventListener('pointerup', () => { paintV = null; data.glyphs[S.glyph] = cur.map(r => r.join('')); putTable('glyphs', data, stock, true); });
    return [h('p', { class: 'muted' }, 'The 64 small 8 × 8 graphics: letters, icons, the arrow, overlays. Pick one, then click or drag to flip dots.'),
      h('div', { class: 'row' }, h('div', { class: 'glyphs' }, hexKeys(data.glyphs).filter(k => !(ed.reserved_glyphs || []).includes(k)).map(k => h('div', { class: 'gl' + (k === S.glyph ? ' on' : '') + (!same(data.glyphs[k], stock.glyphs[k]) ? ' changed' : ''), title: k, onclick: () => { S.glyph = k; render(); } }, lcdCanvas(data.glyphs[k], 4, 8, 8)))),
        h('div', { class: 'panel' }, h('div', { class: 'muted' }, `Graphic ${S.glyph}`), big,
          h('div', { class: 'tools' }, h('button', { onclick: () => { data.glyphs[S.glyph] = clone(stock.glyphs[S.glyph]); putTable('glyphs', data, stock, true); } }, 'Original')))) ];
  },
};
function cellGrid(ed, data, stock, name, lead, poses) {
  const chars = hexKeys(data.grid);
  const states = hexKeys(data.grid[chars[0]]);
  const cell = (c, s) => {
    const v = data.grid[c][s]; const ch = parseInt(c, 16);
    const nibSel = (k, title) => {
      const cur = parseInt(v[k === 'hi' ? 0 : 1], 16);
      return h('select', { title, class: 'nib', onchange: e => { const n = Number(e.target.value).toString(16).toUpperCase(); data.grid[c][s] = k === 'hi' ? n + v[1] : v[0] + n; putTable(name, data, stock, true); } },
        Array.from({ length: 16 }, (_, i) => h('option', { value: i, selected: i === cur }, i.toString(16).toUpperCase())));
    };
    const fr = poses ? (ch >= 12 ? framesOf(ch) : S.roster?.[ch]?.frames) : null;
    // every pose the same size (48 x 48), its letter and number under it
    const thumb = (k, letter) => { const i = parseInt(v[k], 16);
      return h('div', { class: 'posebox' }, fr && fr[i] ? lcdCanvas(fr[i], 3) : h('div', { class: 'poseempty' }, '—'), h('div', { class: 'poselbl' }, letter, ' ', nibSel(k === 1 ? 'lo' : 'hi', 'pose ' + letter))); };
    const pick = poses ? {} : { title: 'show on the screen above', onclick: e => { if (e.target.tagName === 'SELECT') return; S.mock = Object.assign(S.mock || {}, { char: ch, state: parseInt(s, 16) }); render(); } };
    return h('td', Object.assign({ class: (v !== stock.grid[c][s] ? 'changed' : '') + (!poses && S.mock && S.mock.char === ch && S.mock.state === parseInt(s, 16) ? ' sel' : '') }, pick), h('div', { class: 'cellv' },
      poses ? [thumb(1, 'A'), thumb(0, 'B')] : [nibSel('hi', 'movement script'), nibSel('lo', 'animation pattern')]));
  };
  const [bar, shown] = pager(name, states, s => STATE_NAMES[parseInt(s, 16)] || 'state ' + s);
  const sh = sharedOf(name);
  const shareSel = c => h('select', { title: 'Follow another character: its row is copied here and every later edit to it is too', onchange: ev => {
    const v = ev.target.value;
    commit(p => { p.shared = p.shared || {}; const m = p.shared[name] = p.shared[name] || {};
      if (v === 'own') delete m[c]; else { m[c] = v; for (const [k, s2] of Object.entries(m)) if (s2 === c) m[k] = v; }   // no chains
      if (!Object.keys(m).length) delete p.shared[name]; if (!Object.keys(p.shared).length) delete p.shared; }, true);
    if (v !== 'own') putTable(name, data, stock, true); else render();
  } }, h('option', { value: 'own', selected: !sh[c] }, 'own'), chars.filter(o => o !== c && !sh[o]).map(o => h('option', { value: o, selected: sh[c] === o }, 'same as ' + charName(parseInt(o, 16)))));
  return [h('p', { class: 'muted' }, lead), bar,
    h('table', { class: 'grid cells' }, h('tr', {}, h('th', {}, ''), shown.map(s => h('th', { title: 'state ' + s }, STATE_NAMES[parseInt(s, 16)] || 'state ' + s))),
      chars.map(c => h('tr', {}, h('td', { class: 'who' }, S.roster ? lcdCanvas(framesOf(parseInt(c, 16))[0], poses ? 3 : 2) : null, h('span', {}, charName(parseInt(c, 16))), h('div', {}, shareSel(c))),
        sh[c] ? h('td', { colspan: shown.length, class: 'muted' }, `follows ${charName(parseInt(sh[c], 16))}: edit that row to change both`) : shown.map(s => cell(c, s)))))];
}
function stepTable(ed, data, stock, name, cols, lead) {
  const n = data.steps.length;
  const stepSel = (v, on) => h('select', { onchange: e => on(Number(e.target.value)) }, data.steps.map((_, i) => h('option', { value: i, selected: i === v }, `step ${i}`)));
  const field = (st, [k, kind, max, title], i) => {
    if (kind === 'num') { const inp = h('input', { type: 'number', min: 0, max, value: st[k], style: 'width:58px', title }); inp.onchange = () => { const v = Number(inp.value); if (v >= 0 && v <= max) { st[k] = v; putTable(name, data, stock); } else inp.value = st[k]; }; return inp; }
    if (kind === 'glyph') {
      const id = parseInt(st[k], 16);
      return h('span', { class: 'gl', title: title + ': ' + st[k], onclick: async () => { const g = await pickGlyph(ed, id & 0x3F); if (g == null) return; st[k] = hex2(g === 255 ? 255 : (id & 0xC0 && id !== 255 ? id & 0xC0 : 0) | g); putTable(name, data, stock, true); } },
        id === 255 ? h('span', { class: 'muted' }, 'none') : glyphCanvas(ed, id & 0x3F, 3), h('span', { class: 'mono muted' }, ' ' + st[k]));
    }
    const inp = h('input', { value: st[k], style: 'width:46px', class: 'mono', title, maxlength: 2 });
    inp.onchange = () => { const v = inp.value.trim().toUpperCase(); if (/^[0-9A-F]{1,2}$/.test(v)) { st[k] = v.padStart(2, '0'); putTable(name, data, stock); } else inp.value = st[k]; };
    return inp;
  };
  const entries = Object.entries(data.entries);
  return [h('p', { class: 'muted' }, lead + ' The steps keep the room of the original table.'),
    h('h3', {}, 'Scripts'),
    h('div', { class: 'tools' }, entries.map(([k, v]) => h('span', { class: 'chip' }, h('b', {}, k), ' → ', typeof v === 'number' ? stepSel(v, s => { data.entries[k] = s; putTable(name, data, stock); }) : h('span', { class: 'muted', title: 'points outside the steps; not used' }, 'unused')))),
    h('h3', {}, 'Steps'),
    h('table', { class: 'grid' }, h('tr', {}, h('th', {}, '#'), cols.map(c => h('th', {}, c[3])), h('th', {}, 'then'), h('th', {}, '')),
      data.steps.map((st, i) => h('tr', { class: !same(st, stock.steps[i]) ? 'changed' : '' }, h('td', { class: 'mono muted' }, i), cols.map(c => h('td', {}, field(st, c, i))),
        h('td', {}, h('label', {}, h('input', { type: 'checkbox', checked: 'then' in st, onchange: e => { if (e.target.checked) st.then = 0; else delete st.then; putTable(name, data, stock, true); } }), ' go to '),
          'then' in st ? stepSel(st.then, s => { st.then = s; putTable(name, data, stock); }) : h('span', { class: 'muted' }, 'next')),
        h('td', {}, h('button', { class: 'small', title: 'Remove this step', onclick: () => { if (n < 2) return; data.steps.splice(i, 1); for (const s of data.steps) if ('then' in s && s.then >= i) s.then = Math.max(0, s.then - 1); for (const [k, v] of Object.entries(data.entries)) if (typeof v === 'number' && v > i) data.entries[k] = v - 1; putTable(name, data, stock, true); } }, '✕'),
          h('button', { class: 'small', title: 'Insert a copy below', onclick: () => { const c = clone(st); delete c.then; data.steps.splice(i + 1, 0, c); for (const s of data.steps) if ('then' in s && s.then > i) s.then++; for (const [k, v] of Object.entries(data.entries)) if (typeof v === 'number' && v > i) data.entries[k] = v + 1; putTable(name, data, stock, true); } }, '+')))))];
}
function tablesJsonView() {
  const tm = mod('tables'); const cur = tm?.params?.[S.table];
  const ta = h('textarea', { rows: 24, spellcheck: 'false' }); const msg = h('div', { class: 'muted' });
  if (cur) { ta.value = JSON.stringify(cur, null, 1); msg.textContent = 'Edited in this project.'; }
  else { ta.value = 'loading …'; stockTable(S.table).then(t => { ta.value = JSON.stringify(t, null, 1); msg.textContent = 'The original table. Edit and Apply.'; }); }
  return [ta, msg, h('div', { class: 'tools' },
    h('button', { class: 'primary', onclick: async () => { let v; try { v = JSON.parse(ta.value); } catch (e) { toast(e.message); return; } putTable(S.table, v, await stockTable(S.table), true); toast('Applied.'); } }, 'Apply'))];
}

// ================================================================== menus
function menuActions(prm, forIcon) {
  const lists = Object.keys(prm.lists || {});
  const games = S.project.modules.filter(m => m.use === 'minigame').map(m => (typeof m.params.program === 'object' ? m.params.program.name : (m.params.program || '').split('/').pop().replace(/\.json$/, '')));
  const o = [];
  if (forIcon) o.push(['stock', 'as the original']);
  lists.forEach(l => o.push(['list:' + l, 'open list ' + l]));
  o.push(['meal', 'feed a meal'], ['snack', 'feed a snack'], ['lights_on', 'lights on'], ['lights_off', 'lights off']);
  Object.keys(prm.foods || {}).forEach(f => o.push(['food:' + f, 'feed ' + f]));
  (scnList ? scnList() : []).forEach(sc => o.push(['MG_' + sc.name, 'show scene ' + sc.name]));
  if (!forIcon) o.push(['back', 'back to the icons']);
  ['food', 'lights', 'game', 'medicine', 'toilet', 'status', 'discipline'].forEach(i => o.push(['stock:' + i, `the original ${i} menu`]));
  games.forEach(g => o.push(['MG_' + g, 'play ' + g]));
  if (mod('game_menu')) o.push(['GMenu', 'the game menu']);
  return o;
}
function actionSelect(prm, value, forIcon, on) {
  const opts = menuActions(prm, forIcon);
  if (value && !opts.some(([v]) => v === value)) opts.push([value, value]);
  return h('select', { onchange: e => on(e.target.value) }, opts.map(([v, t]) => h('option', { value: v, selected: v === (value || 'stock') }, t)));
}
function menusView() {
  if (!S.ed || S.ed.base !== base()) { edInfo().then(render).catch(e => toast(e.message)); return [h('p', {}, h('span', { class: 'spinner' }), ' reading the ROM ...')]; }
  const out = [h('div', { class: 'tools', style: 'justify-content:space-between' }, h('h2', { style: 'margin:0' }, 'Menus'), jsonSwitch('menus')),
    h('p', { class: 'lead' }, 'Give any main-menu icon another job, and make list menus (two lines a page, like MEAL / SNACK: A moves the arrow, B picks, C goes back). Lists need a 16 KB build; on P1 add bank1_tables for room.')];
  if (S.json?.menus) return out.concat(jsonModuleView('menus', '', '', { icons: {}, lists: {} }).slice(2));
  const m = mod('menus');
  if (!m) return out.concat(h('div', { class: 'tools' }, h('button', { class: 'primary', onclick: () => commit(p => { addModule(p, 'menus', { icons: {}, lists: {} }); }) }, 'Use menus in this project')), metersCard(), iconsPanel());
  const prm = m.params; prm.icons = prm.icons || {}; prm.lists = prm.lists || {};
  const set = (fn, structural = true) => commit(p => { const q = p.modules.find(x => x.use === 'menus').params; q.icons = q.icons || {}; q.lists = q.lists || {}; fn(q); }, !structural);
  out.push(statusLine(), h('h3', {}, 'Icons'),
    h('table', { class: 'grid' }, ['food', 'lights', 'game', 'medicine', 'toilet', 'status', 'discipline'].map(ic => h('tr', {}, h('td', {}, ic),
      h('td', {}, actionSelect(prm, prm.icons[ic], true, v => set(q => { if (v === 'stock') delete q.icons[ic]; else q.icons[ic] = v; })))))),
    h('div', { class: 'field' }, h('label', {}, 'After a compiled game ends, go back to'), h('select', { onchange: e => set(q => { if (e.target.value) q.games_return = e.target.value; else delete q.games_return; }) },
      h('option', { value: '' }, 'the game menu (or the icons)'), Object.keys(prm.lists).map(l => h('option', { value: l, selected: prm.games_return === l }, 'list ' + l))), h('span')),
    h('h3', {}, 'Lists'));
  const playsGames = Object.values(prm.lists).some(l => (l.entries || []).some(e => String(e.do).startsWith('MG_')));
  if (playsGames && !prm.games_return && !mod('game_menu')) out.splice(out.length - 1, 0, h('div', { class: 'note warn' }, 'A list plays a game, but there is no game menu: choose where play comes back to after the game, above.'));
  for (const [name, spec] of Object.entries(prm.lists)) out.push(listCard(prm, name, spec, set));
  out.push(foodsCard(prm, set));
  out.push(metersCard());
  out.push(h('div', { class: 'tools' }, h('button', { onclick: () => { let k = 1; while (('list' + k) in prm.lists) k++; set(q => { q.lists['list' + k] = { entries: [{ text: 'BACK', do: 'back' }] }; }); } }, '+ list'),
    h('button', { onclick: () => commit(p => p.modules.splice(p.modules.findIndex(x => x.use === 'menus'), 1)) }, 'Remove menus from the project')));
  return out.concat(iconsPanel());
}
function listCard(prm, name, spec, set) {
  const E = spec.entries || [];
  const prev = h('div', { class: 'pages' }, h('span', { class: 'spinner' }));
  api('menus/preview', { base: base(), spec }).then(r => prev.replaceChildren(...(r.ok ? r.pages.map((pg, i) => h('div', {}, lcdCanvas(pg, 4), h('div', { class: 'muted', style: 'font-size:11px' }, `page ${i + 1}`))) : [h('span', { class: 'err' }, r.error)])));
  const kindOf = e => 'text' in e ? 'text' : 'stock_text' in e ? 'stock_text' : 'glyphs';
  const stockTexts = () => Object.entries(S.ed?.texts || {}).filter(([, ids]) => ids.length === 8).flatMap(([a]) => [[a, 0], [a, 1]]);
  const line = (e, k) => {
    const kind = kindOf(e);
    let nameEd;
    if (kind === 'text') { nameEd = h('input', { value: e.text, maxlength: 5, style: 'width:80px;text-transform:uppercase', onchange: ev => set(q => { q.lists[name].entries[k].text = ev.target.value.toUpperCase(); }) }); }
    else if (kind === 'stock_text') nameEd = h('select', { onchange: ev => { const [a, l] = ev.target.value.split('/'); set(q => { q.lists[name].entries[k].stock_text = [a, Number(l)]; }); } },
      stockTexts().map(([a, l]) => h('option', { value: `${a}/${l}`, selected: e.stock_text[0] === a && e.stock_text[1] === l }, `text ${a}, line ${l + 1}`)));
    else nameEd = h('span', {}, e.glyphs.map((g, j) => h('span', { class: 'gl', onclick: async () => { const v = await pickGlyph(S.ed, typeof g === 'string' ? parseInt(g, 16) : g); if (v == null) return; set(q => { q.lists[name].entries[k].glyphs[j] = hex2(v); }); } }, glyphCanvas(S.ed, typeof g === 'string' ? g : hex2(g), 3))));
    const kindSel = h('select', { onchange: ev => set(q => { const x = q.lists[name].entries[k]; delete x.text; delete x.stock_text; delete x.glyphs;
      if (ev.target.value === 'text') x.text = 'NEW'; else if (ev.target.value === 'stock_text') x.stock_text = stockTexts()[0] || ['0x0BE8', 0]; else x.glyphs = ['FF', 'FF', 'FF']; }) },
      [['text', 'letters'], ['stock_text', 'the ROM’s own text'], ['glyphs', 'small graphics']].map(([v, t]) => h('option', { value: v, selected: v === kind }, t)));
    return h('tr', {}, h('td', { class: 'mono muted' }, k + 1), h('td', {}, kindSel), h('td', {}, nameEd),
      h('td', {}, actionSelect(prm, e.do, false, v => set(q => { q.lists[name].entries[k].do = v;
        if (v.startsWith('MG_') && !q.games_return && !mod('game_menu')) { q.games_return = name; toast(`After the game, play comes back to list ${name} (change it in “After a compiled game ends”).`); } }))),
      h('td', {}, h('button', { class: 'small', onclick: () => { if (k) set(q => { const L = q.lists[name].entries; [L[k - 1], L[k]] = [L[k], L[k - 1]]; }); } }, '↑'),
        h('button', { class: 'small', onclick: () => { if (E.length > 1) set(q => { q.lists[name].entries.splice(k, 1); }); } }, '✕')));
  };
  const st = spec.start; const stKey = st == null ? '0' : typeof st === 'number' ? String(st) : st.ram === '0x073' && !('odd' in st) ? 'food' : st.ram === '0x04B' ? 'lights' : 'custom';
  const startSel = h('select', { onchange: ev => set(q => { const v = ev.target.value; const L = q.lists[name];
    if (v === 'food') L.start = { ram: '0x073' }; else if (v === 'lights') L.start = { ram: '0x04B', odd: 0, even: 1 }; else if (v === 'custom') return; else if (v === '0') delete L.start; else L.start = Number(v); }) },
    E.map((_, i) => h('option', { value: String(i), selected: stKey === String(i) }, `line ${i + 1}`)),
    h('option', { value: 'food', selected: stKey === 'food' }, 'the last food choice'), h('option', { value: 'lights', selected: stKey === 'lights' }, 'the lights state (on = line 1)'),
    stKey === 'custom' ? h('option', { value: 'custom', selected: true }, 'custom (see JSON)') : null);
  const rename = h('input', { value: name, style: 'width:110px;font-weight:600', onchange: ev => { const nn = ev.target.value.trim(); if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nn) || nn in prm.lists) { toast('list names: letters, digits, _ (and not taken)'); ev.target.value = name; return; }
    set(q => { q.lists[nn] = q.lists[name]; delete q.lists[name]; const fix = o => { for (const x of Object.values(o)) if (x && typeof x === 'object') fix(x); for (const k in o) if (o[k] === 'list:' + name) o[k] = 'list:' + nn; }; fix(q); if (q.games_return === name) q.games_return = nn; }); } });
  return h('div', { class: 'panel', style: 'margin:10px 0' },
    h('div', { class: 'tools', style: 'margin-top:0;align-items:center' }, 'List ', rename,
      h('label', {}, h('input', { type: 'checkbox', checked: spec.asleep === 'back', onchange: ev => set(q => { if (ev.target.checked) q.lists[name].asleep = 'back'; else delete q.lists[name].asleep; }) }), ' not while asleep'),
      h('span', {}, 'arrow starts on ', startSel),
      h('button', { class: 'small', onclick: () => set(q => { delete q.lists[name]; }) }, 'remove list')),
    h('div', { class: 'row' }, h('div', {}, h('table', { class: 'grid' }, E.map(line)),
      E.length < 15 ? h('button', { class: 'small', onclick: () => set(q => { q.lists[name].entries.push({ text: 'NEW', do: 'back' }); }) }, '+ line') : null), prev));
}

// ================================================================== minigames
const KIND_DEFAULT = {
  var: P => P.vars?.[0] || 'happy', value: () => 0, nvar: () => 0, ticks: () => 16, glyph: () => 0, x: () => 0, band: () => 'top', digit: () => 0,
  pic: P => Object.keys(P.pictures || {})[0] || '', pics: P => [Object.keys(P.pictures || {})[0] || ''], text8: () => Array(8).fill(255), pet: () => 'show',
  sound: () => '0x83', count: () => 0, winlose: () => 'win', heart: () => 'happy', happy: () => 'happy', cond: () => ['key', 'B'], block: () => [],
  label: () => 'GMenu', nibble: () => 0, routine: P => Object.keys(P.routines || {})[0] || '', key: () => 'B', conds: () => [['key', 'A'], ['key', 'B']],
};
const STMT_HELP = {
  start_checks: 'checks the pet can play (first step)', intro: 'hearts screen and wipe', set: 'set a variable', add: 'add to a variable', sub: 'take from a variable',
  clear: 'blank the screen buffer', present: 'show the screen', wait: 'pause', glyph: 'draw a small graphic', digit: 'draw a digit', picture: 'draw a picture',
  picture_n: 'draw one of several pictures', text: 'show 8 graphics as text', pet: 'the pet', sound: 'play a sound', beep: 'key beep', react: 'pet reacts',
  reward: '+1 heart', penalty: '-1 happy', weight_down: '-1 weight', score: 'score screen', read_keys: 'read the keys', idle_reset: 'restart the idle timer',
  if: 'if', loop: 'loop until break', while: 'while', repeat: 'repeat n times', break: 'leave the loop', end: 'end the game', quit: 'quit (C key)',
  exit: 'leave silently (idle)', no: 'pet says no', goto: 'go to other code', do: 'run a routine',
};
function gamesView() {
  const games = S.project.modules.map((m, i) => [m, i]).filter(([m]) => m.use === 'minigame');
  S.game = Math.min(S.game || 0, Math.max(0, games.length - 1));
  const out = [h('div', { class: 'tools', style: 'justify-content:space-between' }, h('h2', { style: 'margin:0' }, 'Games'), jsonSwitch('games')),
    h('p', { class: 'lead' }, 'Minigames are lists of steps (docs/MINIGAMES.md). Build them here step by step, or have an AI chatbot write one (below). Check explains any problem in plain words and gives the size.'),
    h('div', { class: 'tools' }, games.map(([m], k) => h('button', { class: k === S.game ? 'on' : '', onclick: () => { S.game = k; render(); } }, progName(m) || 'new game')),
      h('button', { onclick: () => commit(p => { addModule(p, 'minigame', { program: newGame(games.length + 1) }, true); S.game = games.length; }) }, '+ new game'))];
  if (S.json?.games) return out.concat(gamesJsonView(games));
  const g = games[S.game];
  if (g) {
    const [m, i] = g;
    if (typeof m.params.program === 'string') {
      out.push(h('div', { class: 'note' }, `This game is read from the file ${m.params.program}. To change it here, make a copy inside the project.`,
        h('div', { class: 'tools' }, h('button', { class: 'primary', onclick: async () => { const r = await api('gamefile?path=' + encodeURIComponent(m.params.program)); commit(p => { p.modules[i].params.program = r.program; }); } }, 'Edit a copy'))));
    } else {
      const box = h('div', {}, h('span', { class: 'spinner' }));
      edInfo().then(ed => box.replaceChildren(...gameEditor(ed, m.params.program, i))).catch(e => box.replaceChildren(h('div', { class: 'note bad' }, e.message)));
      out.push(box);
    }
  }
  const idea = h('textarea', { rows: 3, placeholder: 'Your idea, e.g. “a reaction game: press B when a heart appears”' });
  const pr = h('textarea', { rows: 6, readonly: true });
  out.push(h('h3', {}, 'Write a game with an AI chatbot'), idea, h('div', { class: 'tools' }, h('button', { onclick: async () => { const r = await api('minigame/prompt', { idea: idea.value || 'a simple game' }); pr.value = r.prompt; pr.select(); } }, 'Make the prompt'),
    h('button', { onclick: () => { pr.select(); navigator.clipboard?.writeText(pr.value).then(() => toast('Copied.')); } }, 'Copy')), pr,
    h('p', { class: 'muted' }, 'Paste the prompt into the chatbot; paste its answer in the JSON view of a new game, Check, Apply. It then opens here as steps.'));
  return out.concat(builderPanel());
}
const progName = m => typeof m.params.program === 'object' ? m.params.program?.name : (m.params.program || '').split('/').pop().replace(/\.json$/, '');
function newGame(n) {
  return { name: 'game' + n, title: 'GAME', vars: ['rounds'], pictures: {}, start: [['start_checks'], ['intro'], ['set', 'rounds', 5],
    ['while', ['>', 'rounds', 0], [['pet', 'show'], ['wait', 16], ['read_keys'], ['if', ['key', 'C'], [['quit']]], ['sub', 'rounds', 1]]], ['end']] };
}
function gameEditor(ed, P, mi) {
  window.__gameSchema = ed.game;
  const edit = (fn, structural = true) => commit(p => fn(p.modules[mi].params.program), !structural);
  const res = h('div', {});
  const doCheck = async () => { const r = await api('minigame/check', { program: S.project.modules[mi].params.program, base: base() }); res.className = 'note ' + (r.ok ? 'ok' : 'bad'); res.replaceChildren(h('pre', { style: 'white-space:pre-wrap;margin:0' }, r.lines.join('\n'))); };
  const varsAll = () => [...(P.vars || []), ...ed.game.builtins.filter(b => family() === 'P1' || !['odds', 'suspense_win', 'suspense_lose'].includes(b))];
  const C = { ed, P, edit, varsAll };
  const meta = h('div', { class: 'panel' },
    h('div', { class: 'tools', style: 'margin-top:0;align-items:center' },
      'Name ', h('input', { value: P.name || '', style: 'width:120px', onchange: e => { const v = e.target.value.trim(); if (!/^[a-z_][a-z0-9_]*$/i.test(v)) { toast('names: letters, digits, _'); e.target.value = P.name; return; } edit(q => { q.name = v; }); } }),
      ' Title ', h('input', { value: P.title || '', maxlength: 5, style: 'width:80px;text-transform:uppercase', onchange: e => edit(q => { q.title = e.target.value.toUpperCase(); }, false) }),
      gameMenuSlot(P)),
    h('textarea', { rows: 2, placeholder: 'What the game is about (for you and for the prompt builder)', onchange: e => edit(q => { q.about = e.target.value; }, false) }, P.about || ''));
  const vars = h('div', { class: 'panel' }, h('b', {}, 'Variables '), h('span', { class: 'muted' }, '(0-15 each, up to 15)'),
    h('div', { class: 'tools' }, (P.vars || []).map((v, k) => h('span', { class: 'chip' },
      h('input', { value: v, style: 'width:90px', onchange: e => { const nv = e.target.value.trim(); if (!/^[a-z_][a-z0-9_]*$/i.test(nv) || varsAll().includes(nv)) { toast('a new name: letters, digits, _'); e.target.value = v; return; } edit(q => { q.vars[k] = nv; renameIn(q, x => x === v ? nv : x, 'var'); }); } }),
      h('button', { class: 'small', onclick: () => edit(q => { q.vars.splice(k, 1); }) }, '✕'))),
      (P.vars || []).length < 15 ? h('button', { class: 'small', onclick: () => edit(q => { q.vars = q.vars || []; let n = 1; while (q.vars.includes('v' + n)) n++; q.vars.push('v' + n); }) }, '+ variable') : null),
    h('div', { class: 'muted', style: 'font-size:12px' }, 'Built in: ' + ed.game.builtins.join(', ')));
  const pics = picturesPanel(C);
  const routines = Object.entries(P.routines || {}).map(([rn, body]) => h('div', { class: 'panel', style: 'margin:8px 0' },
    h('div', { class: 'tools', style: 'margin-top:0' }, h('b', {}, 'Routine '), h('span', { class: 'mono' }, rn), h('button', { class: 'small', onclick: () => edit(q => { delete q.routines[rn]; }) }, 'remove')),
    stmtList(C, body, ['routines', rn])));
  return [meta, h('div', { class: 'row', style: 'margin-top:12px' }, vars, pics),
    h('h3', {}, 'Steps'), h('div', { class: 'panel prog' }, stmtList(C, P.start || [], ['start'])),
    h('h3', {}, 'Routines ', h('span', { class: 'muted', style: 'font-weight:400' }, '(steps used more than once: run them with “do”)')), ...routines,
    h('button', { class: 'small', onclick: () => edit(q => { q.routines = q.routines || {}; let n = 1; while (('r' + n) in q.routines) n++; q.routines['r' + n] = [['present']]; }) }, '+ routine'),
    h('div', { class: 'tools' }, h('button', { class: 'primary', onclick: doCheck }, 'Check'), h('button', { onclick: () => commit(p => p.modules.splice(mi, 1)) }, 'Remove this game')), res];
}
function gameMenuSlot(P) {
  const gm = mod('game_menu'); const label = 'MG_' + P.name;
  const games = gm?.params?.games;
  const cur = games ? games.indexOf(label) : -1;
  const limit = mod('p2_two_eggs') ? 4 : (mod('fish_stack') || (family()==='P1' && S.project.compact_games) ? 8 : 5);
  return h('span', {}, ' In the game menu: ', h('select', { onchange: e => commit(p => {
    const k = Number(e.target.value); const m = p.modules.find(x => x.use === 'game_menu') || (k >= 0 ? addModule(p, 'game_menu', {}) : null);
    if (!m) return; m.params.games = m.params.games || ['stock', 'stock', 'stock', 'stock'];
    while (m.params.games.length <= k) m.params.games.push('stock');
    const stock = family() === 'P1' ? 'GUESS' : 'HI-LO';
    m.params.games = m.params.games.map((g,i) => {
      if (i !== k && g !== label) return g;
      if (m.params.names) m.params.names[i] = i === k ? (P.title || P.name).toUpperCase().slice(0,5) : stock;
      return i === k ? label : 'stock';
    });
    if (m.params.names) m.params.names = m.params.games.map((g,i) => m.params.names[i] || stock);
  }) }, h('option', { value: -1, selected: cur < 0 }, 'not in it'), Array.from({length:limit}, (_,k) => h('option', { value: k, selected: cur === k }, `slot ${k + 1}` + (games && games[k] && games[k] !== label ? ` (now ${games[k]})` : '')))));
}
function renameIn(P, f, kind) {                  // rename a variable / picture / routine wherever statements use it
  const ARG = { var: ['var', 'value', 'nvar', 'digit'], pic: ['pic', 'pics'], routine: ['routine'] }[kind];
  const ST = window.__gameSchema || {};
  const walk = list => { for (const s of list || []) stmt(s); };
  const val = (k, v) => Array.isArray(v) ? (k === 'pics' ? v.map(f) : v) : (typeof v === 'string' ? f(v) : v);
  const cond = c => { if (!Array.isArray(c)) return c; const a = ST.conditions?.[c[0]] || []; for (let i = 1; i < c.length; i++) { const k = a[Math.min(i - 1, a.length - 1)]?.replace('?', ''); if (k === 'cond' || k === 'conds') c[i] = cond(c[i]); else if (ARG.includes(k)) c[i] = val(k, c[i]); } return c; };
  const stmt = s => { const a = ST.statements?.[s[0]] || []; for (let i = 1; i < s.length; i++) { const k = (a[i - 1] || '').replace('?', ''); if (k === 'block') walk(s[i]); else if (k === 'cond') s[i] = cond(s[i]); else if (ARG.includes(k)) s[i] = val(k, s[i]); } };
  walk(P.start); for (const r of Object.values(P.routines || {})) walk(r);
}
function picturesPanel(C) {
  const { P, edit } = C;
  S.pic = S.pic && (P.pictures || {})[S.pic] ? S.pic : Object.keys(P.pictures || {})[0];
  const names = Object.keys(P.pictures || {});
  const body = [];
  if (S.pic) {
    const pic = P.pictures[S.pic];
    if (pic.rows) {
      const W = pic.rows[0].length, H = pic.rows.length, SC = Math.max(8, Math.floor(320 / W));
      { const nm = S.pic; gfxTarget({ sizes: [{ w: W, h: H, label: 'picture ' + nm, apply: rows => edit(q => { q.pictures[nm].rows = rows; }) }] }); }
      const work = pic.rows.map(r => r.split('')); const cv = lcdCanvas(pic.rows, SC); cv.style.cursor = 'crosshair';
      let pv = null; const at = e => { const b = cv.getBoundingClientRect(); return [Math.floor((e.clientX - b.left) / (b.width / W)), Math.floor((e.clientY - b.top) / (b.height / H))]; };
      const paint = e => { const [x, y] = at(e); if (x < 0 || y < 0 || x >= W || y >= H) return; if (pv == null) pv = work[y][x] === '#' ? '.' : '#'; work[y][x] = pv; paintLcd(cv, work.map(r => r.join('')), SC); };
      cv.addEventListener('pointerdown', e => { pv = null; cv.setPointerCapture(e.pointerId); paint(e); });
      cv.addEventListener('pointermove', e => { if (pv != null) paint(e); });
      cv.addEventListener('pointerup', () => { pv = null; const nm = S.pic; edit(q => { q.pictures[nm].rows = work.map(r => r.join('')); }); });
      const resize = (w, hh) => { const nm = S.pic; edit(q => { const r = q.pictures[nm].rows; q.pictures[nm].rows = Array.from({ length: hh }, (_, y) => ((r[y] || '') + '.'.repeat(32)).slice(0, w)); }); };
      body.push(cv, h('div', { class: 'tools' }, 'width ', h('select', { onchange: e => resize(Number(e.target.value), H) }, [4, 8, 12, 16, 20, 24, 28, 32].map(w => h('option', { value: w, selected: w === W }, w))),
        ' height ', h('select', { onchange: e => resize(W, Number(e.target.value)) }, [8, 16].map(v => h('option', { value: v, selected: v === H }, v))),
        h('button', { class: 'small', onclick: () => { const nm = S.pic; edit(q => { q.pictures[nm].rows = q.pictures[nm].rows.map(r => r.split('').reverse().join('')); }); } }, 'Mirror')));
    } else {
      const c = pic.pose_of ?? 1, k = pic.pose ?? 0; const fr = S.roster?.[c]?.frames;
      body.push(fr?.[k] ? lcdCanvas(pic.mirror ? fr[k].map(r => r.split('').reverse().join('')) : fr[k], 8) : h('span', { class: 'muted' }, '(pose)'),
        h('div', { class: 'tools' }, 'character ', h('select', { onchange: e => { const nm = S.pic; edit(q => { q.pictures[nm].pose_of = Number(e.target.value); q.pictures[nm].pose = 0; }); } }, Array.from({ length: 12 }, (_, i) => h('option', { value: i, selected: i === c }, charName(i)))),
          ' pose ', h('select', { onchange: e => { const nm = S.pic; edit(q => { q.pictures[nm].pose = Number(e.target.value); }); } }, (fr || []).map((_, i) => h('option', { value: i, selected: i === k }, i))),
          h('label', {}, h('input', { type: 'checkbox', checked: !!pic.mirror, onchange: e => { const nm = S.pic; edit(q => { q.pictures[nm].mirror = e.target.checked; }); } }), ' mirror')),
        h('div', { class: 'muted', style: 'font-size:12px' }, 'A pose from the ROM (crop / band: JSON view).'));
    }
  }
  const nmInput = S.pic ? h('input', { value: S.pic, style: 'width:100px', onchange: e => { const old = S.pic, nv = e.target.value.trim(); if (!/^[a-z_][a-z0-9_]*$/i.test(nv) || nv in P.pictures) { toast('a new name: letters, digits, _'); e.target.value = old; return; }
    S.pic = nv; edit(q => { q.pictures[nv] = q.pictures[old]; delete q.pictures[old]; renameIn(q, x => x === old ? nv : x, 'pic'); }); } }) : null;
  return h('div', { class: 'panel', style: 'flex:1;min-width:360px' }, h('b', {}, 'Pictures'),
    h('div', { class: 'tools' }, names.map(n => h('button', { class: n === S.pic ? 'on' : '', onclick: () => { S.pic = n; render(); } }, n)),
      h('button', { class: 'small', onclick: () => { let n = 1; while (('pic' + n) in (P.pictures || {})) n++; S.pic = 'pic' + n; edit(q => { q.pictures = q.pictures || {}; q.pictures['pic' + n] = { rows: Array(8).fill('........') }; }); } }, '+ drawing'),
      h('button', { class: 'small', onclick: () => { let n = 1; while (('pose' + n) in (P.pictures || {})) n++; S.pic = 'pose' + n; edit(q => { q.pictures = q.pictures || {}; q.pictures['pose' + n] = { pose_of: 1, pose: 0 }; }); } }, '+ pet pose')),
    S.pic ? h('div', { class: 'tools' }, 'name ', nmInput, h('button', { class: 'small', onclick: () => { const nm = S.pic; S.pic = null; edit(q => { delete q.pictures[nm]; }); } }, 'remove')) : h('div', { class: 'muted' }, 'No pictures yet.'),
    ...body);
}
function at(o, path) { return path.reduce((x, k) => x[k], o); }
function stmtList(C, list, path) {
  const add = h('select', { class: 'add', onchange: e => { const op = e.target.value; if (!op) return; C.edit(q => { at(q, path).push(newStmt(C, op)); }); } },
    h('option', { value: '' }, '+ step …'), Object.keys(C.ed.game.statements).map(op => h('option', { value: op }, `${op} — ${STMT_HELP[op] || ''}`)));
  return h('div', { class: 'stmts' }, list.map((s, k) => stmtRow(C, s, path, k, list.length)), add);
}
function newStmt(C, op) {
  const kinds = C.ed.game.statements[op] || [];
  const s = [op]; for (const k of kinds) if (!k.endsWith('?')) s.push(KIND_DEFAULT[k](C.P));
  return s;
}
function stmtRow(C, s, path, k, n) {
  const kinds = C.ed.game.statements[s[0]] || [];
  const me = [...path, k];
  const setArg = (i, v, structural = true) => C.edit(q => { at(q, me)[i] = v; }, structural);
  const opSel = h('select', { class: 'op', onchange: e => C.edit(q => { at(q, path)[k] = newStmt(C, e.target.value); }) }, Object.keys(C.ed.game.statements).map(op => h('option', { value: op, selected: op === s[0] }, op)));
  const inline = [], blocks = [];
  kinds.forEach((kind, j) => {
    const opt = kind.endsWith('?'); const kd = kind.replace('?', ''); const i = j + 1;
    if (opt && s.length <= i) {
      const lbl = { block: s[0] === 'if' ? '+ else' : '+ steps', count: '+ repeats', sound: '+ jingle', nibble: '+ value for A' }[kd] || '+ ' + kd;
      inline.push(h('button', { class: 'small', onclick: () => C.edit(q => { at(q, me)[i] = KIND_DEFAULT[kd](C.P); }) }, lbl)); return;
    }
    const drop = opt ? h('button', { class: 'small', title: 'remove', onclick: () => C.edit(q => { at(q, me).splice(i); }) }, '✕') : null;
    if (kd === 'block') blocks.push(h('div', { class: 'nest' }, h('div', { class: 'muted nl' }, (s[0] === 'if' ? (i === 2 ? 'then' : 'else') : 'steps'), drop), stmtList(C, s[i], [...me, i])));
    else if (kd === 'pet') { inline.push(argWidget(C, 'pet', s[1], v => C.edit(q => { const t = at(q, me); t.length = 2; t[1] = v; if (v === 'state') t[2] = 5; }))); if (s[1] === 'state') inline.push(numInput(s[2] ?? 5, 0, 15, v => setArg(2, v, false))); }
    else { inline.push(argWidget(C, kd, s[i], (v, st) => setArg(i, v, st !== false), [...me, i])); if (drop) inline.push(drop); }
  });
  return h('div', { class: 'st' }, h('div', { class: 'line' }, opSel, ...inline, h('span', { class: 'acts' },
    h('button', { class: 'small', title: 'Up', onclick: () => { if (k) C.edit(q => { const L = at(q, path); [L[k - 1], L[k]] = [L[k], L[k - 1]]; }); } }, '↑'),
    h('button', { class: 'small', title: 'Down', onclick: () => { if (k < n - 1) C.edit(q => { const L = at(q, path); [L[k + 1], L[k]] = [L[k], L[k + 1]]; }); } }, '↓'),
    h('button', { class: 'small', title: 'Copy', onclick: () => C.edit(q => { const L = at(q, path); L.splice(k + 1, 0, clone(L[k])); }) }, '⧉'),
    h('button', { class: 'small', title: 'Remove', onclick: () => C.edit(q => { at(q, path).splice(k, 1); }) }, '✕'))), ...blocks);
}
function numInput(v, lo, hi, on, w = 56) {
  const i = h('input', { type: 'number', min: lo, max: hi, value: v, style: `width:${w}px` });
  i.onchange = () => { const n = Number(i.value); if (Number.isInteger(n) && n >= lo && n <= hi) on(n); else { i.value = v; toast(`${lo}-${hi}`); } };
  return i;
}
function choice(opts, v, on) { const o = opts.slice(); if (v != null && !o.includes(v)) o.push(v); return h('select', { onchange: e => on(e.target.value) }, o.map(x => h('option', { value: x, selected: x === v }, x))); }
function argWidget(C, kind, v, on, path) {
  const vars = C.varsAll();
  switch (kind) {
    case 'var': return choice(vars, v, on);
    case 'value': case 'nvar': case 'digit': {
      const mode = Array.isArray(v) ? 'random' : typeof v === 'string' ? 'var' : 'num';
      const modes = kind === 'value' ? [['num', 'number'], ['var', 'variable'], ['random', 'random']] : [['num', 'number'], ['var', 'variable']];
      const ms = h('select', { class: 'mode-sel', onchange: e => on(e.target.value === 'var' ? vars[0] : e.target.value === 'random' ? ['random', 4] : 0) }, modes.map(([k, t]) => h('option', { value: k, selected: k === mode }, t)));
      const ed = mode === 'var' ? choice(vars, v, on) : mode === 'random' ? h('span', {}, '0 to ', numInput(v[1] - 1, 0, 15, n => on(['random', n + 1], false), 48)) : numInput(v, 0, kind === 'digit' ? 9 : 15, n => on(n, false));
      return h('span', { class: 'arg' }, ms, ed);
    }
    case 'ticks': { const s = h('span', { class: 'muted' }, ` ≈ ${(v / 32).toFixed(1)} s`); return h('span', { class: 'arg' }, numInput(v, 1, 255, n => on(n, false)), s); }
    case 'glyph': return h('span', { class: 'gl', title: 'graphic ' + v, onclick: async () => { const g = await pickGlyph(C.ed, v); if (g != null) on(g); } }, glyphCanvas(C.ed, v, 3));
    case 'x': return h('span', { class: 'arg' }, 'at x ', numInput(v, 0, 28, n => on(n, false), 50));
    case 'band': return choice(C.ed.game.bands, v, on);
    case 'pic': return choice(Object.keys(C.P.pictures || {}), v, on);
    case 'pics': return h('span', { class: 'arg' }, (v || []).map((p, j) => h('span', { class: 'chip' }, j + ': ', choice(Object.keys(C.P.pictures || {}), p, x => { const a = v.slice(); a[j] = x; on(a); }),
      h('button', { class: 'small', onclick: () => { if (v.length > 1) on(v.filter((_, q) => q !== j)); } }, '✕'))), h('button', { class: 'small', onclick: () => on([...(v || []), Object.keys(C.P.pictures || {})[0] || '']) }, '+'));
    case 'text8': return h('span', { class: 'arg' }, (v || []).map((g, j) => h('span', { class: 'gl', onclick: async () => { const x = await pickGlyph(C.ed, g); if (x != null) { const a = v.slice(); a[j] = x; on(a); } } }, glyphCanvas(C.ed, g, 2))));
    case 'pet': return choice(['show', 'draw', 'overlays', 'look_left', 'look_right', 'state'], v, on);
    case 'sound': {
      const jn = Object.keys(mod('sounds')?.params?.jingles || {});
      const known = [['0x83', 'win'], ['0x9E', 'lose'], ['0x97', 'waiting tick'], ['0xAE', 'jackpot'], ['0xBF', 'alarm']];
      return h('select', { onchange: e => on(e.target.value) }, known.map(([x, t]) => h('option', { value: x, selected: x === v }, `${t} (${x})`)), jn.map(j => h('option', { value: j, selected: j === v }, 'jingle ' + j)),
        v && !known.some(([x]) => x === v) && !jn.includes(v) ? h('option', { value: v, selected: true }, v) : null);
    }
    case 'count': return h('span', { class: 'arg' }, 'repeats ', numInput(v, 0, 15, n => on(n, false), 48));
    case 'nibble': return h('span', { class: 'arg' }, 'A = ', numInput(v, 0, 15, n => on(n, false), 48));
    case 'winlose': return choice(['win', 'lose'], v, on);
    case 'heart': return choice(['happy', 'hunger'], v, on);
    case 'happy': return choice(['happy'], v, on);
    case 'key': return choice(['A', 'B', 'C'], v, on);
    case 'label': { const i = h('input', { value: v, style: 'width:110px', title: 'a label such as GMenu or MG_<game>, or a bank-0 address 0xNNNN' }); i.onchange = () => on(i.value.trim()); return i; }
    case 'routine': return choice(Object.keys(C.P.routines || {}), v, on);
    case 'cond': return condWidget(C, v, on);
  }
  return h('span', { class: 'muted' }, JSON.stringify(v));
}
function condWidget(C, c, on) {
  const ops = Object.keys(C.ed.game.conditions);
  const kinds = C.ed.game.conditions[c[0]] || [];
  const opSel = h('select', { class: 'cond-op', onchange: e => { const op = e.target.value; const nc = [op]; for (const k of C.ed.game.conditions[op]) nc.push(KIND_DEFAULT[k](C.P)); if (op === 'and' || op === 'or') on([op, ...KIND_DEFAULT.conds()]); else on(nc); } },
    ops.map(o => h('option', { value: o, selected: o === c[0] }, { '==': '=', '!=': '≠', '<': '<', '<=': '≤', '>': '>', '>=': '≥', key: 'key pressed', idle_over: 'idle time over', round_win: 'round won (stock odds)', odd: 'is odd', asleep: 'asleep', event_due: 'something to show', not: 'not', and: 'all of', or: 'any of' }[o] || o)));
  const parts = [];
  if (kinds[0] === 'conds') {
    c.slice(1).forEach((sub, j) => parts.push(condWidget(C, sub, v => { const a = c.slice(); a[j + 1] = v; on(a); }), c.length > 3 ? h('button', { class: 'small', onclick: () => on(c.filter((_, q) => q !== j + 1)) }, '✕') : null));
    parts.push(h('button', { class: 'small', onclick: () => on([...c, ['key', 'A']]) }, '+'));
  } else if (['==', '!=', '<', '<=', '>', '>='].includes(c[0])) {
    parts.push(argWidget(C, 'nvar', c[1], v => { const a = c.slice(); a[1] = v; on(a); }), h('b', {}, ' ' + ({ '==': '=', '!=': '≠', '<=': '≤', '>=': '≥' }[c[0]] || c[0]) + ' '), argWidget(C, 'nvar', c[2], v => { const a = c.slice(); a[2] = v; on(a); }));
  } else kinds.forEach((k, j) => parts.push(argWidget(C, k, c[j + 1], v => { const a = c.slice(); a[j + 1] = v; on(a); })));
  return h('span', { class: 'cond' }, opSel, ...parts);
}
function gamesJsonView(games) {
  const g = games[S.game]; if (!g) return [];
  const [m, i] = g; const ta = h('textarea', { rows: 20, spellcheck: 'false' }); const msg = h('div', {});
  if (typeof m.params.program === 'string') { ta.value = 'loading …'; api('gamefile?path=' + encodeURIComponent(m.params.program)).then(r => { ta.value = JSON.stringify(r.program, null, 1); }); }
  else ta.value = JSON.stringify(m.params.program || {}, null, 1);
  return [ta, msg, h('div', { class: 'tools' },
    h('button', { onclick: async () => { let v; try { v = JSON.parse(ta.value); } catch (e) { msg.className = 'err'; msg.textContent = e.message; return; }
      const r = await api('minigame/check', { program: v, base: base() }); msg.className = 'note ' + (r.ok ? 'ok' : 'bad'); msg.replaceChildren(h('pre', { style: 'white-space:pre-wrap;margin:0' }, r.lines.join('\n'))); } }, 'Check'),
    h('button', { class: 'primary', onclick: () => { let v; try { v = JSON.parse(ta.value); } catch (e) { toast(e.message); return; } commit(p => { p.modules[i].params.program = v; }); toast('Applied.'); } }, 'Apply'))];
}

// foods of your own: a stock meal or snack (its animation and effect) plus extra hearts and weight (rules add them)
function foodsCard(prm, set) {
  const foods = prm.foods || {};
  const num = (v, top, on) => h('input', { type: 'number', min: 0, max: top, value: v || 0, style: 'width:4em', onchange: e => on(Math.max(0, Math.min(top, +e.target.value))) });
  const setF = fn => { commit(p => { ensureMod(p, 'rules', { vars: {}, rules: [] }); }, true); set(q => { q.foods = q.foods || {}; fn(q.foods); if (!Object.keys(q.foods).length) delete q.foods; }); };
  return h('div', { class: 'panel', id: 'foods-card' }, h('h3', {}, 'Foods'),
    h('p', { class: 'muted' }, 'Meals and snacks of your own: each starts as the stock meal or snack (its animation, its heart and weight) and adds more. Put them in a list with “feed …”.'),
    h('table', { class: 'grid' }, h('tr', {}, ['name', 'starts as', '+ hunger ♥', '+ happy ♥', '+ weight', ''].map(t => h('th', {}, t))),
      Object.entries(foods).map(([nm, f]) => h('tr', {}, h('td', { class: 'mono' }, nm),
        h('td', {}, h('select', { onchange: e => setF(q => { q[nm].as = e.target.value; }) }, ['meal', 'snack'].map(k => h('option', { value: k, selected: (f.as || 'meal') === k }, k)))),
        h('td', {}, num(f.hunger, 3, v => setF(q => { q[nm].hunger = v; }))), h('td', {}, num(f.happy, 3, v => setF(q => { q[nm].happy = v; }))), h('td', {}, num(f.weight, 9, v => setF(q => { q[nm].weight = v; }))),
        h('td', {}, h('button', { class: 'small', onclick: () => setF(q => { delete q[nm]; }) }, '✕'))))),
    h('div', { class: 'tools' }, h('input', { id: 'food-name', placeholder: 'name, e.g. cake', style: 'width:10em' }),
      h('button', { id: 'food-add', onclick: () => { const v = (document.getElementById('food-name').value || '').trim().toLowerCase(); if (!/^[a-z_][a-z0-9_]*$/.test(v) || foods[v]) { toast('a new name: letters, digits, _'); return; } setF(q => { q[v] = { as: 'snack', happy: 1 }; }); } }, '+ Food')));
}

// care meters of your own (module care_meters): what makes each fall and rise; a status screen for the game menu
function metersCard() {
  const m = mod('care_meters'), ms = m?.params?.meters || [];
  const setM = fn => commit(p => { ensureMod(p, 'rules', { vars: {}, rules: [] }); ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); const x = ensureMod(p, 'care_meters', { meters: [] }); fn(x.params.meters, p); if (!x.params.meters.length) p.modules.splice(p.modules.indexOf(x), 1); });
  const num = (v, lo, hi, on) => h('input', { type: 'number', min: lo, max: hi, value: v ?? 0, style: 'width:4em', onchange: e => on(Math.max(lo, Math.min(hi, +e.target.value))) });
  const RISE = [['meal', 'meal'], ['snack', 'snack'], ['game', 'game'], ['cleaned', 'clean-up'], ['medicine', 'cure'], ['scolded', 'scolding']];
  return h('div', { class: 'panel', id: 'meters-card' }, h('h3', {}, 'Care meters'),
    h('p', { class: 'muted' }, 'Meters of your own, 0-15 (energy, hygiene, fun …): each falls while the pet is awake and changes with what you set (a negative number lowers it). Secrets can depend on them; the status screen shows them from the game menu.'),
    ...ms.map((x, i) => h('div', { class: 'tools meterrow' }, h('b', { class: 'mono' }, x.name), ' starts at ', num(x.start ?? 15, 0, 15, v => setM(a => { a[i].start = v; })),
      ' falls by ', num(x.falls?.by ?? 0, 0, 15, v => setM(a => { if (v) a[i].falls = { every: a[i].falls?.every || 10, by: v }; else delete a[i].falls; })), ' every ', num(x.falls?.every ?? 10, 1, 15, v => setM(a => { if (a[i].falls) a[i].falls.every = v; })), ' min awake;',
      ' asleep +', num(x.rises?.asleep?.by ?? 0, 0, 15, v => setM(a => { a[i].rises = a[i].rises || {}; if (v) a[i].rises.asleep = { every: a[i].rises.asleep?.every || 5, by: v }; else delete a[i].rises.asleep; })), ' every ', num(x.rises?.asleep?.every ?? 5, 1, 15, v => setM(a => { if (a[i].rises?.asleep) a[i].rises.asleep.every = v; })), ' min;',
      ...RISE.map(([k, t]) => h('span', {}, ` ${t} `, num(x.rises?.[k] ?? 0, -15, 15, v => setM(a => { a[i].rises = a[i].rises || {}; if (v) a[i].rises[k] = v; else delete a[i].rises[k]; })))),
      h('button', { class: 'small', onclick: () => setM(a => a.splice(i, 1)) }, '✕'))),
    h('div', { class: 'tools' }, h('input', { id: 'meter-name', placeholder: 'name, e.g. energy', style: 'width:10em' }),
      h('button', { id: 'meter-add', onclick: () => { const v = (document.getElementById('meter-name').value || '').trim().toLowerCase(); if (!/^[a-z_][a-z0-9_]{0,7}$/.test(v) || ms.some(x => x.name === v)) { toast('a new name: letters, digits, _ (at most 8)'); return; } if (ms.length >= 6) { toast('at most 6 meters'); return; }
        setM(a => a.push({ name: v, start: 15, falls: { every: 10, by: 1 }, rises: {} })); } }, '+ Meter'),
      m ? h('label', {}, h('input', { type: 'checkbox', id: 'meter-menu', checked: !!mod('game_menu')?.params?.games?.includes('MG_meters'), onchange: e => commit(p => {
        const gm = ensureMod(p, 'game_menu', {}); gm.params.games = gm.params.games || []; gm.params.names = gm.params.names || []; const k = gm.params.games.indexOf('MG_meters');
        if (e.target.checked && k < 0) { gm.params.games.push('MG_meters'); gm.params.names.push('METER'); } if (!e.target.checked && k >= 0) { gm.params.games.splice(k, 1); gm.params.names.splice(k, 1); } }) }), ' status screen in the game menu') : null));
}

// poses / moves that change by the time of day or on a special day (module daytime): cells that replace the table's
function daytimeCard() {
  const m = mod('daytime'), sets = m?.params?.sets || [], evs = (mod('calendar')?.params?.events || []).map(e => e.name);
  const kind = S.table === 'char_state' ? 'poses' : 'moves';
  const setD = fn => commit(p => { ensureMod(p, 'rules', { vars: {}, rules: [] }); const x = ensureMod(p, 'daytime', { sets: [] }); fn(x.params.sets); if (!x.params.sets.length) p.modules.splice(p.modules.indexOf(x), 1); });
  const hx = n => n.toString(16).toUpperCase();
  const hr = (v, on) => h('input', { type: 'number', min: 0, max: 23, value: v, style: 'width:4em', onchange: e => on(Math.max(0, Math.min(23, +e.target.value))) });
  return h('div', { class: 'panel', id: 'daytime-card' }, h('h3', {}, 'By time of day'),
    h('p', { class: 'muted' }, `Cells of ${kind === 'poses' ? 'Poses by state' : 'Moves by state'} that change at some hours (or on a special day): a different walk at night, a party pose on a birthday. The first set that holds wins; the pet takes it up at its next change of state.`),
    ...sets.map((st, i) => h('div', { class: 'panel' }, h('div', { class: 'tools' }, h('b', {}, st.name),
        st.special_day ? h('span', {}, ' on ', h('select', { onchange: e => setD(a => { a[i].special_day = e.target.value; }) }, evs.map(n => h('option', { value: n, selected: st.special_day === n }, n))))
          : h('span', {}, ' from ', hr(st.hours[0], v => setD(a => { a[i].hours[0] = v; })), ':00 to ', hr(st.hours[1], v => setD(a => { a[i].hours[1] = v; })), ':00'),
        h('button', { class: 'small', onclick: () => setD(a => a.splice(i, 1)) }, '✕')),
      ...Object.entries(st[kind] || {}).flatMap(([c, row]) => Object.entries(row).map(([t, v]) => h('div', { class: 'tools' },
        `${charName(parseInt(c, 16))}, ${STATE_NAMES[parseInt(t, 16)] || 'state ' + t}: `, h('input', { value: v, maxlength: 2, class: 'mono', style: 'width:3.5em', onchange: e => { const x = e.target.value.toUpperCase(); if (/^[0-9A-F]{2}$/.test(x)) setD(a => { a[i][kind][c][t] = x; }); } }),
        h('button', { class: 'small', onclick: () => setD(a => { delete a[i][kind][c][t]; if (!Object.keys(a[i][kind][c]).length) delete a[i][kind][c]; if (!Object.keys(a[i][kind]).length) delete a[i][kind]; }) }, '✕')))),
      (() => { const cs = h('select', {}, Array.from({ length: 12 }, (_, c) => h('option', { value: hx(c) }, charName(c)))), ts = h('select', {}, Object.entries(STATE_NAMES).map(([k, n]) => h('option', { value: hx(+k) }, n)));
        return h('div', { class: 'tools' }, 'Add a cell: ', cs, ts, h('button', { class: 'small daytime-add', onclick: () => setD(a => { a[i][kind] = a[i][kind] || {}; a[i][kind][cs.value] = a[i][kind][cs.value] || {}; a[i][kind][cs.value][ts.value] = kind === 'poses' ? '00' : '00'; }) }, '+')); })())),
    h('div', { class: 'tools' }, h('button', { id: 'daytime-new', onclick: () => setD(a => a.push({ name: 'night', hours: [20, 6] })) }, '+ Set by hours'),
      evs.length ? h('button', { onclick: () => setD(a => a.push({ name: evs[0], special_day: evs[0] })) }, '+ Set for a special day') : null));
}

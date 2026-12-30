'use strict';
/* Evolution tree: the whole tree on one page. The eggs to choose from (the eggs module: 2-4, each hatching its own
   baby), then for each egg every character it can grow into, with every way out of it in words: the evolution
   table's (care and discipline mistakes, checked in order) and the secrets' (any condition the secret engine knows,
   an egg of their own included). "+ Add a way" opens a new secret that grows out of that character (and, with
   several eggs, only from that egg); secrets are edited where they are made. What the tree costs comes from the
   room check, with what is cheap and what is not. */

const TREE = { egg: 0 };
const EGG_L = 'ABCD';
const eggList = () => mod('eggs')?.params?.eggs?.length ? mod('eggs').params.eggs : [{ baby: 1 }];
function setEggs(fn) {
  commit(p => {
    let m = p.modules.find(x => x.use === 'eggs');
    const list = JSON.parse(JSON.stringify(m ? m.params.eggs : [{ baby: 1 }]));
    fn(list);
    if (list.length < 2) {
      if (mod('roster')?.params?.egg_b_characters && !confirm('Removing the egg selector discards all egg B copies. Continue?')) return;
      if (m) p.modules.splice(p.modules.indexOf(m), 1);
      const roster = p.modules.find(x => x.use === 'roster');
      if (roster?.params) {
        delete roster.params.per_egg;
        delete roster.params.egg_b_characters;
        S.editEgg='A';
      }
      return;
    }
    if (!m) {
      if (!p.modules.some(x => x.use === 'bank1_tables' || x.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
      m = addModule(p, 'eggs', { eggs: [] }); p.target = 'emulator16';
    }
    m.params = { eggs: list };
  });
}

// an egg's own picture: a scene drawn in place of it (scenes "backgrounds" with "egg": letter), on the egg screen and while it incubates
const eggLook = x => (mod('scenes')?.params?.backgrounds || []).find(g => g.egg === x && !g.hint_for)?.scene || '';
function setEggLook(x, scene) {
  commit(p => {
    let m = p.modules.find(q => q.use === 'scenes');
    if (!scene && !m) return;
    if (scene) { ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); m = ensureMod(p, 'scenes', { scenes: [] }); ensureMod(p, 'rules', { vars: {}, rules: [] }); }
    const bgs = m.params.backgrounds = (m.params.backgrounds || []).filter(g => !(g.egg === x && !g.hint_for));
    if (scene) bgs.unshift({ scene, egg: x });
    if (!bgs.length) delete m.params.backgrounds;
  });
}
function eggsPanel() {
  const two = mod('two_eggs') || mod('p2_two_eggs');
  if (two) return h('div', { class: 'secpanel', id: 'tree-eggs' }, h('h3', {}, 'Eggs'),
    h('p', { class: 'muted' }, 'This project already has two eggs: the two editions\' (', two.use, '), egg A and egg B, both hatching the baby. Secrets can still tell them apart ("Which egg it hatched from"). For 2-4 eggs of your own, each with its own baby, take that module out first.'),
    two.use === 'two_eggs' ? ['A', 'B'].map((x, i) => h('div', { class: 'treerow egg-row', 'data-egg': i }, h('b', {}, `Egg ${x}`), ' looks like ',
      h('select', { class: 'egg-look', onchange: ev => setEggLook(x, ev.target.value) }, h('option', { value: '', selected: !eggLook(x) }, 'its edition\'s egg'),
        scnList().map(sc => h('option', { value: sc.name, selected: eggLook(x) === sc.name }, `scene: ${sc.name}`)))))
      : h('p', { class: 'muted' }, 'Egg pictures of your own do not fit here: the two P2 editions fill the second half of the ROM.'));
  const eggs = eggList(), ids = charIdsAll();
  const row = (e, i) => h('div', { class: 'treerow egg-row', 'data-egg': i },
    h('b', {}, `Egg ${EGG_L[i]}`), ' ',
    eggs.length > 1 ? h('input', { type: 'text', class: 'egg-name', placeholder: `Egg ${EGG_L[i]}`, value: e.name || '', maxlength: 24, style: 'width:9em',
      onchange: ev => setEggs(l => { l[i].name = ev.target.value.trim() || undefined; }) }) : null,
    ' hatches ', h('select', { class: 'egg-baby', onchange: ev => setEggs(l => { l[i].baby = +ev.target.value; delete l[i].branch; }) },
      ids.map(c => h('option', { value: c, selected: (e.baby || 1) === c }, nameOf(c) + (c === 1 ? ' (the baby)' : '')))),
    eggs.length > 1 ? h('span', {}, ' looks like ', h('select', { class: 'egg-look', onchange: ev => setEggLook(EGG_L[i], ev.target.value) },
      h('option', { value: '', selected: !eggLook(EGG_L[i]) }, 'the stock egg'),
      scnList().map(sc => h('option', { value: sc.name, selected: eggLook(EGG_L[i]) === sc.name }, `scene: ${sc.name}`)))) : null,
    eggs.length > 1 ? h('button', { class: 'egg-remove', onclick: () => { setEggs(l => l.splice(i, 1)); TREE.egg = 0; } }, 'Remove') : null);
  return h('div', { class: 'secpanel', id: 'tree-eggs' }, h('h3', {}, 'Eggs'),
    h('p', { class: 'muted' }, eggs.length > 1
      ? 'At power-on and after a death (A+C) an egg screen shows the egg with its letter\'s number: A goes to the next egg, B picks it. Each egg hatches its own baby, which grows up as that character does in the evolution table; secrets can tell the eggs apart. An egg can look like a scene of your own (draw it on the Scenes page): it is shown on the egg screen and while it incubates.'
      : 'One egg, as the toy has. Add eggs to let the player choose: each can hatch its own baby (any character) and grow its own way.'),
    eggs.map(row),
    h('div', { class: 'tools' }, eggs.length < 4 ? h('button', { id: 'egg-add', onclick: () => setEggs(l => l.push({ baby: 1 })) }, '+ Add an egg') : h('span', { class: 'muted' }, 'Four eggs at most (one A press each on the egg screen).')));
}

// the ways out of character c on branch nb (table), and the secrets that grow out of it (for egg e of n)
function waysOut(evo, design, c, nb, e, n) {
  if (typeof nb === 'string') {             // on a secret's set line ("then" steps): only its next step
    const [i, k] = nb.slice(1).split('-').map(Number), th = (design.secrets[i] || {}).then || [];
    return k < th.length ? [{ kind: 'path', mi: 0, to: th[k].character, nb: k + 1 < th.length ? `s${i}-${k + 1}` : (th[k].branch ?? 15), words: `“${design.secrets[i].name || 'secret'}” goes on` }] : [];
  }
  const br = {}; for (const b of evo.branches) br[b.branch] = b.entries || (evo.branches.find(x => x.branch === b.same_as) || {}).entries || [];
  const out = [];
  (nb !== 15 && br[nb] || []).forEach((x, i, all) => {
    const always = !x.min_care_mistakes && !x.min_discipline_mistakes;
    const parts = []; if (x.min_care_mistakes) parts.push(`${x.min_care_mistakes} or more care mistakes`); if (x.min_discipline_mistakes) parts.push(`${x.min_discipline_mistakes} or more discipline mistakes`);
    const swap = mod('roster')?.params?.per_egg?.[EGG_L[e]]?.[hexId(x.character)];
    out.push({ kind: 'table', to: swap ? parseInt(swap, 16) : x.character, nb: x.next_branch, words: always ? (i === 0 ? 'always' : 'otherwise') : (i ? 'else, with ' : 'with ') + parts.join(' and ') });
  });
  (design.secrets || []).forEach((s, i) => {
    const fits = (s.from || []).some(f => typeof f === 'object' ? f.character === c && f.branch === nb : f === c);
    if (!fits) return;
    const eggC = (s.conditions || []).find(x => x.type === 'egg');
    if (eggC && n > 1 && EGG_L.indexOf(eggC.value) !== e) return;
    const conds = (s.conditions || []).filter(x => !(x.type === 'egg' && n > 1)).map(condWords);
    const tr = s.trigger || {};
    const when = tr.type === 'time' ? (tr.minutes_alive ? `once it is ${tr.minutes_alive} minutes old` : `after ${tr.minutes_in_stage} minutes as ${nameOf(c)}`) : 'when it evolves';
    out.push({ kind: 'secret', mi: S.project.modules.findIndex(x => x.use === 'secrets'), to: s.character, nb: s.then?.length ? `s${i}-0` : (s.branch ?? 15), i, words: `${when}${conds.length ? ', if ' + conds.join(' and ') : ''}` + (s.name ? ` (“${s.name}”)` : '') });
  });
  // secret paths (the secret_path module): from the character whose care counts onto the first step, then step by step
  for (const m of S.project.modules.filter(x => x.use === 'secret_path')) {
    const mi = S.project.modules.indexOf(m);
    const q = m.params || {}, cd = q.conditions || {}, steps = q.path || [], parts = [];
    if (cd.care_mistakes_max != null) parts.push(`${cd.care_mistakes_max === 0 ? 'no' : cd.care_mistakes_max + ' or fewer'} care mistakes`);
    if (cd.discipline_mistakes_max != null) parts.push(`${cd.discipline_mistakes_max === 0 ? 'no' : cd.discipline_mistakes_max + ' or fewer'} discipline mistakes`);
    if (cd.snacks_max != null) parts.push(`${cd.snacks_max === 0 ? 'no' : cd.snacks_max + ' or fewer'} snacks`);
    const name = q.name || 'secret path';
    if (!steps.length) continue;
    if ((q.from ?? 1) === c && !steps.some(st => st.character === c && (st.branch ?? 15) === nb))
      out.push({ kind: 'path', mi, to: steps[0].character, nb: steps[0].branch ?? 15, words: `“${name}”: if it had ${parts.join(' and ') || 'any care'} as ${nameOf(c)}` });
    steps.forEach((st, i) => { if (i + 1 < steps.length && st.character === c && (st.branch ?? 15) === nb)
      out.push({ kind: 'path', mi, to: steps[i + 1].character, nb: steps[i + 1].branch ?? 15, words: `“${name}” goes on` }); });
  }
  // secrets and secret paths come before the table, in the order of their modules (the first that holds takes the pet;
  // seen in the emulator), secrets in their own order; then the table
  return out.filter(w => w.kind !== 'table').sort((a, b) => a.mi - b.mi).concat(out.filter(w => w.kind === 'table'));
}

function treeNodes(evo, design, e, n, baby, nb0) {
  const seen = new Set(), rows = [];
  const walk = (c, nb, depth, how) => {
    const k = c + '|' + nb, again = seen.has(k); seen.add(k);
    rows.push({ c, nb, depth, how, again });
    if (again || depth > 8) return;
    for (const w of waysOut(evo, design, c, nb, e, n)) walk(w.to, w.nb, depth + 1, w);
  };
  walk(baby, nb0, 0, null);
  return rows;
}

function treeView() {
  const eggs = mod('two_eggs') || mod('p2_two_eggs') ? [{baby: 1}, {baby: 1}] : eggList(), n = eggs.length; if (TREE.egg >= n) TREE.egg = 0;
  const design = secDesign();
  const body = h('div', { id: 'tree-body' }, h('span', { class: 'spinner' }));
  chartData().then(data => {
    const evo = data.evo, e = TREE.egg, egg = eggs[e], baby = egg.baby || 1;
    const first = {}; for (const b of evo.branches) for (const x of b.entries || []) if (first[x.character] == null) first[x.character] = x.next_branch;
    const nb0 = egg.branch ?? (baby === 1 ? 0 : first[baby] ?? 15);
    const rows = treeNodes(evo, design, e, n, baby, nb0);
    const multi = {}; for (const k of new Set(rows.map(r => r.c + '|' + r.nb))) { const c = +k.split('|')[0]; multi[c] = (multi[c] || 0) + 1; }
    const add = (c, nb) => {
      const from = evo.branches.filter(b => (b.entries || []).some(x => x.character === c)).length > 1 || nb !== (first[c] ?? nb) ? { character: c, branch: nb } : c;
      startDraft({ from: [from], conditions: n > 1 ? [{ type: 'egg', value: EGG_L[e] }] : [] });
      S.tab = 'secrets'; render(); document.getElementById('sec-draft')?.scrollIntoView({ block: 'start' });
    };
    body.replaceChildren(
      n > 1 ? h('div', { class: 'tabs small', id: 'tree-egg-tabs' }, eggs.map((x, i) => h('a', { class: i === e ? 'on' : '', 'data-egg': i, onclick: () => { TREE.egg = i; render(); } }, x.name || `Egg ${EGG_L[i]}`))) : null,
      h('div', { class: 'tree', id: 'tree-list' }, rows.map(r => h('div', { class: 'tnode' + (r.again ? ' again' : ''), style: `margin-left:${r.depth * 28}px`, 'data-c': r.c },
        r.how ? h('span', { class: 'tway ' + r.how.kind, title: { secret: 'a secret (checked before the table)', path: 'a secret path (it sets the line, whatever the table says)', table: 'the evolution table' }[r.how.kind] }, { secret: '★ ', path: '◆ ', table: '→ ' }[r.how.kind], r.how.words) : h('span', { class: 'tway' }, `${eggs[e].name || 'The egg'} hatches`),
        r.again ? h('b', { class: 'tname' }, eggCharacterName(r.c,EGG_L[e])) : h('span', { class: 'tpic' }, lcdCanvas(eggFrames(r.c,EGG_L[e])[(r.c < 12 ? charInfo(r.c).idle : 0) || 0] || eggFrames(r.c,EGG_L[e])[0], 2), h('b', { class: 'tname' }, eggCharacterName(r.c,EGG_L[e]))),
        multi[r.c] > 1 && typeof r.nb === 'number' && r.nb !== 15 ? h('span', { class: 'muted' }, ` (branch ${r.nb})`) : null,
        r.again ? h('span', { class: 'muted' }, ' (as above)')
          : r.nb === 15 && !waysOut(evo, design, r.c, r.nb, e, n).length ? h('span', { class: 'muted' }, ' final')
          : null,
        !r.again ? h('button', { class: 'small tree-add', title: `a secret that grows out of ${eggCharacterName(r.c,EGG_L[e])}${n > 1 ? ', only from ' + (eggs[e].name || 'egg ' + EGG_L[e]) : ''}`, onclick: () => add(r.c, r.nb) }, '+ Add a way') : null,
        r.how?.kind === 'secret' ? h('button', { class: 'small', onclick: () => { SEC.draft = { i: r.how.i, s: draftOf(design.secrets[r.how.i]), step: 4 }; S.tab = 'secrets'; render(); document.getElementById('sec-draft')?.scrollIntoView({ block: 'start' }); } }, 'Edit') : null))),
      h('p', { class: 'muted' }, 'Ways are listed in the order the game tries them: secrets (★) and secret paths (◆, a set line of characters once the care held) come first, in the order of their modules (the first that holds takes the pet; reorder modules in the list on the left), then the evolution table, top to bottom. A way marked "as above" leads to a character already shown in this tree.'));
  }).catch(err => body.replaceChildren(h('p', { class: 'err' }, String(err.message || err))));
  return [h('h2', {}, 'Evolution tree'),
    h('p', { class: 'lead' }, 'The whole tree on one page: the eggs, then everything each egg can grow into and every way there. Ways by care and discipline mistakes are the evolution table\'s (Tables tab); any other way is a secret: "+ Add a way" makes one that grows out of that character, with any condition (hearts given back, food, games, codes, the calendar, time …).'),
    eggsPanel(), body, spacePanel()];
}

// what the tree costs, from the room check; and what is cheap
function spacePanel() {
  const r = ROOM.rep, design = secDesign(), n = (design.secrets || []).length;
  const mine = ['eggs', 'secrets', 'rules', 'secret_path', 'tables', 'bank1_tables'];
  const used = []; for (const a of r?.areas || []) for (const u of a.used_by || []) if (mine.includes(u.module)) used.push(`${u.title}: ${u.words} words (${{ bank0: 'main code', bank1: 'second area', high: '16 KB area' }[a.area] || a.area})`);
  const e = r?.evolution;
  return h('div', { class: 'secpanel', id: 'tree-space' }, h('h3', {}, 'Space'),
    h('ul', {},
      h('li', {}, `Secrets: ${n} of 12.`),
      e && !e.error ? h('li', {}, `Evolution table: ${e.rules} rules; the game's own table holds ${e.room / 2}${e.need > e.room ? ' (more are moved, taking about ' + (e.moved_words - e.room) + ' words of main code)' : ''}.`) : null,
      ...used.map(t => h('li', {}, t)),
      !r ? h('li', { class: 'muted' }, 'The room check runs after each change …') : null),
    h('p', { class: 'muted' }, 'Cheapest first: a way by care and discipline mistakes alone is a table rule (2 words). A secret adds rules; secrets that count the same thing (care mistakes in this stage, say) share one counter. The egg screen and hatching take about 65 words of main code for two eggs, 5 more for each further egg. Two eggs with the same baby that part ways only later cost one egg condition per secret.'));
}

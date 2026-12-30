'use strict';
/* Game builder (tamakit/game_builder.py): a game from pieces and their roles. Two shapes: a runner (pieces come from
   the right; B jumps; jump over it, catch it, grab it in the air, dodge it) or fall (pieces fall down three lanes; A and
   B move; catch it or dodge it). One or two pieces in flight at once. Draw each piece (8 x 8), set the rounds, the
   points to win and the hits that lose, then add it: it becomes a minigame of the project, in the game menu. */
const GBD = { spec: null };
const GB_ROLES = [['jump', 'on the ground: jump over it'], ['catch', 'on the ground: stay down to catch it'], ['grab', 'in the air: jump to grab it'], ['dodge', 'in the air: stay down to dodge it']];
const GB_FALL_ROLES = [['catch', 'be in its lane to catch it'], ['dodge', 'be out of its lane to dodge it']];
const R8 = s => s.split('/');
const GB_PRESETS = {
  rocks: { name: 'rocks', title: 'ROCKS', pieces: [{ name: 'rock', role: 'jump', rows: R8('......../......../...##.../..####../.######./.######./########/########') }], rounds: 8, win: 5, hits: 3, speed: 3 },
  apples: { name: 'apples', title: 'APPLE', pieces: [{ name: 'apple', role: 'catch', rows: R8('....#.../...#..../.######./########/########/########/.######./..####..') }, { name: 'bird', role: 'dodge', rows: R8('......../#......#/##....##/.######./..####../...##.../......../........') }], rounds: 8, win: 6, hits: 3, speed: 3 },
  stars: { name: 'stars', title: 'STARS', pieces: [{ name: 'star', role: 'grab', rows: R8('...##.../...##.../########/.######./..####../.##..##./##....##/........') }], rounds: 8, win: 5, hits: 3, speed: 2 },
  hail: { name: 'hail', title: 'HAIL', pieces: [{ name: 'hail', role: 'dodge', rows: R8('..####../.######./########/########/.######./..####../......../........') }, { name: 'rock', role: 'jump', rows: R8('......../......../...##.../..####../.######./.######./########/########') }], rounds: 10, win: 7, hits: 3, speed: 2 },
  drops: { name: 'drops', title: 'DROPS', shape: 'fall', pieces: [{ name: 'drop', role: 'catch', rows: R8('...##.../...##.../..####../.######./.######./.######./..####../........') }, { name: 'rock', role: 'dodge', rows: R8('......../......../...##.../..####../.######./.######./########/########') }], rounds: 10, win: 6, hits: 3, speed: 6 },
  duo: { name: 'duo', title: 'DUO', together: 2, gap: 3, pieces: [{ name: 'rock', role: 'jump', rows: R8('......../......../...##.../..####../.######./.######./########/########') }], rounds: 6, win: 8, hits: 4, speed: 3 } };
GB_PRESETS.simon = { name: 'simon', title: 'SIMON', shape: 'pattern', rounds: 5, win: 3, speed: 12 };
const GB_MARKS = [R8('...#..../..##..../.#######/########/.#######/..##..../...#..../........'), R8('..####../.######./########/########/########/.######./..####../........'),
  R8('....#.../....##../#######./########/#######./....##../....#.../........')];
const gbN = sp => sp.rounds * (sp.together || 1);           // pieces in a game: one a round, or two
async function gbInstall(spec) {     // a built game into the project: a minigame module and a game menu entry
    const r = await api('games/build', { spec }); if (!r.ok) { toast(r.error, 6000); return; }
    commit(p => { ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); if (p.target !== 'emulator16') p.target = 'emulator16';
      p.modules = p.modules.filter(m => !(m.use === 'minigame' && typeof m.params.program === 'object' && m.params.program.name === spec.name));
      if (!p.modules.some(m => m.use === 'bank1_tables' || m.use === 'p2_two_eggs')) addModule(p, 'bank1_tables', {});
      addModule(p, 'minigame', { program: r.program }, true);
      const gm = ensureMod(p, 'game_menu', {}); gm.params.games = gm.params.games || []; gm.params.names = gm.params.names || [];
      if (!gm.params.games.includes('MG_' + spec.name)) { gm.params.games.push('MG_' + spec.name); gm.params.names.push((spec.title || spec.name).toUpperCase().slice(0, 5)); } });
    toast(`${spec.title || spec.name} is in the game menu. Build to play it.`);
  }

function builderPanel() {
  GBD.spec = GBD.spec || JSON.parse(JSON.stringify(GB_PRESETS.rocks));
  const sp = GBD.spec, re = () => render();
  const num = (k, lo, hi, label) => h('label', {}, ` ${label} `, h('input', { type: 'number', min: lo, max: hi, value: sp[k], style: 'width:4em', onchange: e => { sp[k] = Math.max(lo, Math.min(hi, +e.target.value)); re(); } }));
  const install = gbInstall;

  const fall = sp.shape === 'fall', pat = sp.shape === 'pattern', roles = fall ? GB_FALL_ROLES : GB_ROLES;
  const resize = () => { if (sp.sequence) sp.sequence = Array.from({ length: gbN(sp) }, (_, i) => sp.sequence[i] ?? 0); sp.win = Math.min(sp.win, gbN(sp)); };
  const pieces = (sp.pieces || []).map((pc, i) => h('div', { class: 'panel gbpiece' }, h('div', { class: 'tools' }, h('b', {}, pc.name || 'piece ' + (i + 1)),
      h('select', { class: 'gb-role', onchange: e => { pc.role = e.target.value; re(); } }, roles.map(([k, t]) => h('option', { value: k, selected: pc.role === k }, t))),
      sp.pieces.length > 1 ? h('button', { class: 'small', onclick: () => { sp.pieces.splice(i, 1); re(); } }, '✕') : null),
    scnPixelEditor(pc.rows, rows => { pc.rows = rows.map(r => r.slice(0, 8).padEnd(8, '.')).slice(0, 8); while (pc.rows.length < 8) pc.rows.push('........'); re(); })));
  return [h('h3', {}, 'Build a game from pieces'),
    h('p', { class: 'muted' }, pat ? 'The pet shows a sequence of marks, one more each round, with a beep each; the player repeats it with A, B and C. A wrong key, or none for a while, ends the game. Draw the three marks below.' : fall ? 'Pieces fall down one of three lanes; A moves left, B moves right. Give each piece a role, then the rules.' : 'Pieces come from the right; B jumps. Give each piece a role, then the rules.', ' Ready-made: pick one to start from or to add as it is.'),
    h('div', { class: 'tools' }, h('label', {}, 'Shape ', h('select', { id: 'gb-shape', onchange: e => { sp.shape = e.target.value; if (sp.shape === 'runner') delete sp.shape;
        if (sp.shape === 'pattern') { sp.rounds = Math.min(6, Math.max(2, sp.rounds)); sp.win = Math.min(sp.win, sp.rounds); sp.speed = 12; delete sp.together; delete sp.gap; delete sp.sequence; re(); return; }
        sp.pieces = sp.pieces?.length ? sp.pieces : JSON.parse(JSON.stringify(GB_PRESETS.rocks.pieces));
        const ok = (sp.shape === 'fall' ? GB_FALL_ROLES : GB_ROLES).map(r => r[0]); for (const pc of sp.pieces) if (!ok.includes(pc.role)) pc.role = 'catch';
        sp.speed = sp.shape === 'fall' ? 6 : 3; re(); } },
        h('option', { value: 'runner', selected: !fall && !pat }, 'runner: things come from the right'), h('option', { value: 'fall', selected: fall }, 'fall: things drop down three lanes'),
        h('option', { value: 'pattern', selected: pat }, 'pattern: repeat the marks (memory)'))),
      pat ? null : h('label', {}, ' pieces at once ', h('select', { id: 'gb-together', onchange: e => { sp.together = +e.target.value; if (sp.together === 1) { delete sp.together; delete sp.gap; } else sp.gap = sp.gap || (fall ? 2 : 3); resize(); re(); } },
        h('option', { value: 1, selected: (sp.together || 1) === 1 }, 'one'), h('option', { value: 2, selected: sp.together === 2 }, 'two'))),
      !pat && sp.together === 2 ? num('gap', 2, 6, 'the second this many steps behind') : null),
    h('div', { class: 'tools' }, 'Start from: ', Object.keys(GB_PRESETS).map(k => h('button', { class: 'small', onclick: () => { GBD.spec = JSON.parse(JSON.stringify(GB_PRESETS[k])); re(); } }, k)),
      h('span', { class: 'sep' }), 'Add as it is: ', Object.keys(GB_PRESETS).map(k => h('button', { class: 'small', id: 'gb-install-' + k, onclick: () => install(GB_PRESETS[k]) }, '+ ' + GB_PRESETS[k].title))),
    h('div', { class: 'tools' }, h('label', {}, 'Name ', h('input', { value: sp.name, style: 'width:8em', onchange: e => { sp.name = e.target.value.trim().toLowerCase(); re(); } })),
      h('label', {}, ' menu title ', h('input', { value: sp.title || '', maxlength: 5, style: 'width:5em', onchange: e => { sp.title = e.target.value.toUpperCase(); re(); } })),
      pat ? [num('rounds', 2, 6, 'rounds (the longest sequence)'), num('win', 0, sp.rounds, 'rounds to win'), num('speed', 4, 40, 'ticks each mark is shown')] :
      [h('label', {}, ' rounds ', h('input', { type: 'number', min: 1, max: 15, value: sp.rounds, style: 'width:4em', onchange: e => { sp.rounds = Math.max(1, Math.min(15, +e.target.value)); resize(); re(); } })), num('win', 0, Math.min(15, gbN(sp)), 'points to win'), num('hits', 1, 15, 'hits that lose'), num('speed', 1, 15, 'speed (ticks a step, lower = faster)')]),
    ...(pat ? [h('div', { class: 'gbpieces', id: 'gb-marks' }, ['A (left)', 'B (middle)', 'C (right)'].map((t, k) => h('div', { class: 'panel gbpiece' }, h('b', {}, `${t}'s mark`),
        scnPixelEditor((sp.marks || GB_MARKS)[k], rows => { sp.marks = sp.marks || JSON.parse(JSON.stringify(GB_MARKS)); sp.marks[k] = rows.map(r => r.slice(0, 8).padEnd(8, '.')).slice(0, 8); while (sp.marks[k].length < 8) sp.marks[k].push('........'); re(); }))))]
      : [gbTimeline(sp, re),
    h('div', { class: 'gbpieces' }, pieces, sp.pieces.length < 2 ? h('button', { onclick: () => { sp.pieces.push({ name: 'piece 2', role: 'catch', rows: Array(8).fill('........') }); re(); } }, '+ A second kind of piece') : null)]),
    h('div', { class: 'tools' }, h('button', { class: 'primary', id: 'gb-add', onclick: () => install(sp) }, 'Add this game to the project'))];
}

// the rounds in order: drag a piece onto a round to fix what comes then (or leave it random)
function gbTimeline(sp, re) {
  const fixed = Array.isArray(sp.sequence);
  const chip = k => { const c = lcdCanvas(sp.pieces[k].rows, 3); c.draggable = true; c.title = `drag onto a round: ${sp.pieces[k].role}`;
    c.addEventListener('dragstart', e => { e.dataTransfer.setData('text/plain', String(k)); }); return h('span', { class: 'gl gbchip', 'data-k': k }, c); };
  const two = sp.together === 2;
  const slot = i => { const k = fixed ? sp.sequence[i] : null, lab = two ? `${(i >> 1) + 1}${'ab'[i & 1]}` : String(i + 1);
    const el = h('div', { class: 'gbslot', 'data-i': i, title: two ? `round ${(i >> 1) + 1}, ${i & 1 ? 'second' : 'first'} piece` : `round ${i + 1}` }, h('small', { class: 'muted' }, lab), k != null && sp.pieces[k] ? lcdCanvas(sp.pieces[k].rows, 3) : h('span', { class: 'muted' }, '?'));
    el.addEventListener('dragover', e => e.preventDefault());
    el.addEventListener('drop', e => { e.preventDefault(); const kk = +e.dataTransfer.getData('text/plain'); if (!fixed) sp.sequence = Array(gbN(sp)).fill(0); sp.sequence[i] = kk; re(); });
    el.addEventListener('click', () => { if (!fixed) return; sp.sequence[i] = (sp.sequence[i] + 1) % sp.pieces.length; re(); });
    return el; };
  return h('div', { class: 'panel', id: 'gb-timeline' }, h('div', { class: 'tools' }, h('b', {}, 'Rounds in order '),
      h('label', {}, h('input', { type: 'checkbox', checked: !fixed, onchange: e => { if (e.target.checked) delete sp.sequence; else sp.sequence = Array(gbN(sp)).fill(0); re(); } }), ' random'),
      h('span', { class: 'muted' }, fixed ? ' — drag a piece onto a round (or click a round to change it)' : ' — each round picks a piece at random; drag a piece onto a round to set the order')),
    h('div', { class: 'tools' }, 'Pieces: ', sp.pieces.map((_, k) => chip(k))),
    h('div', { class: 'gbslots' }, Array.from({ length: gbN(sp) }, (_, i) => slot(i))));
}

// Compact examples use the minigame language directly. Embed the program in
// the project so it stays editable even when moved to a different computer.
async function installCompact(name, rules=null, checkFit=false) {
  const project = S.project;
  try {
    const ids = name === 'arcade' ? ['reels','twenty'] : [name];
    const loaded = Array.isArray(name) ? name.map(program=>({program})) : typeof name==='object' ? [{program:name}] : await Promise.all(ids.map(id=>api('gamefile?path=' + encodeURIComponent('games/pack/' + id + '.json'))));
    if (S.project !== project || S.pets) return;
    const gm = mod('game_menu');
    if (gm && !gm.params?.games) return toast('Choose explicit game menu entries in Advanced before adding this game.', 6000);
    const pending = loaded.map(r=>r.program).filter(g=>!gm?.params.games.includes('MG_'+g.name));
    const field=rules?.format==="tamakit-scene/1"?"scene":"graphics";
    if (rules && !project[field] && pending.length !== loaded.length) return toast('A game with this name is already installed.');
    if (!pending.length && !rules) return toast('Already installed.');
    const limit = mod('p2_two_eggs') ? 4 : (mod('fish_stack') || (family()==='P1' && S.project.compact_games) ? 8 : 5);
    if ((gm?.params.games.length ?? 1)+pending.length>limit) return toast(`The game menu holds ${limit} entries. Free a slot in Advanced first.`, 6000);
    const place = p => {
      p.target = 'emulator16';
      ensureMod(p, 'overlay_repack', {});
      if (!mod('bank1_tables') && !mod('p2_two_eggs')) addModule(p, 'bank1_tables', {});
      ensureMod(p, 'overlays_bank1', {});
      const menu = addModule(p, 'game_menu', { games: ['stock'], names: [family() === 'P2' ? 'GAME' : 'GUESS'] });
      if (rules) {
        p[field]=rules;
        for (const {program} of loaded) {
          const idx=menu.params.games.indexOf('MG_'+program.name);
          if(idx<0) continue;
          const m=p.modules.find(x=>x.use==='minigame' && x.params.program.name===program.name);
          if(m) m.params.program=program;
          if(menu.params.names?.length) menu.params.names[idx]=program.title;
        }
      }
      for (const program of pending) {
        menu.params.games.push('MG_' + program.name);
        if (menu.params.names?.length) menu.params.names.push(program.title);
        addModule(p, 'minigame', { program }, true);
      }
    };
    if(checkFit){
      const candidate=formCopy(project);
      place(candidate);
      candidate.compact_games=true;
      const room=await api('room',{project:candidate});
      if(!room.ok)throw Error(room.problem?.title || 'This combination does not fit. Free space first.');
      if(project!==S.project)return;
      commit(p=>Object.assign(p,candidate));
    }else commit(place);
    toast(rules ? 'Graphical arcade ready. Build to play.' : pending.map(g=>g.title).join(' + ') + ' added. Build to play it.');
    return true;
  } catch (e) { if(checkFit)throw e;toast(e.message, 6000); }
}

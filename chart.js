/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Growth chart: drawn from the project's own evolution table (any design: loops, a secret path through the baby,
   new characters 12-13, one secret per egg), with each character's everyday picture, its name and the condition
   that leads to it. Secret characters can show "?" and hide their conditions; the chart exports as a PNG.
   One canvas renderer serves the page and the export, so what you share is what you see.
   Settings live in the project file under "chart" (the compiler ignores it): {"secret": [ids], "hide": bool, "hide_names": bool}. */

const CHART = { eggB: null, eggBBase: null, stockEvo: null, stockEvoBase: null, death: {}, dying: {} };
// the death screens come from an emulator run (the server keeps them on disk, once per ROM); nothing waits for them:
// the chart is drawn without its death row and drawn again when they arrive
function deathNow(b) {
  if (CHART.death[b]) return CHART.death[b];
  if (!CHART.dying[b]) CHART.dying[b] = api('death?base=' + encodeURIComponent(b)).then(r => {
    CHART.death[b] = r.screens;
    if (document.getElementById('growth')) render();         // a chart on the screen: draw it again with its death row
  }).catch(() => { delete CHART.dying[b]; });
  return null;
}

async function chartData() {
  const p = S.project, b = base();
  if (CHART.stockEvoBase !== b) { CHART.stockEvo = await api('table?base=' + encodeURIComponent(b) + '&name=evolution'); CHART.stockEvoBase = b; }
  const eggB = p.inputs.egg_b && p.modules.some(m => m.use === 'two_eggs' || m.use === 'p2_two_eggs') ? p.inputs.egg_b : null;
  if (eggB && CHART.eggBBase !== eggB) { CHART.eggB = (await api('roster?base=' + encodeURIComponent(eggB))).characters; CHART.eggBBase = eggB; }
  const death = { A: deathNow(b) }; if (eggB) death.B = deathNow(eggB);
  return { evo: mod('tables')?.params?.evolution || CHART.stockEvo, eggB: eggB ? CHART.eggB : null, eggBName: eggB, death };
}

const chartSettings = () => S.project.chart || {};
function setChart(fn) { commit(p => { p.chart = Object.assign({}, p.chart || {}); fn(p.chart); if (!Object.keys(p.chart).length) delete p.chart; }, true); }

// the graph: nodes are (character, branch it follows next); egg -> baby is fixed in the ROM, then the table
function gcGraph(evo, perEggB, paths) {
  const br = {}; for (const b of evo.branches) br[b.branch] = b.entries || (evo.branches.find(x => x.branch === b.same_as) || {}).entries || [];
  const nodes = [], byKey = {}, edges = [];
  const node = (c, nb, depth) => {
    const k = c + '|' + nb;
    if (!byKey[k]) { byKey[k] = { key: k, c, cB: perEggB[c] ?? c, nb, depth, kids: [] }; nodes.push(byKey[k]); }
    return byKey[k];
  };
  const egg = node(0, -1, 0), baby = node(1, 0, 1); edges.push({ from: egg, to: baby, cond: 'hatches' }); egg.kids.push(baby);
  const queue = [baby];
  while (queue.length) {
    const n = queue.shift(); if (n.nb === 15 || !br[n.nb]) continue;
    const ents = br[n.nb];
    ents.forEach((e, i) => {
      const fresh = !byKey[e.character + '|' + e.next_branch];
      const kid = node(e.character, e.next_branch, n.depth + 1);
      const always = e.min_care_mistakes === 0 && e.min_discipline_mistakes === 0;
      const parts = []; if (e.min_care_mistakes) parts.push(`${e.min_care_mistakes}+ care`); if (e.min_discipline_mistakes) parts.push(`${e.min_discipline_mistakes}+ disc.`);
      const cond = always ? (i === 0 ? 'always' : 'otherwise') : parts.join(', ');
      edges.push({ from: n, to: kid, cond, order: i, back: !fresh && kid.depth <= n.depth });
      if (!n.kids.includes(kid)) n.kids.push(kid);
      if (fresh) queue.push(kid);
    });
  }
  // secret paths (the secret_path module): from the character whose care counts, one set character per evolution
  for (const P of paths || []) {
    let prev = nodes.filter(n => [].concat(P.from).some(f => typeof f === 'object' ? n.c === f.character && n.nb === f.branch : n.c === f));
    P.steps.forEach((st, i) => {
      const k = st.character + '|' + (st.branch ?? 15);
      const kid = byKey[k] || node(st.character, st.branch ?? 15, Math.max(...prev.map(n => n.depth)) + 1);
      for (const n of prev) { edges.push({ from: n, to: kid, cond: i === 0 ? P.label : `${P.name}, step ${i + 1}`, special: true }); if (!n.kids.includes(kid)) n.kids.push(kid); }
      prev = [kid];
    });
  }
  return { nodes, edges };
}

// default secrets: characters reached only beyond the adults (egg 0, baby 1, child 2, teen 3, adult 4), as the stock
// secret is; any other (a secret path through the baby, say) is marked in the Secrets list
function defaultSecrets(g) {
  const ids = [...new Set(g.nodes.flatMap(n => [n.c, n.cB]))];
  return ids.filter(c => g.nodes.filter(n => n.c === c || n.cB === c).every(n => n.depth >= 5));
}

function gcLayout(g, heightOf, GY) {   // columns by first depth; rows in the order the parents were placed; boxes as tall as they need
  const cols = {};
  const place = n => { (cols[n.depth] = cols[n.depth] || []); if (!cols[n.depth].includes(n)) cols[n.depth].push(n); };
  const walk = (n, seen) => { if (seen.has(n)) return; seen.add(n); place(n); n.kids.filter(k => k.depth === n.depth + 1).forEach(k => walk(k, seen)); };
  walk(g.nodes[0], new Set()); g.nodes.forEach(place);
  const colH = {};
  for (const [d, list] of Object.entries(cols)) { let y = 0; list.forEach(n => { n.col = +d; n.h = heightOf(n); n.y = y; y += n.h + GY; }); colH[d] = y - GY; }
  const H = Math.max(...Object.values(colH));
  for (const [d, list] of Object.entries(cols)) list.forEach(n => { n.y += (H - colH[d]) / 2; });
  return { cols: Object.keys(cols).length, height: H };
}

function gcDraw(canvas, d, opt) {
  const css = getComputedStyle(document.documentElement), col = k => css.getPropertyValue('--' + k).trim();
  const pal = opt.forExport ? { bg: '#ffffff', ink: '#1b1b18', muted: '#5d5d55', line: '#c9862b', box: '#fffdf8', lcd: '#b7c4a6', on: '#263022', tag: '#7a5a12' }
                            : { bg: col('panel'), ink: col('ink'), muted: col('muted'), line: col('accent'), box: col('bg'), lcd: col('lcd'), on: col('lcd-on'), tag: col('warn') };
  const g = d.graph, PX = 3, BW = 220, GX = 46, GY = 14, M = 20, TOP = 64, LH = 13;
  // a box's name gets a number when the same character has several boxes (different conditions lead on differently)
  const count = {}; g.nodes.forEach(n => { count[n.c] = (count[n.c] || 0) + 1; });
  const seenN = {}; g.nodes.forEach(n => { seenN[n.c] = (seenN[n.c] || 0) + 1; n.dup = count[n.c] > 1 ? seenN[n.c] : 0; });
  const secretOf = n => d.secrets.includes(n.c) || (d.eggB && d.secrets.includes(n.cB));
  const label = n => (n.c === 0 ? 'Egg' : (secretOf(n) && d.hide && d.hideNames ? '???' : d.name(n.c))) + (n.dup ? ' ' + n.dup : '');
  const condLines = n => {                         // one line per way in; with several parents, each names its parent
    if (secretOf(n) && d.hide) return ['???'];
    const ins = g.edges.filter(e => e.to === n);
    const ps = new Set(ins.map(e => e.from));
    return [...new Set(ins.map(e => ps.size > 1 ? `${label(e.from)}: ${e.cond}` : e.cond))];
  };
  const heightOf = n => 16 * PX + 16 + condLines(n).length * LH;
  const L = gcLayout(g, heightOf, GY);
  // death below the chart: the last dying screen (ghost and tombstone), one per egg
  const DP = 2, deaths = Object.entries(d.death || {}).filter(([k, v]) => v && v.length), DH = deaths.length ? 28 + deaths.length * (16 * DP + 10) : 0;
  const W = Math.max(M * 2 + L.cols * BW + (L.cols - 1) * GX, M * 2 + 130 + 4 * (32 * DP + 8)), H = TOP + M + L.height + DH;
  canvas.width = W; canvas.height = H; const c = canvas.getContext('2d');
  c.fillStyle = pal.bg; c.fillRect(0, 0, W, H);
  c.fillStyle = pal.ink; c.font = 'bold 16px system-ui, sans-serif'; c.fillText(d.title, M, 26);
  c.font = '12px system-ui, sans-serif'; c.fillStyle = pal.muted;
  c.fillText((d.eggB ? 'A / B: the character in each egg. ' : '') + 'Under each character: the mistakes that lead to it (care = care mistakes, disc. = discipline mistakes), checked top to bottom; the first that fits wins.' + (d.hasPaths ? '  Dashed: a secret path (it overrides the table).' : '') + (d.anySecretHidden ? '  ?: a secret.' : ''), M, 46);
  const X = n => M + n.col * (BW + GX), Y = n => TOP + n.y, BH = n => n.h;
  const pic = (rows, x, y, secret) => {
    c.fillStyle = pal.lcd; c.fillRect(x, y, 16 * PX, 16 * PX);
    if (secret) { c.fillStyle = pal.on; c.font = 'bold 34px system-ui, sans-serif'; c.textAlign = 'center'; c.fillText('?', x + 8 * PX, y + 13 * PX); c.textAlign = 'left'; return; }
    c.fillStyle = pal.on; rows.forEach((r, yy) => { for (let xx = 0; xx < 16; xx++) if (r[xx] === '#') c.fillRect(x + xx * PX, y + yy * PX, PX, PX); });
  };
  // connectors: parent right edge -> elbow in the gap -> child left edge (the condition sits in the child's box)
  c.strokeStyle = pal.line; c.lineWidth = 2;
  for (const e of g.edges) {
    const x1 = X(e.from) + BW, y1 = Y(e.from) + 30, x2 = X(e.to), y2 = Y(e.to) + 30;
    c.strokeStyle = e.special ? pal.tag : pal.line; c.setLineDash(e.back || e.special ? [5, 4] : []); c.beginPath();
    if (x2 > x1) { const mx = x1 + GX / 2; c.moveTo(x1, y1); c.lineTo(mx, y1); c.lineTo(mx, y2); c.lineTo(x2, y2); }
    else { const yb = Math.max(Y(e.from) + BH(e.from), Y(e.to) + BH(e.to)) + GY / 2; c.moveTo(x1, y1); c.lineTo(x1 + 10, y1); c.lineTo(x1 + 10, yb); c.lineTo(x2 - 10, yb); c.lineTo(x2 - 10, y2); c.lineTo(x2, y2); }
    c.stroke();
  }
  c.setLineDash([]);
  if (deaths.length) {
    let y = TOP + L.height + 22; c.fillStyle = pal.ink; c.font = 'bold 13px system-ui, sans-serif'; c.fillText('Death', M, y); y += 8;
    for (const [egg, screens] of deaths) {
      c.fillStyle = pal.muted; c.font = '11px system-ui, sans-serif'; c.fillText(d.eggB ? `egg ${egg}` : '', M, y + 16 * DP / 2 + 4);
      screens.slice(-1).forEach((scr, i) => { const x0 = M + 60 + i * (32 * DP + 8); c.fillStyle = pal.lcd; c.fillRect(x0, y, 32 * DP, 16 * DP); c.fillStyle = pal.on;
        for (let yy = 0; yy < 16; yy++) for (let xx = 0; xx < 32; xx++) if (scr[yy * 32 + xx] === '#') c.fillRect(x0 + xx * DP, y + yy * DP, DP, DP); });
      y += 16 * DP + 10;
    }
  }
  for (const n of g.nodes) {
    const x = X(n), y = Y(n), hidden = secretOf(n) && d.hide, bh = BH(n);
    c.fillStyle = pal.box; c.strokeStyle = pal.line; c.lineWidth = 2; c.fillRect(x, y, BW, bh); c.strokeRect(x, y, BW, bh);
    const two = d.eggB && (n.cB !== n.c || JSON.stringify(d.pictureB(n.cB)) !== JSON.stringify(d.picture(n.c)));
    pic(d.picture(n.c), x + 6, y + 6, hidden);
    if (two) pic(d.pictureB(n.cB), x + 6 + 16 * PX + 4, y + 6, hidden);
    const tx = x + 10 + (two ? 2 : 1) * (16 * PX + 4) - 4;
    c.fillStyle = pal.ink; c.font = 'bold 13px system-ui, sans-serif';
    const nm = label(n);
    const nmB = two && (n.cB !== n.c || d.nameB(n.cB) !== d.name(n.c)) ? (hidden && d.hideNames ? '???' : d.nameB(n.cB)) : null;
    gcWrap(c, nmB ? `A ${nm}` : nm, tx, y + 18, x + BW - tx - 4, 2, 15);
    if (nmB) { c.fillStyle = pal.tag; gcWrap(c, `B ${nmB}`, tx, y + 36, x + BW - tx - 4, 1, 15); }
    if (two && !nmB) { c.fillStyle = pal.tag; c.font = '11px system-ui, sans-serif'; c.fillText('A / B', tx, y + 50); }
    c.fillStyle = pal.muted; c.font = '11px system-ui, sans-serif';
    condLines(n).forEach((t, i) => gcWrap(c, n.c === 0 ? '' : t, x + 6, y + 16 * PX + 20 + i * LH, BW - 12, 1, LH));
  }
}
function gcWrap(c, text, x, y, w, lines, lh) {
  const words = String(text).split(' '); let line = '', n = 0;
  for (let i = 0; i < words.length; i++) {
    const t = line ? line + ' ' + words[i] : words[i];
    if (c.measureText(t).width > w && line) { c.fillText(n === lines - 1 ? line + '…' : line, x, y + n * lh); n++; line = words[i]; if (n >= lines) return; }
    else line = t;
  }
  if (n < lines) c.fillText(line, x, y + n * lh);
}

function chartModel(data) {
  const pe = mod('roster')?.params?.per_egg?.B || {};
  const perEggB = {}; for (const [k, v] of Object.entries(pe)) perEggB[parseInt(k, 16)] = parseInt(v, 16);
  const paths = S.project.modules.filter(m => m.use === 'secret_path').map(m => { const q = m.params || {}, cd = q.conditions || {}, parts = [];
    if (cd.care_mistakes_max != null) parts.push(`${cd.care_mistakes_max === 0 ? 'no' : '≤' + cd.care_mistakes_max} care mistakes`);
    if (cd.discipline_mistakes_max != null) parts.push(`${cd.discipline_mistakes_max === 0 ? 'no' : '≤' + cd.discipline_mistakes_max} discipline mistakes`);
    if (cd.snacks_max != null) parts.push(`${cd.snacks_max === 0 ? 'no' : '≤' + cd.snacks_max} snacks`);
    const name = q.name || 'secret path';
    return { from: q.from ?? 1, steps: q.path || [], name, label: `${name}: ${parts.join(', ') || 'always'}` }; });
  for (const s of (mod('secrets')?.params?.secrets || [])) {      // the secrets module: dashed, with its conditions in short
    const tr = s.trigger?.type === 'time' ? [s.trigger.minutes_alive ? `${s.trigger.minutes_alive} min` : `${s.trigger.minutes_in_stage} min as it`] : [];
    const label = tr.concat((s.conditions || []).map(condShort)).join(', ') || 'always';
    paths.push({ from: s.from, steps: [{ character: s.character, branch: s.branch ?? 15 }], name: s.name || 'secret', label, plain: true });
  }
  const graph = gcGraph(data.evo, perEggB, paths);
  const st = chartSettings();
  const secrets = st.secret || defaultSecrets(graph);
  const idleOf = c => c >= 12 ? (S.roster[newSpec(c)?.copy_of ?? 7]?.idle ?? 0) : (S.roster[c]?.idle ?? 0);
  const pick = (frames, c) => frames[Math.min(idleOf(c), frames.length - 1)] || frames[0];
  return {
    graph, secrets, hide: !!st.hide, death: data.death, hasPaths: paths.length > 0, hideNames: !!st.hide_names, eggB: data.eggB,
    anySecretHidden: !!st.hide && secrets.length > 0,
    title: `${S.project.name || 'Untitled'}: growth chart`,
    name: c => charName(c).replace(/ \(secret\)$/, ''),
    nameB: c => (c >= 12 || !data.eggB ? charName(c) : data.eggB[c].name).replace(/ \(secret\)$/, ''),
    picture: c => pick(framesOf(c), c),
    pictureB: c => (c >= 12 || !data.eggB) ? pick(framesOf(c), c) : pick(data.eggB[c].frames, c),
  };
}

function chartView(beginner) {
  const host = h('div', { class: 'chartwrap' }, h('p', {}, h('span', { class: 'spinner' }), ' drawing the chart ...'));
  const canvas = h('canvas', { id: 'growth', class: 'chart' });
  const st = chartSettings();
  chartData().then(data => {
    const m = chartModel(data); gcDraw(canvas, m, {});
    const ids = [...new Set(m.graph.nodes.map(n => n.c).concat(m.eggB ? m.graph.nodes.map(n => n.cB) : []))].filter(c => c > 0).sort((a, b) => a - b);
    host.replaceChildren(
      h('div', { class: 'tools' },
        h('label', {}, h('input', { type: 'checkbox', id: 'chart-hide', checked: !!st.hide, onchange: e => { setChart(c_ => { if (e.target.checked) c_.hide = true; else delete c_.hide; }); render(); } }), ' hide secrets (picture ?, conditions ???)'),
        h('label', {}, h('input', { type: 'checkbox', id: 'chart-hide-names', checked: !!st.hide_names, onchange: e => { setChart(c_ => { if (e.target.checked) c_.hide_names = true; else delete c_.hide_names; }); render(); } }), ' and their names'),
        h('span', { class: 'sep' }),
        h('button', { id: 'chart-png', onclick: () => exportChart(m) }, 'Save as PNG'),
        h('button', { id: 'chart-line', title: 'every branch leads down one line: baby, child, a teen, an adult; then change the entries one at a time in Tables → Evolution',
          onclick: () => { if (!confirm('Start the tree from a single line? The evolution table is rewritten (Undo brings it back).')) return; singleLine(data.evo); } }, 'Start from a single line')),
      h('div', { class: 'tools', id: 'chart-secrets' }, h('span', { class: 'muted' }, 'Secrets: '),
        ids.map(c => h('label', { style: 'margin-right:8px' }, h('input', { type: 'checkbox', 'data-c': c, checked: m.secrets.includes(c), onchange: e => {
          setChart(c_ => { const cur = new Set(c_.secret || m.secrets); e.target.checked ? cur.add(c) : cur.delete(c); c_.secret = [...cur].sort((a, b) => a - b); }); render(); } }), ' ' + m.name(c)))),
      h('div', { class: 'scrollx' }, canvas));
  }).catch(e => host.replaceChildren(h('p', { class: 'err' }, String(e.message || e))));
  return [h('h2', {}, 'Growth chart'),
    h('p', { class: 'lead' }, 'Who the pet grows into, from the evolution table as this project has it: every character, its name, and the care and discipline mistakes that lead to it. Change the paths in Advanced → Tables → Evolution.'),
    host,
    beginner ? h('div', { class: 'tools', style: 'margin-top:20px' }, h('button', { onclick: () => { S.step = 'character'; render(); } }, '← Characters')) : null];
}

function exportChart(m) {
  const c = document.createElement('canvas'); gcDraw(c, m, { forExport: true });
  c.toBlob(b => {
    const a = document.createElement('a'); a.href = URL.createObjectURL(b);
    a.download = ((S.project.name || 'Tamagotchi') + ' growth chart').replace(/[^A-Za-z0-9 ._-]/g, '').trim() + '.png';
    document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }, 'image/png');
}

// a tree to build from scratch: the table keeps its shape (7 branches, the same entries), every entry leads down one
// line (egg -> baby -> child 2 -> teen 3 -> adult 5); the designer then branches it one entry at a time
function singleLine(evo) {
  const line = { 0: [2, 1], 1: [3, 2] };
  const ev = JSON.parse(JSON.stringify(evo));
  for (const b of ev.branches) for (const e of b.entries || []) { const [c, nb] = line[b.branch] || [5, 15]; e.character = c; e.next_branch = nb; }
  commit(p => { const m = ensureMod(p, 'tables', {}); m.params = Object.assign({}, m.params, { evolution: ev }); });
  toast('One line now: baby, child, teen, adult. Change entries in Tables → Evolution to branch it.');
}

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Jingle tracker: an 8-bit-tracker style editor for one jingle.
// The buzzer has 8 pitches (C8 ... D6) and the sequencer counts in ticks of 27.34 ms. The grid shows one column per
// tick, a beat line every 4 ticks and a bar line every 16, so time is easy to keep. Pick a note length, then click
// the grid (or press a key on the keyboard) to put in a whole note of that length. The text line underneath is the
// same jingle as text (NOTE:ticks, - rest, | where a repeat starts again) for copying or exact edits.
// Volume only sets how loud the preview and the .wav are: the stock sound driver has no volume of its own.
const TK = { names: ['C8', 'G#7', 'F7', 'D7', 'C7', 'G#6', 'F6', 'D6'], keys: 'asdfghjk', lens: [1, 2, 3, 4, 6, 8, 12, 16, 24, 32], cw: 14, rh: 16 };
TK.state = TK.state || { len: 4, vol: 0.5, loop: false };

function tkParse(text) {                       // same rules as tamakit/sound.py parse(), plus the loop mark
  const alias = { AB7: 'G#7', AB6: 'G#6' }; const notes = []; let loopAt = 0, loopSet = false;
  for (const raw of text.replace(/,/g, ' ').replace(/\|/g, ' | ').split(/\s+/).filter(Boolean)) {
    if (raw === '|') { loopAt = notes.length; loopSet = true; continue; }
    let [name, n] = raw.split(':'); name = alias[name.toUpperCase()] || name.toUpperCase();
    let p;
    if (['-', 'REST', 'R'].includes(name)) p = null;
    else if (TK.names.includes(name)) p = TK.names.indexOf(name);
    else if (/^P[0-7]$/.test(name)) p = Number(name[1]);
    else throw new Error(`${raw}: notes are ${TK.names.join(' ')}, p0-p7 or - (rest)`);
    const k = n ? Number(n) : 4; if (!Number.isInteger(k) || k < 1) throw new Error(`${raw}: the length after ":" is a number of ticks (1 or more)`);
    notes.push([p, k]);
  }
  return { notes, loopAt: loopSet ? loopAt : 0 };
}
function tkText(notes, loopAt) {
  return notes.map(([p, n], i) => (i === loopAt && loopAt > 0 ? '| ' : '') + `${p === null ? '-' : TK.names[p]}:${n}`).join(' ');
}
// notes <-> one cell per tick (pitch or null, plus where each note starts so two equal notes in a row stay two notes)
function tkCells(notes) { const c = []; for (const [p, n] of notes) for (let k = 0; k < n; k++) c.push({ p, start: k === 0 }); return c; }
function tkNotes(cells) {
  while (cells.length && cells[cells.length - 1].p === null) cells.pop();
  const out = []; for (const c of cells) { const last = out[out.length - 1];
    if (last && (c.p === null ? last[0] === null : (last[0] === c.p && !c.start))) last[1]++; else out.push([c.p, 1]); }
  return out;
}

function tkPlayer() {
  const ctx = (window.actx = window.actx || new (window.AudioContext || window.webkitAudioContext)());
  return ctx;
}
// one shared transport: play, pause, stop, repeat; the playhead is drawn from the audio clock
const TKP = { ctx: null, nodes: [], t0: 0, total: 0, on: null, raf: 0 };
function tkStop() {
  for (const o of TKP.nodes) { try { o.stop(); } catch (e) {} } TKP.nodes = []; cancelAnimationFrame(TKP.raf);
  if (TKP.on) { const f = TKP.on; TKP.on = null; f.done(); }
  if (TKP.ctx && TKP.ctx.state === 'suspended') TKP.ctx.resume();
}
function tkPlay(notes, loopAt, ui) {
  tkStop(); const ctx = TKP.ctx = tkPlayer(); if (ctx.state === 'suspended') ctx.resume();
  const tick = TK.tick, freq = TK.freq; const gain = ctx.createGain(); gain.gain.value = 0.16 * TK.state.vol; gain.connect(ctx.destination);
  const once = notes.reduce((a, [, n]) => a + n, 0), head = notes.slice(0, loopAt).reduce((a, [, n]) => a + n, 0);
  const plays = TK.state.loop ? 12 : 1;               // repeat: the part from the | mark, played again and again
  let t = ctx.currentTime + 0.03; TKP.t0 = t; const seq = [];
  for (let r = 0; r < plays; r++) for (const [p, n] of (r === 0 ? notes : notes.slice(loopAt))) {
    const d = n * tick; if (p !== null) { const o = ctx.createOscillator(); o.type = 'square'; o.frequency.value = freq[p]; o.connect(gain); o.start(t); o.stop(t + d - 0.002); TKP.nodes.push(o); }
    seq.push(t); t += d;
  }
  TKP.total = t - TKP.t0; TKP.on = ui;
  const step = () => {
    if (!TKP.on) return; const el = ctx.currentTime - TKP.t0;
    if (el >= TKP.total) { tkStop(); return; }
    let ticks = el / tick; if (ticks >= once && once > head) ticks = head + ((ticks - once) % (once - head));
    ui.head(ticks); TKP.raf = requestAnimationFrame(step);
  };
  step();
}
function tkWav(notes, loopAt, name) {           // a square wave like the buzzer, 16-bit mono, at the volume chosen
  const rate = 22050, tick = TK.tick, vol = 0.6 * TK.state.vol; const seq = notes.concat(TK.state.loop ? [].concat(...Array(3).fill(notes.slice(loopAt))) : []);
  const n = Math.round(seq.reduce((a, [, k]) => a + k, 0) * tick * rate) + Math.round(0.15 * rate);
  const buf = new ArrayBuffer(44 + 2 * n), v = new DataView(buf); const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, 'RIFF'); v.setUint32(4, 36 + 2 * n, true); str(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, 2 * n, true);
  let i = 0;
  for (const [p, k] of seq) { const m = Math.round(k * tick * rate); for (let j = 0; j < m; j++, i++) v.setInt16(44 + 2 * i, p === null ? 0 : ((j * TK.freq[p] / rate) % 1 < 0.5 ? 1 : -1) * vol * 32767, true); }
  const a = h('a', { href: URL.createObjectURL(new Blob([buf], { type: 'audio/wav' })), download: (name || 'jingle') + '.wav' }); document.body.append(a); a.click(); a.remove();
}

// the editor for one jingle. save(text) stores it in the project.
function trackerRow(name, text, si, save, extra) {
  TK.tick = si.tick; TK.freq = si.freq;
  let J; try { J = tkParse(text); } catch (e) { J = { notes: [], loopAt: 0, error: e.message }; }
  let cells = tkCells(J.notes), loopAt = J.loopAt, cursor = cells.length;
  const W = () => Math.max(64, Math.ceil((cells.length + TK.state.len + 8) / 16) * 16);
  const cv = h('canvas', { class: 'tracker' });
  const info = h('div', { class: 'muted', style: 'font-size:12px' });
  const txt = h('input', { value: text, class: 'mono', style: 'width:100%', spellcheck: 'false', title: 'The same jingle as text: NOTE:ticks, - for a rest, | where a repeat starts again' });
  const notesNow = () => tkNotes(cells.slice());
  const loopTicks = () => notesNow().slice(0, loopAt).reduce((a, [, n]) => a + n, 0);
  const commitNow = () => { const ns = notesNow(); loopAt = Math.min(loopAt, ns.length); const t = ns.length ? tkText(ns, loopAt) : ''; txt.value = t; if (t) save(t); draw(); };
  const draw = (headAt) => {
    const w = W(), css = getComputedStyle(document.documentElement), col = k => css.getPropertyValue(k).trim();
    cv.width = 36 + w * TK.cw; cv.height = 9 * TK.rh + 14; const g = cv.getContext('2d');
    g.clearRect(0, 0, cv.width, cv.height); g.font = '10px ' + col('--mono');
    TK.names.concat(['rest']).forEach((nm, r) => { g.fillStyle = r % 2 ? 'rgba(127,127,127,.06)' : 'rgba(127,127,127,.12)'; g.fillRect(36, r * TK.rh, w * TK.cw, TK.rh); g.fillStyle = col('--muted'); g.fillText(nm, 2, r * TK.rh + 12); });
    for (let x = 0; x <= w; x++) { g.strokeStyle = x % 16 === 0 ? col('--text') : x % 4 === 0 ? col('--muted') : col('--line'); g.lineWidth = x % 16 === 0 ? 1.5 : 1; g.globalAlpha = x % 4 === 0 ? 0.8 : 0.35;
      g.beginPath(); g.moveTo(36 + x * TK.cw + 0.5, 0); g.lineTo(36 + x * TK.cw + 0.5, 9 * TK.rh); g.stroke(); g.globalAlpha = 1;
      if (x % 4 === 0 && x < w) { g.fillStyle = col('--muted'); g.fillText(String(x / 4 + 1), 36 + x * TK.cw + 2, 9 * TK.rh + 11); } }
    let x = 0; for (const [p, n] of notesNow()) {
      const r = p === null ? 8 : p; g.fillStyle = p === null ? col('--line') : col('--accent');
      g.fillRect(36 + x * TK.cw + 1, r * TK.rh + 2, n * TK.cw - 2, TK.rh - 4); x += n; }
    if (loopAt > 0) { const lx = 36 + loopTicks() * TK.cw; g.fillStyle = col('--accent'); g.fillRect(lx - 1, 0, 3, 9 * TK.rh); g.fillText('|', lx + 3, 9 * TK.rh + 11); }
    g.strokeStyle = col('--text'); g.setLineDash([3, 3]); g.beginPath(); g.moveTo(36 + cursor * TK.cw + 0.5, 0); g.lineTo(36 + cursor * TK.cw + 0.5, 9 * TK.rh); g.stroke(); g.setLineDash([]);
    if (headAt != null) { g.fillStyle = 'rgba(255,80,80,.8)'; g.fillRect(36 + headAt * TK.cw, 0, 2, 9 * TK.rh); }
    const ns = notesNow(), ticks = ns.reduce((a, [, n]) => a + n, 0);
    info.textContent = J.error && !ns.length ? J.error : `${ns.length} notes · ${ticks} ticks (${(ticks * TK.tick).toFixed(2)} s) · ${2 * ns.length + 1} words in the ROM · beat = 4 ticks (${(4 * TK.tick * 1000).toFixed(0)} ms)`;
  };
  // put a note of the chosen length at tick k (it replaces what was there; a note it cuts into is shortened)
  const place = (k, p) => {
    const len = TK.state.len; while (cells.length < k + len) cells.push({ p: null, start: true });
    for (let i = 0; i < len; i++) cells[k + i] = { p, start: i === 0 };
    if (cells[k + len] && !cells[k + len].start) cells[k + len].start = true;
    cursor = k + len; commitNow();
  };
  const erase = k => { if (k >= cells.length) return; let a = k; while (a > 0 && !cells[a].start) a--; let b = a + 1; while (b < cells.length && !cells[b].start) b++;
    for (let i = a; i < b; i++) cells[i] = { p: null, start: i === a }; cursor = a; commitNow(); };
  const at = e => { const b = cv.getBoundingClientRect(); return [Math.floor(((e.clientX - b.left) * cv.width / b.width - 36) / TK.cw), Math.floor((e.clientY - b.top) * cv.height / b.height / TK.rh)]; };
  cv.addEventListener('pointerdown', e => { const [k, r] = at(e); if (k < 0 || r > 8) return;
    if (e.shiftKey) { const ns = notesNow(); let x = 0, i = 0; while (i < ns.length && x < k) x += ns[i++][1]; loopAt = i; commitNow(); return; }     // shift-click: repeat starts here
    if (e.button === 2 || e.altKey) { erase(k); return; }
    if (r < 8) tkBeep(r); place(k, r === 8 ? null : r); });
  cv.addEventListener('contextmenu', e => e.preventDefault());
  const lenSel = h('div', { class: 'tools seg' }, h('span', { class: 'muted' }, 'Note length'), TK.lens.map(n => h('button', { class: 'small' + (TK.state.len === n ? ' on' : ''), title: `${n} tick${n > 1 ? 's' : ''} = ${(n * TK.tick * 1000).toFixed(0)} ms` + (n % 4 === 0 ? ` (${n / 4} beat${n > 4 ? 's' : ''})` : ''),
    onclick: e => { TK.state.len = n; lenSel.querySelectorAll('button').forEach(b => b.classList.toggle('on', b === e.target)); draw(); } }, n % 4 === 0 ? `${n / 4}♩` : `${n}t`)));
  const kb = h('div', { class: 'tkkeys' }, TK.names.map((nm, p) => h('button', { class: 'tkkey' + (nm.includes('#') ? ' sharp' : ''), title: `${nm} (key ${TK.keys[7 - p].toUpperCase()}): put it in at the cursor`, onclick: () => { tkBeep(p); place(cursor, p); } }, h('b', {}, nm), h('small', {}, TK.keys[7 - p].toUpperCase()))).reverse(),
    h('button', { class: 'tkkey rest', title: 'a rest (space)', onclick: () => place(cursor, null) }, h('b', {}, 'rest'), h('small', {}, '␣')));
  const ui = { head: t => draw(t), done: () => { playB.textContent = '▶ Play'; draw(); } };
  const playB = h('button', { class: 'small', onclick: () => { if (TKP.on === ui) { if (TKP.ctx.state === 'running') { TKP.ctx.suspend(); playB.textContent = '▶ Resume'; } else { TKP.ctx.resume(); playB.textContent = '❚❚ Pause'; } return; }
    tkPlay(notesNow(), loopAt, ui); playB.textContent = '❚❚ Pause'; } }, '▶ Play');
  const transport = h('div', { class: 'tools' }, playB, h('button', { class: 'small', onclick: () => tkStop() }, '■ Stop'),
    h('label', { title: 'play the part from the | mark again and again (as the game does for calls, evolving and hatching)' }, h('input', { type: 'checkbox', checked: TK.state.loop, onchange: e => { TK.state.loop = e.target.checked; } }), ' ⟳ Repeat'),
    h('label', {}, ' Volume ', h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: TK.state.vol, oninput: e => { TK.state.vol = Number(e.target.value); } })),
    h('button', { class: 'small', title: 'Save the jingle as a sound file (square wave, like the buzzer)', onclick: () => tkWav(notesNow(), loopAt, name) }, '⤓ .wav'),
    h('button', { class: 'small', onclick: () => { if (!cells.length) return; if (!confirm(`Clear every note of ${name}?`)) return; cells = []; cursor = 0; loopAt = 0; txt.value = ''; draw(); } }, 'Clear'),
    h('button', { class: 'small', title: 'Remove the last note (Backspace)', onclick: () => { const ns = notesNow(); ns.pop(); cells = tkCells(ns); cursor = cells.length; commitNow(); } }, '⌫'));
  txt.onchange = () => { try { const j = tkParse(txt.value); cells = tkCells(j.notes); loopAt = j.loopAt; cursor = cells.length; J.error = null; save(txt.value); draw(); } catch (e) { info.textContent = e.message; info.className = 'err'; } };
  const wrap = h('div', { class: 'panel tracker-wrap', tabindex: 0, style: 'margin:8px 0' }, extra || null,
    h('p', { class: 'muted', style: 'margin:4px 0' }, 'Click the grid to put in a note of the chosen length (the lowest row is a rest). Right-click or Alt-click removes a note; Shift-click marks where a repeat starts. Keys A-K play and put in a note at the cursor, Space a rest, Backspace removes the last note.'),
    lenSel, h('div', { class: 'scrollx' }, cv), kb, transport, txt, info);
  wrap.addEventListener('keydown', e => {
    if (e.target.tagName === 'INPUT') return;
    const i = TK.keys.indexOf(e.key.toLowerCase());
    if (i >= 0) { const p = 7 - i; tkBeep(p); place(cursor, p); e.preventDefault(); }
    else if (e.key === ' ') { place(cursor, null); e.preventDefault(); }
    else if (e.key === 'Backspace') { const ns = notesNow(); ns.pop(); cells = tkCells(ns); cursor = cells.length; commitNow(); e.preventDefault(); }
  });
  draw(); return wrap;
}
function tkBeep(p) {
  const ctx = tkPlayer(); if (ctx.state === 'suspended') ctx.resume();
  const g = ctx.createGain(); g.gain.value = 0.16 * TK.state.vol; g.connect(ctx.destination);
  const o = ctx.createOscillator(); o.type = 'square'; o.frequency.value = TK.freq[p]; o.connect(g); o.start(); o.stop(ctx.currentTime + 4 * TK.tick);
}

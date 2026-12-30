'use strict';
/* Play the built ROM live: the server runs TamaTool's tamalib in real time (build/emu/tamalive); this page shows its
   screen and menu icons, sends the three buttons (mouse, touch, keys A/S/D or the arrow keys), plays the buzzer and
   shows the pet's numbers from RAM. One game at a time; it stops when you leave this page or press Stop. Save pet privately /
   Load pet keep a running pet in private workspace storage and put it back, into the same build only. */
const LIVE = { sid: null, v: 0, e: 0, mask: 0, audio: null, osc: null, gain: null, freq: 0, on: false, sound: true, ram: null, lost: 0 };
const ICONS = ['🍙', '💡', '🎮', '💊', '🚽', '📊', '📣', '❗'];   // the toy's eight menu icons, left to right, top row then bottom

function livePanel() {
  const playing = !!LIVE.sid;
  const btn = (k, bit) => h('button', { class: 'livebtn', id: 'live-' + k, 'aria-label': 'button ' + k,
    onpointerdown: e => { e.preventDefault(); liveKey(bit, true); }, onpointerup: () => liveKey(bit, false), onpointerleave: () => liveKey(bit, false) }, k);
  const icons = row => h('div', { class: 'liveicons' }, ICONS.slice(row * 4, row * 4 + 4).map((t, i) => h('span', { id: 'live-icon' + (row * 4 + i), class: 'icon' }, liveIcon(row * 4 + i))));
  return h('div', { class: 'secpanel', id: 'live-panel' },
    h('h3', {}, 'Play it live'),
    h('p', { class: 'muted' }, 'The new ROM runs here in real time, in the same emulator core as TamaTool. Buttons: A, B, C below, or the keys A S D (or ← ↓ →). Your pet lives while this page is open.'),
    playing ? h('div', { class: 'liveframe' }, icons(0), (() => { const c = lcdCanvas('.'.repeat(512), 10); c.id = 'live-lcd'; if (S.pets && PETS.survey?.id?.startsWith('DIGI-')) c.style.transform = 'rotate(180deg)'; return c; })(), icons(1)) : null,
    playing ? h('div', { class: 'tools livekeys' }, btn('A', 1), btn('B', 2), btn('C', 4)) : null,
    playing && !S.pets ? h('div', { class: 'muted', id: 'live-status' }, '…') : null,
    h('div', { class: 'tools' },
      !playing && !S.pets && S.build?.five ? h('button', {id:'five-play', class:'primary', onclick:()=>liveStart(true)}, 'Start at arcade menu') : null,
      !playing && S.pets && PETS.build?.power_arcade ? h('button', {id:'play-arcade', onclick:()=>liveStart(true)}, 'Play arcade') : null,
      playing ? null : h('button', { class: 'primary', id: 'live-play', onclick: liveStart }, 'Play'),
      playing ? h('select', { id: 'live-speed', onchange: e => api('play/speed', { sid: LIVE.sid, speed: Number(e.target.value) }).catch(() => {}) },
        [['1', 'real time'], ['2', '2 ×'], ['10', '10 ×'], ['60', '1 minute a second'], ['0', 'as fast as it goes']].map(([v, t]) => h('option', { value: v }, t))) : null,
      playing ? h('label', {}, h('input', { type: 'checkbox', checked: LIVE.sound, onchange: e => { LIVE.sound = e.target.checked; liveTone(); } }), ' sound') : null,
      playing ? h('button', { id: 'live-save', title: 'Private machine state. Save the pet as it is now, to load again later (into this same build)', onclick: liveSave }, 'Save pet locally') : null,
      playing ? h('button', { id: 'live-load', title: 'load a saved pet into this game (saved from this same build)', onclick: liveChoose }, 'Load pet') : null,
      playing ? h('input', { type: 'file', id: 'live-load-file', accept: '.tkpet,application/json', hidden: true, onchange: e => { const f = e.target.files[0]; e.target.value = ''; if (f) f.text().then(liveLoad); } }) : null,
      playing ? h('button', { id: 'live-stop', onclick: liveStop }, 'Stop') : null),
    playing && !S.pets ? debugPanel() : null);
}

// ---- debug: jump ahead without waiting (RAM writes in the running game; checked in the emulator, docs/GUI.md)
const N = (a, v) => [a, v];
const EVOLVE_NOW = [N(0x210, 0), N(0x211, 0), N(0x212, 0)];          // the evolution countdown (minutes) runs out
async function poke(pokes, say) {
  if (!LIVE.sid) return;
  try { await api('play/poke', { sid: LIVE.sid, pokes }); toast(say); } catch (e) { toast(e.message); }
}
const ramNib = a => LIVE.ram ? parseInt(LIVE.ram.hex[a], 16) || 0 : 0;     // the live driver sends all of RAM (0x000-0x2FF)
// every way the evolution table makes a character: branch + the fewest mistakes that pick that rule
function jumpChoices(evo) {
  const out = [], info = branchInfo(evo);
  for (const b of evo.branches) (b.entries || []).forEach((e, k) => {
    const nb = e.next_branch, tag = nb !== 15 && info[nb] && info[nb].chars.length ? info[nb].label : charName(e.character);
    if (out.some(o => o.c === e.character && o.nb === nb)) return;
    out.push({ c: e.character, nb, label: `${tag}${nb === 15 ? '' : ''} (from branch ${b.branch})`, pokes: [N(0x050, b.branch), N(0x042, e.min_care_mistakes), N(0x051, e.min_discipline_mistakes)].concat(EVOLVE_NOW),
      why: `sets the branch to ${b.branch} and the mistakes to ${e.min_care_mistakes} care / ${e.min_discipline_mistakes} discipline, then evolves` });
  });
  return out;
}
function debugPanel() {
  const box = h('details', { class: 'secpanel', id: 'live-debug', open: !!LIVE.debugOpen, ontoggle: e => { LIVE.debugOpen = e.target.open; } },
    h('summary', {}, h('b', {}, 'Debug: jump ahead')),
    h('p', { class: 'muted' }, 'For checking: these change the running game\'s memory, as if time had passed. Secrets are checked at an evolution as usual, so jump to the stage a secret grows out of, set up its conditions, then Evolve now. The pet never evolves while asleep (it does on waking).'),
    h('div', { class: 'tools' },
      h('button', { id: 'dbg-hatch', onclick: () => poke([N(0x07C, 0)], 'The egg hatches in a few seconds.') }, 'Hatch now'),
      h('button', { id: 'dbg-evolve', onclick: () => poke(EVOLVE_NOW, ramNib(0x4A) & 8 ? 'It is asleep: it evolves when it wakes up (press Wake up).' : 'Evolves within a minute of game time (by the table, or a secret whose conditions hold).') }, 'Evolve now'),
      h('button', { onclick: () => poke([N(0x040, 0)], 'Hungry: no hunger hearts.') }, 'Hungry'),
      h('button', { onclick: () => poke([N(0x041, 0)], 'Unhappy: no happy hearts.') }, 'Unhappy'),
      h('button', { onclick: () => poke([N(0x20D, 0), N(0x20E, 0), N(0x20F, 0)], 'Gets sick in a moment.') }, 'Get sick'),
      h('button', { onclick: () => poke([N(0x042, Math.min(15, ramNib(0x42) + 1))], `Care mistakes: ${Math.min(15, ramNib(0x42) + 1)}`) }, '+1 care mistake'),
      h('button', { onclick: () => poke([N(0x051, Math.min(15, ramNib(0x51) + 1))], `Discipline mistakes: ${Math.min(15, ramNib(0x51) + 1)}`) }, '+1 discipline mistake'),
      h('button', { onclick: () => poke(mistakes(0, 0), 'No mistakes.') }, 'Clear mistakes'),
      h('button', { id: 'dbg-wake', title: 'sets the clock to a minute before this character wakes up', onclick: () => {
        let w = 7; try { w = recordOf(ramNib(0x5D)).wake_hour; } catch (e) {}
        if (!(w >= 1 && w <= 23)) { toast('This character has no wake-up hour.'); return; }
        const hh = w - 1; poke([N(0x015, hh >> 4), N(0x014, hh & 15), N(0x013, 5), N(0x012, 9)], `Clock: ${hh}:59; it wakes at ${w}:00 (a few seconds at 10x).`); } }, 'Wake up'),
      h('button', { id: 'dbg-morning', onclick: () => poke([N(0x015, 0), N(0x014, 7), N(0x013, 0), N(0x012, 0)], 'Clock: 7:00 (morning).') }, 'Clock 7:00'),
      h('button', { onclick: () => poke([N(0x015, 1), N(0x014, 5), N(0x013, 0), N(0x012, 0)], 'Clock: 21:00 (bedtime soon).') }, 'Clock 21:00')));
  box.append(h('div', { class: 'tools', id: 'dbg-care' }, h('b', {}, 'Care: '),
    h('button', { id: 'dbg-perfect', title: 'full hunger and happy hearts, discipline 100%, no poop, well, no care or discipline mistakes', onclick: () =>
      poke([N(0x040, 15), N(0x041, 15), N(0x043, 15), N(0x04D, 0), N(0x048, 7)].concat(mistakes(0, 0)), 'Perfect care: full hearts, 100% discipline, clean, well, no mistakes.') }, '★ Perfect care'),
    h('button', { id: 'dbg-meal', title: 'as if it ate a meal: +1 hunger heart, +1 weight, and one more meal for the secrets', onclick: () => careAction('meal') }, 'Feed a meal'),
    h('button', { id: 'dbg-snack', title: 'as if it ate a snack: +1 happy heart, +2 weight, and one more snack for the secrets', onclick: () => careAction('snack') }, 'Give a snack'),
    h('button', { id: 'dbg-game', title: 'as if it won a game: +1 happy heart, -1 weight, and one more game for the secrets', onclick: () => careAction('game') }, 'Win a game'),
    h('button', { id: 'dbg-clean', onclick: () => poke([N(0x04D, 0)], 'Cleaned up (the secrets count it if there was poop).') }, 'Clean up'),
    h('button', { id: 'dbg-medicine', onclick: () => poke([N(0x048, 7)], 'Well again (the secrets count a cure if it was sick).') }, 'Medicine'),
    h('button', { id: 'dbg-praise', title: 'a scolding that counts: the discipline meter goes up a quarter', onclick: () => { const v = Math.min(15, ramNib(0x43) + 4); poke([N(0x043, v)], `Discipline: ${v >= 15 ? 100 : v / 4 * 25}%.`); } }, 'Discipline +25%')));
  const jump = h('div', { class: 'tools', id: 'dbg-jumps' }, h('span', { class: 'spinner' }));
  chartData().then(d => {
    const js = jumpChoices(d.evo); const sec = mod('secrets')?.params?.secrets || [];
    const sel = h('select', { id: 'dbg-become' }, js.map((o, i) => h('option', { value: i, title: o.why }, `${o.label}`)));
    const secSel = sec.length ? h('select', { id: 'dbg-secret' }, sec.map((s, i) => h('option', { value: i }, `${s.name || 'secret ' + (i + 1)}: go to ${(s.from || []).map(f => typeof f === 'object' ? fromLabel(f, d.evo) : charName(f)).join(' / ')}`))) : null;
    jump.replaceChildren(...['Become ', sel, h('button', { id: 'dbg-become-go', onclick: () => { const o = js[+sel.value]; poke(o.pokes, `Becoming ${charName(o.c)} (${o.why}).`); } }, 'Go'),
      secSel ? h('span', { class: 'sep' }) : null,
      secSel ? h('span', {}, 'Secret: ', secSel, h('button', { id: 'dbg-secret-go', onclick: () => {
        const s = sec[+secSel.value]; const f = (s.from || [])[0]; const want = typeof f === 'object' ? f : { character: f };
        const o = js.find(x => x.c === want.character && (want.branch == null || x.nb === want.branch));
        if (!o) { toast(`${charName(want.character)} is not made by the evolution table, so there is no jump to it.`); return; }
        poke(o.pokes, `Going to ${charName(want.character)}: now set up the secret's conditions, then Evolve now.`); } }, 'Go to its stage')) : null].filter(x => x != null));
  }).catch(e => jump.replaceChildren(h('span', { class: 'muted' }, String(e.message || e))));
  box.append(jump);
  return box;
}
// the secret engine's counters in this build (from the build notes: "rules: variable NAME: RAM 0x0AB-0x0AC")
function buildVars() {
  const out = {};
  for (const n of S.build?.notes || []) { const m = /variable (\w+): RAM 0x([0-9A-F]{3})(?:-0x([0-9A-F]{3}))?/.exec(typeof n === 'string' ? n : n[1] || ''); if (!m) continue;
    const lo = parseInt(m[2], 16), hi = m[3] ? parseInt(m[3], 16) : lo; out[m[1]] = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i); }
  return out;
}
const ramNum = addrs => addrs.reduce((a, ad, i) => a + (ramNib(ad) << 4 * i), 0);
const numPokes = (addrs, v) => addrs.map((ad, i) => N(ad, (v >> 4 * i) & 15));
// care / discipline mistakes, and the engine's "seen" copies with them (else it would count the change as new mistakes)
function mistakes(care, disc) {
  const V = buildVars(), out = [N(0x042, care), N(0x051, disc)];
  if (V.care_mistakes_seen) out.push(...numPokes(V.care_mistakes_seen, care));
  if (V.discipline_mistakes_seen) out.push(...numPokes(V.discipline_mistakes_seen, disc));
  return out;
}
function careAction(kind) {
  const V = buildVars(), out = [];
  const heart = a => N(a, Math.min(15, ramNib(a) + 4));
  const w = ramNib(0x47) * 10 + ramNib(0x46), nw = Math.max(1, Math.min(99, w + { meal: 1, snack: 2, game: -1 }[kind]));
  out.push(N(0x046, nw % 10), N(0x047, Math.floor(nw / 10)));
  out.push(heart(kind === 'meal' ? 0x040 : 0x041));
  const counted = { meal: 'meals', snack: 'snacks', game: 'games' }[kind];
  for (const k of [`${counted}_this`, `${counted}_life`, `pf_${counted}_this`, `pf_${counted}_life`]) if (V[k]) { const top = 16 ** V[k].length - 1; out.push(...numPokes(V[k], Math.min(top, ramNum(V[k]) + 1))); }
  poke(out, { meal: 'Fed a meal', snack: 'Had a snack', game: 'Won a game' }[kind] + `: weight ${nw}` + (V[`${counted}_this`] ? `, ${counted} this stage ${Math.min(255, ramNum(V[counted + '_this']) + 1)}` : '') + '.');
}
async function liveStart(arcade = false) {
  try { const r = await api('play/start', { job: S.buildJob, arcade: arcade === true }); LIVE.sid = r.sid; LIVE.v = 0; LIVE.e = 0; LIVE.mask = 0; LIVE.lost = 0; }
  catch (e) { toast(e.message, 6000); return; }
  try { LIVE.audio = LIVE.audio || new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { LIVE.audio = null; }
  render(); liveLoop();
}
// Machine state may contain live pixels, tables and other private data.
async function liveSave(){
  try{
    const job=S.buildJob;
    const {pet}=await api('play/save',{sid:LIVE.sid});
    await api('local-pets',{op:'save',job,pet});
    toast('Saved here. Use Load pet in this build to resume.');
  }catch(e){toast(e.message,7000)}
}
async function liveChoose(){
  try{
    const job=S.buildJob;
    const {items}=await api('local-pets',{op:'list',job});
    const choose=h('select',{id:'local-snapshot'},items.map((x,i)=>h('option',{value:x.id},x.saved.replace('T',' ')+(i===0?' · newest':''))));
    const buttons=[['Cancel','cancel'],['Open older .tkpet file','import']];
    if(items.length)buttons.push(['Resume','resume','primary']);
    const action=await dialog(h('div',{},h('h3',{},'Private saves for this build'),
      items.length?choose:h('p',{},'No local saves yet.'),h('p',{},'These snapshots stay in this workspace.')),buttons);
    if(action==='import')return document.getElementById('live-load-file').click();
    if(action!=='resume')return;
    const {pet}=await api('local-pets',{op:'load',job,id:choose.value});
    await liveLoad(JSON.stringify(pet));
  }catch(e){toast(e.message,7000)}
}
async function liveLoad(text) {
  try { const pet = JSON.parse(text); await api('play/load', { sid: LIVE.sid, pet }); toast('Pet loaded: it carries on from where it was saved.'); }
  catch (e) { toast(e instanceof SyntaxError ? 'That is not a TamaKit pet file.' : e.message, 7000); }
}
async function liveStop() {
  const sid = LIVE.sid; LIVE.sid = null; LIVE.on = false; liveTone();
  if (sid) await api('play/stop', { sid }).catch(() => {});
  render();
}
async function liveLoop() {
  const sid = LIVE.sid;
  while (LIVE.sid === sid) {
    if (!document.getElementById('live-lcd')) { if (++LIVE.lost > 8) { liveStop(); return; } await new Promise(r => setTimeout(r, 250)); continue; }
    LIVE.lost = 0;
    let r; try { r = await api(`play/poll?sid=${sid}&v=${LIVE.v}&e=${LIVE.e}`); } catch (e) { if (LIVE.sid === sid) { toast(e.message); LIVE.sid = null; render(); } return; }
    if (LIVE.sid !== sid) return; // A final poll from a stopped session can arrive after the next launch.
    LIVE.v = r.v; LIVE.e = r.e;
    const c = document.getElementById('live-lcd'); if (c) paintLcd(c, r.frame, 10);
    for (let i = 0; i < 8; i++) { const el = document.getElementById('live-icon' + i); if (el) el.classList.toggle('on', r.icons[i] === '1'); }
    for (const ev of r.events) { const [k, v] = ev.split(' '); if (k === 'S') LIVE.freq = Number(v) / 10; else LIVE.on = v === '1'; }
    liveTone();
    if (r.ram && !S.pets) { LIVE.ram = r.ram; liveStatus(r.ram); }
    if (!r.running) { toast('the game stopped'); LIVE.sid = null; render(); return; }
  }
}
function liveTone() {
  const A = LIVE.audio; if (!A) return;
  const want = LIVE.sid && LIVE.sound && LIVE.on && LIVE.freq > 20;
  if (want && !LIVE.osc) { LIVE.osc = A.createOscillator(); LIVE.gain = A.createGain(); LIVE.osc.type = 'square'; LIVE.gain.gain.value = 0.04; LIVE.osc.connect(LIVE.gain).connect(A.destination); LIVE.osc.start(); }
  if (LIVE.osc) { if (want) LIVE.osc.frequency.setValueAtTime(LIVE.freq, A.currentTime); else { LIVE.osc.stop(); LIVE.osc = null; } }
}
function liveKey(bit, down) {
  const m = down ? LIVE.mask | bit : LIVE.mask & ~bit; if (m === LIVE.mask || !LIVE.sid) return;
  LIVE.mask = m; document.querySelectorAll('.livebtn').forEach(b => b.classList.toggle('down', !!(m & { A: 1, B: 2, C: 4 }[b.textContent])));
  if (LIVE.audio && LIVE.audio.state === 'suspended') LIVE.audio.resume();
  api('play/keys', { sid: LIVE.sid, mask: m }).catch(() => {});
}
function liveStatus(ram) {
  const n = i => parseInt(ram.hex[0x40 + i], 16), el = document.getElementById('live-status'); if (!el) return;
  const c = n(0x1D), name = S.roster ? (charInfo(c)?.name || `character ${c}`) : `character ${c}`;
  const hearts = v => '♥'.repeat(v >= 15 ? 4 : v >> 2) + '♡'.repeat(4 - (v >= 15 ? 4 : v >> 2));
  el.textContent = `${name} · hunger ${hearts(n(0))} · happy ${hearts(n(1))} · age ${n(0x15) * 10 + n(0x14)} · weight ${n(7) * 10 + n(6)} · care mistakes ${n(2)}`
    + ` · discipline mistakes ${n(0x11)} · branch ${n(0x10) === 15 ? 'final' : n(0x10)}` + (n(8) & 8 ? ' · sick' : '') + (n(0xA) & 8 ? ' · asleep' : '') + (n(0xD) ? ` · poop ${n(0xD)}` : '') + ` · ${Math.floor(ram.t / 60)} min of pet time`;
}
const LIVEKEYS = { a: 1, arrowleft: 1, s: 2, arrowdown: 2, ' ': 2, d: 4, arrowright: 4 };
document.addEventListener('keydown', e => { if (!LIVE.sid || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) return; const b = LIVEKEYS[e.key.toLowerCase()]; if (b) { e.preventDefault(); liveKey(b, true); } });
document.addEventListener('keyup', e => { const b = LIVEKEYS[e.key.toLowerCase()]; if (b) liveKey(b, false); });

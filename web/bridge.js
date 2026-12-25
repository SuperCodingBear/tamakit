/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* TamaKit in the browser (docs/WEB.md): this page is the desktop app's own page. bridge.js starts the kit (Python in
   worker.js) and the service worker (sw.js), then loads the app's scripts; the service worker hands every /api/...
   request here: play/... is answered by the live player below (live.wasm), everything else by the kit in the worker.
   Your ROM files and projects stay in this browser. */
(function () {
  const APP = document.currentScript.dataset.app.split(',');
  const over = document.createElement('div'); over.id = 'web-boot';
  over.innerHTML = '<div><b>TamaKit</b><p>Starting TamaKit in your browser … (about 7 MB the first time, then a couple of seconds)</p><p class="err"></p></div>';
  over.style.cssText = 'position:fixed;inset:0;display:grid;place-items:center;background:var(--bg,#f6f5f1);z-index:9999;font:15px system-ui;text-align:center';
  document.addEventListener('DOMContentLoaded', () => document.body.append(over));
  const fail = m => { const p = over.querySelector('.err'); if (p) p.textContent = m; };

  // ---- the kit: worker.js
  const W = { w: new Worker('worker.js', { type: 'module' }), n: 0, wait: new Map() };
  W.w.onmessage = e => { const p = W.wait.get(e.data.id); W.wait.delete(e.data.id); e.data.ok ? p.res(e.data.data) : p.rej(new Error(e.data.data)); };
  const ask = (msg, tr) => new Promise((res, rej) => { const id = ++W.n; W.wait.set(id, { res, rej }); W.w.postMessage({ id, ...msg }, tr || []); });
  const route = (method, path, query, body) => ask({ op: 'route', method, path, query, body });
  const json = (status, obj) => ({ status, body: new TextEncoder().encode(JSON.stringify(obj)), headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });

  // ---- live play: the desktop server's Live, in the page (same answers: tamakit/gui/server.py)
  const LV = { mod: null, ex: null, sid: null, rom: null, sha: '', v: 0, ev: [], e0: 0, frame: '', icons: '', ram: null, speed: 1, paused: false, timer: null, last: 0, lastRam: 0, freq: -1, buzz: -1, wake: [] };
  async function liveEx() {
    if (LV.ex) return LV.ex;
    const { WASI, File, OpenFile, ConsoleStdout } = await import('./wasi/index.js');
    const wasi = new WASI([], [], [new OpenFile(new File([])), ConsoleStdout.lineBuffered(() => {}), ConsoleStdout.lineBuffered(() => {})], { debug: false });
    const { instance } = await WebAssembly.instantiate(await (await fetch('live.wasm')).arrayBuffer(), { wasi_snapshot_preview1: wasi.wasiImport });
    wasi.initialize(instance); return (LV.ex = instance.exports);
  }
  const u8 = (p, n) => new Uint8Array(LV.ex.memory.buffer, p, n);
  // Sound: every buzzer change comes with its emulated time; each is scheduled on the audio clock at that time (a
  // fixed short delay behind), so short beeps and their rhythm come out as the game plays them. The app page's own
  // tone player is not used here (no S / E events are passed on). Volume and the square wave match it.
  const SND = { osc: null, gain: null, ctx: null, freq: 0, on: 0, heard: false, LAT: 0.08, at: 0, emuAt: 0 };
  function sndCtx() {
    const A = typeof LIVE !== 'undefined' ? LIVE.audio : null; if (!A) return null;
    if (SND.ctx !== A) { SND.ctx = A; SND.osc = A.createOscillator(); SND.gain = A.createGain(); SND.osc.type = 'square'; SND.gain.gain.value = 0;
      SND.osc.connect(SND.gain).connect(A.destination); SND.osc.start(); }
    if (A.state === 'suspended') A.resume().catch(() => {});
    return A;
  }
  const allowed = () => !!LV.timer && !LV.paused && (typeof LIVE === 'undefined' || LIVE.sound !== false);
  function sndSet(t) { const A = SND.ctx; if (SND.freq > 200) SND.osc.frequency.setValueAtTime(SND.freq / 10, t); SND.gain.gain.setValueAtTime(SND.on && SND.freq > 200 && allowed() ? 0.04 : 0, t); }
  function sndSilence() { if (SND.ctx && SND.gain) { SND.gain.gain.cancelScheduledValues(SND.ctx.currentTime); SND.gain.gain.setValueAtTime(0, SND.ctx.currentTime); } }
  function sndFrame(ex, dtReal, emuSecs) {
    const n = ex.live_sound_n(); const A = sndCtx();
    if (n && A) {
      // frames laid end to end on the audio clock (each frame's notes keep their exact spacing, also across frames);
      // re-anchored only when that line drifts away from the clock (a stalled tab, a slow frame)
      const end = SND.at + dtReal; if (!(end > A.currentTime + 0.02 && end < A.currentTime + SND.LAT + 0.12)) SND.at = A.currentTime + SND.LAT - dtReal;
      const a = new Int32Array(ex.memory.buffer, ex.live_sound(), n * 3), base = SND.at, k = emuSecs > 0 ? dtReal / emuSecs : 0;
      for (let i = 0; i < n; i++) {
        if (a[3 * i + 1] === 0) SND.freq = a[3 * i + 2]; else SND.on = a[3 * i + 2];
        if (LV.sndlog) LV.sndlog.push([SND.emuAt + a[3 * i] / 32768, a[3 * i + 1], a[3 * i + 2], emuSecs > 0 ? emuSecs / dtReal : 0]);   // tests: what the emulator did, when
        sndSet(Math.max(A.currentTime, base + Math.min(emuSecs, a[3 * i] / 32768) * k));
      }
    } else if (n) { for (let i = 0, a = new Int32Array(ex.memory.buffer, ex.live_sound(), n * 3); i < n; i++) { if (a[3 * i + 1] === 0) SND.freq = a[3 * i + 2]; else SND.on = a[3 * i + 2]; } }
    ex.live_sound_clear(); SND.at += dtReal; SND.emuAt += emuSecs;                          // where the next frame starts on the audio clock
    const heard = allowed(); if (heard !== SND.heard) { SND.heard = heard; if (!heard) sndSilence(); else if (A) sndSet(A.currentTime); }   // muted, paused or stopped: quiet now
  }
  function tick() {
    const v0 = LV.v, ex = LV.ex, now = performance.now(), dt = Math.min(0.25, (now - LV.last) / 1000); LV.last = now;
    const emu = LV.paused ? 0 : (LV.speed > 0 ? dt * LV.speed : 0.5);
    if (!LV.paused) ex.live_run(Math.round(emu * 32768));
    sndFrame(ex, dt, emu);
    const s = u8(ex.live_screen(), 520); let f = '', ic = '';
    for (let i = 0; i < 512; i++) f += s[i] ? '#' : '.'; for (let i = 512; i < 520; i++) ic += s[i] ? '1' : '0';
    if (f !== LV.frame || ic !== LV.icons) { LV.frame = f; LV.icons = ic; LV.v++; }
    const fq = ex.live_freq(), bz = ex.live_buzz();
    LV.freq = fq; LV.buzz = bz;                                     // sound is played here (sndFrame), not by the page
    if (LV.ev.length > 400) { LV.e0 += 200; LV.ev = LV.ev.slice(200); }
    if (now - LV.lastRam >= 1000) { LV.lastRam = now; const r = u8(ex.live_ram(), 0x300); let hx = ''; for (let i = 0; i < 0x300; i++) hx += r[i].toString(16).toUpperCase(); LV.ram = { t: Math.round(ex.live_seconds() * 10) / 10, hex: hx }; LV.v++; }
    if (LV.v !== v0 && LV.wake.length) { const w = LV.wake; LV.wake = []; w.forEach(f => f()); }   // something new: answer waiting polls now
  }
  const b64 = a => { let s = ''; for (let i = 0; i < a.length; i += 0x8000) s += String.fromCharCode.apply(null, a.subarray(i, i + 0x8000)); return btoa(s); };
  const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
  const stopLive = () => { clearInterval(LV.timer); LV.timer = null; LV.sid = null; sndSilence(); SND.heard = false; };
  async function play(path, q, body) {
    const B = body ? JSON.parse(body) : {}, Q = Object.fromEntries(new URLSearchParams(q));
    const need = () => { if (!LV.sid || (B.sid || Q.sid) !== LV.sid) throw new Error('that game is not running any more: press Play again'); };
    if (path === 'play/start') {
      const r = await route('GET', 'rom', 'job=' + encodeURIComponent(B.job), '');
      if (r.status !== 200) throw new Error('build first');
      const ex = await liveEx(); stopLive(); LV.rom = r.body; LV.sha = hex(await crypto.subtle.digest('SHA-256', r.body));
      u8(ex.live_rom(r.body.length), r.body.length).set(r.body);
      if (!ex.live_init(r.body.length)) throw new Error('this ROM could not be started');
      Object.assign(LV, { sid: Math.random().toString(16).slice(2, 14), v: 0, ev: [], e0: 0, frame: '', icons: '', ram: null, speed: 1, paused: false, last: performance.now(), lastRam: 0, freq: -1, buzz: -1 });
      LV.timer = setInterval(tick, 1000 / 60); return { sid: LV.sid };
    }
    if (path === 'play/stop') { if (!B.sid || B.sid === LV.sid) stopLive(); return { ok: true }; }
    need();
    if (path === 'play/poll') {
      const v = Number(Q.v || 0), e = Number(Q.e || 0);
      if (LV.v <= v) await new Promise(r => { const t = setTimeout(r, 120); LV.wake.push(() => { clearTimeout(t); r(); }); });
      return { v: LV.v, frame: LV.frame || '.'.repeat(512), icons: LV.icons || '00000000', events: LV.ev.slice(Math.max(0, e - LV.e0)), e: LV.e0 + LV.ev.length, ram: LV.ram, running: !!LV.timer };
    }
    if (path === 'play/keys') { LV.ex.live_buttons(Number(B.mask) & 7); return { ok: true }; }
    if (path === 'play/speed') { LV.speed = Number(B.speed); return { ok: true }; }
    if (path === 'play/pause') { LV.paused = !!B.paused; return { ok: true }; }
    if (path === 'play/poke') { for (const [a, v] of B.pokes) { if (!(a >= 0 && a < 0x300 && v >= 0 && v <= 15)) throw new Error('pokes: RAM 0x000-0x2FF, values 0-15'); LV.ex.live_poke(a, v); } LV.lastRam = 0; return { ok: true }; }   // the status shows the change on the next frame
    if (path === 'play/save') {
      const n = LV.ex.live_state_size(), st = u8(LV.ex.live_save(), n).slice(), hx = LV.ram?.hex || '';
      return { pet: { format: 'tamakit-pet/1', rom_sha256: LV.sha, saved: new Date().toISOString().slice(0, 19), pet_time: LV.ram?.t ?? null, character: hx.length > 0x5D ? parseInt(hx[0x5D], 16) : null, state: b64(st) } };
    }
    if (path === 'play/load') {
      const pet = B.pet; if (!pet || pet.format !== 'tamakit-pet/1') throw new Error('that is not a TamaKit pet file');
      if (pet.rom_sha256 !== LV.sha) throw new Error('this pet was saved from a different ROM: build the project it came from (unchanged), press Play, then load it');
      const st = unb64(pet.state); u8(LV.ex.live_load_buf(st.length), st.length).set(st);
      if (!LV.ex.live_load(st.length)) throw new Error('the pet file could not be read (damaged?)');
      LV.frame = ''; LV.last = performance.now(); return { ok: true };
    }
    throw new Error('unknown request');
  }
  window.__webLive = LV;

  // ---- requests from the service worker
  let appReady; const appReadyP = new Promise(r => { appReady = r; });
  navigator.serviceWorker.addEventListener('message', async e => {
    if (!e.data || e.data.tk !== 'api') return;
    const { method, path, query, body } = e.data, port = e.ports[0];
    if (path === '__ready') { await appReadyP; const r = json(200, { ok: true }); return port.postMessage(r, [r.body.buffer]); }
    let r;
    try { r = path.startsWith('play/') ? json(200, await play(path, query, body)) : await route(method, path, query, body); }
    catch (err) { r = json(400, { error: String(err.message || err) }); }
    port.postMessage(r, [r.body.buffer]);
  });

  navigator.serviceWorker.startMessages();         // deliver the service worker's requests now, not only after the page has loaded

  // ---- start: service worker in control, kit ready, then the app's scripts in order
  (async () => {
    try {
      if (!('serviceWorker' in navigator)) throw new Error('this browser cannot run TamaKit (no service workers)');
      await navigator.serviceWorker.register('sw.js');
      if (!navigator.serviceWorker.controller) await new Promise(res => navigator.serviceWorker.addEventListener('controllerchange', res, { once: true }));
      if (/[?&]seed=1\b/.test(location.search)) fetch('api/__ready').then(r => r.text()).catch(() => {});   // tests: a request open until the app is ready, so "page loaded" means ready
      window.__webStart = await ask({ op: 'init' });
      if (/[?&]seed=1\b/.test(location.search)) {        // tests only: the test server's testroms/ (a real site has none)
        const list = await fetch('testroms/list.json').then(r => r.ok ? r.json() : []).catch(() => []);
        const add = [];
        for (const name of list) { const b = new Uint8Array(await (await fetch('testroms/' + encodeURIComponent(name))).arrayBuffer()); let t = ''; for (let i = 0; i < b.length; i += 0x8000) t += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); add.push({ name, b64: btoa(t) }); }
        if (add.length) await route('POST', 'webroms', '', JSON.stringify({ add }));
      }
      for (const src of APP) await new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.async = false; s.onload = res; s.onerror = () => rej(new Error('could not load ' + src)); document.body.append(s); });
      over.remove(); window.__webReady = true; setTimeout(appReady, 300);
    } catch (err) { fail('TamaKit could not start: ' + (err.message || err)); }
  })();
})();

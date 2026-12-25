/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// The whole app as a web page (tests/test_web.py): served under a sub-path as GitHub Pages serves a project site, no
// test seeding. TamaKit starts in the page, takes the user's ROM files through "Add ROM files…" (a modified one listed
// as not used, with the reason), builds a project with its code and emulator checks through the same api/ calls the
// desktop answers, gives the ROM to download, keeps the files over a reload, and removes one on request.
const puppeteer = require('puppeteer-core');
const fs = require('fs');
const [url, out, projectFile, ...romFiles] = process.argv.slice(2);   // the Bandai dumps, then one modified ROM
const res = []; const ok = (name, c, detail) => res.push({ name, ok: !!c, detail: detail || '' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'] });
  const p = await b.newPage(); await p.setViewport({ width: 1200, height: 1400 });
  const errs = []; p.on('pageerror', e => errs.push(String(e))); p.on('console', m => { if (m.type() === 'error' && !/favicon/.test(m.text())) errs.push(m.text()); });
  const ready = () => p.waitForFunction(() => window.__webReady && document.querySelector('#web-roms'), { timeout: 240000 });
  try {
    const t0 = Date.now(); await p.goto(url, { waitUntil: 'load' }); await ready();
    const empty = await p.$eval('#web-roms', e => e.textContent);
    ok('TamaKit starts in the page, with no ROM files yet', /No ROM files yet/.test(empty), `${((Date.now() - t0) / 1000).toFixed(1)} s to ready`);
    const inp = await p.$('#web-rom-input'); await inp.uploadFile(...romFiles);
    await p.waitForFunction(n => document.querySelectorAll('#web-roms li').length >= n, { timeout: 120000 }, romFiles.length);
    const list = await p.$$eval('#web-roms li', l => l.map(x => (x.className || 'ready') + ': ' + x.textContent.replace(/Remove$/, '')));
    ok('Add ROM files: the dumps are ready, the modified ROM is listed as not used, with the reason',
      list.filter(x => x.startsWith('ready')).length === romFiles.length - 1 && list.some(x => /^muted: modified\.bin: ./.test(x)), list.join(' | ').slice(0, 400));
    const cards = await p.$$eval('.card[data-spec]', c => c.filter(x => !x.classList.contains('off')).map(x => x.dataset.spec));
    ok('the editions those files make can be picked', cards.includes('P1/ja'), cards.join(', '));
    // a build through the page's own api/ path, as the app's Build button does (relative URL: works under any folder)
    const project = JSON.parse(fs.readFileSync(projectFile, 'utf8')); project.inputs.base = 'P1/ja';
    const tb = Date.now();
    const r = await p.evaluate(async project => {
      const j = await (await fetch('api/build', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project, check: true }) })).json();
      let s; for (;;) { s = await (await fetch('api/job?id=' + j.job)).json(); if (s.status !== 'running' && s.status !== 'queued') break; await new Promise(r => setTimeout(r, 300)); }
      const res = s.result || {}; if (!res.rom) return { s };
      const resp = await fetch(res.rom); const rom = Array.from(new Uint8Array(await resp.arrayBuffer()));
      return { s: { status: s.status, ok: res.ok, counts: res.counts }, rom, rel: !res.rom.startsWith('/'), disp: resp.headers.get('Content-Disposition') };
    }, project);
    if (r.rom) fs.writeFileSync(out + '/web_build.bin', Buffer.from(r.rom));
    ok(`"${project.name}" builds and passes its checks in the page`, r.rom && r.s.status === 'done' && r.s.ok === true,
      `${((Date.now() - tb) / 1000).toFixed(1)} s · ` + JSON.stringify(r.s).slice(0, 300));
    ok('the ROM comes back as a download, from a link relative to the page', r.rel && /attachment/.test(r.disp || ''), r.disp);
    await p.screenshot({ path: out + '/web_roms.png' });
    await p.reload({ waitUntil: 'load' }); await ready();
    const kept = await p.$$eval('#web-roms li', l => l.length);
    ok('the ROM files are still there after a reload (kept in this browser)', kept === romFiles.length, kept + ' files');
    await p.evaluate(() => { const li = [...document.querySelectorAll('#web-roms li')].find(x => /modified\.bin/.test(x.textContent)); li.querySelector('button').click(); });
    await p.waitForFunction(n => document.querySelectorAll('#web-roms li').length === n, { timeout: 60000 }, romFiles.length - 1).catch(() => {});
    const left = await p.$$eval('#web-roms li', l => l.map(x => x.textContent));
    ok('Remove takes a file out of this browser', left.length === romFiles.length - 1 && !left.some(x => /modified/.test(x)), left.join(' | ').slice(0, 200));
    ok('no errors in the page', !errs.length, errs.join(' | ').slice(0, 400));
  } catch (e) { ok('the web flow ran to the end', false, String(e.stack || e).slice(0, 600)); }
  fs.writeFileSync(out + '/web_flow.json', JSON.stringify({ steps: res }, null, 1));
  for (const x of res) console.log((x.ok ? 'PASS ' : 'FAIL ') + x.name + (x.detail ? '  | ' + x.detail : ''));
  await b.close();
})();

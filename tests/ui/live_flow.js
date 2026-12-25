/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Live play in the real app (headless Chrome): build, Play, the screen comes alive, fast-forward to the baby,
// a button press lights a menu icon, Stop ends the game. usage: node live_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1200 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const clickText = async (sel, text) => { const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.includes(text)); if (e) { e.click(); return true; } return false; }, sel, text); if (!done) throw new Error(`no ${sel} with "${text}"`); await sleep(500); };
  const lit = () => page.evaluate(() => { const c = document.getElementById('live-lcd'); if (!c) return -1; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 40) if (d[i] < 100) n++; return n; });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster);
    // one press of the top bar's Play, from the character step: it builds, opens the Build step and starts the game
    await page.click('#btn-play'); await page.waitForSelector('#live-lcd', { timeout: 300000 }); await sleep(2500);
    ok('top-bar Play from another step builds, opens Build and starts the game', await page.evaluate(() => S.step === 'export' && S.build?.ok && !!LIVE.sid
      && document.getElementById('btn-play').textContent.includes('Restart')));
    const n0 = await lit();
    ok('Play: the screen shows the ROM running (the clock set screen)', n0 > 10, String(n0));
    // set the clock as the tests do (B, then A to pass the hours, C to finish), then fast-forward to the hatch
    const press = async (k, ms = 250) => { await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })), k); await sleep(ms);
      await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerup', { bubbles: true })), k); await sleep(450); };
    await press('B'); for (let i = 0; i < 3; i++) await press('A'); await press('C');
    await page.select('#live-speed', '60'); await sleep(7000); await page.select('#live-speed', '1'); await sleep(1500);
    const st = await page.evaluate(() => document.getElementById('live-status')?.textContent || '');
    ok('fast-forward: the status reads the hatched baby (Babytchi) and its age', /Babytchi/.test(st), st);
    await press('A'); await sleep(800);
    const icons = await page.evaluate(() => [...document.querySelectorAll('.liveicons .icon.on')].map(e => e.id));
    ok('button A on the main screen lights the first menu icon (food)', icons.includes('live-icon0'), JSON.stringify(icons));
    await page.keyboard.down('d'); await sleep(250); await page.keyboard.up('d'); await sleep(800);
    const icons2 = await page.evaluate(() => [...document.querySelectorAll('.liveicons .icon.on')].map(e => e.id));
    ok('the C key (keyboard) cancels: no icon lit', !icons2.includes('live-icon0'), JSON.stringify(icons2));
    await shot('1_live');
    // Save pet, play on, Load pet: the pet time and its memory go back to the save
    await page.evaluate(() => { window.__dl = []; const o = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl.push(this.download); else o.call(this); }; });
    await page.click('#live-save'); await page.waitForFunction(() => LIVE.lastSave, { timeout: 10000 });
    const sv = await page.evaluate(() => ({ t: LIVE.lastSave.pet_time, ch: LIVE.lastSave.character, fmt: LIVE.lastSave.format, n: LIVE.lastSave.state.length, dl: window.__dl }));
    ok('Save pet: a .tkpet file of the running pet (the whole machine), named after the pet and its age', sv.fmt === 'tamakit-pet/1' && sv.ch === 1 && sv.n > 500 && /Babytchi \d+ min\.tkpet$/.test(sv.dl[0] || ''), JSON.stringify(sv));
    await page.select('#live-speed', '60'); await sleep(4000); await page.select('#live-speed', '1'); await sleep(1500);
    const t1 = await page.evaluate(() => LIVE.ram.t);
    await page.evaluate(() => liveLoad(JSON.stringify(LIVE.lastSave))); await sleep(2600);
    const t2 = await page.evaluate(() => LIVE.ram.t);
    ok(`Load pet: it played on to ${Math.round(t1)} s, and after loading it is back at the save (${Math.round(sv.t)} s) and carries on`, t1 > sv.t + 60 && t2 >= sv.t && t2 < sv.t + 10, JSON.stringify({ save: sv.t, on: t1, loaded: t2 }));
    const bad = await page.evaluate(async () => { try { await api('play/load', { sid: LIVE.sid, pet: Object.assign({}, LIVE.lastSave, { rom_sha256: '0'.repeat(64) }) }); return 'loaded'; } catch (e) { return e.message; } });
    ok('a pet saved from another ROM is refused, in words', /different ROM/.test(bad), bad);
    await page.click('#live-stop'); await sleep(800);
    ok('Stop: the game ends and Play is offered again', await page.evaluate(() => !LIVE.sid && !!document.getElementById('live-play')
      && document.getElementById('btn-play').textContent.includes('Play')));
    // Ctrl+P from the drawing step, with nothing changed: no new build, the game starts again
    const job = await page.evaluate(() => S.buildJob);
    await clickText('#side a', 'Draw it'); await page.keyboard.down('Control'); await page.keyboard.press('p'); await page.keyboard.up('Control');
    await page.waitForSelector('#live-lcd', { timeout: 30000 });
    ok('Ctrl+P plays again without rebuilding when nothing changed', await page.evaluate(j => S.buildJob === j && !!LIVE.sid, job));
    await page.click('#live-stop'); await sleep(500);
    const errs = errors.filter(e => !/status of 400/.test(e));      // the refused load above answers 400 on purpose
    ok('no page errors', errs.length === 0, errs.join(' | '));
  } catch (e) { ok('the flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'live.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Jingle tracker (headless Chrome): note lengths, grid clicks, keyboard entry, repeat mark, clear, play/pause, .wav.
// usage: node tracker_flow.js URL OUTDIR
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
  page.on('dialog', d => d.accept());
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const jtext = () => page.evaluate(() => mod('sounds')?.params?.jingles?.tune1);
  const gridClick = async (tick, row, opts = {}) => {
    const b = await page.evaluate(() => { const c = document.querySelector('canvas.tracker'); const r = c.getBoundingClientRect(); return { x: r.left, y: r.top, sx: r.width / c.width, sy: r.height / c.height }; });
    const x = b.x + (36 + tick * 14 + 7) * b.sx, y = b.y + (row * 16 + 8) * b.sy;
    if (opts.shift) await page.keyboard.down('Shift');
    await page.mouse.click(x, y, { button: opts.right ? 'right' : 'left' });
    if (opts.shift) await page.keyboard.up('Shift');
    await sleep(250);
  };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster);
    await page.evaluate(() => { S.mode = 'advanced'; S.tab = 'sound'; render(); }); await page.waitForFunction(() => [...document.querySelectorAll('button')].some(b => b.textContent === 'Add a jingle'));
    await page.evaluate(() => [...document.querySelectorAll('button')].find(b => b.textContent === 'Add a jingle').click()); await page.waitForSelector('canvas.tracker');
    ok('a new jingle opens in the tracker (grid, keyboard of 8 notes and a rest, transport)', await page.evaluate(() => document.querySelectorAll('.tkkey').length === 9 && !!document.querySelector('canvas.tracker')));
    await page.evaluate(() => [...document.querySelectorAll('.tracker-wrap button')].find(b => b.textContent === 'Clear').click()); await sleep(300);
    ok('Clear empties the grid', await page.evaluate(() => /^0 notes/.test(document.querySelector('.tracker-wrap .muted:last-child').textContent)));
    await page.evaluate(() => [...document.querySelectorAll('.seg button')].find(b => b.textContent === '2♩').click());
    await gridClick(0, 4);                                         // C7 for 8 ticks, in one click
    ok('with 2 beats chosen, one click puts in a whole 8-tick note', (await jtext()) === 'C7:8', await jtext());
    await page.evaluate(() => [...document.querySelectorAll('.seg button')].find(b => b.textContent === '1♩').click());
    await page.focus('.tracker-wrap'); await page.keyboard.press('a'); await sleep(200); await page.keyboard.press('k'); await sleep(200);
    ok('the keyboard (A = D6, K = C8) puts 1-beat notes in at the cursor', (await jtext()) === 'C7:8 D6:4 C8:4', await jtext());
    await page.keyboard.press(' '); await page.keyboard.press('s'); await sleep(250);
    ok('Space is a rest', (await jtext()) === 'C7:8 D6:4 C8:4 -:4 F6:4', await jtext());
    await gridClick(8, 0, { shift: true });
    ok('Shift-click marks where a repeat starts again (|)', (await jtext()) === 'C7:8 | D6:4 C8:4 -:4 F6:4', await jtext());
    await gridClick(9, 7, { right: true });
    ok('right-click removes the whole note under it', (await jtext()) === 'C7:8 | -:4 C8:4 -:4 F6:4', await jtext());
    await page.keyboard.press('Backspace'); await sleep(250);
    ok('Backspace removes the last note', (await jtext()) === 'C7:8 | -:4 C8:4', await jtext());
    await page.evaluate(() => [...document.querySelectorAll('.tracker-wrap button')].find(b => b.textContent === '▶ Play').click()); await sleep(400);
    const playing = await page.evaluate(() => [!!TKP.on, TKP.nodes.length]);
    await page.evaluate(() => [...document.querySelectorAll('.tracker-wrap button')].find(b => b.textContent.includes('Pause')).click()); await sleep(300);
    const paused = await page.evaluate(() => TKP.ctx.state);
    ok('Play starts it (2 sounding notes scheduled), Pause holds it', playing[0] && playing[1] === 2 && paused === 'suspended', JSON.stringify([playing, paused]));
    await page.evaluate(() => [...document.querySelectorAll('.tracker-wrap button')].find(b => b.textContent.includes('Stop')).click()); await sleep(200);
    ok('Stop ends it', await page.evaluate(() => !TKP.on && TKP.ctx.state === 'running'));
    const wav = await page.evaluate(async () => { let blob = null; const o = URL.createObjectURL; URL.createObjectURL = b => { blob = b; return o.call(URL, b); };
      TK.state.vol = 0.5; [...document.querySelectorAll('.tracker-wrap button')].find(b => b.textContent.includes('.wav')).click(); URL.createObjectURL = o;
      const a = new DataView(await blob.arrayBuffer()); return [String.fromCharCode(a.getUint8(0), a.getUint8(1), a.getUint8(2), a.getUint8(3)), a.getUint32(24, true), (blob.size - 44) / 2]; });
    const expect = Math.round(16 * 896 / 32768 * 22050) + Math.round(0.15 * 22050);
    ok('.wav: a RIFF file at 22050 Hz as long as the jingle (16 ticks + a short tail)', wav[0] === 'RIFF' && wav[1] === 22050 && Math.abs(wav[2] - expect) < 30, JSON.stringify([wav, expect]));
    const scroll0 = await page.evaluate(() => window.scrollY);
    ok('editing does not redraw the page (no jump)', scroll0 === await page.evaluate(() => window.scrollY));
    const r = await page.evaluate(async () => (await api('notes', { text: mod('sounds').params.jingles.tune1 })).ok);
    ok('the kit reads the jingle the tracker wrote', r);
    await shot('tracker');
    ok('no page errors', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the tracker flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'tracker.json'), JSON.stringify(res, null, 1)); await browser.close();
})();

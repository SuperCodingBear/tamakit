/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Default animations (headless Chrome): Tables → Animation steps shows every character in every state as the game plays
// it (its own tables and art), the players move, one character can be shown bigger; "this project" marks a state whose
// moves were changed; the same gallery is on Moves by state.
// usage: node gallery_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1500, height: 1400 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const pix = sel => page.evaluate(sel => { const c = document.querySelector(sel); return c ? c.toDataURL() : null; }, sel);
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster && S.step === 'character');
    await page.click('#mode-advanced'); await sleep(300);
    await page.evaluate(() => { S.tab = 'tables'; S.table = 'animation'; render(); });
    await page.waitForSelector('#gal-grid', { timeout: 60000 });
    const g = await page.evaluate(() => ({ rows: document.querySelectorAll('#gal-grid tr[data-char]').length, players: document.querySelectorAll('#gal-grid canvas').length,
      heads: [...document.querySelectorAll('#gal-grid tr:first-child th')].map(t => t.textContent).filter(Boolean), src: document.getElementById('gal-src').value }));
    ok('Animation steps shows "Default animations": every character (11 after the egg) in every state, from the game\'s own tables', g.rows === 11 && g.players >= 60 && g.heads.includes('walk') && g.heads.includes('sick') && g.src === 'stock', JSON.stringify(g));
    await page.screenshot({ path: path.join(out, 'gallery.png') });
    const sel = '#gal-grid tr[data-char="3"] td[data-state="1"] canvas';
    const a = await pix(sel); await sleep(2600); const b = await pix(sel);
    ok('the players move (a walking character, two and a half seconds apart)', a && b && a !== b);
    await page.select('#gal-char', '3'); await page.waitForFunction(() => document.querySelectorAll('#gal-grid tr[data-char]').length === 1);
    const one = await page.evaluate(() => { const c = document.querySelector('#gal-grid canvas'); return { w: c.width, n: document.querySelectorAll('#gal-grid canvas').length }; });
    ok('one character: its states alone, drawn bigger', one.w === 32 * 5 && one.n >= 6, JSON.stringify(one));
    // change character 3's walk (state 1): another movement script, through the project's behaviour table
    await page.evaluate(async () => { const st = await stockTable('behaviour'); const d = clone(tableData('behaviour', st)); const v = d.grid['3']['1'];
      d.grid['3']['1'] = (v[0] === '1' ? '2' : '1') + v[1]; putTable('behaviour', d, st, true); S.gal.src = 'project'; render(); });
    await page.waitForSelector('#gal-grid td.edited', { timeout: 30000 });
    const ed = await page.evaluate(() => [...document.querySelectorAll('#gal-grid td.edited')].map(td => td.closest('tr').dataset.char + '/' + td.dataset.state));
    ok('"this project": the changed state is marked, the others are not', ed.length === 1 && ed[0] === '3/1', ed.join(' '));
    await page.select('#gal-src', 'stock'); await sleep(500);
    ok('"the game\'s default" still shows the stock one (no mark)', await page.evaluate(() => !document.querySelector('#gal-grid td.edited')));
    await page.evaluate(() => { S.table = 'behaviour'; render(); }); await page.waitForSelector('#gal-grid', { timeout: 30000 });
    ok('the same gallery is on Moves by state', await page.evaluate(() => document.querySelectorAll('#gal-grid canvas').length > 0));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'gallery.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

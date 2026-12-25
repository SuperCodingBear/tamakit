/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Beginner mode, Extras step (headless Chrome): eggs, the clock and a ready-made game added from one page; it builds.
// usage: node extras_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1300 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster && S.step === 'character');
    await sleep(500);
    const side = await page.evaluate(() => [...document.querySelectorAll('#side a, .side a, nav a')].map(a => a.textContent));
    const ix = side.findIndex(t => t.endsWith('Extras: eggs, clock, games')), bx = side.findIndex(t => t.endsWith('Build and try it'));
    ok('Beginner mode lists the Extras step just before "Build and try it"', ix >= 0 && bx === ix + 1, side.join('|'));
    await page.evaluate(() => [...document.querySelectorAll('a')].find(a => a.textContent.endsWith('Extras: eggs, clock, games')).click()); await page.waitForSelector('#egg-add');
    ok('the Extras page shows eggs, the clock and the ready-made games', await page.evaluate(() => !!document.getElementById('tree-eggs') && !!document.getElementById('clock-24') && document.querySelectorAll('.extras-game').length >= 6));
    await page.click('#egg-add'); await sleep(500);
    await page.evaluate(() => { const r = document.getElementById('clock-24'); r.click(); }); await sleep(500);
    await page.evaluate(() => document.querySelector('.extras-game[data-game="simon"]').click()); await page.waitForFunction(() => S.project.modules.some(m => m.use === 'minigame'), { timeout: 30000 }); await sleep(400);
    const st = await page.evaluate(() => ({ eggs: mod('eggs')?.params?.eggs?.length, hours: mod('clock')?.params?.hours, game: mod('game_menu')?.params?.games, badge: !!document.querySelector('#extras-games .badge') }));
    ok('two eggs, the 24-hour clock and SIMON in the game menu, added from the one page (SIMON then shows as added)', st.eggs === 2 && st.hours === 24 && JSON.stringify(st.game) === '["MG_simon"]' && st.badge, JSON.stringify(st));
    await page.screenshot({ path: path.join(out, 'extras.png'), fullPage: true });
    await page.click('#extras-next'); await sleep(300);
    await page.evaluate(() => doBuild()); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 });
    const b = await page.evaluate(() => ({ ok: S.build.ok, err: S.build.error || S.build.problem?.title }));
    ok('"Build and try it →": the project with all three builds and passes the checks', b.ok, JSON.stringify(b));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'extras.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

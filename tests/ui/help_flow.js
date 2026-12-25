/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Help (headless Chrome): the first-run tour (forced with ?tour=1) steps through its 5 bubbles; Help → Recipes lists
// them; "Do it for me" adds four eggs, a 24-hour clock and a game, and the project then builds; "Take me there" points.
// usage: node help_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1000 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  try {
    await page.goto(url + '?tour=1', { waitUntil: 'networkidle0' });
    await page.waitForSelector('#tour-bubble', { timeout: 5000 });
    const seen = [];
    for (let i = 0; i < 8 && await page.$('#tour-bubble'); i++) {
      seen.push(await page.evaluate(() => ({ t: document.querySelector('#tour-bubble b').textContent, spot: document.querySelector('.tour-spot')?.id || document.querySelector('.tour-spot')?.tagName })));
      if (i === 1) await page.screenshot({ path: path.join(out, 'tour.png') });
      await page.click('#tour-next'); await sleep(150);
    }
    ok('the tour shows its 5 bubbles, each pointing at its control, then closes', seen.length === 5 && seen.every(s => s.spot) && !(await page.$('.tour-spot')), JSON.stringify(seen));
    await page.goto(url, { waitUntil: 'networkidle0' }); await sleep(800);
    ok('…and not in an automated browser without ?tour=1', !(await page.$('#tour-bubble')));
    await page.click('#btn-help'); await page.waitForSelector('#about');
    ok('Help says who made it and the licence', await page.evaluate(() => /made by Skrunkly/.test(document.getElementById('about').textContent) && /GPL/.test(document.getElementById('about').textContent)));
    await page.click('#help-recipes'); await page.waitForSelector('#recipes');
    const n = await page.$$eval('#recipes .recipe', x => x.length);
    const off = await page.$$eval('#recipes .recipe-do', b => b.every(x => x.disabled));
    ok('Help → Recipes lists the recipes; "Do it for me" waits until a Tamagotchi is picked', n >= 8 && off, `${n} recipes`);
    await page.evaluate(() => $('#dlg').close('x'));
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster && S.step === 'character');
    for (const id of ['eggs', 'clock', 'game']) {
      await page.click('#btn-help'); await page.waitForSelector('#help-recipes'); await page.click('#help-recipes'); await page.waitForSelector('#recipes');
      await page.evaluate(id => { const d = document.querySelector(`.recipe[data-recipe="${id}"]`); d.open = true; d.querySelector('.recipe-do').click(); }, id);
      await sleep(900);
    }
    const st = await page.evaluate(() => ({ eggs: mod('eggs')?.params?.eggs?.length, hours: mod('clock')?.params?.hours, games: S.project.modules.filter(m => m.use === 'minigame').length, step: S.step }));
    ok('"Do it for me": four eggs, a 24-hour clock and a game are in the project (on the Extras step)', st.eggs === 4 && st.hours === 24 && st.games >= 1 && st.step === 'extras', JSON.stringify(st));
    await page.evaluate(() => { S.step = 'export'; render(); doBuild(); }); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 });
    ok('…and that project builds', await page.evaluate(() => S.build.ok), await page.evaluate(() => S.build.error || ''));
    await page.click('#btn-help'); await page.waitForSelector('#help-recipes'); await page.click('#help-recipes'); await page.waitForSelector('#recipes');
    await page.evaluate(() => { const d = document.querySelector('.recipe[data-recipe="share"]'); d.open = true; d.querySelector('.recipe-go').click(); }); await sleep(400);
    ok('"Take me there" (Share your mod) opens the build step and points at "Share as a mod…"', await page.evaluate(() => document.querySelector('.tour-spot')?.id === 'btn-share-mod'));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'help.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

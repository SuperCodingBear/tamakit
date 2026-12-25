/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Make it fit (headless Chrome): a project too big to build; "Find what makes it fit" lists the ways out that build,
// Apply takes one, and the project then builds and passes. usage: node fit_flow.js URL OUTDIR PROJECTJSON
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out, projFile] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1300 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster);
    const proj = JSON.parse(fs.readFileSync(projFile, 'utf8'));
    await page.evaluate(p => { commit(q => { for (const k of Object.keys(q)) delete q[k]; Object.assign(q, p); }, true); S.mode = 'advanced'; S.tab = 'build'; render(); }, proj);
    await page.evaluate(() => doBuild()); await page.waitForFunction(() => !S.building && S.build, { timeout: 120000 });
    const b0 = await page.evaluate(() => ({ ok: S.build.ok, title: S.build.problem?.title, err: (S.build.error || '').slice(0, 200), keys: Object.keys(S.build) }));
    ok('the project as it is does not build: "Not enough room"', !b0.ok && b0.title === 'Not enough room', JSON.stringify(b0));
    await page.waitForSelector('#fit-run'); await page.click('#fit-run');
    await page.waitForSelector('#fit-ok, #fit-box details', { timeout: 300000 });
    const opts = await page.evaluate(() => FIT.res.options.map(o => [o.fits, o.label, o.words]));
    ok('"Find what makes it fit" lists the ways out that build, each with the room it leaves', opts.some(o => o[0]) && opts.filter(o => o[0]).every(o => /fits; free after: \d+ words in the main code area/.test(o[2])), JSON.stringify(opts.slice(0, 4)));
    ok('…and says which ones still do not fit', opts.some(o => !o[0]));
    await page.screenshot({ path: path.join(out, 'fit.png'), fullPage: true });
    await page.evaluate(() => document.querySelector('#fit-ok .fit-apply').click()); await sleep(500);
    await page.evaluate(() => doBuild()); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 });
    const b1 = await page.evaluate(() => ({ ok: S.build.ok, err: S.build.error || S.build.problem?.title, mods: S.project.modules.map(m => m.use) }));
    ok('Apply on the first: the project builds and passes the checks', b1.ok, JSON.stringify(b1));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'fit.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Beginner flow in the real app, driven in headless Chrome: pick a ROM, pick the baby, draw it, change how fast
// it gets hungry, build, run it on the screen, save twice (a backup), undo / redo. Writes screenshots and
// result.json for tests/test_gui.py. usage: node beginner_flow.js URL OUTDIR  (NODE_PATH must find puppeteer-core)
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--window-size=1400,1000'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1000 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  const shot = n => page.screenshot({ path: path.join(out, n + '.png') });
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.includes(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} with "${text}"`); await new Promise(r => setTimeout(r, 250));
  };
  const waitText = (text, ms = 120000) => page.waitForFunction(t => document.body.innerText.includes(t), { timeout: ms }, text);
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await waitText('Pick a Tamagotchi'); await shot('1_base'); ok('the app opens on "Pick a Tamagotchi"', true);
    await page.click('.card[data-spec="P1-EN/en"]'); await waitText('Pick a character'); await shot('2_character');
    ok('picking a ROM shows its 12 characters, and the "New character" and "From scratch" cards', (await page.$$('.card:not(#add-char):not(#add-blank)')).length === 12 && !!(await page.$('#add-char')) && !!(await page.$('#add-blank')));
    await clickText('.card', 'Babytchi'); await waitText('Draw Babytchi');
    // draw: clear pose 0, then a box outline 4..11 (click each dot: pointer down / up on the canvas)
    await clickText('button', 'Clear');
    const box = await (await page.$('#pixed')).boundingBox(); const cell = box.width / 16;
    const dots = []; for (let i = 4; i <= 11; i++) { dots.push([i, 4], [i, 11], [4, i], [11, i]); }
    for (const [x, y] of dots) {
      const b = await (await page.$('#pixed')).boundingBox();
      await page.mouse.move(b.x + (x + .5) * cell, b.y + (y + .5) * cell); await page.mouse.down(); await page.mouse.up();
      await new Promise(r => setTimeout(r, 30));
    }
    // the same picture for every pose: select pose i, "Copy the pose before"
    const nposes = (await page.$$('.poses .p')).length;
    for (let i = 1; i < nposes; i++) { await page.evaluate(i => document.querySelectorAll('.poses .p')[i].click(), i); await new Promise(r => setTimeout(r, 150)); await clickText('button', 'Copy the pose before'); }
    await shot('3_draw');
    res.poses = nposes;
    ok('drawing changes the pose (undo is available)', await page.$eval('#btn-undo', b => !b.disabled));
    await clickText('button', 'Next: behaviour'); await waitText('How Babytchi behaves');
    // "Gets hungry every": the first slider; set it to 1 min
    await page.evaluate(() => { const i = document.querySelector('.field input[type=range]'); i.value = 1; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); });
    await new Promise(r => setTimeout(r, 300)); await shot('4_behaviour');
    ok('the changed setting is marked', await page.evaluate(() => !!document.querySelector('.field.changed')));
    // undo / redo of that change
    await page.click('#btn-undo'); await new Promise(r => setTimeout(r, 200));
    const afterUndo = await page.evaluate(() => document.querySelector('.field .v').textContent);
    await page.click('#btn-redo'); await new Promise(r => setTimeout(r, 200));
    const afterRedo = await page.evaluate(() => document.querySelector('.field .v').textContent);
    ok('undo brings the original back, redo the change', afterUndo.startsWith('3') && afterRedo.startsWith('1'), `${afterUndo} / ${afterRedo}`);
    await clickText('button', 'Next: build and try it'); await waitText('Build and try it');
    await page.click('#btn-build'); await waitText('Download the ROM', 180000); await shot('5_built');
    const built = await page.evaluate(() => document.querySelector('#build-out').innerText);
    ok('build: "Built and checked", is the original size (12 KB)', built.includes('Built and checked') && built.includes('original size (12 KB)'), built.slice(0, 200));
    res.rom = await page.evaluate(() => [...document.querySelectorAll('a')].find(a => a.textContent.includes('Download the ROM')).href);
    await clickText('button', 'Run it'); await page.waitForSelector('.player canvas', { timeout: 240000 });
    await page.evaluate(() => { const s = document.querySelector('.player input[type=range]'); s.value = s.max * 0.6 | 0; s.dispatchEvent(new Event('input')); });
    await new Promise(r => setTimeout(r, 300)); await shot('6_preview');
    ok('the ROM plays on the screen, with the timeline', !!(await page.$('.player canvas.timeline')));
    // save twice: the second save keeps a backup
    await page.click('#btn-save'); await page.waitForSelector('dialog[open] input');
    await page.evaluate(() => { document.querySelector('dialog input').value = 'ui test'; }); await clickText('dialog button', 'Save');
    await waitText('Saved'); await page.click('#btn-save'); await new Promise(r => setTimeout(r, 600));
    await page.click('#btn-backups'); await page.waitForSelector('dialog[open] .list'); await shot('7_backups');
    ok('saving again keeps a backup', (await page.$$('dialog .list .it')).length >= 1);
    await clickText('dialog button', 'Close');
    // advanced mode: every tab opens
    await page.click('#mode-advanced');
    for (const t of ['Project', 'Characters', 'Tables', 'Sound', 'Games', 'Menus', 'Build & preview']) {
      await clickText('.tabs a', t); await new Promise(r => setTimeout(r, 700)); await shot('8_adv_' + t.replace(/\W+/g, '_'));
    }
    ok('advanced mode: all 7 tabs open', true);
    await clickText('.tabs a', 'Project');
    ok('the project holds the sprites and tables modules', await page.evaluate(() => document.body.innerText.includes('sprites') && document.body.innerText.includes('tables')));
  } catch (e) { ok('flow finished', false, String(e)); await shot('error'); }
  ok('no script errors in the page', !errors.length, errors.join(' | '));
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

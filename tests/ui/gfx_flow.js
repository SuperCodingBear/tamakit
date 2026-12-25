/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Paste / drop pictures into the graphic editors, a character from blank tiles, the single-line tree, and the
// in front / behind chooser, in the real app (headless Chrome). usage: node gfx_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1500, height: 1100 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('dialog', d => d.accept());
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.includes(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} with "${text}"`); await sleep(500);
  };
  // make a picture in the page (rows of #/. at a scale, optional 1-dot gaps between frames) and paste or drop it
  const send = (how, frames, scale, gap) => page.evaluate(async (how, frames, scale, gap) => {
    const w = frames[0][0].length, hgt = frames[0].length, n = frames.length;
    const c = document.createElement('canvas'); c.width = (n * (w + gap) - gap) * scale; c.height = hgt * scale;
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#000';
    frames.forEach((f, k) => f.forEach((r, y) => { for (let x = 0; x < w; x++) if (r[x] === '#') g.fillRect((k * (w + gap) + x) * scale, y * scale, scale, scale); }));
    const blob = await new Promise(r => c.toBlob(r, 'image/png')); const file = new File([blob], 'pic.png', { type: 'image/png' });
    if (how === 'drop') { const dt = new DataTransfer(); dt.items.add(file); document.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }
    else { const dt = new DataTransfer(); dt.items.add(file); const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }); document.dispatchEvent(ev); }
  }, how, frames, scale, gap);
  const pat = (w, h, f) => Array.from({ length: h }, (_, y) => Array.from({ length: w }, (_, x) => f(x, y) ? '#' : '.').join(''));
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster);
    await page.click('#add-blank'); await sleep(700);
    const c = await page.evaluate(() => S.char);
    ok('"From scratch": a new character (C) with every pose blank, opened in Draw it', c === 12 && await page.evaluate(c => framesOf(c).every(f => !f.join('').includes('#')), c), String(c));
    const n = await page.evaluate(c => framesOf(c).length, c);
    const X = pat(16, 16, (x, y) => x === y || x === 15 - y);
    await send('drop', [X], 4, 0); await sleep(800);
    ok('drop a 16 x 16 picture (scale 4): pose 0 becomes it, upper and lower halves', await page.evaluate((c, X) => JSON.stringify(framesOf(c)[0]) === JSON.stringify(X), c, X));
    await page.click('#half-top'); await sleep(300);
    const T = pat(16, 8, (x, y) => y === 0 || x === 0);
    await send('paste', [T], 3, 0); await sleep(800);
    ok('paste a 16 x 8 picture with the top half chosen: only the top half changes', await page.evaluate((c, T, X) => JSON.stringify(framesOf(c)[0]) === JSON.stringify(T.concat(X.slice(8))), c, T, X));
    await page.click('#half-whole'); await sleep(300);
    const sheet = Array.from({ length: n }, (_, k) => pat(16, 16, (x, y) => (x + y + k) % 5 === 0));
    await send('drop', sheet, 2, 1); await sleep(900);
    ok(`drop a row of ${n} poses with 1-dot gaps: every pose placed at once`, await page.evaluate((c, sheet) => JSON.stringify(framesOf(c)) === JSON.stringify(sheet), c, sheet));
    await page.evaluate(c => setNewChar(c, sp => { const f = framesOf(c).map(x => x.slice()); for (let i = 1; i < f.length; i++) f[i] = Array(16).fill('.'.repeat(16)); sp.frames = f; }), c);
    await page.evaluate(() => render()); await sleep(300);
    ok('empty poses are marked in the strip', await page.evaluate(() => document.querySelectorAll('.poses .p.empty').length) === n - 1);
    await page.click('#fill-empty'); await sleep(500);
    ok('"Fill empty poses": every empty pose shows the first drawn one', await page.evaluate(c => framesOf(c).every(f => JSON.stringify(f) === JSON.stringify(framesOf(c)[0])), c));
    await shot('1_draw');
    // the behind chooser (step 4)
    await clickText('#side a', 'Change how it'); await page.waitForSelector('#behind-panel input[data-g="1E"]', { timeout: 20000 });
    await page.click('#behind-panel input[data-g="1E"]'); await sleep(500); await page.waitForSelector('#behind-panel input[data-g="1F"]'); await page.click('#behind-panel input[data-g="1F"]'); await sleep(500);
    ok('behind the pet: poop (1E, 1F) chosen adds behind_pet', await page.evaluate(() => JSON.stringify(mod('behind_pet')?.params?.behind) === '["1E","1F"]'));
    await shot('2_behind');
    // the rare meal: four pictures in one row (8 x 8 with 1-dot gaps = 35 x 8)
    await clickText('#side a', 'Secret characters'); await page.waitForSelector('#rm-add', { timeout: 20000 }); await page.click('#rm-add'); await sleep(700);
    const four = [0, 1, 2, 3].map(k => pat(8, 8, (x, y) => y >= 2 * k && (x + y) % 2 === 0));
    await send('paste', [four.reduce((a, f) => a.map((r, y) => r + (a[0].length ? '.' : '') + f[y]), Array(8).fill(''))], 4, 0); await sleep(800);
    ok('rare meal: one 35 x 8 picture fills its four pictures', await page.evaluate(four => JSON.stringify(secDesign().rare_meal.pictures) === JSON.stringify(four), four));
    // the single-line tree
    await clickText('#side a', 'Pick a character'); await page.click('#open-chart'); await page.waitForSelector('#chart-line', { timeout: 60000 });
    await page.click('#chart-line'); await sleep(1500); await page.waitForSelector('#chart-line', { timeout: 60000 });
    const chars = await page.evaluate(async () => [...new Set(chartModel(await chartData()).graph.nodes.map(n => n.c))].sort((a, b) => a - b));
    ok('"Start from a single line": the chart shows egg, baby, child, teen, adult only', JSON.stringify(chars) === '[0,1,2,3,5]', JSON.stringify(chars));
    await shot('3_line');
    fs.writeFileSync(path.join(out, 'project.json'), JSON.stringify(await page.evaluate(() => S.project)));
    ok('no page errors', errors.length === 0, errors.join(' | '));
  } catch (e) { ok('the flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'gfx.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

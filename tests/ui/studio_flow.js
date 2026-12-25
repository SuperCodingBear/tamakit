/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// The 20 Dec batch in the real app (headless Chrome): bigger poses by state, screen mockups for moves by state,
// movement / animation / overlay steps, the hidden "nothing" graphic, drawing by halves (and halves from other
// characters), saving and loading a character as an image, the chart's death screens and a secret path.
// usage: node studio_flow.js URL OUTDIR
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
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.trim().startsWith(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} starting "${text}"`); await sleep(700);
  };
  const mockMoves = async () => { await page.waitForSelector('#mock canvas', { timeout: 30000 }); const a = await page.evaluate(() => document.querySelector('#mock canvas').toDataURL()); await sleep(2600);
    return a !== await page.evaluate(() => document.querySelector('#mock canvas').toDataURL()); };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster);
    await page.click('#mode-advanced'); await sleep(500); await clickText('.tabs a', 'Tables');
    await clickText('.tools button', 'Poses by state'); await page.waitForSelector('.posebox canvas');
    const sizes = await page.evaluate(() => [...new Set([...document.querySelectorAll('.posebox canvas, .poseempty')].map(c => { const r = c.getBoundingClientRect(); return `${Math.round(r.width)}x${Math.round(r.height)}`; }))]);
    ok('poses by state: every pose shown the same size, 48 x 48', sizes.length === 1 && sizes[0] === '48x48', sizes.join(' '));
    await shot('1_poses');
    await clickText('.tools button', 'Moves by state');
    ok('moves by state: a screen mockup that plays', await mockMoves());
    await page.evaluate(() => [...document.querySelectorAll('table.cells td')].find(td => td.title === 'show on the screen above' && td.parentElement.querySelector('td.who span').textContent.includes('Mametchi')).click()); await sleep(1200);
    ok('clicking a cell shows that character on the mockup', await page.evaluate(() => S.mock.char === 5));
    await shot('2_moves');
    for (const [t, n] of [['Movement steps', 'movement'], ['Animation steps', 'animation'], ['Overlay steps', 'overlays']]) {
      await clickText('.tools button', t); ok(`${n}: a screen mockup that plays`, await mockMoves());
    }
    await shot('3_overlays');
    await clickText('.tools button', 'Small graphics'); await page.waitForSelector('.glyphs .gl');
    const titles = await page.evaluate(() => [...document.querySelectorAll('.glyphs .gl')].map(g => g.title));
    ok('small graphics: 3F (drawn off screen when nothing should show) is hidden, the other 63 are there', !titles.includes('3F') && titles.length === 63, `${titles.length} shown`);
    // drawing by halves, and a half from another character
    await clickText('.tabs a', 'Characters'); await sleep(800);
    await page.evaluate(() => { S.char = 2; S.pose = 0; render(); }); await sleep(600);
    await page.click('#half-bottom'); await sleep(400); await page.click('#pick-half'); await page.waitForSelector('.halves .gl');
    const picked = await page.evaluate(() => { const g = [...document.querySelectorAll('.halves .gl')].find(x => x.title.startsWith('Mametchi')); const t = g.title; g.click(); return t; });
    await sleep(900);
    const ok1 = await page.evaluate(() => { const mine = framesOf(2)[0], m = framesOf(5); return m.some(f => f.slice(8).join() === mine.slice(8).join() || f.slice(8).map(r => r.split('').reverse().join('')).join() === mine.slice(8).join()) && mine.slice(0, 8).join() === S.roster[2].frames[0].slice(0, 8).join(); });
    ok(`Marutchi's pose 0 takes the bottom half of "${picked}", its top half unchanged`, ok1);
    await page.click('#half-top'); await sleep(400); await clickText('button', 'Clear'); await sleep(500);
    ok('Clear with "Top half" clears only the top half', await page.evaluate(() => framesOf(2)[0].slice(0, 8).every(r => r === '.'.repeat(16)) && framesOf(2)[0].slice(8).some(r => r.includes('#'))));
    await shot('4_halves');
    const cdp = await page.target().createCDPSession(); await cdp.send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: out });
    const before = await page.evaluate(() => JSON.stringify(framesOf(2)));
    await page.click('#save-image'); let f = null;
    for (let i = 0; i < 40 && !f; i++) { await sleep(250); f = fs.readdirSync(out).find(x => x === 'Marutchi poses.png'); }
    ok('Save as image: a PNG of the poses', !!f, f || 'none');
    await page.evaluate(() => { setFrames(2, S.roster[2].frames.map(x => x.slice())); render(); }); await sleep(500);
    const input = await page.$('#load-image'); await input.uploadFile(path.join(out, f)); await sleep(1500);
    ok('Load from image: the same poses come back', await page.evaluate(b => JSON.stringify(framesOf(2)) === b, before));
    // the chart: death screens, and the perfect-baby path
    const demo = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'projects', 'roster', 'P1J_perfect_baby_STAR.json'), 'utf8'));
    await page.evaluate(d => { S.project = d; S.roster = null; S.rosterBase = null; S.tab = 'chart'; render(); }, demo);
    await page.waitForFunction(() => S.roster, { timeout: 60000 }); await sleep(300); await page.evaluate(() => render());
    await page.waitForFunction(() => document.querySelector('#chart-png'), { timeout: 120000 });
    const m = await page.evaluate(async () => { const d = await chartData(); const mm = chartModel(d);
      return { special: mm.graph.edges.filter(e => e.special).map(e => [e.from.c, e.to.c, e.to.nb, e.cond]), death: (d.death.A || []).length, secrets: mm.secrets }; });
    ok('chart: the perfect-baby path is drawn: baby -> Marutchi -> Tamatchi (branch 3) -> Maskutchi (final) -> STAR',
       JSON.stringify(m.special.map(e => [e[0], e[1]])) === '[[1,2],[2,3],[3,7],[7,12]]' && m.special[0][3].startsWith('perfect baby: no care mistakes, no snacks') && m.special[1][2] === 3, JSON.stringify(m.special));
    ok('chart: the death screens are there (from the emulator)', m.death >= 2, String(m.death));
    ok('chart: STAR is a secret by default', m.secrets.includes(12), JSON.stringify(m.secrets));
    await shot('5_chart');
    ok('no errors in the page', errors.length === 0, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran to the end', false, String(e).slice(0, 300)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'studio.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

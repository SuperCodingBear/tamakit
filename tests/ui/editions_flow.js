/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// A user who owns only the Japanese P2 ROM: the picker offers the editions, P2 B in Japanese opens with P2 B's
// characters, builds, and fits the original size (12 KB). usage: node editions_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] }; const ok = (n, c, d) => res.steps.push({ name: n, ok: !!c, detail: d || '' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1000 });
  const errors = []; page.on('pageerror', e => errors.push(String(e)));
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    const cards = await page.evaluate(() => [...document.querySelectorAll('.card')].map(c => [c.querySelector('.t').textContent, !c.classList.contains('off')]));
    const usable = cards.filter(c => c[1]).map(c => c[0]);
    ok('the picker lists all 10 editions; the 6 P2 ones are usable from Japanese P2 alone', cards.length === 10 && usable.length === 6 && usable.every(t => /P2/.test(t)), JSON.stringify(cards));
    await page.screenshot({ path: path.join(out, 'editions_picker.png') });
    await page.evaluate(() => [...document.querySelectorAll('.card')].find(c => c.textContent.startsWith('P2 B in Japanese')).click());
    await page.waitForFunction(() => S.step === 'character' && S.roster, { timeout: 300000 });
    res.roster = await page.evaluate(() => S.roster.map(c => c.frames));
    await page.evaluate(() => { S.step = 'export'; render(); }); await sleep(500);
    await page.click('#btn-build'); await page.waitForFunction(() => /Built and checked|Not usable|build stopped/.test(document.querySelector('#build-out')?.innerText || ''), { timeout: 600000 });
    const built = await page.evaluate(() => document.querySelector('#build-out').innerText);
    ok('P2 B in Japanese: built and checked, is the original size (12 KB)', built.includes('Built and checked') && built.includes('original size (12 KB)'), built.slice(0, 200));
    res.rom = await page.evaluate(() => [...document.querySelectorAll('a')].find(a => a.textContent.includes('Download the ROM'))?.href);
    res.base = await page.evaluate(() => S.project.inputs.base);
    ok('no errors in the page', errors.length === 0, errors.join(' | '));
  } catch (e) { ok('the editions flow ran to the end', false, String(e).slice(0, 300)); }
  fs.writeFileSync(path.join(out, 'editions.json'), JSON.stringify(res));
  await browser.close();
})();

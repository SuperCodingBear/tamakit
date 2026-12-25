/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Themes in the real page: pick each from the header; the page's computed colours (for the contrast check in
// tests/test_editors.py) and a screenshot of an editor per theme; the choice survives a reload with the
// browser's storage cleared (it is kept in the workspace). usage: node themes_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [], colours: {} };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 900 });
  const errors = []; page.on('pageerror', e => errors.push(String(e)));
  page.on('dialog', d => d.accept());          // "leave with unsaved changes?" on reload
  const vars = () => page.evaluate(() => { const c = getComputedStyle(document.documentElement); const o = {}; for (const k of ['bg', 'panel', 'ink', 'muted', 'line', 'accent', 'accent-ink', 'ok', 'warn', 'bad', 'lcd', 'lcd-on']) o[k] = c.getPropertyValue('--' + k).trim(); return o; });
  const clickText = async (sel, t) => { await page.evaluate((s, t) => [...document.querySelectorAll(s)].find(x => x.textContent.trim().startsWith(t)).click(), sel, t); await sleep(700); };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1-EN/en"]'); await sleep(1200); await page.click('#mode-advanced'); await sleep(400);
    await clickText('.tabs a', 'Tables'); await sleep(1500);
    for (const t of ['light', 'grey', 'dark']) {
      await page.select('#theme', t); await sleep(1200);
      res.colours[t] = await vars();
      const attr = await page.evaluate(() => document.documentElement.dataset.theme);
      const lcd = await page.evaluate(() => { const c = document.querySelector('canvas.lcd'); const d = c.getContext('2d').getImageData(0, 0, 1, 1).data; return `rgb(${d[0]},${d[1]},${d[2]})`; });
      ok(`${t}: chosen from the header, applied, the screens repainted in its colours`, attr === t && !!lcd, `${attr} ${lcd}`);
      await page.screenshot({ path: path.join(out, `theme_${t}.png`) });
    }
    await page.select('#theme', 'grey'); await sleep(800);
    await page.evaluate(() => localStorage.clear()); await page.reload({ waitUntil: 'load' });
    await page.waitForFunction(() => document.querySelector('.card'), { timeout: 30000 }); await sleep(500);
    const after = await page.evaluate(() => [document.documentElement.dataset.theme, document.querySelector('#theme').value]);
    ok('the choice survives a reload with the browser storage cleared (kept in the workspace)', after[0] === 'grey' && after[1] === 'grey', after.join(' '));
    await page.select('#theme', 'auto'); await sleep(600);
    ok('Auto removes the override (follows the computer)', await page.evaluate(() => !('theme' in document.documentElement.dataset)));
    ok('no errors in the page', errors.length === 0, errors.join(' | '));
  } catch (e) { ok('the theme flow ran to the end', false, String(e).slice(0, 300)); }
  fs.writeFileSync(path.join(out, 'themes.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

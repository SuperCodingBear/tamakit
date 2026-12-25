/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// New characters in the real app (headless Chrome), as a person would: pick the Japanese P1, add a new character
// from the character cards, name it, start it from character 7, draw a dot, change a setting, send the evolution
// table's branch 0 to it (Advanced, Tables), build with the emulator checks. usage: node roster_flow.js URL OUTDIR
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
  const project = () => page.evaluate(() => JSON.parse(JSON.stringify(S.project)));
  const spec = async () => (await project()).modules.find(m => m.use === 'roster')?.params?.characters?.C;
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.trim().startsWith(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} starting "${text}"`); await sleep(600);
  };
  let n = 0;
  const mark = async (fn, ...args) => { const id = 't' + (++n); const found = await page.evaluate(new Function('id', '...a', `const e = (${fn})(...a); if (e) e.setAttribute('data-t', id); return !!e;`), id, ...args); if (!found) throw new Error('not found: ' + fn.toString().slice(0, 80)); return `[data-t="${id}"]`; };
  const choose = async (sel, value) => { await page.select(sel, String(value)); await sleep(700); };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster && document.body.innerText.includes('Pick a character'));
    await page.click('#add-char'); await sleep(800);
    let p = await project(); let c = await spec();
    ok('"New character" adds character C, with bank1_tables before it and the 16 KB size', !!c && p.target === 'emulator16' &&
      p.modules.findIndex(m => m.use === 'bank1_tables') >= 0 && p.modules.findIndex(m => m.use === 'bank1_tables') < p.modules.findIndex(m => m.use === 'roster'), JSON.stringify(p.modules.map(m => m.use)));
    ok('it opens on the drawing page with its own tools', await page.evaluate(() => !!document.querySelector('#newchar') && !!document.querySelector('#pixed')));
    await page.click('#newchar input', { clickCount: 3 }); await page.keyboard.press('Backspace'); await page.type('#newchar input', 'STAR'); await page.keyboard.press('Tab'); await sleep(700);
    await choose('#newchar select', 7);
    c = await spec(); ok('named STAR, starting from character 7', c.name === 'STAR' && c.copy_of === 7, JSON.stringify(c));
    const before = await page.evaluate(() => framesOf(12)[0][0]);
    const box = await (await page.$('#pixed')).boundingBox();
    await page.mouse.click(box.x + box.width / 32, box.y + box.height / 32); await sleep(800);       // the top-left dot
    c = await spec();
    ok('a dot drawn on pose 0 is kept in the new character', !!c.frames && c.frames[0][0][0] === '#' && before[0] !== '#', c.frames ? c.frames[0][0] : 'no frames');
    await shot('1_draw');
    await clickText('button', 'Next: behaviour'); await sleep(500);
    await page.evaluate(() => { const i = document.querySelector('.field input'); i.value = 3; i.dispatchEvent(new Event('change')); }); await sleep(800);
    c = await spec(); ok('the first setting (hunger interval) set to 3 in the new character', c.settings?.hunger_interval_min === 3, JSON.stringify(c.settings || {}).slice(0, 120));
    await clickText('button', '← Draw'); await clickText('button', '← Characters');
    ok('the character cards show STAR', await page.evaluate(() => [...document.querySelectorAll('.card .t')].some(t => t.firstChild && t.firstChild.textContent === 'STAR')));
    await page.click('#mode-advanced'); await sleep(500);
    await clickText('.tabs a', 'Tables'); await clickText('.tools button', 'Evolution'); await page.waitForFunction(() => document.body.innerText.includes('Branch 0'));
    const sel = await mark(() => document.querySelector('.panel table.grid tr:nth-child(2) td:nth-child(4) select'));
    ok('the evolution list offers C STAR', await page.evaluate(s => [...document.querySelector(s).options].some(o => o.value === '12' && o.textContent.includes('STAR')), sel));
    await choose(sel, 12);
    p = await project(); ok('branch 0 (the baby growing up) now becomes character 12', p.modules.find(m => m.use === 'tables')?.params?.evolution?.branches[0].entries[0].character === 12);
    await shot('2_evolution');
    await clickText('.tabs a', 'Build'); await page.evaluate(() => { const c = [...document.querySelectorAll('label')].find(l => l.textContent.includes('also play it')).querySelector('input'); c.click(); });
    await page.click('#btn-build'); await page.waitForFunction(() => /Built and checked|Not usable|build stopped/.test(document.querySelector('#build-out')?.innerText || ''), { timeout: 900000 });
    const built = await page.evaluate(() => document.querySelector('#build-out').innerText);
    ok('build with the emulator checks: "Built and checked"', built.includes('Built and checked'), built.slice(0, 300));
    await shot('3_built');
    res.rom = await page.evaluate(() => [...document.querySelectorAll('a')].find(a => a.textContent.includes('Download the ROM'))?.href);
    res.project = await project();
    await clickText('.tabs a', 'Project'); await sleep(300);
    await page.click('#mode-beginner').catch(() => {}); await sleep(500);
    // two eggs: the per-egg choice on a new character's page (the demo project, opened as the app opens a project)
    const demoFile = path.join(__dirname, '..', '..', 'projects', 'roster', 'P1_two_eggs_SLOTS_STAR_NOVA.json');
    if (fs.existsSync(demoFile)) {          // two translation ROMs: not in the public kit
      const demo = JSON.parse(fs.readFileSync(demoFile, 'utf8'));
      await page.evaluate(d => { S.project = d; S.roster = null; S.rosterBase = null; S.char = 12; S.step = 'draw'; S.mode = 'beginner'; render(); }, demo);
      await page.waitForFunction(() => S.roster && document.querySelector('#peregg select'), { timeout: 60000 });
      const pe = await page.evaluate(() => { const s_ = document.querySelector('#peregg select'); return s_.options[s_.selectedIndex].textContent; });
      ok('two eggs: STAR\'s page says egg B gets NOVA instead', pe === 'NOVA instead', pe);
      await page.select('#peregg select', 'same'); await sleep(700);
      ok('choosing "STAR too" removes the per-egg swap from the project', await page.evaluate(() => !mod('roster').params.per_egg));
      await shot('4_per_egg');
    }
    ok('no errors in the page', errors.length === 0, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the roster flow ran to the end', false, String(e).slice(0, 300)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'roster.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

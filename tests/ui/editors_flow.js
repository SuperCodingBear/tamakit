/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// The visual editors (M12) in the real app, driven in headless Chrome as a person would: type into fields, pick
// from lists, click the drawing grid. Settings, evolution, a small graphic, a list menu on the game icon and a new
// minigame with an extra step; Check; build with the emulator checks. Writes result.json (steps, the project the
// page made, the ROM's URL) for tests/test_editors.py, which checks the ROM in the emulator.
// usage: node editors_flow.js URL OUTDIR   (NODE_PATH must find puppeteer-core)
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
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const project = () => page.evaluate(() => JSON.parse(JSON.stringify(S.project)));
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.trim().startsWith(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} starting "${text}"`); await sleep(600);
  };
  // mark an element found by a page-side function, so puppeteer can type into / select it like a person
  let n = 0;
  const mark = async (fn, ...args) => { const id = 't' + (++n); const found = await page.evaluate(new Function('id', '...a', `const e = (${fn})(...a); if (e) e.setAttribute('data-t', id); return !!e;`), id, ...args); if (!found) throw new Error('not found: ' + fn.toString().slice(0, 80)); return `[data-t="${id}"]`; };
  const typeInto = async (sel, text) => { await page.click(sel, { clickCount: 3 }); await page.keyboard.press('Backspace'); await page.type(sel, String(text)); await page.keyboard.press('Tab'); await sleep(700); };
  const choose = async (sel, value) => { await page.select(sel, String(value)); await sleep(700); };
  const status = () => page.evaluate(() => document.querySelector('#edstatus')?.textContent || '');
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1-EN/en"]'); await page.waitForFunction(() => document.body.innerText.includes('Pick a character'));
    await page.click('#mode-advanced'); await sleep(500);
    // 16 KB and bank1_tables, for the list menu and the game
    await clickText('.tabs a', 'Build'); await choose(await mark(() => [...document.querySelectorAll('select')].find(s => [...s.options].some(o => o.value === 'emulator16'))), 'emulator16');
    await clickText('.tabs a', 'Project'); await choose(await mark(() => [...document.querySelectorAll('select')].find(s => s.options[0]?.textContent.startsWith('Add a module'))), 'bank1_tables');

    // tables: settings
    await clickText('.tabs a', 'Tables'); await clickText('.tools button', 'Settings'); await page.waitForSelector('table.settings');
    const hunger = await mark(() => { const th = [...document.querySelectorAll('table.settings th')]; const col = th.findIndex(t => t.textContent.startsWith('hunger interval')); const row = [...document.querySelectorAll('table.settings tr')].find(r => r.querySelector('td.who span')?.textContent.includes('Marutchi')); return row.children[col].querySelector('input'); });
    await typeInto(hunger, 1); await sleep(600);
    const st1 = await status(); const p1 = await project();
    ok('settings: typing a value writes it (Marutchi hungry every 1 min) and the table check says it fits', p1.modules.find(m => m.use === 'tables')?.params?.settings?.characters[2].hunger_interval_min === 1 && st1.startsWith('Fits'), st1);
    await page.evaluate(() => [...document.querySelectorAll('.pager button')].find(b => b.title.includes('weight max')).click()); await page.waitForFunction(() => [...document.querySelectorAll('table.settings th')].some(t => t.textContent.startsWith('weight max')));
    ok('settings: 4 columns at a time, in pages (15 columns: 4, 4, 4, 3)', await page.evaluate(() => [...document.querySelectorAll('.pager button')].filter(b => b.title).map(b => b.title.split(', ').length).join(',') === '4,4,4,3'));
    await typeInto(await mark(() => { const th = [...document.querySelectorAll('table.settings th')]; const col = th.findIndex(t => t.textContent.startsWith('weight max')); const row = [...document.querySelectorAll('table.settings tr')].find(r => r.querySelector('td.who span')?.textContent.includes('Marutchi')); return row.children[col].querySelector('input'); }), 150);
    const st2 = await status(); const p2 = await project();
    ok('settings: an impossible value is refused in words and not written', p2.modules.find(m => m.use === 'tables').params.settings.characters[2].weight_max === 99 && /0-99/.test(st2), st2);
    await shot('1_settings');
    // tables: evolution, branch 0 (the baby growing up) becomes Tamatchi (3)
    await clickText('.tools button', 'Evolution'); await page.waitForFunction(() => document.body.innerText.includes('Branch 0'));
    await choose(await mark(() => document.querySelector('.panel table.grid tr:nth-child(2) td:nth-child(4) select')), 3);
    const p3 = await project();
    ok('evolution: the baby now grows into Tamatchi', p3.modules.find(m => m.use === 'tables').params.evolution?.branches[0].entries[0].character === 3);
    await shot('2_evolution');
    // tables: small graphic 00, flip the dot at (0, 0)
    await clickText('.tools button', 'Small graphics'); await page.waitForSelector('.panel canvas.lcd');
    const big = await page.$('.panel canvas.lcd'); const bb = await big.boundingBox();
    await page.mouse.move(bb.x + bb.width / 16, bb.y + bb.height / 16); await page.mouse.down(); await page.mouse.up(); await sleep(800);
    const p4 = await project();
    ok('small graphics: a click flips a dot of graphic 00', p4.modules.find(m => m.use === 'tables').params.glyphs?.glyphs['00'][0][0] === '#');
    await shot('3_glyphs');

    // games: a new game, with a reward step moved up before "end", checked
    await clickText('.tabs a', 'Games'); await clickText('button', '+ new game'); await page.waitForSelector('.stmts');
    await choose(await mark(() => [...document.querySelectorAll('.prog > .stmts > select.add')][0]), 'reward');
    await page.evaluate(() => { const rows = [...document.querySelectorAll('.prog > .stmts > .st')]; rows[rows.length - 1].querySelector('button[title=Up]').click(); }); await sleep(700);
    const game = (await project()).modules.find(m => m.use === 'minigame').params.program;
    ok('games: a step added from the list and moved up: reward happy before end', JSON.stringify(game.start.slice(-2)) === '[["reward","happy"],["end"]]', JSON.stringify(game.start.slice(-2)));
    await clickText('button', 'Check'); await page.waitForFunction(() => document.querySelector('.note.ok, .note.bad'), { timeout: 60000 });
    const chk = await page.evaluate(() => document.querySelector('.note.ok, .note.bad').innerText);
    ok('games: Check passes and gives the size', /words/.test(chk) && !!(await page.$('.note.ok')), chk.slice(0, 160));
    await shot('4_game');

    // menus: list1 = MEAL (meal) and PLAY (the new game); the game icon opens it
    await clickText('.tabs a', 'Menus'); await clickText('button', 'Use menus'); await clickText('button', '+ list');
    await typeInto(await mark(() => document.querySelector('.panel table.grid tr td:nth-child(3) input')), 'MEAL');
    await choose(await mark(() => document.querySelector('.panel table.grid tr td:nth-child(4) select')), 'meal');
    await clickText('button', '+ line');
    await typeInto(await mark(() => document.querySelectorAll('.panel table.grid tr')[1].querySelector('td:nth-child(3) input')), 'PLAY');
    await choose(await mark(() => document.querySelectorAll('.panel table.grid tr')[1].querySelector('td:nth-child(4) select')), 'MG_game1');
    await choose(await mark(() => [...document.querySelectorAll('table.grid tr')].find(r => r.firstChild?.textContent === 'game').querySelector('select')), 'list:list1');
    await page.waitForFunction(() => document.querySelector('.pages canvas'), { timeout: 20000 }); await sleep(500);
    const mp = (await project()).modules.find(m => m.use === 'menus').params;
    ok('menus: the game icon opens a list of MEAL and PLAY (play comes back to it), with a page preview', mp.icons.game === 'list:list1' && mp.games_return === 'list1' && JSON.stringify(mp.lists.list1.entries) === '[{"text":"MEAL","do":"meal"},{"text":"PLAY","do":"MG_game1"}]' && (await page.$$('.pages canvas')).length === 1, JSON.stringify(mp));
    await shot('5_menus');

    // undo / redo of the last change
    await page.click('#btn-undo'); await sleep(500); const u = (await project()).modules.find(m => m.use === 'menus').params.icons.game;
    await page.click('#btn-redo'); await sleep(500); const r = (await project()).modules.find(m => m.use === 'menus').params.icons.game;
    ok('undo / redo work on editor changes', u === undefined && r === 'list:list1', `${u} / ${r}`);

    // build with the emulator checks
    await clickText('.tabs a', 'Build'); await page.evaluate(() => { const c = [...document.querySelectorAll('label')].find(l => l.textContent.includes('also play it')).querySelector('input'); c.click(); });
    await page.click('#btn-build'); await page.waitForFunction(() => /Built and checked|Not usable|build stopped/.test(document.querySelector('#build-out')?.innerText || ''), { timeout: 900000 });
    const built = await page.evaluate(() => document.querySelector('#build-out').innerText);
    ok('build with the emulator checks: "Built and checked"', built.includes('Built and checked'), built.slice(0, 300));
    await shot('6_built');
    res.rom = await page.evaluate(() => [...document.querySelectorAll('a')].find(a => a.textContent.includes('Download the ROM'))?.href);
    res.project = await project();
    ok('no errors in the page', errors.length === 0, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the editor flow ran to the end', false, String(e).slice(0, 300)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

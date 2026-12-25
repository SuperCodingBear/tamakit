/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Scenes page (headless Chrome): new scene, layers, drawing, drag to move, order, cost, game menu entry, then the
// built ROM shows the scene from the game menu in the emulator. usage: node scenes_flow.js URL OUTDIR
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
  page.on('dialog', d => d.accept());
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const sc = () => page.evaluate(() => mod('scenes')?.params?.scenes?.[SCN.sel]);
  const drag = async (sel, x0, y0, x1, y1, cols = 32, rows = 16) => {
    const b = await page.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); r.scrollIntoView?.(); return { x: r.left, y: r.top, w: r.width, h: r.height }; }, sel);
    const P = (x, y) => [b.x + (x + 0.5) * b.w / cols, b.y + (y + 0.5) * b.h / rows];
    await page.mouse.move(...P(x0, y0)); await page.mouse.down(); await page.mouse.move(...P((x0 + x1) / 2, (y0 + y1) / 2)); await page.mouse.move(...P(x1, y1)); await page.mouse.up(); await sleep(400);
  };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster);
    await page.evaluate(() => { commit(p => { p.target = 'emulator16'; ensureMod(p, 'bank1_tables', {}); }); S.mode = 'advanced'; S.tab = 'scenes'; render(); });
    await page.waitForSelector('#scn-new'); await page.click('#scn-new'); await page.waitForSelector('#scn-screen');
    let s = await sc();
    ok('New scene: one 32 × 16 background layer, the screen drawn with the menu icons', s && s.layers.length === 1 && s.layers[0].rows.length === 16 && (await page.$$('.liveframe .icon')).length === 8);
    // draw a floor line on the background
    await page.evaluate(() => { const c = document.getElementById('scn-pixels'); c.scrollIntoView({ block: 'center' }); });
    await drag('#scn-pixels', 0, 15, 31, 15);
    s = await sc(); ok('drawing on the background (a drag) sets its dots', s.layers[0].rows[15] === '#'.repeat(32), s.layers[0].rows[15]);
    // a small layer with a dot pattern, then dragged on the screen
    await page.evaluate(() => [...document.querySelectorAll('.scn-layers button')].find(b => b.textContent.startsWith('small')).click()); await sleep(500);
    await page.evaluate(() => { document.getElementById('scn-pixels').scrollIntoView({ block: 'center' }); });
    await drag('#scn-pixels', 0, 0, 7, 7, 8, 8);
    s = await sc(); ok('a small 8 × 8 layer is added in front and drawn on', s.layers.length === 2 && s.layers[1].rows.join('').includes('#') && s.layers[1].rows.length === 8);
    await page.evaluate(() => document.getElementById('scn-screen').scrollIntoView({ block: 'center' }));
    await drag('#scn-screen', 0, 0, 12, 4);
    s = await sc(); ok('dragging it on the screen moves it (x 12, y 4)', s.layers[1].x === 12 && s.layers[1].y === 4, JSON.stringify([s.layers[1].x, s.layers[1].y]));
    await page.evaluate(() => { const r = [...document.querySelectorAll('.scn-layer')].find(e => e.dataset.k === '1'); r.querySelector('button[title="further back"]').click(); }); await sleep(400);
    s = await sc(); ok('▼ puts it behind the background (order changes)', s.layers[0].rows.length === 8 && SCN_dummy_check(s), '');
    await page.evaluate(() => { const r = [...document.querySelectorAll('.scn-layer')].find(e => e.dataset.k === '0'); r.querySelector('button[title="further front"]').click(); }); await sleep(400);
    // move it every frame, 4 frames
    await page.evaluate(() => { const i = [...document.querySelectorAll('.scn-props input')].find(x => x.closest('label')?.textContent.includes('Moves each frame')); i.value = 4; i.dispatchEvent(new Event('change')); }); await sleep(300);
    await page.evaluate(() => { const i = [...document.querySelectorAll('.scn-left input')].find(x => x.closest('label')?.textContent.startsWith('Frames')); i.value = 3; i.dispatchEvent(new Event('change')); }); await sleep(1200);
    s = await sc(); ok('the layer moves 4 dots right each frame, 3 frames', JSON.stringify(s.layers[1].move) === '[4,0]' && s.frames === 3, JSON.stringify(s));
    // tiles: fill the background with the dither tile; the cost stays small
    await page.evaluate(() => { SCN.layer = 0; render(); }); await sleep(300);
    await page.evaluate(() => { const t = [...document.querySelectorAll('#tile-row .gl')].findIndex(e => e.title === 'dither'); document.querySelectorAll('#tile-row .gl')[t].click(); }); await sleep(300);
    await page.click('#tile-fill'); await sleep(1500);
    s = await sc(); ok('Paint with tiles: "Fill the layer with dither" fills the background with the repeated tile', s.layers[0].rows[0] === '#.#.#.#.'.repeat(4) && s.layers[0].rows[15] === '.#.#.#.#'.repeat(4), s.layers[0].rows[0]);
    await page.evaluate(() => { const g = document.getElementById('tile-grid'); g.scrollIntoView({ block: 'center' }); });
    await page.evaluate(() => { const t = [...document.querySelectorAll('#tile-row .gl')].findIndex(e => e.title === 'solid'); document.querySelectorAll('#tile-row .gl')[t].click(); }); await sleep(300);
    await drag('#tile-grid', 0, 0, 1, 0, 4, 2);
    s = await sc(); ok('stamping by dragging across the grid puts the solid tile in the first two cells', s.layers[0].rows[0].startsWith('#'.repeat(16)) && s.layers[0].rows[0].slice(16) === '#.#.#.#.'.repeat(2), s.layers[0].rows[0]);
    await sleep(1200);
    const cost = await page.$eval('#scn-cost', e => e.textContent);
    ok('the cost is shown before building (engine count: pieces, drawing, code)', /3 frames, about \d+ words: \d+ distinct pieces .* words drawing them, \d+ words of code/.test(cost), cost);
    await page.click('#scn-menu'); await sleep(500);
    ok('"show it from the game menu" adds it as a game menu entry', await page.evaluate(() => mod('game_menu').params.games.includes('MG_scene1') && !!mod('helpers')));
    await shot('1_scene');
    // build, then open the game menu's first entry in the emulator and compare the screen with the scene's frames
    const r = await page.evaluate(async () => { const proj = JSON.parse(JSON.stringify(S.project)); proj.name = 'scn';
      const { job } = await api('build', { project: proj }); const j = await waitJob(job); if (j.status !== 'done') return { error: j.error || JSON.stringify(j.problem) };
      const pv = await api('preview', { job, presses: ['350:L', '351:L', '352:L', '353:M'], secs: 372, start: 354 }); const k = await waitJob(pv.job);
      const sc = mod('scenes').params.scenes[0]; const want = [0, 1, 2].map(f => scnFrame(sc, f).join(''));
      const seen = new Set(); for (const fr of k.result.frames) { const i = want.indexOf(fr); if (i >= 0) seen.add(i); }
      const distinct = [...new Set(want.map(f => want.indexOf(f)))].sort();      // frames that look the same count once
      return { seen: [...seen].sort(), distinct }; });
    ok('built: the game menu (one entry: it opens straight away) shows the scene, and every different frame appears on the emulator screen exactly as designed', !r.error && r.seen.join() === r.distinct.join(), JSON.stringify(r));
    // calendar, a special day, a background, then the emulator icons
    await page.evaluate(() => { S.tab = 'scenes'; render(); }); await page.waitForSelector('#cal-add'); await page.click('#cal-add'); await sleep(400);
    await page.click('#cal-day'); await sleep(400); await page.click('#bg-add'); await sleep(400);
    const cfg = await page.evaluate(() => [mod('calendar')?.params, mod('scenes').params.backgrounds, !!mod('rules')]);
    ok('Calendar added (with rules), a special day "birthday", a background between 6:00 and 20:00', cfg[0] && cfg[0].events[0].name === 'birthday' && JSON.stringify(cfg[1][0].hours) === '[6,20]' && cfg[2], JSON.stringify(cfg));
    await page.evaluate(() => { S.tab = 'menus'; render(); }); await page.waitForFunction(() => [...document.querySelectorAll('button')].some(b => b.textContent === 'Start from blank icons'), { timeout: 30000 });
    await page.evaluate(() => [...document.querySelectorAll('button')].find(b => b.textContent === 'Start from blank icons').click()); await sleep(400);
    await page.evaluate(() => document.getElementById('scn-pixels').scrollIntoView({ block: 'center' }));
    await drag('#scn-pixels', 2, 2, 12, 12, 16, 16);
    const ic = await page.evaluate(() => [S.project.icons.icons.length, S.project.icons.icons[0].rows.join('').split('#').length - 1, liveIcon(0) instanceof HTMLCanvasElement, iconsCanvas(S.project.icons).width]);
    ok('Emulator icons: 8 blank icons, drawing on the first one, the live screen uses it, the sheet is 8 icons wide', ic[0] === 8 && ic[1] >= 10 && ic[2] && ic[3] === 8 * 16 * 4, JSON.stringify(ic));
    await page.evaluate(() => { document.getElementById('meter-name').value = 'energy'; }); await page.click('#meter-add'); await sleep(500);
    ok('Care meters: "energy" added (falls 1 every 10 min), with rules', await page.evaluate(() => mod('care_meters')?.params?.meters?.[0]?.name === 'energy' && !!mod('rules')));
    await page.click('#meter-menu'); await sleep(400);
    ok('…and its status screen in the game menu', await page.evaluate(() => mod('game_menu').params.games.includes('MG_meters')));
    await page.evaluate(() => { S.tab = 'minigames'; render(); }); await page.waitForSelector('#gb-install-apples', { timeout: 30000 });
    await page.click('#gb-install-apples'); await sleep(1500);
    ok('Game builder: APPLES added as it is (a minigame module and a game menu entry)', await page.evaluate(() => S.project.modules.some(m => m.use === 'minigame' && m.params.program?.name === 'apples') && mod('game_menu').params.games.includes('MG_apples')));
    // drag-and-drop: the first piece onto round 2 (HTML drag events with a DataTransfer)
    await page.evaluate(() => { const dt = new DataTransfer(); const chip = document.querySelector('.gbchip canvas'); chip.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
      const slot = document.querySelectorAll('.gbslot')[1]; slot.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true })); slot.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }); await sleep(500);
    ok('Game builder: dragging a piece onto round 2 fixes the order (a sequence of 8 rounds)', await page.evaluate(() => Array.isArray(GBD.spec.sequence) && GBD.spec.sequence.length === GBD.spec.rounds && GBD.spec.sequence[1] === 0));
    await page.click('#gb-add'); await sleep(1500);
    ok('…and the piece editor\'s game (ROCKS to start from) added too', await page.evaluate(() => S.project.modules.filter(m => m.use === 'minigame').length === 2 && mod('game_menu').params.games.includes('MG_rocks')));
    // the fall shape with two pieces at once: roles change to the fall ones, the order has a slot for each piece, the server compiles it
    await page.evaluate(() => { const s = document.getElementById('gb-shape'); s.value = 'fall'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    await page.evaluate(() => { const s = document.getElementById('gb-together'); s.value = '2'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    const gs = await page.evaluate(async () => { const sp = GBD.spec; const r = await api('games/build', { spec: sp });
      return { shape: sp.shape, together: sp.together, gap: sp.gap, roles: [...document.querySelectorAll('.gb-role')].map(x => x.options.length), slots: document.querySelectorAll('.gbslot').length, rounds: sp.rounds, ok: r.ok, err: r.error }; });
    ok('Game builder: shape "fall" with two pieces at once (roles: catch / dodge; a slot for each of the pieces in the order); the server compiles it',
      gs.shape === 'fall' && gs.together === 2 && gs.gap >= 2 && gs.roles.every(n => n === 2) && gs.slots === gs.rounds * 2 && gs.ok, JSON.stringify(gs));
    // the pattern shape: three marks to draw, rounds 2-6, no pieces; the server compiles SIMON
    await page.evaluate(() => { const s = document.getElementById('gb-shape'); s.value = 'pattern'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    const pt = await page.evaluate(async () => { const r = await api('games/build', { spec: GBD.spec }); return { shape: GBD.spec.shape, marks: document.querySelectorAll('#gb-marks .gbpiece').length, slots: document.querySelectorAll('.gbslot').length, ok: r.ok, err: r.error }; });
    ok('Game builder: shape "pattern" shows three marks to draw (no pieces or rounds order), and the server compiles it', pt.shape === 'pattern' && pt.marks === 3 && pt.slots === 0 && pt.ok, JSON.stringify(pt));
    await page.evaluate(() => { S.tab = 'tables'; S.table = 'char_state'; render(); }); await page.waitForSelector('#daytime-new', { timeout: 30000 });
    await page.click('#daytime-new'); await sleep(800); await page.evaluate(() => document.querySelector('.daytime-add').click()); await sleep(800);
    const dt = await page.evaluate(() => mod('daytime')?.params?.sets?.[0]);
    ok('By time of day: a "night" set (20:00-6:00) with a poses cell added under Poses by state', dt && JSON.stringify(dt.hours) === '[20,6]' && dt.poses && Object.keys(dt.poses).length === 1, JSON.stringify(dt));
    await page.evaluate(() => commit(p => { for (const g of ['rocks', 'apples']) { p.modules = p.modules.filter(m => !(m.use === 'minigame' && m.params.program?.name === g)); const gm = p.modules.find(m => m.use === 'game_menu'); const k = gm.params.games.indexOf('MG_' + g); gm.params.games.splice(k, 1); gm.params.names.splice(k, 1); } }));
    const b2 = await page.evaluate(async () => { const proj = JSON.parse(JSON.stringify(S.project)); proj.name = 'scn2'; const { job } = await api('build', { project: proj }); const j = await waitJob(job); return j.status === 'done' ? 'ok' : (j.error || JSON.stringify(j.problem)); });
    ok('the project with a scene, calendar, background, care meter (and its screen) and icons builds (the built games taken out again: with them the second area is 173 words over, said in words)', b2 === 'ok', b2);
    // clock panel: the time in the bottom half, own seconds marks (a dot clicked), then back to the toy's clock
    await page.evaluate(() => { S.tab = 'scenes'; render(); }); await page.waitForSelector('#clock-row');
    await page.evaluate(() => { const s = document.getElementById('clock-row'); s.value = 'bottom'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    await page.evaluate(() => { const s = document.getElementById('clock-bar'); s.value = 'own'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    await page.evaluate(() => { const c = document.querySelectorAll('#clock-marks canvas')[1]; c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect();
      c.dispatchEvent(new MouseEvent('click', { clientX: r.left + r.width * 2.5 / 3, clientY: r.top + r.height * 0.5 / 8, bubbles: true })); }); await sleep(400);
    const ck = await page.evaluate(() => mod('clock')?.params);
    ok('Clock: the time in the bottom half, own seconds marks; clicking the filled mark\'s top-right dot turns it on', ck && ck.row === 'bottom' && Array.isArray(ck.bar) && ck.bar[1][0] === '..#' && ck.bar[0][4] === '..#', JSON.stringify(ck));
    await page.evaluate(() => { const s = document.getElementById('clock-bar'); s.value = 'stock'; s.dispatchEvent(new Event('change')); }); await sleep(300);
    await page.evaluate(() => { const s = document.getElementById('clock-row'); s.value = 'top'; s.dispatchEvent(new Event('change')); }); await sleep(300);
    ok('…and set back as the toy has it, the clock module is taken out again', await page.evaluate(() => !mod('clock')));
    await shot('2_menus');
    ok('no page errors', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the scenes flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'scenes.json'), JSON.stringify(res, null, 1)); await browser.close();
})();
function SCN_dummy_check() { return true; }

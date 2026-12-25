/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Translate (headless Chrome): the text screens appear with their tiles; a click redraws a dot of a tile (and every
// screen sharing it shows it); a dropped 8 x 8 picture replaces the selected tile, a 32 x 16 one the screen's tiles,
// the downloaded text sheet (edited) all of them; Undo; the project builds.
// usage: node translate_flow.js URL OUTDIR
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
  // a picture as a File, from rows of '#' / '.', drawn 6 times bigger, then handed to the drop handler
  const drop = rows => page.evaluate(async rows => {
    const s = 6, c = document.createElement('canvas'); c.width = rows[0].length * s; c.height = rows.length * s; const g = c.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = '#000';
    rows.forEach((r, y) => [...r].forEach((v, x) => { if (v === '#') g.fillRect(x * s, y * s, s, s); }));
    const blob = await new Promise(r => c.toBlob(r)); await gfxApply(new File([blob], 'p.png', { type: 'image/png' }));
  }, rows);
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster && S.step === 'character');
    await page.click('#mode-advanced'); await sleep(300);
    await page.evaluate(() => { S.tab = 'translate'; render(); });
    await page.waitForSelector('#tr-screens .card', { timeout: 120000 });
    const names = await page.$$eval('#tr-screens .card', cs => cs.map(c => c.innerText.trim()));
    ok('Translate lists the text screens the emulator found (Food, Lights, Status …), each drawn from its tiles', ['Food', 'Lights', 'Status', 'Status 4'].every(n => names.includes(n)), names.join(', '));
    await page.screenshot({ path: path.join(out, 'translate.png') });
    // the Food screen, its first tile: one dot clicked
    await page.evaluate(() => { TR.sel = TR.data[base()].screens.findIndex(s => s.name === 'Food'); TR.pos = null; render(); });
    const t0 = await page.evaluate(() => { const s = TR.data[base()].screens[TR.sel], c = s.cells.find(c => c.x === 0 && c.y === 0) || s.cells[0]; return { g: c.g, x: c.x, y: c.y, where: trWhere(c.g), dot: trGlyphs().glyphs[c.g][2][3] }; });
    await page.evaluate(t => { const b = document.getElementById('tr-big'), r = b.getBoundingClientRect();
      b.dispatchEvent(new MouseEvent('click', { clientX: r.left + (t.x + 3.5) / 32 * r.width, clientY: r.top + (t.y + 2.5) / 16 * r.height, bubbles: true })); }, t0);
    await sleep(300);
    const t1 = await page.evaluate(g => ({ dot: mod('tables')?.params?.glyphs?.glyphs?.[g]?.[2]?.[3], note: document.getElementById('tr-tile-note')?.textContent || '' }), t0.g);
    ok(`a click on the screen turns a dot of tile ${t0.g} over and selects it; the note says the other screens it is on (${t0.where.join(', ')})`,
      t1.dot && t1.dot !== t0.dot && (t0.where.length < 2 || t0.where.filter(n => n !== 'Food').every(n => t1.note.includes(n))), JSON.stringify(t1));
    const shared = await page.evaluate(g => { const X = trTexts(), G = trGlyphs(); const sc = TR.data[base()].screens.filter(s => trPositions(s, X).some(p => p.g === g));
      return sc.length > 0 && sc.every(s => { const c = trPositions(s, X).find(p => p.g === g); return trAssemble(s, G, X).slice(c.y, c.y + 8).map(r => r.slice(c.x, c.x + 8)).join() === G.glyphs[g].join(); }); }, t0.g);
    ok('every screen that shares the tile is drawn with the change', shared);
    // an 8 x 8 picture on the selected tile
    const BOX = ['########', '#......#', '#.####.#', '#.#..#.#', '#.#..#.#', '#.####.#', '#......#', '########'];
    await drop(BOX); await sleep(300);
    ok('a dropped 8 x 8 picture replaces the selected tile', await page.evaluate((g, b) => JSON.stringify(trGlyphs().glyphs[g]) === JSON.stringify(b), t0.g, BOX));
    // a 32 x 16 picture: the screen's tiles take its dots
    const scr = Array.from({ length: 16 }, (_, y) => Array.from({ length: 32 }, (_, x) => (x + y) % 3 === 0 ? '#' : '.').join(''));
    await drop(scr); await sleep(300);
    const got = await page.evaluate(scr => { const s = TR.data[base()].screens[TR.sel], G = trGlyphs(), X = trTexts(), res = trReserved();
      return trPositions(s, X).filter(p => p.g !== 'FF' && !res.has(p.g)).every(p => G.glyphs[p.g].join() === scr.slice(p.y, p.y + 8).map(r => r.slice(p.x, p.x + 8)).join()); }, scr);
    ok('a dropped 32 x 16 picture gives each of the screen\'s tiles its dots', got);
    // the text sheet: downloaded, one screen changed, dropped back
    await page.evaluate(() => { window.__dl = []; const o = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl.push(this.download); else o.call(this); }; });
    await page.click('#tr-sheet'); await sleep(500);
    const sheet = await page.evaluate(() => { const sc = TR.data[base()].screens, G = trGlyphs(), X = trTexts(), [w, hh, cols] = trSheetSize(sc.length);
      const rows = Array.from({ length: hh }, () => Array(w).fill('.'));
      sc.forEach((s, i) => { const ox = (i % cols) * 33, oy = Math.floor(i / cols) * 17; trAssemble(s, G, X).forEach((r, y) => [...r].forEach((v, x) => { rows[oy + y][ox + x] = v; })); });
      const st = sc.findIndex(s => s.name === 'Status 2'), c = sc[st].cells[0], ox = (st % cols) * 33 + c.x, oy = Math.floor(st / cols) * 17 + c.y;
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) rows[oy + y][ox + x] = (x === y || x === 7 - y) ? '#' : '.';
      return { rows: rows.map(r => r.join('')), g: c.g, file: window.__dl[0] }; });
    await drop(sheet.rows); await sleep(400);
    const X = ['#......#', '.#....#.', '..#..#..', '...##...', '...##...', '..#..#..', '.#....#.', '#......#'];
    ok(`"Download the text sheet" writes a picture of every screen; edited and dropped back, it changes tile ${sheet.g} (Status 2) to the X drawn on it`,
      /text sheet\.png$/.test(sheet.file || '') && await page.evaluate((g, X) => trGlyphs().glyphs[g].join() === X.join(), sheet.g, X), sheet.file);
    await page.evaluate(() => undo()); await sleep(300);
    ok('Undo takes the sheet back', await page.evaluate((g, X) => trGlyphs().glyphs[g].join() !== X.join(), sheet.g, X));
    // a word that needs more letters: Lights' blank cell takes a fresh tile (blank tiles checked free in the emulator)
    await page.evaluate(() => { TR.sel = TR.data[base()].screens.findIndex(s => s.name === 'Lights'); render(); });
    const bl = await page.evaluate(() => { const s = TR.data[base()].screens[TR.sel]; const p = trPositions(s, trTexts()).find(p => p.g === 'FF' && p.slot != null); return p && { x: p.x, y: p.y, slot: p.slot, str: s.string }; });
    await page.evaluate(b => { TR.pos = { x: b.x, y: b.y }; render(); }, bl);
    await page.click('#tr-fresh'); await page.waitForFunction(() => !TR.busy && TR.free[base()], { timeout: 400000 }); await sleep(300);
    if (await page.evaluate(b => trTexts().strings[b.str][b.slot] === 'FF', bl)) { await page.click('#tr-fresh'); await sleep(300); }
    const fr = await page.evaluate(b => ({ id: trTexts().strings[b.str][b.slot], free: TR.free[base()] }), bl);
    ok(`"Give this cell a fresh tile": Lights' blank cell (${bl && bl.x},${bl && bl.y}) points at fresh tile ${fr.id}, one of the blank tiles the game never draws (${(fr.free || []).join(', ')})`, bl && fr.free && fr.free.includes(fr.id), JSON.stringify(fr));
    await drop(BOX); await sleep(300);
    ok('…and an 8 x 8 picture dropped on it draws the new letter, shown on the screen', await page.evaluate((id, B) => { const s = TR.data[base()].screens[TR.sel]; return trGlyphs().glyphs[id].join() === B.join() && trAssemble(s, trGlyphs(), trTexts()).join().includes(B[1]); }, fr.id, BOX));
    // another cell of the same string: pointed at the blank tile, then at another tile
    const oc = await page.evaluate(b => { const s = TR.data[base()].screens[TR.sel]; const p = trPositions(s, trTexts()).find(p => p.slot != null && p.g !== 'FF' && !(p.x === b.x && p.y === b.y)); return { x: p.x, y: p.y, slot: p.slot, g: p.g }; }, bl);
    await page.evaluate(c => { TR.pos = { x: c.x, y: c.y }; render(); }, oc); await page.click('#tr-blank'); await sleep(300);
    ok('"Make it blank" points a cell at the blank tile', await page.evaluate((b, c) => trTexts().strings[b.str][c.slot] === 'FF', bl, oc));
    await page.evaluate(c => { TR.pos = { x: c.x, y: c.y }; render(); }, oc); await page.click('#tr-other'); await page.waitForSelector('#tr-picker');
    await page.evaluate(() => document.querySelector('#tr-picker .gl[data-g="1D"]').click()); await sleep(300);
    ok('"Use another tile…" points it at any tile (here 1D, the heart)', await page.evaluate((b, c) => trTexts().strings[b.str][c.slot] === '1D', bl, oc));
    await page.evaluate(() => { S.tab = 'build'; render(); doBuild(); }); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 });
    ok('the project builds and its checks pass', await page.evaluate(() => S.build.ok), await page.evaluate(() => S.build.error || ''));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'translate.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// The app's room and plain-words checks, the evolution editor, secrets edit/remove and per-branch choices, new
// characters in Tables, linked halves, and the live debug jumps (headless Chrome, P2J). usage: node batch_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1500, height: 1300 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('dialog', d => d.accept());
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const clickText = async (sel, text) => { const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.includes(text)); if (e) { e.click(); return true; } return false; }, sel, text); if (!done) throw new Error(`no ${sel} with "${text}"`); await sleep(500); };
  const roomOk = () => page.waitForFunction(() => ROOM.rep && !ROOM.busy, { timeout: 20000 }).then(() => page.evaluate(() => ROOM.rep));
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P2-A/ja"], .card[data-spec="P2/ja"]');   // P2 A in Japanese here; Japanese P2 in the public kit await page.waitForFunction(() => S.roster);
    let R = await roomOk();
    ok('Room: ready to build, the main code area\'s free words shown', R.ok && (await page.$eval('#room-status', e => e.textContent)).includes('Ready') && R.areas[0].area === 'bank0', JSON.stringify(R.areas?.map(a => [a.area, a.free])));
    ok('every stock character marked fine (✓) on the cards', await page.evaluate(() => document.querySelectorAll('.card .cbadge.ok').length >= 12));
    // ---- evolution editor
    await page.click('#mode-advanced').catch(() => {}); await page.evaluate(() => { S.mode = 'advanced'; S.tab = 'tables'; S.table = 'evolution'; render(); });
    await page.waitForSelector('#evo-b2', { timeout: 20000 }); await sleep(1200);
    const heads = await page.$$eval('.evo-head b', e => e.map(x => x.textContent));
    ok('branches labelled by who is on them: Tongaritchi 1 / 2, Hashitamatchi 1 / 2', heads.some(t => /Tongaritchi 1/.test(t)) && heads.some(t => /Tongaritchi 2/.test(t)) && heads.some(t => /Hashitamatchi 2/.test(t)), heads.join(' | '));
    ok('the how-it-works explanation is there', (await page.$eval('.howto', e => e.textContent)).includes('from the top'));
    ok('room line: 21 rules, the game\'s table holds 21', /21 rules/.test(await page.$eval('#evo-room', e => e.textContent)));
    ok('every stock rule marked ✓', await page.evaluate(() => [...document.querySelectorAll('table.evo td.mark')].every(e => e.textContent === '✓')));
    // a rule that can never be reached: the row says so in words
    ok('a full branch (6 rules) cannot take another', await page.evaluate(() => [...document.querySelectorAll('#evo-b2 button')].find(x => x.textContent === '+ rule').disabled));
    await page.evaluate(() => { const r = document.querySelectorAll('#evo-b3 table.evo tr')[1]; const i = r.querySelectorAll('input'); i[0].value = 0; i[0].dispatchEvent(new Event('change')); }); await sleep(300);
    await page.evaluate(() => { const r = document.querySelectorAll('#evo-b3 table.evo tr')[1]; const i = r.querySelectorAll('input'); i[1].value = 0; i[1].dispatchEvent(new Event('change')); }); await sleep(1800);
    const bad = await page.$$eval('#evo-b3 tr.bad td.small', e => e.map(x => x.textContent));
    ok('a rule above that always matches: the rows below it are marked ✗ "can never be reached"', bad.length >= 1 && bad.every(t => /never be reached/.test(t)), bad.join(' | '));
    R = await roomOk();
    ok('Room: the same problem, before building (the evolution table problem in words)', !R.ok && /evolution/i.test(R.problem.title + R.problem.what), JSON.stringify(R.problem).slice(0, 200));
    await page.evaluate(() => { const t = mod('tables'); if (t) { delete t.params.evolution; } render(); scheduleRoom(); }); await sleep(800);
    // a new branch: 22+ rules -> fits by moving, the room line says so
    await page.evaluate(() => { S.table = 'evolution'; render(); }); await page.waitForSelector('#evo-new-branch'); await page.click('#evo-new-branch'); await sleep(1500);
    ok('a new branch: told it fits once the build gives the table more room', /gives the table more room/.test(await page.$eval('#evo-room', e => e.textContent)));
    await shot('1_evolution');
    await page.evaluate(() => { const t = mod('tables'); delete t.params.evolution; render(); });
    // ---- secrets: add, edit, remove; per-branch choices
    await page.evaluate(() => { S.tab = 'secrets'; render(); }); await page.waitForSelector('#sec-quick');
    await page.waitForFunction(() => [...document.querySelectorAll('.stagecol .secchar .nm')].some(e => e.textContent === 'Tongaritchi 2') && [...document.querySelectorAll('#quick-from option')].some(o => o.textContent === 'Tongaritchi 2'), { timeout: 20000 }).catch(() => {});
    const teen = await page.$$eval('.stagecol .secchar .nm', e => e.map(x => x.textContent));
    ok('secret board: Tongaritchi 1 and 2 are separate choices', teen.includes('Tongaritchi 1') && teen.includes('Tongaritchi 2'), teen.join(', '));
    const opt = await page.$$eval('#quick-from option', e => e.map(x => [x.value, x.textContent]));
    const t2 = opt.find(o => o[1] === 'Tongaritchi 2');
    await page.select('#quick-from', t2[0]); await page.select('#quick-to', '11'); await page.click('#quick-add'); await sleep(1500);
    const d1 = await page.evaluate(() => secDesign().secrets);
    ok('quick secret from Tongaritchi 2 only: {character 3, branch 3}', d1.length === 1 && JSON.stringify(d1[0].from) === JSON.stringify([{ character: 3, branch: 3 }]), JSON.stringify(d1));
    await page.waitForFunction(() => [...document.querySelectorAll('.secline .sentence')].some(e => /Tongaritchi 2/.test(e.textContent)), { timeout: 20000 }).catch(() => {});
    ok('its sentence says Tongaritchi 2', (await page.$$eval('.secline .sentence', e => e.map(x => x.textContent))).some(t => /When Tongaritchi 2 evolves/.test(t)));
    await page.click('.secline .sec-edit'); await sleep(800);
    ok('Edit opens the secret (no page error)', await page.evaluate(() => !!document.getElementById('sec-draft')) && !errors.length, errors.join(' | '));
    await page.evaluate(() => [...document.querySelectorAll('#sec-draft .secsteps a')][1].click()); await sleep(500);
    ok('step 2 offers Tongaritchi 2 selected, Tongaritchi 1 not', await page.evaluate(() => { const c = [...document.querySelectorAll('#sec-draft .secchar')]; const on = c.filter(x => x.classList.contains('on')).map(x => x.querySelector('.nm').textContent); return on.length === 1 && on[0] === 'Tongaritchi 2'; }));
    await page.click('#sec-save'); await sleep(800);
    await page.click('.secline .sec-remove'); await sleep(1200);
    ok('Remove works straight after (the list is empty)', await page.evaluate(() => secDesign().secrets.length === 0 && !document.querySelector('.secline')));
    // ---- new characters in Tables
    await page.evaluate(() => { S.tab = 'characters'; S.char = 7; render(); }); await sleep(600);
    await page.evaluate(() => { commit(p => { p.target = 'emulator16'; }); addNewChar(7); render(); }); await sleep(800);
    await page.evaluate(() => { S.tab = 'tables'; S.table = 'settings'; render(); }); await page.waitForSelector('table.settings'); await sleep(800);
    const rowsS = await page.$$eval('table.settings td.who span', e => e.map(x => x.textContent));
    ok('Tables → Settings has the new character as a row', rowsS.length === 13 && /NEW1|new/i.test(rowsS[12]), rowsS.join(','));
    await page.evaluate(() => { const r = [...document.querySelectorAll('table.settings tr')].at(-1); const i = r.querySelector('input'); i.value = 33; i.dispatchEvent(new Event('change')); }); await sleep(800);
    const sp = await page.evaluate(() => newSpec(12)); const tset = await page.evaluate(() => !!mod('tables')?.params?.settings);
    ok('editing its row writes to the new character (roster), not the game\'s table', sp.settings && Object.values(sp.settings).includes(33) && !tset, JSON.stringify(sp.settings).slice(0, 120));
    await page.evaluate(() => { S.table = 'char_state'; render(); }); await page.waitForSelector('table.cells'); await sleep(800);
    ok('Poses by state has the new character too', (await page.$$eval('table.cells td.who span', e => e.map(x => x.textContent))).length === 13);
    // ---- editing does not jump to the top; pages of 4; sharing rows and settings
    await page.setViewport({ width: 1280, height: 600 });
    const yb = await page.evaluate(() => { const r = [...document.querySelectorAll('table.cells tr')].at(-3); r.scrollIntoView(); return window.scrollY; });
    await page.evaluate(() => { const sel = [...document.querySelectorAll('table.cells tr')].at(-3).querySelector('select.nib'); sel.value = String((Number(sel.value) + 1) % 16); sel.dispatchEvent(new Event('change')); }); await sleep(900);
    const ya = await page.evaluate(() => window.scrollY);
    ok('a pose edit far down the table keeps the page where it was (no jump to the top)', yb > 100 && Math.abs(ya - yb) < 30, `before ${yb}, after ${ya}`);
    ok('Poses by state: 11 states in pages of 4, 4, 3', await page.evaluate(() => [...document.querySelectorAll('.pager button')].filter(b => b.title).map(b => b.title.split(', ').length).join(',') === '4,4,3'));
    await page.evaluate(() => { const r = [...document.querySelectorAll('table.cells tr')].find(r => r.querySelector('td.who span')?.textContent === charName(9)); const s = r.querySelector('td.who select'); s.value = '5'; s.dispatchEvent(new Event('change')); }); await sleep(900);
    const shared = await page.evaluate(() => { const t = mod('tables').params.char_state.grid; return [JSON.stringify(t['9']) === JSON.stringify(t['5']), S.project.shared?.char_state?.['9']]; });
    ok('Poses by state: "same as" character 5 copies its row and keeps following it', shared[0] && shared[1] === '5', JSON.stringify(shared));
    await page.evaluate(() => { const r = [...document.querySelectorAll('table.cells tr')].find(r => r.querySelector('td.who span')?.textContent === charName(5)); const sel = r.querySelector('select.nib'); sel.value = String((Number(sel.value) + 3) % 16); sel.dispatchEvent(new Event('change')); }); await sleep(900);
    ok('...an edit to character 5\'s row is copied to character 9', await page.evaluate(() => { const t = mod('tables').params.char_state.grid; return JSON.stringify(t['9']) === JSON.stringify(t['5']); }));
    await page.evaluate(() => { S.table = 'settings'; render(); }); await page.waitForSelector('table.settings'); await sleep(600);
    await page.evaluate(() => { const r = [...document.querySelectorAll('table.settings tr')].find(r => r.querySelector('td.who span')?.textContent === charName(9)); const s = r.querySelector('td.who select'); s.value = '5'; s.dispatchEvent(new Event('change')); }); await sleep(1500);
    const ss = await page.evaluate(() => [mod('tables').params.settings.characters.find(r => r.character === 9), document.querySelector('#edstatus').textContent]);
    ok('Settings: "same as" character 5 shares one copy in the ROM, and the table check says it fits', ss[0].same_as === 5 && Object.keys(ss[0]).length === 2 && /^Fits/.test(ss[1]), JSON.stringify(ss));
    R = await roomOk();
    ok('Room: the new character is marked ✗ until something leads to it (in words)', R.characters.some(c => c.character === 12 && !c.ok && /nothing leads to it/.test(c.problems.join())), JSON.stringify(R.characters.find(c => c.character === 12)));
    // ---- linked halves
    await page.evaluate(() => { S.tab = 'characters'; S.char = 5; S.pose = 0; S.half = 'bottom'; render(); }); await sleep(600);
    await page.evaluate(() => { const f = framesOf(9)[2]; const g = framesOf(5).map(x => x.slice()); g[0] = withHalf(g[0], 'bottom', halfRows(f, 'bottom')); setLink(5, 0, 'bottom', { c: 9, pose: 2, half: 'bottom', mirror: false }); setFrames(5, g); render(); }); await sleep(600);
    ok('a linked half says so under the drawing', /linked to .*pose 2/.test(await page.$eval('#link-line', e => e.textContent)));
    await page.evaluate(() => { const g = framesOf(9).map(x => x.slice()); g[2] = withHalf(g[2], 'bottom', halfRows(g[2], 'bottom').map((r, i) => i === 7 ? '#'.repeat(16) : r)); setFrames(9, g); }); await sleep(500);
    ok('redrawing the source: the linked half follows it', await page.evaluate(() => halfRows(framesOf(5)[0], 'bottom').join() === halfRows(framesOf(9)[2], 'bottom').join()));
    await page.evaluate(() => { const g = framesOf(5).map(x => x.slice()); g[0] = g[0].map((r, i) => i === 15 ? '.'.repeat(16) : r); setFrames(5, g); }); await sleep(500);
    ok('drawing on the linked half makes it its own (unlinked)', await page.evaluate(() => !linkOf(5, 0, 'bottom')));
    R = await roomOk();
    ok('Room shows the drawings\' tile room: here (P2: every slot in use) a plain refusal naming how to free slots', R.tiles && (R.tiles.pool > 0 || /tile slots/.test(R.tiles.error || '')), JSON.stringify(R.tiles));
    await shot('2_room');
    // ---- explained build problem (no room): too much in a 12 KB P1J is checked in test_evolution_room; here one click fixes
    // ---- live debug
    await page.evaluate(() => { const r = S.project.modules.find(m => m.use === 'roster'); S.project.modules.splice(S.project.modules.indexOf(r), 1); delete S.project.links; const sp = S.project.modules.find(m => m.use === 'sprites'); if (sp) S.project.modules.splice(S.project.modules.indexOf(sp), 1); S.build = null; render(); });
    await page.click('#btn-play'); await page.waitForSelector('#live-lcd', { timeout: 300000 }); await sleep(2000);
    await page.evaluate(() => { document.getElementById('live-debug').open = true; }); await page.waitForSelector('#dbg-become', { timeout: 20000 });
    const press = async k => { await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })), k); await sleep(250); await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerup', { bubbles: true })), k); await sleep(450); };
    await press('B'); for (let i = 0; i < 3; i++) await press('A'); await press('C');
    await page.click('#dbg-hatch'); await page.select('#live-speed', '10'); await sleep(6000);
    const st1 = await page.$eval('#live-status', e => e.textContent);
    ok('debug: Hatch now hatches the egg (Shirobabytchi)', /Shirobabytchi/.test(st1), st1);
    const opts = await page.$$eval('#dbg-become option', e => e.map(x => [x.value, x.textContent]));
    const hk = opts.find(o => /^Hashitamatchi 2/.test(o[1]));
    await page.click('#dbg-morning'); await sleep(500);
    await page.select('#dbg-become', hk[0]); await page.click('#dbg-become-go');
    await page.waitForFunction(() => /Hashitamatchi/.test(document.getElementById('live-status').textContent), { timeout: 40000 }).catch(() => {});
    const st2 = await page.$eval('#live-status', e => e.textContent);
    ok('debug: Become Hashitamatchi 2 -> it is Hashitamatchi on branch 5', /Hashitamatchi/.test(st2) && /branch 5/.test(st2), st2);
    await sleep(2000);   // let the game take the new character on (it settles its weight and may fall asleep) before waking it
    await page.click('#dbg-wake'); await page.waitForFunction(() => !/asleep/.test(document.getElementById('live-status').textContent), { timeout: 40000 }).catch(() => {});
    await page.click('#dbg-evolve');
    await page.waitForFunction(() => /Takotchi|Kusatchi/.test(document.getElementById('live-status').textContent), { timeout: 40000 }).catch(() => {});
    const st3 = await page.$eval('#live-status', e => e.textContent);
    ok('debug: Evolve now -> an adult of branch 5 (Takotchi or Kusatchi)', /Takotchi|Kusatchi/.test(st3), st3);
    await shot('3_debug');
    await page.click('#dbg-perfect'); await sleep(2500);
    const pc = await page.evaluate(() => [0x40, 0x41, 0x43, 0x42, 0x51, 0x4D].map(a => LIVE.ram.hex[a]).join(''));
    ok('debug: Perfect care -> full hearts, 100% discipline, no mistakes, no poop (RAM ' + pc + ')', pc === 'FFF000', pc);
    const w0 = await page.evaluate(() => ramNib(0x47) * 10 + ramNib(0x46));
    await page.click('#dbg-meal'); await sleep(2500);
    const w1 = await page.evaluate(() => ramNib(0x47) * 10 + ramNib(0x46));
    ok('debug: Feed a meal -> weight +1', w1 === w0 + 1, `${w0} -> ${w1}`);
    ok('the live RAM view covers all of RAM (0x000-0x2FF), so the debug panel can read the secrets\' counters', await page.evaluate(() => LIVE.ram.hex.length === 0x300));
    await page.click('#live-stop'); await sleep(500);
    ok('no page errors', errors.length === 0, errors.join(' | '));
  } catch (e) { ok('the flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'batch.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

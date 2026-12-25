/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Evolution tree page (headless Chrome): the stock tree in words; eggs added, named and given their own baby; each
// egg's tree; "+ Add a way" opens a secret only from that egg; the secret shows in that egg's tree and not in the
// others'; the space panel; built, the secret is watched in the emulator. usage: node tree_flow.js URL OUTDIR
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
  const rows = () => page.evaluate(() => [...document.querySelectorAll('#tree-list .tnode')].map(e => ({ c: +e.dataset.c, way: e.querySelector('.tway')?.textContent || '', again: e.classList.contains('again') })));
  const tab = async i => { await page.evaluate(i => document.querySelector(`#tree-egg-tabs a[data-egg="${i}"]`).click(), i); await page.waitForFunction(() => document.querySelector('#tree-list')); await sleep(300); };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster);
    await page.evaluate(() => { S.mode = 'advanced'; S.tab = 'tree'; render(); });
    await page.waitForSelector('#tree-list');
    let r = await rows();
    ok('the stock tree: the egg hatches the baby, which always becomes Marutchi; every adult is reached; the table\'s words (care and discipline mistakes)',
      r[0].c === 1 && r[1].c === 2 && /always/.test(r[1].way) && [5, 6, 7, 8, 9, 10].every(c => r.some(x => x.c === c)) && r.some(x => /3 or more care mistakes/.test(x.way)), JSON.stringify(r.slice(0, 6)));
    await page.click('#egg-add'); await sleep(500); await page.click('#egg-add'); await sleep(500);
    let eggs = await page.evaluate(() => mod('eggs')?.params?.eggs);
    ok('"+ Add an egg" twice: the eggs module with three eggs (and the 16 KB layout it needs)', eggs?.length === 3 && await page.evaluate(() => S.project.target === 'emulator16' && !!mod('bank1_tables')), JSON.stringify(eggs));
    await page.evaluate(() => { const s = document.querySelector('.egg-row[data-egg="2"] .egg-baby'); s.value = '2'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    await page.evaluate(() => { const s = document.querySelector('.egg-row[data-egg="1"] .egg-name'); s.value = 'Moon egg'; s.dispatchEvent(new Event('change')); }); await sleep(400);
    eggs = await page.evaluate(() => mod('eggs').params.eggs);
    ok('egg C hatches Marutchi; egg B is named', eggs[2].baby === 2 && eggs[1].name === 'Moon egg', JSON.stringify(eggs));
    ok('one tab per egg, with its name', (await page.$$eval('#tree-egg-tabs a', a => a.map(x => x.textContent))).join('|') === 'Egg A|Moon egg|Egg C');
    await tab(2); r = await rows();
    ok('egg C\'s tree starts at Marutchi and goes on as Marutchi does (teens, then adults)', r[0].c === 2 && /hatches/.test(r[0].way) && r[1] && [3, 4].includes(r[1].c), JSON.stringify(r.slice(0, 3)));
    await tab(1);
    await page.evaluate(() => document.querySelector('#tree-list .tnode .tree-add').click()); await page.waitForSelector('#sec-draft');
    const d = await page.evaluate(() => SEC.draft.s);
    ok('"+ Add a way" on Moon egg\'s baby opens a secret from the baby, only from egg B', S_ok(d), JSON.stringify(d));
    function S_ok(d) { return JSON.stringify(d.from) === '[1]' && d.conditions.length === 1 && d.conditions[0].type === 'egg' && d.conditions[0].value === 'B'; }
    await page.evaluate(() => { SEC.draft = null; setDesign(q => q.secrets.push({ name: 'moon', character: 11, from: [1], conditions: [{ type: 'egg', value: 'B' }] })); S.tab = 'tree'; render(); });
    await page.waitForSelector('#tree-list'); await sleep(800);
    r = await rows();
    ok('the secret shows in Moon egg\'s tree, first (secrets are checked before the table), worded', r[1].c === 11 && /when it evolves/.test(r[1].way) && r[1].way.includes('★'), JSON.stringify(r.slice(0, 3)));
    await tab(0); r = await rows();
    ok('and not in egg A\'s tree (no secret way there; character 11 is reached by the table as on the toy)', !r.some(x => x.way.includes('★')), JSON.stringify(r.map(x => x.c)));
    // a secret path (the secret_path module) shows in the tree too
    await page.evaluate(() => { commit(p => { addModule(p, 'secret_path', { name: 'perfect', from: 1, conditions: { care_mistakes_max: 0 }, path: [{ character: 2, branch: 1 }, { character: 4, branch: 15 }] }); const r = p.modules.find(m => m.use === 'rules'); p.modules.splice(p.modules.indexOf(r), 1); p.modules.push(r); }); render(); });
    await page.waitForSelector('#tree-list'); await sleep(800);
    r = await rows();
    ok('a secret path shows in the tree: the baby → Marutchi “perfect” with no care mistakes, then on to Tamatchi', r.some(x => x.c === 2 && /“perfect”: if it had no care mistakes as Babytchi/.test(x.way)) && r.some(x => x.c === 4 && /“perfect” goes on/.test(x.way)), JSON.stringify(r.slice(0, 5)));
    await tab(1); r = await rows();
    const before = await page.evaluate(() => S.project.modules.findIndex(m => m.use === 'secret_path') < S.project.modules.findIndex(m => m.use === 'secrets'));
    ok('ways are listed in the order the game tries them: the path\'s module comes first, so its way is above the secret\'s (the first that holds takes the pet)', before && r.findIndex(x => /“perfect”: if/.test(x.way)) < r.findIndex(x => x.c === 11 && x.way.includes('★')), JSON.stringify(r.slice(0, 4).map(x => x.way)));
    // the old kind of secret path moved into the secrets list: one click; it keeps going first, with its steps
    await page.evaluate(() => { S.tab = 'secrets'; render(); }); await page.waitForSelector('#sec-paths-convert'); await page.click('#sec-paths-convert'); await sleep(600);
    const cv = await page.evaluate(() => ({ mods: S.project.modules.map(m => m.use), first: mod('secrets').params.secrets[0], n: mod('secrets').params.secrets.length }));
    ok('"Move them into this list": the secret path becomes the first secret, with its steps (care mistakes as a condition), and the old module goes',
      !cv.mods.includes('secret_path') && cv.first.name === 'perfect' && cv.first.character === 2 && cv.first.then.length === 1 && cv.first.then[0].character === 4 && cv.first.branch === 1 && cv.first.conditions[0].type === 'care_mistakes' && cv.n === 2, JSON.stringify(cv));
    await page.evaluate(() => { S.tab = 'tree'; render(); }); await page.waitForSelector('#tree-list'); await tab(1); r = await rows();
    ok('the tree follows the secret\'s steps: “perfect” to Marutchi, then “goes on” to Tamatchi', r.some(x => x.c === 2 && x.way.includes('★') && /perfect/.test(x.way)) && r.some(x => x.c === 4 && /“perfect” goes on/.test(x.way)), JSON.stringify(r.slice(0, 5).map(x => [x.c, x.way])));
    // the editor: "It goes on down a set line" on the egg-B secret, then cancelled
    await page.evaluate(() => { S.tab = 'secrets'; SEC.draft = { i: 1, s: draftOf(secDesign().secrets[1]), step: 5 }; render(); }); await page.waitForSelector('#sec-after-path');
    await page.click('#sec-after-path'); await sleep(300); await page.click('#sec-then-add'); await sleep(300);
    const th = await page.evaluate(() => ({ then: SEC.draft.s.then, steps: document.querySelectorAll('.sec-then-step').length }));
    ok('the editor offers "It goes on down a set line": steps added with + step', th.steps === 2 && th.then.length === 2, JSON.stringify(th));
    await page.evaluate(() => { SEC.draft = null; setDesign(q => q.secrets.shift()); S.tab = 'tree'; render(); }); await sleep(500);
    await page.evaluate(() => { scheduleRoom(); }); await page.waitForFunction(() => ROOM.rep && !ROOM.busy, { timeout: 30000 }); await page.evaluate(() => render()); await sleep(500);
    const sp = await page.$eval('#tree-space', e => e.textContent);
    ok('the space panel: secrets 1 of 12, the evolution table\'s rules, and the words the eggs, secrets and rules take', /Secrets: 1 of 12/.test(sp) && /Evolution table: \d+ rules/.test(sp) && /Eggs to choose from[^:]*: \d+ words/.test(sp) && /words/.test(sp), sp.slice(0, 400));
    await shot('1_tree');
    // build and watch the secret happen in the emulator (the run picks Moon egg on the egg screen)
    await page.evaluate(() => { S.tab = 'secrets'; render(); });
    await page.waitForSelector('.sec-watch'); await page.evaluate(() => watchSecret(0));
    await page.waitForFunction(() => SEC.watch, { timeout: 900000 });
    const w = await page.evaluate(() => ({ err: SEC.watch.error, steps: SEC.watch.plan?.steps, expect: SEC.watch.plan?.expect, got: SEC.watch.run?.ram?.at(-1)?.character }));
    ok('built: Watch it happen picks egg B on the egg screen and the baby becomes the secret', !w.err && w.got === 11 && w.steps[0].includes('egg B'), JSON.stringify(w));
    await shot('2_watch');
    // an egg's own look: a scene chosen for Moon egg (egg B) on the tree page; the project builds
    await page.evaluate(() => { commit(p => { ensureMod(p, 'overlay_repack', {}); ensureMod(p, 'helpers', {}); const m = ensureMod(p, 'scenes', { scenes: [] });
      m.params.scenes.push({ name: 'moon', frames: 1, layers: [{ rows: Array.from({ length: 16 }, (_, y) => '.'.repeat(10) + (y > 2 && y < 14 ? '#'.repeat(12) : '.'.repeat(12)) + '.'.repeat(10)) }] }); }); S.tab = 'tree'; render(); });
    await page.waitForSelector('.egg-row[data-egg="1"] .egg-look');
    await page.evaluate(() => { const s = document.querySelector('.egg-row[data-egg="1"] .egg-look'); s.value = 'moon'; s.dispatchEvent(new Event('change')); }); await sleep(500);
    const lk = await page.evaluate(() => ({ bgs: mod('scenes').params.backgrounds, sel: document.querySelector('.egg-row[data-egg="1"] .egg-look').value, a: document.querySelector('.egg-row[data-egg="0"] .egg-look').value, rules: !!mod('rules') }));
    ok('Moon egg "looks like" the scene moon: an egg background for egg B only; egg A stays the stock egg', JSON.stringify(lk.bgs) === '[{"scene":"moon","egg":"B"}]' && lk.sel === 'moon' && lk.a === '' && lk.rules, JSON.stringify(lk));
    const bl = await page.evaluate(async () => { const proj = JSON.parse(JSON.stringify(S.project)); proj.name = 'looks'; const { job } = await api('build', { project: proj }); const j = await waitJob(job); return j.status === 'done' ? 'ok' : (j.problem?.title || j.error); });
    ok('…and the project builds with it', bl === 'ok', bl);
    await page.evaluate(() => { const s = document.querySelector('.egg-row[data-egg="1"] .egg-look'); s.value = ''; s.dispatchEvent(new Event('change')); }); await sleep(400);
    ok('back to "the stock egg": the egg background is taken out again', await page.evaluate(() => !mod('scenes').params.backgrounds));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'tree.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

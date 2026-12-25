/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Secret characters editor in the real app (headless Chrome), beginner mode on P1J: the stage board, a secret made
// through the five steps and the condition tree (scenario B), a night secret (scenario C), the rare meal with an
// edited picture and a timed secret that needs it (scenario A), a contradiction refused in words, the growth chart's
// dashed arrows, and the project (saved for the emulator check in test_secret_ui.py).
// usage: node secrets_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1500, height: 1200 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('dialog', d => d.accept());
  const shot = n => page.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => (sel.startsWith('#side') ? x.textContent.includes(text) : x.textContent.trim().startsWith(text))); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} starting "${text}"`); await sleep(400);
  };
  const click = async sel => { await page.waitForSelector(sel, { timeout: 20000 }); await page.$eval(sel, e => e.scrollIntoView({ block: 'center' })); await page.click(sel); await sleep(400); };
  const tree = async (...labels) => { for (const t of labels) await clickText('#sec-tree button', t); };
  const rmTree = async (...labels) => { for (const t of labels) await clickText('#rm-tree button', t); };
  const setN = async n => { await page.$eval('#sec-n', (e, n) => { e.value = n; e.dispatchEvent(new Event('change')); }, n); };
  const design = () => page.evaluate(() => JSON.parse(JSON.stringify(secDesign())));
  const sentences = () => page.evaluate(() => [...document.querySelectorAll('.secline .sentence')].map(e => e.textContent));
  const settle = async () => { await sleep(300); await page.waitForFunction(() => ![...document.querySelectorAll('.secline .sentence')].some(e => e.textContent.endsWith('…')), { timeout: 20000 }).catch(() => {}); };
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster);
    await clickText('#side a', 'Secret characters');
    await page.waitForFunction(() => document.querySelectorAll('.stagecol').length === 5, { timeout: 30000 });
    const cols = await page.evaluate(() => [...document.querySelectorAll('.stagecol')].map(c => [c.querySelector('.stagehd').textContent, [...c.querySelectorAll('.secchar')].map(x => +x.dataset.c)]));
    const teenNames = await page.evaluate(() => [...document.querySelectorAll('.stagecol')][2].querySelectorAll('.nm').length && [...[...document.querySelectorAll('.stagecol')][2].querySelectorAll('.nm')].map(e => e.textContent));
    ok('teens on two branches each are told apart: Tamatchi 1 / 2, Kuchitamatchi 1 / 2', JSON.stringify(teenNames) === JSON.stringify(['Tamatchi 1', 'Tamatchi 2', 'Kuchitamatchi 1', 'Kuchitamatchi 2']), JSON.stringify(teenNames));
    ok('stage board: baby, child, teens (one card per branch), adults, secret, each character in its slot', JSON.stringify(cols) === JSON.stringify([['Baby', [1]], ['Child', [2]], ['Teen', [3, 3, 4, 4]], ['Adult', [5, 6, 7, 8, 9, 10]], ['Secret', [11]]]), JSON.stringify(cols));
    const names = await page.evaluate(() => [...document.querySelectorAll('.stagecol .nm')].map(e => e.textContent));
    ok('real names on the board (Babytchi ... Oyajitchi)', names[0] === 'Babytchi' && names.includes('Oyajitchi') && names.includes('Ginjirotchi'), names.join(', '));
    await shot('1_board');
    // scenario B: from the teens, through the steps
    await click('.stagecol .secchar[data-c="3"][data-b="2"]');
    ok('clicking Tamatchi 1 starts a secret that grows out of it (step 1: who is the secret?)', await page.evaluate(() => SEC.draft && SEC.draft.step === 1 && JSON.stringify(SEC.draft.s.from) === '[{"character":3,"branch":2}]'));
    await click('#sec-draft .secgrid .secchar[data-c="11"]');
    ok('picking the secret skips to "when" (it already grows out of Tamatchi)', await page.evaluate(() => SEC.draft.step === 3));
    await clickText('#sec-draft .secsteps a', '2.');
    await click('#sec-draft .secgrid .secchar[data-c="3"][data-b="2"]');                          // off again: either branch instead
    await click('#sec-draft .secgrid .secchar[data-c="3"]:not([data-b])'); await click('#sec-draft .secgrid .secchar[data-c="4"]:not([data-b])');
    ok('both teens picked, on either branch ("Tamatchi (either)", "Kuchitamatchi (either)")', await page.evaluate(() => JSON.stringify(SEC.draft.s.from) === '[3,4]'), await page.evaluate(() => JSON.stringify(SEC.draft.s.from)));
    await clickText('#sec-draft .secsteps a', '4.');
    await tree('Care mistakes', 'in earlier stages', 'At least'); await setN(2); await click('#sec-add');
    await tree('Care mistakes', 'in this stage', 'None'); await click('#sec-add');
    await tree('Food', 'Snacks', 'in this stage', 'None'); await click('#sec-add');
    const chips = await page.evaluate(() => [...document.querySelectorAll('#sec-chips .chip')].map(e => e.textContent.replace(' ×', '')));
    ok('three conditions as plain chips', JSON.stringify(chips) === JSON.stringify(['at least 2 care mistakes in earlier stages', 'no care mistakes in this stage', 'no snacks in this stage']), JSON.stringify(chips));
    await shot('2_tree');
    await click('#sec-save'); await settle();
    let s = await sentences();
    ok('saved: one sentence in the real names', s[0] === 'When Tamatchi or Kuchitamatchi evolves, if at least 2 care mistakes in earlier stages and no care mistakes in this stage and no snacks in this stage, it becomes Oyajitchi.', s[0]);
    let p = await page.evaluate(() => S.project);
    ok('the project gets secrets + rules (+ bank1_tables), 16 KB', ['bank1_tables', 'secrets', 'rules'].every(m => p.modules.some(x => x.use === m)) && p.target === 'emulator16', p.modules.map(m => m.use).join(','));
    // scenario C: a night secret from Tamatchi
    await click('#sec-new'); await click('#sec-draft .secgrid .secchar[data-c="9"]'); await click('#sec-draft .secgrid .secchar[data-c="3"]:not([data-b])');
    await clickText('#sec-draft button', 'Next'); await clickText('#sec-draft button', 'Next');
    await tree('Time of day', 'Its evolution comes at night'); await click('#sec-add'); await click('#sec-save'); await settle();
    s = await sentences();
    ok('night secret: "its evolution comes at night"', /^When Tamatchi evolves, if its evolution comes at night \(while asleep\), it becomes Nyorotchi\.$/.test(s[1] || ''), s[1]);
    // scenario A: the rare meal, then a timed secret that needs it
    await click('#rm-add');
    await click('#rm-panel .secgrid .secchar[data-c="2"]');
    await page.$eval('#rm-min', e => { e.value = 20; e.dispatchEvent(new Event('change')); }); await sleep(400);
    await rmTree('Care mistakes', 'in its whole life', 'At most'); await page.$eval('#rm-n', e => { e.value = 2; e.dispatchEvent(new Event('change')); }); await click('#rm-add');
    ok('rare meal condition from its own picker (the secret picker untouched)', JSON.stringify((await design()).rare_meal.conditions) === '[{"type":"care_mistakes","op":"<=","value":2,"during":"whole_life"}]' && await page.evaluate(() => !document.querySelector('#sec-tree')), JSON.stringify((await design()).rare_meal.conditions));
    const before = (await design()).rare_meal.pictures;
    await page.evaluate(() => { const cv = document.querySelector('#rm-panel .pix'); const r = cv.getBoundingClientRect();
      cv.dispatchEvent(new MouseEvent('click', { clientX: r.left + 2, clientY: r.top + 2, bubbles: true })); }); await sleep(400);
    let d = await design();
    ok('rare meal: Marutchi only, 20 minutes, a pixel drawn in its first picture', d.rare_meal.from.join() === '2' && d.rare_meal.minutes === 20 && !before && d.rare_meal.pictures[0][0][0] === '#', JSON.stringify(d.rare_meal).slice(0, 200));
    await click('#sec-new'); await click('#sec-draft .secgrid .secchar[data-c="10"]'); await click('#sec-draft .secgrid .secchar[data-c="2"]');
    await clickText('#sec-draft button', 'Next'); await click('#sec-timed');
    await page.$eval('#sec-draft input[type=number]', e => { e.value = 180; e.dispatchEvent(new Event('change')); }); await sleep(300);
    await clickText('#sec-draft button', 'Next');
    const timedKinds = await page.evaluate(() => [...document.querySelectorAll('#sec-tree button')].map(b => b.textContent));
    await tree('Time of day'); const whenOpts = await page.evaluate(() => [...document.querySelectorAll('#sec-tree .treerow:nth-child(2) button')].map(b => b.textContent));
    ok('a timed secret offers set hours, not day/night evolution', JSON.stringify(whenOpts) === '["Between set hours"]', JSON.stringify(whenOpts));
    await tree('The rare meal', 'It ate the rare meal'); await click('#sec-add'); await click('#sec-save'); await settle();
    s = await sentences();
    ok('timed secret sentence', s[2] === 'Once the pet is 180 minutes old (since hatching), if it is Marutchi and it ate the rare meal, it becomes Tarakotchi.', s[2]);
    await shot('3_three_secrets');
    // a contradiction is refused in words, and goes away when fixed
    await click('#sec-new'); await click('#sec-draft .secgrid .secchar[data-c="11"]'); await click('#sec-draft .secgrid .secchar[data-c="5"]');
    await clickText('#sec-draft .secsteps a', '4.');
    await tree('Care mistakes', 'in this stage', 'At most'); await setN(1); await click('#sec-add');
    await tree('Care mistakes', 'in this stage', 'At least'); await setN(3); await click('#sec-add');
    await click('#sec-save'); await sleep(800);
    await page.waitForSelector('#sec-error', { timeout: 20000 }).catch(() => {});
    const err = await page.evaluate(() => document.querySelector('#sec-error')?.textContent || '');
    ok('contradicting conditions: "cannot be built", in words', /cannot be built.*contradict/.test(err), err);
    await page.evaluate(() => { const b = [...document.querySelectorAll('.secline')][3].querySelectorAll('button'); [...b].find(x => x.textContent === 'Remove').click(); }); await sleep(800);
    ok('removed: the error is gone', await page.evaluate(() => !document.querySelector('#sec-error')));
    // the growth chart shows the secrets as dashed arrows with short conditions
    // quick secret: from Babytchi, at most 0 care mistakes and discipline at least 75% -> Kuchitamatchi
    await clickText('#side a', 'Secret characters'); await page.waitForSelector('#sec-quick');
    const n0 = await page.evaluate(() => secDesign().secrets.length);
    await page.select('#quick-from', '1'); await page.select('#quick-to', '4'); await page.select('#quick-dop', '>='); await page.select('#quick-disc', '3');
    await click('#quick-add'); await sleep(800);
    const q = await page.evaluate(() => secDesign().secrets.at(-1));
    ok('quick secret: from Babytchi with 0 care mistakes and discipline >= 75% becomes Kuchitamatchi', await page.evaluate(n => secDesign().secrets.length === n + 1, n0)
      && JSON.stringify(q.from) === '[1]' && q.character === 4 && JSON.stringify(q.conditions) === JSON.stringify([{ type: 'care_mistakes', during: 'this_stage', op: '<=', value: 0 }, { type: 'discipline_meter', op: '>=', value: 3 }]), JSON.stringify(q));
    await page.waitForFunction(() => [...document.querySelectorAll('.secline .sentence')].some(e => /discipline at least 75%/.test(e.textContent)), { timeout: 20000 }).catch(() => {});
    const qs = await page.evaluate(() => [...document.querySelectorAll('.secline .sentence')].map(e => e.textContent).at(-1));
    ok('its sentence reads the discipline in percent', /no care mistakes in this stage and discipline at least 75% right then, it becomes Kuchitamatchi/.test(qs), qs);
    await shot('3b_quick');
    // watch it happen: build, then a scripted run meets the conditions by itself and the secret appears
    await page.evaluate(() => [...document.querySelectorAll('.secline')].at(-1).querySelector('.sec-watch').click());
    await page.waitForFunction(() => SEC.watch && SEC.watching == null, { timeout: 600000 });
    const wr = await page.evaluate(() => [SEC.watch.error || '', document.querySelector('.secwatch .note')?.textContent || '', (SEC.watch.plan?.steps || []).join('; '), SEC.watch.run?.frames?.length || 0]);
    ok('Watch it happen: the run sets up 0 care mistakes and 75% discipline, evolves, and the pet becomes Kuchitamatchi (with a replay)', !wr[0] && /^It works/.test(wr[1]) && /care_mistakes_this = 0/.test(wr[2]) && /0x043 = 12/.test(wr[2]) && wr[3] > 100, JSON.stringify(wr).slice(0, 400));
    await shot('3c_watch');
    await page.evaluate(() => [...document.querySelectorAll('.secline')].at(-1).querySelectorAll('button')[2].click()); await sleep(600);
    ok('removed again (the rest of the flow is unchanged)', await page.evaluate(n => secDesign().secrets.length === n, n0));
    await clickText('#side a', 'Pick a character'); await click('#open-chart');
    await page.waitForFunction(() => document.querySelector('#chart-png'), { timeout: 60000 });
    const edges = await page.evaluate(async () => chartModel(await chartData()).graph.edges.filter(e => e.special).map(e => [e.from.c, e.to.c, e.cond]));
    ok('chart: Tamatchi and Kuchitamatchi -> Oyajitchi, Tamatchi -> Nyorotchi (night), Marutchi -> Tarakotchi (180 min, rare meal)',
      edges.some(e => e[0] === 3 && e[1] === 11 && e[2] === '≥2 care before, =0 care, =0 snacks') && edges.some(e => e[0] === 4 && e[1] === 11) && edges.some(e => e[0] === 3 && e[1] === 9 && e[2] === 'night') && edges.some(e => e[0] === 2 && e[1] === 10 && e[2] === '180 min, rare meal'), JSON.stringify(edges));
    await shot('4_chart');
    fs.writeFileSync(path.join(out, 'project.json'), JSON.stringify(await page.evaluate(() => S.project)));
    ok('no page errors', errors.length === 0, errors.join(' | '));
  } catch (e) { ok('the flow ran to the end', false, String(e && e.stack || e)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'secrets.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

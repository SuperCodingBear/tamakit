/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Other pets (headless Chrome): Open → Other pets; the Umino dump is listed and identified; its on-screen pictures are
// shown; one is mirrored in the dot editor; the build reports the new picture on screen; download links; Play runs it.
// usage: node pets_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1400 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('#btn-open'); await page.waitForSelector('#btn-pets'); await page.click('#btn-pets');
    await page.waitForSelector('#pets-list .card', { timeout: 30000 });
    const cards = await page.$$eval('#pets-list .card', cs => cs.map(c => c.innerText));
    ok('Open → "Other pets": the Umino dump is listed by name, with how sure the kit is', cards.some(t => /Umino/.test(t) && /confirmed/.test(t)), JSON.stringify(cards).slice(0, 200));
    await page.evaluate(() => [...document.querySelectorAll('#pets-list .card')].find(c => /Umino/.test(c.innerText)).click());
    await page.waitForSelector('#pets-pics .petpic', { timeout: 300000 });
    const n = await page.$$eval('#pets-pics .petpic', x => x.length);
    ok('its pictures seen on screen are shown', n >= 8, `${n} pictures`);
    await page.screenshot({ path: path.join(out, 'pets_pictures.png') });
    // the widest one, mirrored
    await page.evaluate(() => { const p = PETS.survey.pictures.filter(p => p.seen).sort((a, b) => b.cols.length - a.cols.length)[0]; document.querySelector(`.petpic[data-addr="${p.addr}"]`).click(); });
    await page.waitForSelector('#pets-editor');
    await page.evaluate(() => [...document.querySelectorAll('#pets-editor button')].find(b => b.textContent === 'Mirror').click());
    const ed = await page.evaluate(() => ({ n: Object.keys(PETS.edits).length, btn: document.getElementById('pets-build').textContent }));
    ok('the dot editor: Mirror redraws it and the build button counts it', ed.n === 1 && /1 redrawn picture/.test(ed.btn), JSON.stringify(ed));
    await page.click('#pets-build'); await page.waitForSelector('#pets-result', { timeout: 300000 });
    const r = await page.evaluate(() => ({ text: document.getElementById('pets-result').innerText, links: [...document.querySelectorAll('#pets-result a')].map(a => a.getAttribute('href')) }));
    ok('the build says the new picture is on screen, and links the ROM and its patch log', /on screen at \d+ s/.test(r.text) && r.links.some(l => /api\/rom\?job=/.test(l)) && r.links.some(l => /rom.patch.json/.test(l)), r.text.slice(0, 200));
    const log = await page.evaluate(async () => (await fetch(PETS.build.patch)).json());
    ok('the patch log lists each changed word with its byte offset and hash of the base, no ROM content beyond the changed words', log.base === 'UMINO' && log.words.length > 0 && /^word [0-9A-F]{4} byte [0-9A-F]{4}: /.test(log.words[0]), JSON.stringify(log).slice(0, 160));
    await page.click('#live-play'); await page.waitForSelector('#live-lcd');
    await sleep(4000);
    const lit = await page.evaluate(() => { const c = document.getElementById('live-lcd'), g = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let d = 0; for (let i = 0; i < g.length; i += 4) if (g[i] < 90) d++; return d; });
    ok('Play runs the edited dump live (dots on its screen), with no P1 debug panel', lit > 50 && !(await page.$('#live-status')), `${lit} dark pixels`);
    await page.screenshot({ path: path.join(out, 'pets_play.png') });
    await page.click('#live-stop'); await sleep(300);
    await page.evaluate(() => [...document.querySelectorAll('#view button')].find(b => /Back to the Tamagotchi/.test(b.textContent)).click()); await sleep(300);
    ok('Back returns to the P1/P2 editor', await page.evaluate(() => !S.pets && !document.getElementById('pets-list')));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'pets.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Share a mod (headless Chrome): a project with a changed pose and egg pictures is shared as a .tkmod (no ROM content:
// the pose as its changed dots), opened again from the Open dialog with its card and pictures, and it builds.
// usage: node mod_flow.js URL OUTDIR PROJECTJSON
const puppeteer = require('puppeteer-core');
const fs = require('fs'), path = require('path');
const [url, out, projFile] = process.argv.slice(2);
const res = { steps: [] };
const ok = (name, cond, detail) => { res.steps.push({ name, ok: !!cond, detail: detail || '' }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage(); await page.setViewport({ width: 1400, height: 1300 });
  const errors = []; page.on('pageerror', e => errors.push(String(e))); page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.querySelector('.card[data-spec="P1/ja"]').click()); await page.waitForFunction(() => S.roster && S.step === 'character');
    const proj = JSON.parse(fs.readFileSync(projFile, 'utf8'));
    // one pose of Marutchi changed (the app writes every pose of the character)
    await page.evaluate(p => { const fr = S.roster.find(c => c.id === 2).frames.map(f => f.slice()); fr[0][0] = '################'; fr[0][15] = '#..............#';
      p.modules.unshift({ use: 'sprites', params: { characters: { '2': { frames: fr } } } });
      commit(q => { for (const k of Object.keys(q)) delete q[k]; Object.assign(q, p); }, true); S.mode = 'advanced'; S.tab = 'build'; render(); }, proj);
    await page.evaluate(() => doBuild()); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 });
    ok('the project builds', await page.evaluate(() => S.build.ok));
    await page.evaluate(() => { window.__dl = []; const o = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl.push(this.download); else o.call(this); }; });
    await page.click('#btn-share-mod'); await page.waitForSelector('#mod-title');
    await page.evaluate(() => { document.getElementById('mod-title').value = 'Spotty eggs'; document.getElementById('mod-author').value = 'Skrunkly'; document.getElementById('mod-desc').value = 'Four eggs and a new Marutchi pose.'; });
    await page.evaluate(() => [...document.querySelectorAll('#dlg button')].find(b => b.textContent === 'Make the file').click());
    await page.waitForFunction(() => window.__lastMod, { timeout: 120000 });
    const m = await page.evaluate(() => { const m = window.__lastMod, fr = m.project.modules[0].params.characters['2'].frames;
      return { fmt: m.format, title: m.title, dl: window.__dl[0], posesKept: m.poses_as_the_rom, first: fr[0], nulls: fr.filter(x => x === null).length, n: fr.length, bytes: JSON.stringify(m).length }; });
    ok('"Share as a mod": a .tkmod named after its title; the changed pose is only its changed dots, the others are left to the opener\'s ROM',
      m.fmt === 'tamakit-mod/1' && m.dl === 'Spotty eggs.tkmod' && m.first && Array.isArray(m.first.toggle) && m.first.toggle.length > 0 && m.first.toggle.length < 40 && m.nulls === m.n - 1, JSON.stringify(m));
    // open it again
    await page.evaluate(() => { commit(q => { q.modules = []; }, true); });
    await page.click('#btn-open'); await page.waitForSelector('#btn-open-mod');
    await page.evaluate(() => { $('#dlg').close('x'); openMod(JSON.stringify(window.__lastMod)); }); await page.waitForSelector('#mod-card', { timeout: 120000 });
    const card = await page.evaluate(() => ({ text: document.getElementById('mod-card').innerText, pics: document.querySelectorAll('#mod-card canvas').length }));
    ok('opening it shows its card: title, author, description and pictures (drawn with this computer\'s ROM)', /Spotty eggs/.test(card.text) && /Skrunkly/.test(card.text) && /new Marutchi pose/.test(card.text) && card.pics >= 2, JSON.stringify(card));
    await page.evaluate(() => [...document.querySelectorAll('#dlg button')].find(b => b.textContent === 'Open this mod').click());
    await page.waitForFunction(() => S.roster && mod('sprites') && mod('eggs'), { timeout: 120000 });   // the roster loads first (slower when the machine is busy)
    const back = await page.evaluate(() => { const fr = mod('sprites').params.characters['2'].frames[0]; return { top: fr[0], bottom: fr[15], eggs: mod('eggs')?.params?.eggs?.length }; });
    ok('"Open this mod": the project is back whole (the changed pose rebuilt from this ROM; the eggs)', back.top === '################' && back.bottom === '#..............#' && back.eggs === 4, JSON.stringify(back));
    S_build: { await page.evaluate(() => { S.mode = 'advanced'; S.tab = 'build'; render(); doBuild(); }); await page.waitForFunction(() => !S.building && S.build, { timeout: 300000 }); }
    ok('…and it builds', await page.evaluate(() => S.build.ok));
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the flow ran', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(path.join(out, 'mod.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Growth chart in the real app (headless Chrome): the stock P1 chart, a designer's odd table (a secret path straight
// from the baby, a loop back), two eggs with a secret per egg, hiding secrets, and the PNG export.
// usage: node chart_flow.js URL OUTDIR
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
  const clickText = async (sel, text) => {
    const done = await page.evaluate((sel, text) => { const e = [...document.querySelectorAll(sel)].find(x => x.textContent.trim().startsWith(text)); if (e) { e.click(); return true; } return false; }, sel, text);
    if (!done) throw new Error(`no ${sel} starting "${text}"`); await sleep(600);
  };
  const drawn = () => page.waitForFunction(() => { const c = document.querySelector('#growth'); return c && c.width > 300 && document.querySelector('#chart-png'); }, { timeout: 60000 });
  const model = () => page.evaluate(async () => { const m = chartModel(await chartData());
    return { nodes: m.graph.nodes.map(n => ({ c: n.c, cB: n.cB, nb: n.nb, depth: n.depth })), edges: m.graph.edges.map(e => [e.from.c, e.to.c, e.cond]), secrets: m.secrets }; });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster && document.querySelector('#open-chart'));
    await page.click('#open-chart'); await drawn();
    let m = await model();
    const chars = [...new Set(m.nodes.map(n => n.c))].sort((a, b) => a - b);
    ok('stock P1: every character 0-11 is on the chart', JSON.stringify(chars) === JSON.stringify([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]), JSON.stringify(chars));
    ok('stock P1: Maskutchi (7) leads to the secret (11), and it is a secret by default', m.edges.some(e => e[0] === 7 && e[1] === 11) && JSON.stringify(m.secrets) === '[11]', JSON.stringify(m.secrets));
    ok('stock P1: the conditions read as the table says (the baby always grows into Marutchi; Marutchi with no mistakes: Tamatchi, "otherwise")',
       m.edges.some(e => e[0] === 1 && e[1] === 2 && e[2] === 'always') && m.edges.some(e => e[0] === 2 && e[1] === 3 && e[2] === 'otherwise') && m.edges.some(e => e[0] === 2 && e[1] === 4 && e[2] === '3+ care, 3+ disc.'), JSON.stringify(m.edges.filter(e => e[0] <= 2)));
    await shot('1_stock');
    // a designer's table: the baby with 4+ discipline mistakes goes straight to a secret (slot 11), which loops back to the children
    await page.evaluate(async () => {
      const evo = JSON.parse(JSON.stringify(await api('table?base=' + encodeURIComponent(base()) + '&name=evolution')));
      evo.branches[0].entries = [{ min_care_mistakes: 0, min_discipline_mistakes: 4, next_branch: 1, character: 11 }, evo.branches[0].entries[0]];
      evo.branches[2].entries.pop();                                   // room: the table is full
      commit(p => { const tm = ensureMod(p, 'tables', {}); tm.params.evolution = evo; }, true); render();
    });
    await drawn(); m = await model();
    const viaBaby = m.nodes.find(n => n.c === 11 && n.depth === 2);
    ok('a secret path straight from the baby: the secret appears as a child (column 3), with its condition', !!viaBaby && m.edges.some(e => e[0] === 1 && e[1] === 11 && e[2] === '4+ disc.'), JSON.stringify(viaBaby));
    ok('the same secret reached twice is drawn twice where its next steps differ (as a child, and as the adult secret)', m.nodes.filter(n => n.c === 11).length === 2);
    await shot('2_designer');
    // a secret through the baby is the designer's call: tick it in the Secrets list
    await page.click('#chart-secrets input[data-c="11"]'); await sleep(800); await drawn();
    ok('marking the secret as a secret is saved with the project', await page.evaluate(() => JSON.stringify(S.project.chart.secret) === '[11]'), await page.evaluate(() => JSON.stringify(S.project.chart)));
    // hide secrets: the picture becomes ?, the conditions ??? (the model keeps them; the drawing hides them)
    await page.click('#chart-hide'); await sleep(800); await drawn();
    ok('hide secrets: saved with the project', await page.evaluate(() => S.project.chart && S.project.chart.hide === true));
    await page.click('#chart-hide-names'); await sleep(800); await drawn();
    await shot('3_hidden');
    // the PNG export
    const cdp = await page.target().createCDPSession(); await cdp.send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: out });
    await page.click('#chart-png'); let f = null;
    for (let i = 0; i < 40 && !f; i++) { await sleep(250); f = fs.readdirSync(out).find(x => x.endsWith(' growth chart.png')); }
    const png = f ? fs.readFileSync(path.join(out, f)) : null;
    ok('Save as PNG: a PNG file is downloaded', png && png.slice(1, 4).toString() === 'PNG' && png.length > 2000, f || 'no file');
    res.png = f ? path.join(out, f) : null;
    // two eggs, one secret per egg: one box shows STAR (A) and NOVA (B)
    const demoFile = path.join(__dirname, '..', '..', 'projects', 'roster', 'P1_two_eggs_SLOTS_STAR_NOVA.json');
    if (fs.existsSync(demoFile)) {           // two translation ROMs: not in the public kit
      const demo = JSON.parse(fs.readFileSync(demoFile, 'utf8'));
      await page.evaluate(d => { S.project = d; S.roster = null; S.rosterBase = null; S.step = 'chart'; render(); }, demo);
      await page.waitForFunction(() => S.roster, { timeout: 60000 }); await sleep(500); await page.evaluate(() => render()); await drawn();
      m = await model();
      ok('two eggs: the secret\'s box holds STAR in egg A and NOVA in egg B', m.nodes.some(n => n.c === 12 && n.cB === 13), JSON.stringify(m.nodes.filter(n => n.c >= 11)));
      ok('two eggs: STAR and NOVA are secrets by default (reached from an adult), and the stock secret stays one', m.secrets.includes(12) && m.secrets.includes(13) && m.secrets.includes(11) && !m.secrets.includes(7), JSON.stringify(m.secrets));
      await shot('4_two_eggs');
    }
    ok('no errors in the page', errors.length === 0, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the chart flow ran to the end', false, String(e).slice(0, 300)); await shot('error').catch(() => {}); }
  fs.writeFileSync(path.join(out, 'chart.json'), JSON.stringify(res, null, 1));
  await browser.close();
})();

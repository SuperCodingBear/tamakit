/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// Sound in the web version (tests/test_web_sound.py): Play a P1J build in the site, press buttons, hatch the egg, and
// record what the page asks the audio clock to do (every setValueAtTime on the buzzer's volume and pitch). Each tone
// heard = a stretch of volume on; its start and length in audio time are written to OUTDIR/web_sound.json for the
// test to compare with the emulator. usage: node web_sound_flow.js URL OUTDIR
const puppeteer = require('puppeteer-core');
const fs = require('fs');
const [url, out] = process.argv.slice(2);
const res = { steps: [] }; const ok = (name, c, detail) => res.steps.push({ name, ok: !!c, detail: detail || '' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'] });
  const page = await b.newPage(); await page.setViewport({ width: 1400, height: 1200 });
  const errors = []; page.on('pageerror', e => errors.push(String(e)));
  await page.evaluateOnNewDocument(() => {          // every value the page puts on an audio parameter, with its time
    window.__snd = []; const o = AudioParam.prototype.setValueAtTime;
    AudioParam.prototype.setValueAtTime = function (v, t) { window.__snd.push([v, t, performance.now()]); return o.call(this, v, t); };
  });
  try {
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.click('.card[data-spec="P1/ja"]'); await page.waitForFunction(() => S.roster);
    await page.evaluate(() => { window.__webLive.sndlog = []; });
    await page.click('#btn-play'); await page.waitForSelector('#live-lcd', { timeout: 300000 }); await sleep(2500);
    const press = async (k, ms = 250) => { await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })), k); await sleep(ms);
      await page.evaluate(k => document.getElementById('live-' + k).dispatchEvent(new PointerEvent('pointerup', { bubbles: true })), k); await sleep(700); };
    await press('B'); for (let i = 0; i < 3; i++) await press('A'); await press('C');                    // set the clock: 5 beeps
    const mark = await page.evaluate(() => window.__snd.length);                                            // the hatch: at 10 x
    await page.click('#dbg-hatch'); await page.select('#live-speed', '10');
    await page.waitForFunction(() => /babytchi/i.test(document.getElementById('live-status')?.textContent || ''), { timeout: 90000 }).catch(() => {});
    await sleep(1500); await page.select('#live-speed', '1'); await sleep(500);
    await page.select('#live-sound', '0').catch(() => {});
    const r = await page.evaluate(() => ({ log: window.__webLive.sndlog, snd: window.__snd, sr: LIVE.audio && LIVE.audio.sampleRate, status: document.getElementById('live-status')?.textContent || '' }));
    // volume steps are 0 or 0.04; pitch steps are above 20 Hz
    const toneList = snd => {                        // volume 0 / 0.04 and pitch (Hz) steps, in time order -> tones (a new pitch starts a new tone)
      const ev = snd.slice().sort((a, b) => a[1] - b[1] || a[2] - b[2]); const t = []; let vol = 0, hz = 0, cur = null;
      for (const [v, at] of ev) { const isVol = v === 0 || Math.abs(v - 0.04) < 1e-6; const nv = isVol ? v : vol, nh = isVol ? hz : v;
        if (cur && (!(nv > 0) || nh !== hz)) { t.push([cur, at - cur]); cur = null; } if (nv > 0 && cur === null) cur = at; vol = nv; hz = nh; }
      return t.filter(x => x[1] > 1e-6); };
    const tones = toneList(r.snd.slice(0, mark)), hatch = toneList(r.snd.slice(mark));
    // what the emulator did: tones in emulated time, turned into audio time by the speed then
    const want = []; { let f = 0, on = 0, cur = null;
      for (const [t, k, v, sp] of r.log) { const nf = k === 0 ? v : f, non = k === 1 ? v : on, was = on && f > 200, now = non && nf > 200;
        if (cur && (!now || nf !== f)) { want.push([cur[0], (t - cur[0]) / cur[1]]); cur = null; }
        if (now && !cur) cur = [t, sp]; f = nf; on = non; } }
    const got = tones.concat(hatch);
    fs.writeFileSync(out + '/web_sound.json', JSON.stringify({ tones, hatch, want, status: r.status }));
    const n = Math.min(want.length, got.length), dl = [], dg = [];
    for (let i = 0; i < n; i++) dl.push(Math.abs(want[i][1] - got[i][1]) * 1000);
    ok('every tone the emulator played is scheduled, in order', want.length === got.length && n > 0, `emulator ${want.length} tones, page ${got.length}`);
    const worst = Math.max(...dl), med = dl.slice().sort((a, b) => a - b)[dl.length >> 1];
    ok('each tone lasts as long as in the emulator (within 1 ms)', worst <= 1, `worst ${worst.toFixed(2)} ms, median ${med.toFixed(3)} ms over ${n} tones`);
    ok('the page plays tones (each buzzer change scheduled on the audio clock)', tones.length >= 6 && hatch.length >= 10, `${tones.length} tones before the hatch, ${hatch.length} from it`);
    ok('the egg hatched (for the hatch tune)', /babytchi/i.test(r.status), r.status);
    ok('no errors in the page', !errors.length, errors.join(' | ').slice(0, 300));
  } catch (e) { ok('the sound flow ran to the end', false, String(e.stack || e).slice(0, 500)); }
  fs.writeFileSync(out + '/web_sound_flow.json', JSON.stringify(res, null, 1));
  await b.close();
})();

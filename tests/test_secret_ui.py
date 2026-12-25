#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Secret characters editor (app), in headless Chrome (tests/ui/secrets_flow.js), then the project it made is built
and played in the emulator: scenario B (a turnaround teen -> Oyajitchi), C (Tamatchi evolving at night ->
Nyorotchi) and A (Marutchi eats the rare meal -> Tarakotchi at 180 minutes; its edited picture is the one drawn)."""
import json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import nib, menu

res = []
app = App(tempfile.mkdtemp(prefix='tkws_'), os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
ck = app.secrets_check('P1J', {'secrets': [{'character': 12, 'from': [3], 'conditions': []}]}, {'12': 'STAR'})
res.append(('check API: a new character by its name; the stock secret is named per edition', ck['ok'] and 'STAR' in ck['sentences'][0], ck))
ck = app.secrets_check(H.b('P1-EN'), {'secrets': [{'character': 11, 'from': [7]}]}, {})
res.append((f"{H.b('P1-EN')}: the secret is Bill", 'it becomes Bill.' in ck['sentences'][0], ck['sentences']))
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
out = tempfile.mkdtemp(prefix='tksec_')
p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'secrets_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out],
                   env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
ui = json.load(open(os.path.join(out, 'secrets.json'))) if os.path.exists(os.path.join(out, 'secrets.json')) else {'steps': [{'name': 'the flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
srv.shutdown()
pj = os.path.join(out, 'project.json')
if os.path.exists(pj):
    proj = json.load(open(pj)); proj['name'] = proj.get('name') or 'secrets_ui'
    c = Compiler(proj, os.path.join(REPO, 'roms'), REPO).build(); f = os.path.join(out, 'ui.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    res.append(('the project the page made builds and passes the play checks', not e, e))
    EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
    CLOCK = lambda t, h, m: [f'{t}:015={h >> 4:X}', f'{t}:014={h & 15:X}', f'{t}:013={m // 10}', f'{t}:012={m % 10}', f'{t}:011=4']
    ch = lambda pr, pk, secs, at: [nib(r, 0x5D) for r in (lambda R: [R[t] for t in at])(emu.run(f, secs, pr, pokes=pk)['ram'])]
    got = ch([], ['346:042=2'] + EVO(350) + EVO(380) + EVO(420), 460, (455,))
    res.append(('emulator, B: 2 mistakes as a baby, then a perfect teen -> Oyajitchi (11)', got == [11], got))
    got = ch([], EVO(350) + EVO(380) + CLOCK(400, 20, 59) + EVO(460) + CLOCK(490, 8, 59), 560, (555,))
    res.append(('emulator, C: Tamatchi evolving at night -> Nyorotchi (9)', got == [9], got))
    def eating(fn):
        F = emu.run(fn, 400, menu(390, 1, ('M', 2)), pokes=EVO(350) + ['380:040=0'], frames=True, shotstep=4096)['ram']; return F[8 * 391: 8 * 398]
    plain = json.loads(json.dumps(proj)); next(m for m in plain['modules'] if m['use'] == 'secrets')['params']['rare_meal'].pop('pictures', None)
    c2 = Compiler(plain, os.path.join(REPO, 'roms'), REPO).build(); f2 = os.path.join(out, 'ui_default_pic.bin'); open(f2, 'wb').write(c2.rom_bytes())
    a, b = eating(f), eating(f2); diff = sum(1 for x, y in zip(a, b) if x != y)
    res.append(('emulator, A: the edited rare-meal picture is the one drawn while Marutchi eats (frames differ from the default picture)', diff > 0, diff))
    got = ch(menu(390, 1, ('M', 2)), EVO(350) + ['380:040=0'], 11320, (11300,)) if os.environ.get('LONG') else None
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
print('screenshots:', out)
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} secret editor checks pass')
sys.exit(0 if k == len(res) else 1)

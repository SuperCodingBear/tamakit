#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Paste / drop graphics, blank-tile characters, the single-line tree, behind the pet (app), then its project built.
Old: Secret characters editor (app), in headless Chrome (tests/ui/gfx_flow.js), then the project it made is built
and played in the emulator: scenario B (a turnaround teen -> Oyajitchi), C (Tamatchi evolving at night ->
Nyorotchi) and A (Marutchi eats the rare meal -> Tarakotchi at 180 minutes; its edited picture is the one drawn)."""
import json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import nib, menu

res = []
app = App(tempfile.mkdtemp(prefix='tkws_'), os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
out = tempfile.mkdtemp(prefix='tkgfx_')
p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'gfx_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out],
                   env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
ui = json.load(open(os.path.join(out, 'gfx.json'))) if os.path.exists(os.path.join(out, 'gfx.json')) else {'steps': [{'name': 'the flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
srv.shutdown()
pj = os.path.join(out, 'project.json')
if os.path.exists(pj):
    proj = json.load(open(pj)); proj['name'] = 'gfx'
    c = Compiler(proj, os.path.join(REPO, 'roms'), REPO).build(); f = os.path.join(out, 'gfx.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    res.append(('the project the page made (blank-tile character drawn, poop behind, rare meal, single line) builds and passes the play checks', not e, e))
    EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
    R = emu.run(f, 470, [], pokes=EVO(350) + EVO(380) + EVO(420))['ram']; line = [nib(R[t], 0x5D) for t in (349, 375, 415, 465)]
    res.append(('emulator: the single line baby -> child 2 -> teen 3 -> adult 5', line == [1, 2, 3, 5], line))
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
print('screenshots:', out)
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} graphics editor checks pass')
sys.exit(0 if k == len(res) else 1)

#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The 20 Dec app batch in headless Chrome (tests/ui/studio_flow.js): poses by state at one size, screen mockups
(moves by state, movement / animation / overlay steps), the hidden "nothing" graphic, drawing by halves and halves
from other characters, save / load a character as an image, the chart's death screens and a secret path."""
import json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler

res = []
app = App(tempfile.mkdtemp(prefix='tkws_'), os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
from tamakit import tables as T
from tamakit.compiler import _scan_roms
R0 = _scan_roms(os.path.join(REPO, 'roms'))
rg = {b: T.reserved_glyphs(R0[b][0]) for b in R0}
res.append(('the "nothing" graphic is 3F on every base (found from the overlay table, not assumed)', all(v == ['3F'] for v in rg.values()), str(rg)))
d = app.death('P1J')
res.append(('death screens from the emulator: P1J shows the dying pet and the grave (2-4 screens)', 2 <= len(d['screens']) <= 4, str(len(d['screens']))))
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
if node and chrome and npath:
    out = tempfile.mkdtemp(prefix='tkstudio_')
    p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'studio_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out],
                       env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
    ui = json.load(open(os.path.join(out, 'studio.json'))) if os.path.exists(os.path.join(out, 'studio.json')) else {'steps': [{'name': 'the app flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
    for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
    print('screenshots:', out)
else: res.append(('page: headless Chrome with puppeteer-core available', False, 'install puppeteer-core in ~/uitest, and Chrome'))
srv.shutdown()
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} app batch checks pass')
sys.exit(0 if k == len(res) else 1)

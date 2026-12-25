#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Other pets in the app (tests/ui/pets_flow.js, headless Chrome): list, pictures, redraw, build with the on-screen check, Play.
The roms folder is a copy of the kit's plus the Umino dump; skipped when that dump is not here (tests/pet_dumps.py)."""
import json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler
sys.path.insert(0, os.path.dirname(__file__)); import pet_dumps

res = []
umino = pet_dumps.find().get('9142d58924afe0e1')
if not umino: print('skipped: the Umino dump is not here (set TAMAKIT_PET_DUMPS)'); print('0/0 other-pet page checks (skipped)'); sys.exit(0)
roms = tempfile.mkdtemp(prefix='tkroms_')
for f in os.listdir(os.path.join(REPO, 'roms')): shutil.copy(os.path.join(REPO, 'roms', f), roms)
shutil.copy(umino, os.path.join(roms, 'TamagotchiUmino.bin'))
app = App(tempfile.mkdtemp(prefix='tkws_'), roms)
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
out = tempfile.mkdtemp(prefix='tkpets_')
p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'pets_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out],
                   env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
ui = json.load(open(os.path.join(out, 'pets.json'))) if os.path.exists(os.path.join(out, 'pets.json')) else {'steps': [{'name': 'the flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
srv.shutdown()
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
print('screenshots:', out)
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} other-pet page checks pass')
sys.exit(0 if k == len(res) else 1)

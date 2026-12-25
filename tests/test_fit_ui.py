#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Make it fit in the app (tests/ui/fit_flow.js, headless Chrome): a project too big to build, the ways out that fit, Apply, then it builds."""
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
out = tempfile.mkdtemp(prefix='tkfit_')
# all four pack games on P1J with none of the room-making modules: too big as it is
PJ = os.path.join(out, 'big.json')
pp = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
pp['modules'] = [m for m in pp['modules'] if m['use'] not in ('no_lcd_test', 'bank1_tables', 'overlays_bank1')]
for m in pp['modules']:
    if m['use'] == 'minigame' and isinstance(m['params'].get('program'), str): m['params']['program'] = json.load(open(os.path.normpath(os.path.join(REPO, 'projects/games_pack', m['params']['program']))))
json.dump(pp, open(PJ, 'w'))
p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'fit_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out, PJ],
                   env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
ui = json.load(open(os.path.join(out, 'fit.json'))) if os.path.exists(os.path.join(out, 'fit.json')) else {'steps': [{'name': 'the flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
srv.shutdown()
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
print('screenshots:', out)
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} make-it-fit checks pass')
sys.exit(0 if k == len(res) else 1)

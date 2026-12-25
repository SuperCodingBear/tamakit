#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Growth chart (app): drawn from the project's own evolution table, in headless Chrome (tests/ui/chart_flow.js):
the stock P1 chart and its conditions; a designer's table with a secret path straight from the baby; marking a
secret, hiding secrets (picture ?, conditions ???, names); the PNG export; two eggs with a secret per egg."""
import json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler

res = []
app = App(tempfile.mkdtemp(prefix='tkws_'), os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
r = app.roster('P1J')['characters']
res.append(('roster API: every character has its everyday picture (state 1, pose A)', all(0 <= c['idle'] < len(c['frames']) for c in r)))
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
if node and chrome and npath:
    out = tempfile.mkdtemp(prefix='tkchart_')
    p = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'chart_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/', out],
                       env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1500)
    ui = json.load(open(os.path.join(out, 'chart.json'))) if os.path.exists(os.path.join(out, 'chart.json')) else {'steps': [{'name': 'the chart flow ran', 'ok': False, 'detail': p.stderr[-300:]}]}
    for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
    if ui.get('png'):
        from PIL import Image
        im = Image.open(ui['png'])
        res.append(('the PNG opens: a full-size chart (wider than the page shows it)', im.width > 1200 and im.height > 400, f'{im.width} x {im.height}'))
    print('screenshots:', out)
else: res.append(('page: headless Chrome with puppeteer-core available', False, 'install puppeteer-core in ~/uitest, and Chrome'))
srv.shutdown()
for x in res: print(('PASS' if x[1] else 'FAIL'), x[0], ('' if x[1] or len(x) < 3 else '- ' + str(x[2])))
k = sum(1 for x in res if x[1]); print(f'{k}/{len(res)} chart checks pass')
sys.exit(0 if k == len(res) else 1)

#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The whole app in the browser (tools/make_web.py, docs/WEB.md): the site is built from this tree and served by a plain
static server, and the app's own page tests (tests/ui/*_flow.js) are run against it unchanged. The test server also
serves testroms/ (this tree's ROM files), which the page loads with ?seed=1, since a fresh browser has none.
usage: python3 tests/test_web_app.py [flow ...]      (default: the list below)
Skipped when Zig or npm is not here."""
import functools, glob, http.server, json, os, shutil, subprocess, sys, tempfile, threading, time
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H, pet_dumps
if subprocess.run([sys.executable, '-m', 'ziglang', 'version'], capture_output=True).returncode or not shutil.which('npm'):
    print('skipped: Zig or npm is not here'); print('0/0 web app checks (skipped)'); sys.exit(0)
# flow, extra arguments (relative to the repo)
FLOWS = [('beginner_flow', []), ('live_flow', []), ('mod_flow', ['projects/try_these/P1J_eggs_with_pictures.json']), ('translate_flow', []),
         ('gallery_flow', []), ('help_flow', []), ('extras_flow', []), ('tree_flow', []), ('secrets_flow', []), ('scenes_flow', []),
         ('gfx_flow', []), ('tracker_flow', []), ('chart_flow', []), ('editors_flow', []), ('pets_flow', []),
         ('roster_flow', []), ('batch_flow', []), ('studio_flow', []), ('fit_flow', ['@big']), ('web_sound_flow', [])]
pick = sys.argv[1:]   # flow names to run (all if none); FLOWJS=path runs that script in place of the flow's own and prints its log
out = tempfile.mkdtemp(prefix='tkwebapp_'); site = os.path.join(out, 'site')
t = time.time(); r = subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'make_web.py'), REPO, site], capture_output=True, text=True)
if r.returncode: print('FAIL building the site:', r.stderr[-600:]); sys.exit(1)
print(r.stdout.strip(), f'({time.time() - t:.0f} s)')
tr = os.path.join(site, 'testroms'); os.makedirs(tr)
names = []
for i in H.bases('P1J', 'P1-EN', 'P2J'):
    f = H.files(i)[i]; shutil.copy(os.path.join(REPO, 'roms', f), tr); names.append(f)
umino = pet_dumps.find().get('9142d58924afe0e1')
if umino: shutil.copy(umino, os.path.join(tr, 'TamagotchiUmino.bin')); names.append('TamagotchiUmino.bin')
json.dump(names, open(os.path.join(tr, 'list.json'), 'w'))
class Hd(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm'}
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Hd, directory=site)); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/?seed=1'
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
total = passed = 0; bad = []
def big_project():
    # as in test_fit_ui: all four pack games on P1J with none of the room-making modules, too big as it is
    pj = os.path.join(out, 'big.json')
    pp = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    pp['modules'] = [m for m in pp['modules'] if m['use'] not in ('no_lcd_test', 'bank1_tables', 'overlays_bank1')]
    for m in pp['modules']:
        if m['use'] == 'minigame' and isinstance(m['params'].get('program'), str):
            m['params']['program'] = json.load(open(os.path.normpath(os.path.join(REPO, 'projects/games_pack', m['params']['program']))))
    json.dump(pp, open(pj, 'w')); return pj
def arg(x): return big_project() if x == '@big' else os.path.join(REPO, x)
for flow, extra in FLOWS:
    if pick and flow not in pick: continue
    if flow == 'pets_flow' and not umino: print(f'skip {flow}: no Umino dump'); continue
    d = os.path.join(out, flow); os.makedirs(d)
    t = time.time()
    r = subprocess.run(['node', (os.environ.get('FLOWJS') or os.path.join(REPO, 'tests', 'ui', flow + '.js')), URL, d] + [arg(x) for x in extra],
                       capture_output=True, text=True, env=dict(os.environ, NODE_PATH=npath), timeout=1500)
    steps = []
    for j in glob.glob(os.path.join(d, '*.json')):
        try: data = json.load(open(j))
        except Exception: continue
        steps += data.get('steps', []) if isinstance(data, dict) else []
    k = sum(1 for s in steps if s.get('ok')); n = len(steps)
    total += n; passed += k
    if os.environ.get('FLOWJS'): print(r.stdout[-6000:])
    print(f'{"PASS" if n and k == n else "FAIL"} {flow}: {k}/{n} ({time.time() - t:.0f} s)')
    for s in steps:
        if not s.get('ok'): bad.append(flow); print('     -', s.get('name', '')[:120], '|', str(s.get('detail', ''))[:240])
    if not n: bad.append(flow); print('     ', (r.stdout + r.stderr)[-500:])
srv.shutdown()
print(f'{passed}/{total} web app checks pass' + (f'; failed: {", ".join(dict.fromkeys(bad))}' if bad else '')); sys.exit(0 if passed == total and not bad else 1)

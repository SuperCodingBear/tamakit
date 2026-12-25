#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The web version (tools/make_web.py, docs/WEB.md): the site is built from this tree and served by a plain static
server from a sub-folder (/tamakit/, as GitHub Pages serves a project site), then driven in headless Chrome with no
test seeding (tests/ui/web_flow.js): TamaKit starts, takes the ROM files through Add ROM files (a modified one listed
as not used), builds an example project with its emulator checks, gives the ROM to download, keeps the files over a
reload, removes one. The ROM the page built must equal the native build byte for byte.
The rest of the app in the browser: tests/test_web_app.py (every page test, run against this site).
Skipped when Zig (pip install ziglang) or npm is not here."""
import functools, http.server, json, os, shutil, subprocess, sys, tempfile, threading
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
if subprocess.run([sys.executable, '-m', 'ziglang', 'version'], capture_output=True).returncode or not shutil.which('npm'):
    print('skipped: Zig or npm is not here'); print('0/0 web checks (skipped)'); sys.exit(0)
out = tempfile.mkdtemp(prefix='tkweb_'); root = os.path.join(out, 'pages'); site = os.path.join(root, 'tamakit')
r = subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'make_web.py'), REPO, site], capture_output=True, text=True)
if r.returncode: print('FAIL building the site:', r.stderr[-600:]); sys.exit(1)
print(r.stdout.strip())
class Hd(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm'}
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Hd, directory=root)); threading.Thread(target=srv.serve_forever, daemon=True).start()
roms = [os.path.join(REPO, 'roms', f) for f in H.files('P1J', 'P1-EN').values()]
bad = os.path.join(out, 'modified.bin'); d = bytearray(open(roms[0], 'rb').read()); d[200] ^= 1; open(bad, 'wb').write(d)
proj = 'projects/try_these/P1J_eggs_with_pictures.json'
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
r = subprocess.run(['node', os.path.join(REPO, 'tests', 'ui', 'web_flow.js'), f'http://127.0.0.1:{srv.server_address[1]}/tamakit/', out, os.path.join(REPO, proj), *roms, bad],
                   capture_output=True, text=True, env=dict(os.environ, NODE_PATH=npath), timeout=1200)
srv.shutdown()
lines = [l for l in r.stdout.splitlines() if l.startswith(('PASS', 'FAIL'))]
for l in lines: print(l[:400])
if not lines: print(r.stdout[-800:], r.stderr[-1200:])
from tamakit.compiler import Compiler
same = False
if os.path.exists(os.path.join(out, 'web_build.bin')):
    p = json.load(open(os.path.join(REPO, proj))); p['inputs']['base'] = 'P1/ja'
    c = Compiler(p, os.path.join(REPO, 'roms'), os.path.dirname(os.path.join(REPO, proj))).build()
    same = bytes(c.rom_bytes()) == open(os.path.join(out, 'web_build.bin'), 'rb').read()
print(('PASS' if same else 'FAIL') + f' the ROM the page built ({proj}) is byte for byte the native build')
n = sum(l.startswith('PASS') for l in lines) + same; t = len(lines) + 1
print(f'{n}/{t} web checks pass'); sys.exit(0 if n == t else 1)

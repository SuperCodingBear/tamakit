#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The app window: full screen by default (--window for a window), and the Quit button closes it (desktop only)."""
import json, os, sys, tempfile, threading, urllib.request
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.gui import desktop
from tamakit.gui.server import App, handler
from http.server import ThreadingHTTPServer
res = []
def check(n, ok, d=''): res.append((n, bool(ok), d))
a = desktop.browser_args('chrome', 'http://x/', '/p'); w = desktop.browser_args('chrome', 'http://x/', '/p', fullscreen=False)
check('the window opens full screen', '--start-fullscreen' in a and '--app=http://x/' in a, a)
check('--window: a 1280 x 860 window instead', '--start-fullscreen' not in w and '--window-size=1280,860' in w, w)
app = App(tempfile.mkdtemp(), os.path.join(REPO, 'roms'))
check('in a browser tab (no desktop window) Quit is hidden', app.info()['desktop'] is False)
quit = threading.Event(); app.on_quit = quit.set
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_address[1]}/api/'
check('in the desktop window Quit is shown', json.load(urllib.request.urlopen(base + 'info'))['desktop'] is True)
r = urllib.request.urlopen(urllib.request.Request(base + 'quit', data=b'{}', headers={'Content-Type': 'application/json'}))
check('Quit closes the window', json.load(r)['ok'] and quit.wait(3))
srv.shutdown()
for n, ok, d in res: print('PASS' if ok else 'FAIL', n, '' if ok else d)
k = sum(o for _, o, _ in res); print(f'{k}/{len(res)} desktop window checks pass'); sys.exit(0 if k == len(res) else 1)

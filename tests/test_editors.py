# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""M12 exit check: the visual editors, driven in the real page (tests/ui/editors_flow.js), make a project whose ROM
does what was edited, checked in the emulator:
  - settings / evolution / a small graphic: the built ROM's decoded tables hold the edits;
  - evolution: the baby grows into Tamatchi (character 3) instead of Marutchi (after its hour);
  - the game icon opens the new list: MEAL feeds (hunger up), PLAY runs the new game, whose added step gives a
    happy heart at the end.
Also: the editor endpoints (editor info, table check, menu preview) and the game schema covering the language."""
import json, os, shutil, subprocess, sys, tempfile, threading, urllib.request
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler
from tamakit import emu, tables as T, isa, minigame as MG
from tamakit.emu import menu, nib

res = []
ws = tempfile.mkdtemp(prefix='tkws_')
app = App(ws, os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'

# endpoints
ed = app.editor('P1J')
res.append(('editor info: font, 64 small graphics, texts, field ranges', len(ed['glyphs']) == 64 and 'A' in ed['font'] and ed['settings_fields']['weight_max']['max'] == 99))
res.append(('game schema names exactly the language\'s statements and conditions', set(ed['game']['statements']) == set(MG.STATEMENTS) and set(ed['game']['conditions']) == set(MG.CONDITIONS)))
st = app.table('P1J', 'settings'); st['characters'][2]['hunger_interval_min'] = 999
res.append(('table check refuses a value that does not fit, in words', 'does not fit' in app.table_check('P1J', 'settings', st).get('error', '')))
pv = app.menu_preview('P1J', {'entries': [{'text': 'MEAL', 'do': 'meal'}, {'text': 'BACK', 'do': 'back'}, {'text': 'X', 'do': 'back'}]})
res.append(('menu preview: 3 lines = 2 pages of 32 x 16, arrow on the first line', pv['ok'] and len(pv['pages']) == 2 and len(pv['pages'][0]) == 16 and pv['pages'][0][3].startswith('.#####')))

# the page
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules', os.path.join(REPO, 'tests', 'ui', 'node_modules')) if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
if node and chrome and npath:
    out = tempfile.mkdtemp(prefix='tked_')
    r = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'editors_flow.js'), URL, out], env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1800)
    ui = json.load(open(os.path.join(out, 'result.json'))) if os.path.exists(os.path.join(out, 'result.json')) else {'steps': [{'name': 'the editor flow ran', 'ok': False, 'detail': r.stderr[-300:]}]}
    for s in ui['steps']: res.append(('page: ' + s['name'], s['ok'], s['detail']))
    if ui.get('rom'):
        romp = os.path.join(out, 'built.bin'); open(romp, 'wb').write(urllib.request.urlopen(ui['rom']).read())
        W = isa.load(romp)
        S2 = T.CODECS['settings'].decode(W)['characters'][2]; E = T.CODECS['evolution'].decode(W)['branches'][0]['entries'][0]
        G = T.CODECS['glyphs'].decode(W)['glyphs']['00']
        res.append(('the ROM: Marutchi\'s hunger interval 1 min, branch 0 becomes character 3, graphic 00 has its new dot', S2['hunger_interval_min'] == 1 and E['character'] == 3 and G[0][0] == '#'))
        R = emu.run(romp, 4300)['ram']
        seen = [nib(R[t], 0x5D) for t in range(300, 4300)]
        grown = next((300 + i for i, c in enumerate(seen) if c not in (0, 1)), None)
        res.append(('the ROM in the emulator: the baby grows into Tamatchi (character 3), never Marutchi', grown is not None and seen[grown - 300] == 3 and 2 not in seen, f'first grown character {seen[grown - 300] if grown else None} at {grown} s'))
        # the game icon -> the list: B on line 1 (MEAL) feeds
        R = emu.run(romp, 360, menu(345, 3, ('M', 1.5)))['ram']
        h0, h1 = nib(R[344], 0x40), nib(R[-1], 0x40)
        res.append(('game icon -> list -> MEAL: the pet eats (hunger up)', h1 > h0, f'hunger {h0} -> {h1}'))
        # A to line 2 (PLAY), B: the game; B every second; then the reward step: happy up by a heart
        pr = menu(345, 3, ('L', 1.5), ('M', 1.5)) + [f'{353 + i}:M' for i in range(30)]
        R = emu.run(romp, 400, pr)['ram']
        a0, a1 = nib(R[344], 0x41), nib(R[-1], 0x41)
        res.append(('game icon -> list -> PLAY: the new game runs and its added step gives a happy heart', a1 - a0 >= 4, f'happy {a0} -> {a1}'))
    # themes: chosen in the page; every text colour against its background reaches WCAG AA (4.5:1)
    r = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'themes_flow.js'), URL, out], env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=600)
    th = json.load(open(os.path.join(out, 'themes.json'))) if os.path.exists(os.path.join(out, 'themes.json')) else {'steps': [{'name': 'the theme flow ran', 'ok': False, 'detail': r.stderr[-300:]}], 'colours': {}}
    for s_ in th['steps']: res.append(('page: theme ' + s_['name'], s_['ok'], s_['detail']))
    def lum(c):
        c = c.lstrip('#'); c = ''.join(x * 2 for x in c) if len(c) == 3 else c
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return sum(w * f(int(c[i:i + 2], 16) / 255) for w, i in ((0.2126, 0), (0.7152, 2), (0.0722, 4)))
    def ratio(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x + 0.05) / (y + 0.05)
    PAIRS = [('ink', 'bg'), ('ink', 'panel'), ('muted', 'bg'), ('muted', 'panel'), ('accent-ink', 'accent'), ('ok', 'panel'), ('warn', 'panel'), ('bad', 'panel'), ('lcd-on', 'lcd'), ('bg', 'ok')]
    for t, C in th['colours'].items():
        low = [(f, b, round(ratio(C[f], C[b]), 1)) for f, b in PAIRS if ratio(C[f], C[b]) < 4.5]
        res.append((f'theme {t}: every text colour reaches 4.5:1 on its background', not low and len(C) == 12, str(low)))
    print('screenshots:', out)
else:
    res.append(('page: headless Chrome with puppeteer-core available (NODE_PATH)', False, 'install: npm install puppeteer-core in ~/uitest, and Chrome'))

srv.shutdown()
for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] or len(r) < 3 else '- ' + str(r[2])))
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} editor checks pass')
sys.exit(0 if k == len(res) else 1)

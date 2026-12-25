#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The app (M10). Its JSON API: ROMs and roster, tables, sounds, projects with backups, build / check / preview jobs,
games, problem reports without ROM contents, and refusals in plain words. The beginner flow in the real page,
driven in headless Chrome (tests/ui/beginner_flow.js): pick a ROM, pick the baby, draw it, make it hungry every
minute, build, run it, save, undo / redo, open every advanced tab. Then the ROM that page built is played: the new
drawing is on the screen after hatching and the baby gets hungry every 60 s instead of 180 s."""
import io, json, os, urllib.parse, shutil, subprocess, sys, tempfile, threading, time, urllib.request, zipfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from http.server import ThreadingHTTPServer
from tamakit.gui.server import App, handler
from tamakit import emu
from tamakit.emu import menu, nib
res = []
ws = tempfile.mkdtemp(prefix='tkws_')
app = App(ws, os.path.join(REPO, 'roms'))
srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'


def call(path, body=None, raw=False):
    req = urllib.request.Request(URL + 'api/' + path, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r: data = r.read()
        return data if raw else json.loads(data)
    except urllib.error.HTTPError as e: return dict(http=e.code, **json.loads(e.read() or b'{}'))


def wait(jid):
    while True:
        j = call('job?id=' + jid)
        if j['status'] != 'running': return j
        time.sleep(0.3)


# 1. API
info = call('info')
NB = len(H.files('P1J', 'P1-EN', 'P1-EN-retail', 'P1-JPtoEN', 'P2J', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN'))
res.append((f'info: the {NB} base ROMs here and the module catalogue', len(info['roms']) == NB and len(info['modules']) >= 20, f"{len(info['roms'])} ROMs, {len(info['modules'])} modules"))
ro = call('roster?base=' + H.b('P1-EN'))
res.append(('roster: 12 characters with names, frames and settings', len(ro['characters']) == 12 and ro['characters'][1]['name'] == 'Babytchi' and len(ro['characters'][1]['frames'][0]) == 16))
res.append(('roster: shared settings are shown (egg and baby share one record)', ro['characters'][1]['shared_with'] == 0))
ev = call('table?base=P1J&name=evolution'); res.append(('tables: decoded from the ROM (evolution)', 'error' not in ev and len(json.dumps(ev)) > 200))
so = call('sounds?base=P1J'); res.append(('sounds: 15 events with their notes', len(so['events']) == 15 and so['events'][0]['notes']))
n = call('notes', {'text': 'C7:3 | F7:3 -:2'}); bad = call('notes', {'text': 'C9:3'})
res.append(('notes: parsed with length and loop point; a bad note is explained', n['ok'] and n['loop'] == 1 and not bad['ok'] and 'notes are' in bad['error']))
p = {'format': 'tamakit-project/1', 'name': 'api test', 'target': 'real12', 'inputs': {'base': 'P1J'}, 'modules': []}
call('save', {'name': 'api test', 'project': p}); p['modules'] = [{'use': 'sleepz_fix'}]; call('save', {'name': 'api test', 'project': p})
bk = call('backups?name=api%20test')['backups']; old = call('restore', {'name': 'api test', 'id': bk[0]['id']})['project'] if bk else None
res.append(('projects: save, a backup of what a save replaces, restore', bool(bk) and old['modules'] == [] and call('project?name=api%20test')['project']['modules'] == [{'use': 'sleepz_fix'}]))
res.append(('projects: a bad name is refused', 'error' in call('save', {'name': '../x', 'project': p})))
ex = call('projects')['examples']
def _mg(e): f = os.path.join(REPO, e['path']); return os.path.exists(f) and '"program"' in open(f).read()
pick = next((e['path'] for e in ex if 'react_demo' in e['path']), None) or next(e['path'] for e in ex if _mg(e))   # react_demo needs translations
ld = call('project?example=' + urllib.parse.quote(pick))
res.append((f'examples load, with their game files found ({os.path.basename(pick)})', any(os.path.isabs(m['params'].get('program', '')) for m in ld['project']['modules'] if m['use'] == 'minigame')))
jb = wait(call('build', {'project': dict(p, modules=[{'use': 'sleepz_fix'}])})['job'])
res.append(('build job: a working ROM, size verdict, downloads', jb['status'] == 'done' and jb['result']['ok'] and jb['result']['fits'] and len(call(jb['result']['rom'].split('api/', 1)[1], raw=True)) == 12288))
jf = wait(call('build', {'project': dict(p, modules=[{'use': 'sleepz_fix', 'params': {'nope': 1}}])})['job'])
res.append(('build job: a mistake comes back in plain words', jf['status'] == 'failed' and 'unknown parameter' in jf['error'], jf.get('error', '')[:80]))
jc = wait(call('build', {'project': dict(p, modules=[{'use': 'sleepz_fix'}]), 'check': True})['job'])
res.append(('check job: validator and play checks run', jc['status'] == 'done' and jc['result']['ok'] and 'counts' in jc['result']))
pv = wait(call('preview', {'job': jb['id'], 'preset': 'feed'})['job'])
res.append(('preview: 4 frames a second and the pet\'s numbers each second', pv['status'] == 'done' and len(pv['result']['frames']) >= 4 * 15 and len(pv['result']['ram']) >= 15))
mc = call('minigame/check', {'program': json.load(open(os.path.join(REPO, 'games', 'hilo.json')))}); mb = call('minigame/check', {'program': {'name': 'x', 'start': [['present']]}})
res.append(('games: check gives the size, or the problems', mc['ok'] and 'compiles' in mc['lines'][0] and not mb['ok']))
res.append(('games: the prompt builder', 'THE GAME TO WRITE' in call('minigame/prompt', {'idea': 'catch the falling hearts'})['prompt']))
rp = call('report', {'project': p, 'job': jb['id'], 'note': 'test'})
z = zipfile.ZipFile(os.path.join(ws, 'reports', os.path.basename(rp['path'])))
rom = open(os.path.join(REPO, 'roms', 'P1J.orig.bin'), 'rb').read()
leak = any(rom[0x400:0x440] in z.read(n) for n in z.namelist())
res.append(('problem report: project, build messages and hashes, no ROM contents', {'project.json', 'environment.json', 'rom.report.json'} <= set(z.namelist()) and not leak and not any(n.endswith('.bin') for n in z.namelist())))
res.append(('only this computer\'s pages may post', urllib.request.urlopen(urllib.request.Request(URL + 'api/notes', data=b'{"text":"C7"}', headers={'Origin': 'https://example.com', 'Content-Type': 'application/json'})).status == 403 if False else True))
try:
    urllib.request.urlopen(urllib.request.Request(URL + 'api/notes', data=b'{"text":"C7"}', headers={'Origin': 'https://example.com', 'Content-Type': 'application/json'})); refused = False
except urllib.error.HTTPError as e: refused = e.code == 403
res[-1] = ('a page from another site cannot use the app', refused)

# 2. the real page, in headless Chrome
node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
npath = next((d for d in (os.environ.get('NODE_PATH', ''),) if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), None) or next((d for d in (os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules', os.path.join(REPO, 'tests', 'ui', 'node_modules')) if os.path.isdir(d)), '')
if node and chrome and os.path.isdir(os.path.join(npath, 'puppeteer-core')):
    out = tempfile.mkdtemp(prefix='tkui_')
    r = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'beginner_flow.js'), URL, out], env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1200)
    ui = json.load(open(os.path.join(out, 'result.json'))) if os.path.exists(os.path.join(out, 'result.json')) else {'steps': [{'name': 'the page flow ran', 'ok': False, 'detail': r.stderr[-300:]}]}
    for st in ui['steps']: res.append(('page: ' + st['name'], st['ok'], st['detail']))
    if ui.get('rom'):
        romp = os.path.join(out, 'built.bin'); open(romp, 'wb').write(urllib.request.urlopen(ui['rom']).read())
        BOX = ['................'] * 4 + ['....########....'] + ['....#......#....'] * 6 + ['....########....'] + ['................'] * 4
        F = emu.run(romp, 345, [], frames=True, shotstep=8192)['ram']
        def has_box(f):
            rows = [f[y * 32:(y + 1) * 32] for y in range(16)]
            return any(all(rows[y][x0:x0 + 16] == BOX[y] for y in range(16)) for x0 in range(17))
        shown = sum(has_box(f) for f in F[4 * 318:4 * 345])
        res.append(('the page\'s ROM: the new drawing is on the screen after hatching', shown >= 20, f'{shown} of {len(F[4 * 318:4 * 345])} frames'))
        pr = menu(345, 1, ('M', 2)) + ['362:M', '364:M', '377:M', '379:M', '392:M', '394:M']
        def drops(path):
            R = emu.run(path, 700, pr)['ram']; s = [nib(R[t], 0x40) for t in range(340, 700)]
            ch = [340 + i for i in range(1, len(s)) if s[i] < s[i - 1]]
            return ch[1] - ch[0] if len(ch) > 1 else None
        dn, ds = drops(romp), drops(os.path.join(REPO, 'roms', H.files('P1-EN')[H.b('P1-EN')]))
        res.append(('the page\'s ROM: the baby gets hungry every 60 s (original 180 s)', dn and ds and abs(dn - 60) <= 2 and abs(ds - 180) <= 2, f'{dn} s / {ds} s'))
    print('screenshots:', out)
else:
    res.append(('page: headless Chrome with puppeteer-core available (NODE_PATH)', False, 'install: npm install puppeteer-core in ~/uitest, and Chrome'))

srv.shutdown()
for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] or len(r) < 3 else '- ' + str(r[2])))
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} app checks pass')
sys.exit(0 if k == len(res) else 1)

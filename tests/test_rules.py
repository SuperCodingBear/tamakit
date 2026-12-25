#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Rule engine checks in the emulator: the poop-sickness mod rebuilt as rule data behaves like the hand-written
module; a multi-condition secret evolution happens only when every condition holds; a rule variable counts; a
rule starts a sound. Every build is validated."""
import os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from concurrent.futures import ThreadPoolExecutor
from tamakit.compiler import Compiler
from tamakit import validate as V, emu
from tamakit.emu import menu, nib
ROMS = os.path.join(REPO, 'roms'); TMP = tempfile.mkdtemp(); res = []
def rom(mods, name, base='P1J'):
    c = Compiler(dict(format='tamakit-project/1', target='emulator16', inputs={'base': base}, modules=mods), ROMS).build()
    F = [f for f in V.static(c) if f['severity'] != 'info']
    p = os.path.join(TMP, name + '.bin'); open(p, 'wb').write(c.rom_bytes()); return p, F, c

POOP = {'rules': [{'name': f'poop sickness ({w})', 'when': w,
                   'if': [{'ram': '0x048', 'bit': 3, 'is': 0}, {'ram': '0x05A', 'op': '<', 'ram2': '0x04D'}, {'ram': '0x010', 'bit': 0, 'is': 0}],
                   'then': [{'set': ['0x20D', '0x20E', '0x20F'], 'value': 0}]} for w in ('fed_meal', 'fed_snack')]}
data_rom, F1, _ = rom([{'use': 'rules', 'params': POOP}], 'poop_data')
stock = os.path.join(TMP, 'stock.bin'); open(stock, 'wb').write(Compiler(dict(format='tamakit-project/1', target='emulator16', inputs={'base': 'P1J'}, modules=[]), ROMS).build().rom_bytes())
meals = menu(345, 1, ('M', 2)) + menu(356, 1, ('M', 2)) + menu(367, 1, ('M', 2)) + menu(378, 1, ('M', 2)) + menu(389, 1, ('L', 1), ('M', 1), ('M', 2)) + menu(400, 1, ('L', 1), ('M', 1), ('M', 2))
def sick(r): return any(nib(l, 0x48) & 8 for l in r['ram'][346:])
jobs = {'data, poop': (data_rom, ['340:04D=8']), 'data, clean': (data_rom, ['340:04D=0']), 'stock, poop': (stock, ['340:04D=8'])}
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
    out = dict(zip(jobs, ex.map(lambda j: emu.run(j[0], 420, meals, pokes=j[1] + ['344:048=0', '344:20F=9']), jobs.values())))
res.append(('poop-sickness as data: eating with poop around makes the pet sick', sick(out['data, poop']) and not F1, f'sick: {sick(out["data, poop"])}'))
res.append(('poop-sickness as data: no poop, no sickness', not sick(out['data, clean']), f'sick: {sick(out["data, clean"])}'))
res.append(('control: the stock ROM does not get sick from the same meals', not sick(out['stock, poop']), f'sick: {sick(out["stock, poop"])}'))

# secret evolution: the baby becomes the secret character (B) only with no care mistakes, no discipline mistakes,
# weight 6 or less and after 18:00; otherwise the stock choice (Marutchi, 2) stands
SECRET = {'rules': [{'name': 'secret evolution', 'when': 'evolved',
                     'if': [{'ram': '0x05D', 'op': '==', 'value': 2}, {'ram': '0x042', 'op': '==', 'value': 0}, {'ram': '0x051', 'op': '==', 'value': 0},
                            {'ram': ['0x046', '0x047'], 'op': '<=', 'value': 6, 'bcd': True}, {'ram': ['0x014', '0x015'], 'op': '>=', 'value': 18, 'bcd': True}],
                     'then': [{'set': '0x05D', 'value': 0xB}, {'set': '0x050', 'value': 0xF}], 'stop': True}]}
sec_rom, F3, _ = rom([{'use': 'rules', 'params': SECRET}], 'secret')
base = ['344:042=0', '344:051=0', '344:014=9', '344:015=1', '345:05C=5']           # 19:xx, no mistakes
cases = {'all conditions': base, 'one care mistake': base + ['344:042=1'], 'one discipline mistake': base + ['344:051=1'],
         'too early (17:xx)': base[:2] + ['344:014=7', '344:015=1', '345:05C=5'], 'too heavy (weight 7)': base + ['344:046=7']}
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
    ev = dict(zip(cases, ex.map(lambda pk: emu.run(sec_rom, 380, pokes=pk), cases.values())))
got = {k: (nib(r['ram'][-1], 0x5D), nib(r['ram'][-1], 0x50)) for k, r in ev.items()}
res.append(('secret evolution: all conditions met -> secret character B', got['all conditions'][0] == 0xB and not F3, f'char {got["all conditions"][0]:X}, branch {got["all conditions"][1]:X}'))
for k in list(cases)[1:]:
    res.append((f'secret evolution: {k} -> stock choice', got[k][0] == 2, f'char {got[k][0]:X}'))
r = ev['all conditions']
res.append(('secret evolution: the secret character\'s settings were loaded', r['ram'][-1][0x230:0x24A] != ev['one care mistake']['ram'][-1][0x230:0x24A], 'settings RAM differs from Marutchi\'s'))

# a rule variable counts meals; on the 2nd meal a rule starts a sound
COUNT = {'vars': {'meals': 1}, 'rules': [{'name': 'count', 'when': 'fed_meal', 'then': [{'add': 'var:meals', 'value': 1}]},
                                         {'name': 'fanfare', 'when': 'fed_meal', 'if': [{'ram': 'var:meals', 'op': '==', 'value': 2}], 'then': [{'sound': '0x0AE'}]}]}
cnt_rom, F4, c4 = rom([{'use': 'rules', 'params': COUNT}], 'count')
va = next(n for m, n in c4.notes if 'variable meals' in n).split('0x')[1][:3]
three = menu(345, 1, ('M', 2)) + ['360:M', '362:M']      # 15 s apart (a meal takes ~10 s); the cursor stays on food
r = emu.run(cnt_rom, 392, three); r2 = emu.run(stock, 392, three)
vals = [nib(r['ram'][t], int(va, 16)) for t in (344, 358, 373)]
res.append(('rule variable counts meals', vals == [0, 1, 2] and not F4, f'before, after meal 1, after meal 2: {vals} (RAM 0x{va})'))
ptr = lambda rr, t: int(rr['ram'][t][0x37] + rr['ram'][t][0x36], 16)        # sound pointer M37:M36
jingle = lambda rr: [t for t in range(358, 392) if 0xAE <= ptr(rr, t) < 0xC4]
res.append(('a rule starts a sound (the 0xAE jingle plays after the 2nd meal only)', bool(jingle(r)) and min(jingle(r)) > 360 and not jingle(r2),
            f'jingle playing at {jingle(r)[:3]}...; stock: {jingle(r2) or "never"}'))
# all five hooks at once (example project, bank1_tables makes room in bank 0): tick and event hooks fire
import json
from tamakit.compiler import build
c5 = build(os.path.join(REPO, 'projects', 'examples', 'P1J_rules_demo.json'), ROMS, TMP, 'demo')
F5 = [f for f in V.static(c5) if f['severity'] != 'info']
r = emu.run(os.path.join(TMP, 'demo.bin'), 360, pokes=['345:05C=4'])
tk = [nib(r['ram'][t], 0x00C) | nib(r['ram'][t], 0x00D) << 4 for t in (340, 350)]
res.append(('all five hooks in one build: tick hook counts main-loop passes', tk[0] != tk[1] and not F5, f'counter {tk[0]} -> {tk[1]} over 10 s'))
res.append(('all five hooks in one build: event hook sees a poop event', nib(r['ram'][344], 0x00B) == 0 and nib(r['ram'][-1], 0x00B) == 1,
            f'poop counter {nib(r["ram"][344], 0x00B)} -> {nib(r["ram"][-1], 0x00B)}'))
bad = 0
for n, ok, d in res:
    bad += not ok; print(f'{"PASS" if ok else "FAIL"}  {n:62s} {d}')
print(f'{len(res)} rule checks, {bad} failed'); sys.exit(1 if bad else 0)

#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Sound (M9): the jingle format round-trips on every base; new jingles play in the emulator exactly as written
(the buzzer's pitch and length, tick by tick, from its sound log), on the events they were given and from the
sound test; stock jingles still play exactly as before after the sound data moves to bank 1; a jingle written in
place fits the original size, 12 KB (P1 and P2); every build passes the validator and the play checks."""
import json, os, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from concurrent.futures import ThreadPoolExecutor
from tamakit import emu, sound as S
from tamakit.emu import menu
from tamakit.compiler import _scan_roms, Compiler
res = []
def prefix_ok(got, want):
    """the run was cut off and a jingle that loops forever goes on: the heard notes and the expected ones must agree
    as far as both go (the last heard note may be cut). Same pitches in the same order; a note may be one tick
    longer or shorter when the timer interrupt was held back for a moment (code running with interrupts off), but
    the drift never adds up (cumulative difference within 1 tick)"""
    want = list(want)
    while want and want[0][0] is None: want.pop(0)            # the log starts at the first sounding note
    g = S.merge(got)[:-1]; w = S.merge(want)
    if len(got) == 1: g = S.merge(got)                        # a single note: compare it too
    n = min(len(g), len(w)); drift = 0
    if not got or n == 0: return False
    for (pg, dg), (pw, dw) in zip(g[:n], w[:n]):
        if pg != pw or abs(dg - dw) > 1: return False
        drift += dg - dw
        if abs(drift) > 1: return False
    return True
B = os.path.join(REPO, 'build', 'projects')
found = _scan_roms(os.path.join(REPO, 'roms'))

# 1. format: every stock jingle, re-encoded from its notes, gives back the same words (in place, same loop point)
for bid, (W, _) in sorted(found.items()):
    bad = []
    for off, ev in S.STOCK.items():
        notes = S.decode(W, off)
        ws, a, entry = [], 0x0E00 | off, 0
        while True:                              # entries up to the first 3-word one (the jingle's end)
            w = W[a + len(ws)]; ws.append(w); entry += 1
            if w & 0xF00 == 0x100:
                if entry == 3: break
                entry = 0
        jump = ws[-1] & 0xFF
        end, loop = ('stop', 0) if jump == S.SILENCE else ('loop', (jump - off) // 2)
        if S.encode(notes[:(len(ws) - 1) // 2], off, end, loop) != ws: bad.append(ev)
    res.append((f'{bid}: the 15 stock jingles re-encode word for word', not bad, ', '.join(bad)))
try: S.parse('C7:4 X9'); ok = False
except S.SoundError: ok = True
res.append(('refuses a note the buzzer cannot play', ok))

# 2. builds
for proj in ('P1J_sound_demo', 'P1J_sound_inplace'):
    r = subprocess.run([sys.executable, '-m', 'tamakit', 'check', f'projects/sound/{proj}.json'], cwd=REPO, capture_output=True, text=True)
    res.append((f'{proj}: builds, validator and play checks pass', r.returncode == 0, (r.stdout.strip().splitlines() or [''])[-2:][0]))
rep = json.load(open(os.path.join(B, 'P1J_sound_demo.report.json')))
res.append(('demo: the 128-word stock sound area in bank 0 is free for code', any('0x0E7D-0x0EFC (128 words) free' in n for n in rep['notes'])))
ip = json.load(open(os.path.join(B, 'P1J_sound_inplace.report.json')))
res.append(('in place: fits the original size (12 KB)', ip['size']['fits_real_hardware']))
for bid, page, tgt in [x for x in (('P2J', 'bank1', 'emulator16'), ('P2-EN', 'stock', 'real12')) if H.has(x[0])] or [('P2J', 'stock', 'real12')]:
    p = {'format': 'tamakit-project/1', 'name': 't', 'target': tgt, 'inputs': {'base': bid},
         'modules': [{'use': 'sounds', 'params': {'page': page, 'jingles': {'rise': 'D6:3 F6:3 G#6:3 C7:3 D7:3 F7:3 G#7:3 C8:6'}, 'events': {'evolve': 'rise'}}}]}
    c = Compiler(p, os.path.join(REPO, 'roms')).build(); path = os.path.join(REPO, 'build', 'tmp', f'snd_{bid}.bin')
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'wb').write(c.rom_bytes())
    heard = S.heard(emu.run(path, 352, [], pokes=['345:05C=5'], sound=True)['sound'], 345, 351.9)
    want = S.expected(S.parse('D6:3 F6:3 G#6:3 C7:3 D7:3 F7:3 G#7:3 C8:6'), 0, 'loop', S.repeats(found[bid][0])['evolve'])
    res.append((f'{bid} ({page}): the new evolve jingle plays as written', heard == want, S.text(heard)[:80]))

# 3. emulator: events in the demo
demo = os.path.join(B, 'P1J_sound_demo.bin'); ref = os.path.join(B, 'P1J_reference.bin')
if not os.path.exists(ref):
    subprocess.run([sys.executable, '-m', 'tamakit', 'build', 'projects/menus/P1J_reference.json'], cwd=REPO, capture_output=True)
prm = [m for m in json.load(open(os.path.join(REPO, 'projects', 'sound', 'P1J_sound_demo.json')))['modules'] if m['use'] == 'sounds'][0]['params']
J = prm['jingles']; W = found['P1J'][0]; reps = S.repeats(W)
def heard(rom, secs, t0, t1, pokes=(), presses=()):
    return S.heard(emu.run(rom, secs, list(presses), pokes=list(pokes), sound=True)['sound'], t0, t1)
jobs = {'evolve': (demo, 352, 345, 351.9, ['345:05C=5']), 'hatch': (demo, 317, 312.5, 317.5),
        'call, reference': (ref, 358, 345, 357.9, ['345:05C=2']), 'call, demo': (demo, 358, 345, 357.9, ['345:05C=2']),
        'death, reference': (ref, 358, 345, 357.9, ['345:05C=6']), 'death, demo': (demo, 358, 345, 357.9, ['345:05C=6']),
        'keys, reference': (ref, 350, 344.9, 349.9, [], ['345:L', '346:L', '347:R']), 'keys, demo': (demo, 350, 344.9, 349.9, [], ['345:L', '346:L', '347:R'])}
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
    H = dict(zip(jobs, ex.map(lambda j: heard(*j), jobs.values())))
res.append(('evolve plays the new "fanfare", repeated as the stock evolve call asks', H['evolve'] == S.expected(S.parse(J['fanfare']), 0, 'loop', reps['evolve'])[:len(H['evolve'])] and len(H['evolve']) >= 3 * len(S.parse(J['fanfare'])), S.text(H['evolve'])[:80]))
hw = S.expected(S.parse(J['hatchling']), 0, 'loop', reps['hatch'])
res.append(('the egg hatches to the new "hatchling", repeated', prefix_ok(H['hatch'], hw) and len(H['hatch']) > len(S.parse(J['hatchling'])), S.text(H['hatch'])[:80]))
for k in ('call', 'death', 'keys'):
    res.append((f'{k}: the stock jingle plays exactly as before after the move to bank 1', H[f'{k}, reference'] == H[f'{k}, demo'] and H[f'{k}, demo'], S.text(H[f'{k}, demo'])[:60]))

# 4. the sound test: every entry (15 stock, 5 new) plays what the ROM holds, and new ones as written
Wd = list(open(demo, 'rb').read()); Wd = [Wd[2 * i] << 8 | Wd[2 * i + 1] for i in range(len(Wd) // 2)]
sp = int(next(n for n in rep['notes'] if 'moved to page' in n).split('page ')[1][:2], 16)
items = [f'0x{o:02X}' for o in sorted(S.STOCK)] + list(J)
new = {f'0x{o:02X}': j for e, j in prm['events'].items() for o, ee in S.STOCK.items() if ee == e}
cnt = {f'0x{o:02X}': reps[e] for o, e in S.STOCK.items() if e in reps}
cnt.update({j: reps[e] for e, j in prm['events'].items() if e in reps})
offs = {j: int(n.split('at 0x')[1][2:4], 16) for n in rep['notes'] for j in J if f'jingle {j} ' in n and 'at 0x' in n}
def test_entry(k):
    pr = menu(345, 3, ('L', 1.5), ('M', 1.5)) + [f'{356 + 0.8 * i:.1f}:L' for i in range(k)] + [f'{356 + 0.8 * k + 0.5:.1f}:M']
    tb = 356 + 0.8 * k + 0.5
    return S.heard(emu.run(demo, int(tb) + 10, pr, sound=True)['sound'], tb + 0.05, tb + 9.5)
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
    got = list(ex.map(test_entry, range(len(items))))
bad = []
for k, it in enumerate(items):
    off = int(it, 16) if it.startswith('0x') else None
    if off is None:                          # a project jingle: where it was placed (the "stop" copy if any)
        cands = [int(n.split('at 0x')[1][2:4], 16) for n in rep['notes'] if f'jingle {it} ' in n]
        off = cands[0] if cands else None
    want = S.decode(Wd, off, cnt.get(it, 0xF0), page=sp, maxn=200, once=False) if off is not None else None
    g = got[k]
    if not want or not prefix_ok(g, want): bad.append(f'{k + 1:02d} {it} heard {S.text(g)[:50]} want {S.text(want)[:50]}')
res.append((f'sound test: all {len(items)} entries play what the ROM holds', not bad, ', '.join(bad)))
first = {it: got[k] for k, it in enumerate(items)}
ok = all(S.merge(first[j][:len(S.parse(J[j]))]) == S.merge(S.parse(J[j])) for j in J)
res.append(('sound test: each new jingle sounds exactly as written (pitch and ticks)', ok, '; '.join(f'{j}: {S.text(first[j])[:40]}' for j in J if S.merge(first[j][:len(S.parse(J[j]))]) != S.merge(S.parse(J[j])))))

# 5. game win / lose (stock GUESS, from the PLAY list)
pr = menu(345, 3, ('M', 1.5)) + [f'{349 + 2 * i:.1f}:M' for i in range(16)]
log = emu.run(demo, 390, pr, sound=True)['sound']; hh = S.text(S.heard(log, 349, 389))
res.append(('stock GUESS rounds end with the new "yay" / "aww"', S.text(S.parse(J['yay'])) in hh or S.text(S.parse(J['aww'])) in hh, hh[:100]))

for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] or len(r) < 3 else '- ' + str(r[2])))
n = sum(1 for r in res if r[1]); print(f'{n}/{len(res)} sound checks pass')
sys.exit(0 if n == len(res) else 1)
